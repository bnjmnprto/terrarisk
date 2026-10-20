import geopandas as gpd
import numpy as np
import pandas as pd
import pytest

from terrarisk.config import COUNTIES, snapshot_dir
from terrarisk.prepare import verify_bundle
from terrarisk.spatial import Dataset

pytestmark = pytest.mark.realdata


def test_real_bundle_contract_and_lending_reconciliation():
    manifest = verify_bundle(snapshot_dir())
    tracts = gpd.read_parquet(snapshot_dir() / "tracts.parquet")
    lending = pd.read_parquet(snapshot_dir() / "lending.parquet")
    assert set(tracts.county_fips) == set(COUNTIES)
    assert tracts.crs.to_epsg() == 4326
    assert tracts.geoid.is_unique and tracts.is_valid.all()
    assert set(lending.geoid).issubset(set(tracts.geoid))
    assert not lending.duplicated(["geoid", "lei", "activity_year"]).any()
    quality = manifest["quality"]["hmda"].values()
    assert sum(q["retained_originations"] for q in quality) == lending.originations.sum()
    assert sum(q["retained_reported_amount"] for q in quality) == lending.reported_amount.sum()
    for q in manifest["quality"]["hmda"].values():
        assert q["source_rows"] == q["excluded_outside_cohort"] + q["cohort_rows"]
        assert q["cohort_rows"] == q["retained_originations"] + q["unmatched_tract_rows"] + q["invalid_and_matched_rows"]


def test_actual_replay_obeys_financial_and_spatial_bounds():
    data = Dataset.load(snapshot_dir())
    results = [data.replay("2020-08-22T23:59:59Z", radius_m=r) for r in [375, 750, 1500]]
    amounts = [r["summary"]["area_allocated_lending_proxy"] for r in results]
    assert amounts == sorted(amounts)
    for result in results:
        summary = result["summary"]
        assert 0 <= summary["area_allocated_lending_proxy"] <= summary["intersecting_tract_lending"] <= summary["cohort_reported_amount"]
        assert all(np.isfinite(r["overlap_fraction"]) and 0 <= r["overlap_fraction"] <= 1 for r in result["tracts"])
    assert data.fires.detection_id.is_unique
