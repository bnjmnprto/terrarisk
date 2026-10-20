"""Source contracts and a compact, real-only research bundle."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from terrarisk.config import COUNTIES, LENDING_YEAR, METRIC_CRS, TRACT_VINTAGE
from terrarisk.ingest import sha256, source_specs


class ContractError(ValueError):
    """An input failed an explicit scientific data contract."""


def require_columns(frame: pd.DataFrame, columns: list[str]) -> None:
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ContractError(f"Missing source columns: {sorted(missing)}")


def normalize_geoid(value: str) -> str | None:
    """HMDA sometimes serializes a numeric tract with a trailing '.0'."""
    value = str(value).strip()
    if value.endswith(".0"):
        value = value[:-2]
    if not value.isdigit() or len(value) not in (10, 11):
        return None
    return value.zfill(11)


def prepare_tracts(path: Path) -> gpd.GeoDataFrame:
    tracts = gpd.read_file(path)
    require_columns(tracts, ["GEOID", "COUNTYFP", "geometry"])
    if tracts.crs is None:
        raise ContractError("Tract CRS is missing")
    tracts = tracts[tracts.GEOID.str[:5].isin(COUNTIES)].to_crs(4326).copy()
    if tracts.empty or tracts.GEOID.duplicated().any() or not tracts.is_valid.all():
        raise ContractError("Missing, duplicate, or invalid tract polygons")
    if set(tracts.GEOID.str[:5]) != set(COUNTIES):
        raise ContractError("Case-study county coverage is incomplete")
    tracts = tracts.rename(columns={"GEOID": "geoid"})[["geoid", "geometry"]]
    tracts["county_fips"] = tracts.geoid.str[:5]
    tracts["county"] = tracts.county_fips.map(COUNTIES)
    tracts["vintage"] = TRACT_VINTAGE
    tracts["area_m2"] = tracts.to_crs(METRIC_CRS).area
    if (tracts.area_m2 <= 0).any():
        raise ContractError("Nonpositive tract area")
    return tracts.sort_values("geoid").reset_index(drop=True)


def prepare_firms(path: Path, receipt: dict, tracts: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, dict]:
    required = ["latitude", "longitude", "acq_date", "acq_time", "satellite", "instrument",
                "confidence", "frp", "type"]
    west, south, east, north = tracts.total_bounds
    nearby = tracts.to_crs(METRIC_CRS).geometry.union_all().buffer(2000)
    pieces, total, bbox_count, rejected = [], 0, 0, 0
    for chunk in pd.read_csv(path, dtype={"acq_time": str}, chunksize=100_000):
        require_columns(chunk, required)
        total += len(chunk)
        chunk = chunk[chunk.longitude.between(west - .03, east + .03)
                      & chunk.latitude.between(south - .03, north + .03)].copy()
        bbox_count += len(chunk)
        accepted = chunk.confidence.isin(["n", "h"]) & chunk["type"].eq(0)
        rejected += int((~accepted).sum())
        chunk = chunk[accepted].copy()
        if chunk.empty:
            continue
        if (not np.isfinite(chunk[["longitude", "latitude", "frp"]].to_numpy()).all()
                or (chunk.frp < 0).any() or not chunk.instrument.eq("VIIRS").all()):
            raise ContractError("Invalid VIIRS numeric value or instrument")
        chunk["observed_at"] = pd.to_datetime(
            chunk.acq_date + " " + chunk.acq_time.str.zfill(4), format="%Y-%m-%d %H%M", utc=True)
        if not chunk.observed_at.dt.year.eq(receipt["observation_year"]).all():
            raise ContractError("Unexpected acquisition year")
        chunk = gpd.GeoDataFrame(chunk, geometry=gpd.points_from_xy(chunk.longitude, chunk.latitude), crs=4326)
        chunk = chunk[chunk.to_crs(METRIC_CRS).geometry.intersects(nearby)].copy()
        # Native acquisition identity: intentionally independent of FRP/derived labels.
        keys = chunk.apply(lambda r: f"{r.satellite}|{r.observed_at.isoformat()}|{r.latitude:.5f}|{r.longitude:.5f}", axis=1)
        chunk["detection_id"] = keys.map(lambda key: hashlib.sha256(key.encode()).hexdigest())
        chunk["source_id"] = receipt["id"]
        chunk["available_at"] = pd.Timestamp(receipt["retrieved_at"])
        pieces.append(chunk[["detection_id", "observed_at", "available_at", "latitude", "longitude",
                             "satellite", "confidence", "frp", "source_id", "geometry"]])
    if not pieces:
        raise ContractError("No eligible observations in the source area")
    fires = gpd.GeoDataFrame(pd.concat(pieces, ignore_index=True), crs=4326)
    before = len(fires)
    repeated = fires[fires.detection_id.duplicated(keep=False)]
    if not repeated.empty and repeated.groupby("detection_id")[["frp", "confidence"]].nunique().gt(1).any().any():
        raise ContractError("Conflicting values for one native acquisition identity")
    fires = fires.drop_duplicates("detection_id").sort_values(["observed_at", "detection_id"])
    return fires, {"original_rows": total, "bbox_rows": bbox_count,
                   "confidence_or_type_excluded_in_bbox": rejected,
                   "duplicate_observations_removed": before - len(fires), "accepted_near_case": len(fires)}


def prepare_hmda(frame: pd.DataFrame, tract_ids: set[str], county: str) -> tuple[pd.DataFrame, dict]:
    required = ["activity_year", "lei", "county_code", "census_tract", "action_taken",
                "loan_purpose", "lien_status", "occupancy_type", "construction_method", "total_units",
                "reverse_mortgage", "open-end_line_of_credit", "business_or_commercial_purpose", "loan_amount"]
    require_columns(frame, required)
    frame = frame.copy()
    if not pd.to_numeric(frame.activity_year).eq(LENDING_YEAR).all():
        raise ContractError("HMDA activity year mismatch")
    if not frame.county_code.astype(str).str.zfill(5).eq(county).all():
        raise ContractError("HMDA county mismatch")
    values = {name: pd.to_numeric(frame[name], errors="coerce") for name in required
              if name not in {"lei", "county_code", "census_tract"}}
    cohort = (values["action_taken"].eq(1) & values["loan_purpose"].eq(1)
              & values["lien_status"].eq(1) & values["occupancy_type"].eq(1)
              & values["construction_method"].eq(1) & values["total_units"].between(1, 4)
              & values["reverse_mortgage"].eq(2) & values["open-end_line_of_credit"].eq(2)
              & values["business_or_commercial_purpose"].eq(2))
    selected = frame[cohort].copy()
    selected["geoid"] = selected.census_tract.map(normalize_geoid)
    selected["amount"] = pd.to_numeric(selected.loan_amount, errors="coerce")
    valid_amount = selected.amount.notna() & np.isfinite(selected.amount) & selected.amount.gt(0)
    matched = selected.geoid.isin(tract_ids) & selected.geoid.str.startswith(county, na=False)
    audit = {
        "source_rows": len(frame), "cohort_rows": len(selected),
        "excluded_outside_cohort": int((~cohort).sum()),
        "invalid_amount_rows": int((~valid_amount).sum()),
        "unmatched_tract_rows": int((~matched).sum()),
        "unmatched_reported_amount": float(selected.loc[~matched & valid_amount, "amount"].sum()),
    }
    selected = selected[valid_amount & matched]
    if selected.empty or selected.lei.isna().any():
        raise ContractError("HMDA cohort empty or missing reporting institution")
    # Keep legitimate identical public rows: redacted identifiers do not permit loan-level deduplication.
    grouped = selected.groupby(["geoid", "lei"], as_index=False).agg(
        originations=("amount", "size"), reported_amount=("amount", "sum"))
    grouped["activity_year"] = LENDING_YEAR
    grouped["amount_lower"] = (grouped.reported_amount - 5000 * grouped.originations).clip(lower=0)
    grouped["amount_upper"] = grouped.reported_amount + 5000 * grouped.originations
    audit["retained_originations"] = int(grouped.originations.sum())
    audit["retained_reported_amount"] = float(grouped.reported_amount.sum())
    audit["invalid_and_matched_rows"] = int((~valid_amount & matched).sum())
    return grouped, audit


def build_bundle(raw: Path, output: Path) -> dict:
    receipts = []
    for spec in source_specs():
        path = raw / spec["filename"]
        receipt = json.loads(path.with_suffix(path.suffix + ".receipt.json").read_text())
        if sha256(path) != receipt["sha256"] or spec["url"] != receipt["url"]:
            raise ContractError(f"Original source hash mismatch: {path.name}")
        receipts.append(receipt)
    tracts = prepare_tracts(raw / "cb_2019_06_tract_500k.zip")
    fires, lending, quality = [], [], {"firms": {}, "hmda": {}}
    for receipt in receipts:
        if receipt["id"].startswith("firms"):
            f, q = prepare_firms(raw / receipt["filename"], receipt, tracts)
            fires.append(f)
            quality["firms"][receipt["id"]] = q
        if receipt["id"].startswith("hmda"):
            frame = pd.read_csv(raw / receipt["filename"], dtype=str, keep_default_na=False)
            h, q = prepare_hmda(frame, set(tracts.geoid), receipt["county_fips"])
            lending.append(h)
            quality["hmda"][receipt["county_fips"]] = q
    all_fires = gpd.GeoDataFrame(pd.concat(fires, ignore_index=True), crs=4326)
    if all_fires.detection_id.duplicated().any():
        raise ContractError("Cross-file duplicate detection identity")
    all_lending = pd.concat(lending, ignore_index=True).sort_values(["geoid", "lei"])
    output.parent.mkdir(parents=True, exist_ok=True)
    # Publish the manifest last: incomplete writes cannot be mistaken for a verified bundle.
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        stage = Path(temporary)
        tracts.to_parquet(stage / "tracts.parquet", index=False)
        all_fires.to_parquet(stage / "detections.parquet", index=False)
        all_lending.to_parquet(stage / "lending.parquet", index=False)
        quality["tracts"] = len(tracts)
        quality["detections"] = len(all_fires)
        files = {p.name: {"sha256": sha256(p), "size_bytes": p.stat().st_size}
                 for p in sorted(stage.glob("*.parquet"))}
        identity = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        manifest = {"schema_version": 1, "bundle_id": identity, "data_mode": "real_public_data",
                    "counties": COUNTIES, "tract_vintage": TRACT_VINTAGE,
                    "lending_year": LENDING_YEAR, "metric_crs": METRIC_CRS,
                    "files": files, "sources": receipts, "quality": quality,
                    "strict_available_at": max(r["retrieved_at"] for r in receipts)}
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        output.mkdir(exist_ok=True)
        if (output / "manifest.json").exists():
            previous = verify_bundle(output)
            if previous["bundle_id"] != identity:
                archive = output.parent / "bundles" / previous["bundle_id"]
                archive.mkdir(parents=True, exist_ok=True)
                for name in [*previous["files"], "manifest.json"]:
                    shutil.copyfile(output / name, archive / name)
        for name in [*files, "manifest.json"]:
            os.replace(stage / name, output / name)
    return manifest


def verify_bundle(directory: Path) -> dict:
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["data_mode"] != "real_public_data" or manifest["tract_vintage"] != TRACT_VINTAGE:
        raise ContractError("Unsupported bundle contract")
    for name, info in manifest["files"].items():
        if Path(name).name != name or sha256(directory / name) != info["sha256"]:
            raise ContractError(f"Bundle hash mismatch: {name}")
    expected = hashlib.sha256(json.dumps(manifest["files"], sort_keys=True).encode()).hexdigest()
    if expected != manifest["bundle_id"]:
        raise ContractError("Bundle identity mismatch")
    return manifest
