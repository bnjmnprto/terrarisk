import numpy as np
import pandas as pd
import pytest

from terrarisk.model import make_panel, metrics, paired_week_bootstrap, split_panel
from terrarisk.spatial import Dataset
from terrarisk.model import evaluate


def panel_fixture():
    rows = []
    for geoid, county in [("a", "06095"), ("b", "06055")]:
        for date in ["2020-05-16", "2020-06-06", "2020-07-18", "2020-08-01", "2020-08-08"]:
            cutoff = pd.Timestamp(date, tz="UTC")
            rows.append(dict(geoid=geoid, county_fips=county, cutoff=cutoff,
                             label_end=cutoff + pd.Timedelta(days=7), target=int(date.endswith("08"))))
    return pd.DataFrame(rows)


def test_split_is_temporally_purged_and_spatially_disjoint():
    train, cal, test = split_panel(panel_fixture())
    assert train.label_end.max() < cal.cutoff.min()
    assert cal.label_end.max() < test.cutoff.min()
    assert not set(train.geoid) & set(test.geoid)
    assert not set(cal.geoid) & set(test.geoid)


def test_metrics_proper_scoring_and_single_class():
    assert metrics([0, 1], [.1, .9])["brier"] == pytest.approx(.01)
    assert metrics([0, 0], [.1, .1])["roc_auc"] is None
    assert metrics([0, 0], [.1, .1])["average_precision"] is None


def test_week_bootstrap_keeps_pairing():
    frame = panel_fixture().query("county_fips == '06055'")
    p = np.full(len(frame), .2)
    result = paired_week_bootstrap(frame, p, p, draws=100)
    assert result["p025_p50_p975"] == [0, 0, 0]


def test_future_observation_changes_label_but_never_past_features():
    tract = pd.DataFrame({"geoid": ["a"], "county_fips": ["06055"], "area_m2": [1e6]})
    past = pd.DataFrame({"tract_geoid": ["a"], "observed_at": pd.to_datetime(["2019-02-01T00:00Z"]), "frp": [10]})
    future = pd.DataFrame({"tract_geoid": ["a"], "observed_at": pd.to_datetime(["2019-02-03T00:00Z"]), "frp": [9999]})
    first = make_panel(Dataset({}, tract, past, None)).iloc[0]
    second = make_panel(Dataset({}, tract, pd.concat([past, future]), None)).iloc[0]
    assert first.target == 0 and second.target == 1
    for column in ["log_count_7d", "log_count_28d", "log_frp_7d"]:
        assert first[column] == second[column]


def test_small_dataset_refuses_to_report_performance(monkeypatch, tmp_path):
    monkeypatch.setattr("terrarisk.model.make_panel", lambda data: panel_fixture())
    result = evaluate(Dataset({"bundle_id": "fixture_only"}, None, None, None), tmp_path)
    assert result["status"] == "insufficient_support"
    assert "models" not in result
