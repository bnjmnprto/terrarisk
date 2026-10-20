"""Fetch public originals atomically; never substitute synthetic data after an error."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx

from terrarisk.config import COUNTIES


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_specs() -> list[dict]:
    sources = [
        {"id": f"firms_{year}", "filename": f"viirs_snpp_us_{year}.csv", "format": "csv",
         "url": f"https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/{year}/viirs-snpp_{year}_United_States.csv",
         "publisher": "NASA LANCE/FIRMS", "product": "VIIRS S-NPP 375m annual archive",
         "observation_year": year}
        for year in (2019, 2020)
    ]
    sources.append({
        "id": "tracts_2019", "filename": "cb_2019_06_tract_500k.zip", "format": "zip",
        "url": "https://www2.census.gov/geo/tiger/GENZ2019/shp/cb_2019_06_tract_500k.zip",
        "publisher": "US Census Bureau", "product": "2019 cartographic tracts, 2010 definitions",
        "boundary_vintage": 2010,
    })
    for fips in COUNTIES:
        params = urlencode({"counties": fips, "years": 2019, "actions_taken": 1})
        sources.append({
            "id": f"hmda_{fips}", "filename": f"hmda_2019_{fips}.csv", "format": "csv",
            "url": "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?" + params,
            "publisher": "CFPB / FFIEC", "product": "HMDA Data Browser public modified data",
            "activity_year": 2019, "county_fips": fips,
        })
    return sources


def fetch_one(spec: dict, destination: Path, refresh: bool = False) -> dict:
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / spec["filename"]
    receipt_path = target.with_suffix(target.suffix + ".receipt.json")
    if target.exists() and receipt_path.exists() and not refresh:
        receipt = json.loads(receipt_path.read_text())
        if receipt["sha256"] != sha256(target) or receipt["url"] != spec["url"]:
            raise ValueError(f"Cached source changed: {target.name}")
        return receipt
    temporary = target.with_suffix(target.suffix + ".part")
    for attempt in range(3):
        try:
            with httpx.Client(follow_redirects=True, timeout=120) as client:
                with client.stream("GET", spec["url"]) as response:
                    response.raise_for_status()
                    with temporary.open("wb") as out:
                        for chunk in response.iter_bytes():
                            out.write(chunk)
                    headers = dict(response.headers)
            with temporary.open("rb") as incoming:
                prefix = incoming.read(512).lstrip()
            if (spec["format"] == "zip" and not prefix.startswith(b"PK")) or (
                spec["format"] == "csv" and (b"," not in prefix or prefix.startswith(b"<"))
            ):
                raise ValueError(f"Unexpected source content: {spec['id']}")
            digest = sha256(temporary)
            objects = destination / "objects"
            objects.mkdir(exist_ok=True)
            # Preserve every acquired byte version before updating the friendly filename.
            if target.exists() and receipt_path.exists():
                previous = json.loads(receipt_path.read_text())
                previous_object = objects / previous["sha256"]
                if not previous_object.exists():
                    shutil.copyfile(target, previous_object)
                (objects / f"{previous['id']}_{previous['sha256']}.json").write_text(json.dumps(previous, indent=2) + "\n")
            temporary.replace(target)
            receipt = {
                **spec, "sha256": digest, "size_bytes": target.stat().st_size,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "etag": headers.get("etag"), "last_modified": headers.get("last-modified"),
                "availability_policy": "retrieved_at is the only verified version-availability time",
            }
            # Rechecking identical bytes does not erase the earlier verified retrieval time.
            if receipt_path.exists():
                earlier = json.loads(receipt_path.read_text())
                if earlier.get("sha256") == digest:
                    receipt["retrieved_at"] = earlier["retrieved_at"]
            object_path = objects / digest
            if not object_path.exists():
                try:
                    os.link(target, object_path)
                except OSError:
                    shutil.copyfile(target, object_path)
            (objects / f"{spec['id']}_{digest}.json").write_text(json.dumps(receipt, indent=2) + "\n")
            receipt_tmp = receipt_path.with_suffix(".json.part")
            receipt_tmp.write_text(json.dumps(receipt, indent=2) + "\n")
            receipt_tmp.replace(receipt_path)
            return receipt
        except (httpx.TransportError, httpx.HTTPStatusError):
            temporary.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("Unreachable")


def fetch_sources(destination: Path, refresh: bool = False) -> list[dict]:
    # Two simultaneous streams respect public services and keep memory use bounded.
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lambda s: fetch_one(s, destination, refresh), source_specs()))
