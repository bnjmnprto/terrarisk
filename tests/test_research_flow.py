"""Offline end-to-end model reproduction with independent score reconciliation."""

import json

import numpy as np
import pandas as pd

from terrarisk.cli import main


def test_offline_evaluation_scores_reconcile_with_heldout_predictions(tmp_path):
    main(["--reports-dir", str(tmp_path), "evaluate"])
    report = json.loads((tmp_path / "model_evaluation.json").read_text())
    predictions = pd.read_parquet(tmp_path / "heldout_predictions.parquet")
    assert report["operationally_validated"] is False
    assert set(predictions.county_fips) == {"06055", "06097"}
    assert len(predictions) == report["partitions"]["test"]["rows"]
    assert (predictions.label_end > predictions.cutoff).all()
    y = predictions.target.to_numpy()
    for method in ["logistic", "gradient_boosting"]:
        probability = predictions[method + "_probability"].to_numpy()
        assert np.isfinite(probability).all() and ((probability >= 0) & (probability <= 1)).all()
        independent_brier = float(np.mean((probability - y)**2))
        assert np.isclose(independent_brier, report["models"][method]["sigmoid_calibrated"]["brier"])


def test_cli_replay_export_is_time_and_bundle_identified(tmp_path):
    output = tmp_path / "replay.json"
    main(["replay", "--output", str(output)])
    result = json.loads(output.read_text())
    assert result["replay_mode"] == "reconstructed"
    assert result["cutoff"] == "2020-08-22T23:59:59+00:00"
    assert len(result["bundle_id"]) == 64
    assert result["summary"]["area_allocated_lending_proxy"] <= result["summary"]["cohort_reported_amount"]
