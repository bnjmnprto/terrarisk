"""These tests must run against a disposable database; unset DSN is an explicit skip."""

import os

import numpy as np
import psycopg
import pytest

from terrarisk.config import snapshot_dir
from terrarisk.db import PostGISReplay, load_dataset, migrate
from terrarisk.spatial import Dataset

pytestmark = pytest.mark.postgis


@pytest.fixture(scope="module")
def database():
    dsn = os.environ.get("TERRARISK_TEST_DSN")
    if not dsn:
        pytest.skip("TERRARISK_TEST_DSN unset: PostGIS integration was not executed")
    migrate(dsn)
    data = Dataset.load(snapshot_dir())
    load_dataset(dsn, data)
    return dsn, data


@pytest.mark.parametrize("cutoff,radius", [("2020-08-01T00:00Z", 375),
    ("2020-08-22T23:59:59Z", 750), ("2020-09-10T00:00Z", 1500)])
def test_reference_and_postgis_agree(database, cutoff, radius):
    dsn, data = database
    expected = data.replay(cutoff, radius_m=radius)
    actual = PostGISReplay(dsn, data).replay(cutoff, radius_m=radius)
    assert expected["summary"]["detections"] == actual["summary"]["detections"]
    a = {r["geoid"]: r for r in actual["tracts"]}
    for row in expected["tracts"]:
        assert row["originations"] == a[row["geoid"]]["originations"]
        assert row["detection_count"] == a[row["geoid"]]["detection_count"]
        assert np.isclose(row["overlap_fraction"], a[row["geoid"]]["overlap_fraction"], atol=1e-8)


def test_reloading_same_bundle_does_not_duplicate_rows(database):
    dsn, data = database
    load_dataset(dsn, data)
    with psycopg.connect(dsn) as connection:
        result = connection.execute("SELECT count(*) FROM terrarisk.detections WHERE bundle_id=%s",
                                    (data.manifest["bundle_id"],)).fetchone()[0]
    assert result == len(data.fires)
