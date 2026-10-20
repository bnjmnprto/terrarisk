"""Readable reference implementation of the PostGIS replay contract."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from terrarisk.config import BUFFERS_M, DISCLAIMER, METRIC_CRS
from terrarisk.prepare import verify_bundle


class AvailabilityError(ValueError):
    pass


def utc(value) -> pd.Timestamp:
    result = pd.Timestamp(value)
    if result.tzinfo is None:
        raise ValueError("A timezone-aware cutoff is required")
    return result.tz_convert("UTC")


def observed_window(fires: pd.DataFrame, cutoff, days: int) -> pd.DataFrame:
    cutoff = utc(cutoff)
    if not 1 <= days <= 30:
        raise ValueError("lookback_days must be between 1 and 30")
    # Half-open on the left, closed on the right: each acquisition enters one boundary.
    return fires[(fires.observed_at > cutoff - pd.Timedelta(days=days))
                 & (fires.observed_at <= cutoff)].copy()


def assign_tracts(fires: gpd.GeoDataFrame, tracts: gpd.GeoDataFrame) -> pd.Series:
    """Resolve shared-boundary points once, choosing the lexicographically first tract."""
    joined = gpd.sjoin(fires[["detection_id", "geometry"]], tracts[["geoid", "geometry"]],
                      how="left", predicate="intersects")
    chosen = joined.sort_values("geoid", na_position="last").drop_duplicates("detection_id")
    return fires.detection_id.map(chosen.set_index("detection_id").geoid)


def area_fractions(tract_geometry, point_geometry, radius_m: int) -> np.ndarray:
    if radius_m not in BUFFERS_M:
        raise ValueError(f"buffer_m must be one of {BUFFERS_M}")
    tracts = np.asarray(tract_geometry, dtype=object)
    if len(point_geometry) == 0:
        return np.zeros(len(tracts))
    # Same 16 quadrant segments in Python and PostGIS; union removes overlapping pixels.
    footprint = shapely.union_all(shapely.buffer(np.asarray(point_geometry), radius_m, quad_segs=16))
    areas = shapely.area(shapely.intersection(tracts, footprint))
    return np.clip(areas / shapely.area(tracts), 0, 1)


@dataclass
class Dataset:
    manifest: dict
    tracts: gpd.GeoDataFrame
    fires: gpd.GeoDataFrame
    lending: pd.DataFrame

    @classmethod
    def load(cls, directory: Path) -> "Dataset":
        manifest = verify_bundle(directory)
        tracts = gpd.read_parquet(directory / "tracts.parquet").to_crs(METRIC_CRS)
        fires = gpd.read_parquet(directory / "detections.parquet").to_crs(METRIC_CRS)
        lending = pd.read_parquet(directory / "lending.parquet")
        fires["tract_geoid"] = assign_tracts(fires, tracts)
        return cls(manifest, tracts, fires, lending)

    def ensure_available(self, cutoff, mode: str) -> None:
        if mode not in {"reconstructed", "strict"}:
            raise ValueError("Unknown replay mode")
        if mode == "strict" and utc(cutoff) < utc(self.manifest["strict_available_at"]):
            raise AvailabilityError(
                "Exact source versions were retrieved after this cutoff. Only an explicitly "
                "reconstructed archive replay is supported for this historical date.")

    def replay(self, cutoff, days: int = 7, radius_m: int = 750,
               mode: str = "reconstructed") -> dict:
        self.ensure_available(cutoff, mode)
        selected = observed_window(self.fires, cutoff, days)
        fractions = area_fractions(self.tracts.geometry, selected.geometry, radius_m)
        amounts = self.lending.groupby("geoid")[["originations", "reported_amount", "amount_lower", "amount_upper"]].sum()
        rows = self.tracts.drop(columns="geometry").merge(amounts, on="geoid", how="left").fillna(0)
        rows["overlap_fraction"] = fractions
        rows["detection_count"] = rows.geoid.map(selected.tract_geoid.value_counts()).fillna(0).astype(int)
        rows["allocated_lending_proxy"] = rows.reported_amount * rows.overlap_fraction
        rows["intersecting_tract_lending"] = np.where(rows.overlap_fraction > 0, rows.reported_amount, 0)
        return replay_payload(self.manifest, rows, cutoff, days, radius_m, mode, len(selected), "shapely_reference")


def replay_payload(manifest, rows, cutoff, days, radius_m, mode, detection_count, engine) -> dict:
    return {
        "bundle_id": manifest["bundle_id"], "engine": engine,
        "cutoff": utc(cutoff).isoformat(), "lookback_days": days, "buffer_m": radius_m,
        "replay_mode": mode, "data_mode": "real_public_data",
        "interpretation": "Area-weighted historical origination proxy; not property exposure or bank loss",
        "availability_note": "Retrospective archive reconstruction; no claim of contemporaneous availability"
            if mode == "reconstructed" else "Exact input versions available by cutoff",
        "disclaimer": DISCLAIMER,
        "summary": {
            "detections": int(detection_count), "tracts": len(rows),
            "intersecting_tracts": int(rows.overlap_fraction.gt(0).sum()),
            "cohort_originations": int(rows.originations.sum()),
            "cohort_reported_amount": float(rows.reported_amount.sum()),
            "area_allocated_lending_proxy": float(rows.allocated_lending_proxy.sum()),
            "intersecting_tract_lending": float(rows.intersecting_tract_lending.sum()),
        },
        "tracts": rows.sort_values(["allocated_lending_proxy", "geoid"], ascending=[False, True]).to_dict("records"),
    }
