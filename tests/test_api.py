from io import StringIO
import json

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from terrarisk.api import create_app


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(dsn="")) as client:
        yield client


def test_readiness_catalog_and_real_replay(client):
    assert client.get("/health").json()["status"] == "alive"
    ready = client.get("/ready").json()
    catalog = client.get("/api/catalog").json()
    replay = client.get("/api/replay").json()
    assert ready["bundle_id"] == catalog["bundle_id"] == replay["bundle_id"]
    assert catalog["data_mode"] == "real_public_data"
    assert len(catalog["sources"]) == 8
    assert replay["engine"] == "shapely_reference"
    assert "not current" in replay["disclaimer"]
    assert replay["summary"]["cohort_originations"] == sum(r["originations"] for r in replay["tracts"])


@pytest.mark.parametrize("query", ["lookback_days=0", "lookback_days=31", "buffer_m=1",
    "cutoff=2020-08-22T00:00:00", "cutoff=2021-01-01T00:00:00Z", "mode=pretend"])
def test_invalid_requests_fail(client, query):
    assert client.get("/api/replay?" + query).status_code == 422


def test_strict_replay_and_sensitivity_fail_closed(client):
    assert client.get("/api/replay?mode=strict").status_code == 409
    assert client.get("/api/sensitivity?mode=strict").status_code == 409
    assert client.get("/api/export?mode=strict").status_code == 409


def test_timeline_hides_future_observations(client):
    cutoff = "2020-08-03T23:59:59Z"
    result = client.get("/api/timeline", params={"cutoff": cutoff}).json()
    assert len(result["days"]) == 3
    assert all(row["date"] <= "2020-08-03" for row in result["days"])
    obs = client.get("/api/observations", params={"cutoff": cutoff, "lookback_days": 3}).json()
    assert sum(row["detections"] for row in result["days"]) == obs["count"]


def test_export_carries_provenance_and_semantics(client):
    response = client.get("/api/export")
    assert response.status_code == 200
    table = pd.read_csv(StringIO(response.text), dtype={"geoid": str})
    assert table.geoid.is_unique
    assert table.bundle_id.nunique() == 1
    assert table.replay_mode.eq("reconstructed").all()
    assert table.interpretation.str.contains("not property exposure").all()
    assert table.originations.sum() == client.get("/api/replay").json()["summary"]["cohort_originations"]


def test_sensitivity_zero_stress_is_zero_and_identified(client):
    response = client.get("/api/sensitivity?stress_fraction=0")
    assert response.status_code == 200
    for result in response.json()["results"]:
        assert result["kind"] == "conditional_assumption_sensitivity"
        assert result["illustrative_stress_amount_p05_p50_p95"] == [0, 0, 0]


def test_application_and_geojson_are_served(client):
    response = client.get("/")
    assert response.status_code == 200 and "TERRARISK" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert client.get("/assets/app.js").status_code == 200
    geometry = client.get("/api/tracts").json()
    assert geometry["type"] == "FeatureCollection"
    assert len(geometry["features"]) == client.get("/api/replay").json()["summary"]["tracts"]


def test_missing_model_is_not_invented(tmp_path):
    with TestClient(create_app(dsn="", report_dir=tmp_path)) as client:
        assert client.get("/api/model-evaluation").status_code == 503


def test_stale_model_is_rejected(tmp_path):
    (tmp_path / "model_evaluation.json").write_text(json.dumps({"bundle_id": "some_other_source"}))
    with TestClient(create_app(dsn="", report_dir=tmp_path)) as client:
        assert client.get("/api/model-evaluation").status_code == 409


def test_missing_data_has_no_demo_fallback(tmp_path):
    with pytest.raises(FileNotFoundError):
        with TestClient(create_app(data_dir=tmp_path, dsn="")):
            pass


def test_database_failure_does_not_silently_switch_engines():
    with TestClient(create_app(dsn="postgresql://terrarisk@127.0.0.1:9/terrarisk?connect_timeout=1")) as client:
        assert client.get("/ready").status_code == 503
        response = client.get("/api/replay")
        assert response.status_code == 503
        assert "127.0.0.1" not in response.text
