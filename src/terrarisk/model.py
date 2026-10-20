"""A modest, auditable satellite-detection hindcast, not a mortgage-loss model."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from terrarisk.spatial import Dataset, utc


FEATURES = ["log_count_7d", "log_count_28d", "log_frp_7d", "log_area_km2", "season_sin", "season_cos"]
HOLDOUT_COUNTIES = {"06055", "06097"}  # Napa and Sonoma never enter fit or calibration.
HORIZON = pd.Timedelta(days=7)


def make_panel(data: Dataset) -> pd.DataFrame:
    """Weekly nonoverlapping target windows; searchsorted enforces cutoff boundaries."""
    anchors = pd.date_range("2019-02-02", "2020-09-05", freq="7D", tz="UTC")
    rows = []
    grouped = {key: group.sort_values("observed_at") for key, group in data.fires.dropna(subset="tract_geoid").groupby("tract_geoid")}
    for tract in data.tracts.itertuples():
        group = grouped.get(tract.geoid)
        time = np.array([], dtype="int64") if group is None else group.observed_at.astype("int64").to_numpy()
        # pandas timestamp units may be microseconds; explicit nanoseconds keep comparisons consistent.
        if group is not None:
            time = group.observed_at.to_numpy(dtype="datetime64[ns]").astype("int64")
        frp = np.array([]) if group is None else group.frp.to_numpy(float)
        cumulative = np.r_[0, np.cumsum(frp)]
        for cutoff in anchors:
            index = np.searchsorted(time, cutoff.value, side="right")
            left7 = np.searchsorted(time, (cutoff - HORIZON).value, side="right")
            left28 = np.searchsorted(time, (cutoff - 4 * HORIZON).value, side="right")
            target_end = cutoff + HORIZON
            right = np.searchsorted(time, target_end.value, side="right")
            phase = 2 * np.pi * cutoff.dayofyear / 365.25
            rows.append({"geoid": tract.geoid, "county_fips": tract.county_fips,
                "cutoff": cutoff, "label_end": target_end,
                "log_count_7d": np.log1p(index - left7),
                "log_count_28d": np.log1p(index - left28),
                "log_frp_7d": np.log1p(cumulative[index] - cumulative[left7]),
                "log_area_km2": np.log1p(tract.area_m2 / 1e6),
                "season_sin": np.sin(phase), "season_cos": np.cos(phase),
                "target": int(right > index)})
    return pd.DataFrame(rows)


def split_panel(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    spatial_holdout = panel.county_fips.isin(HOLDOUT_COUNTIES)
    train = panel[(~spatial_holdout) & (panel.label_end < utc("2020-06-01T00:00Z"))].copy()
    calibration = panel[(~spatial_holdout) & (panel.cutoff >= utc("2020-06-01T00:00Z"))
                        & (panel.label_end <= utc("2020-07-25T00:00Z"))].copy()
    test = panel[spatial_holdout & (panel.cutoff >= utc("2020-08-01T00:00Z"))].copy()
    if any(frame.empty for frame in (train, calibration, test)):
        raise ValueError("Empty train, calibration, or test partition")
    if train.label_end.max() >= calibration.cutoff.min() or calibration.label_end.max() >= test.cutoff.min():
        raise ValueError("Target windows cross partition boundaries")
    if set(train.geoid) & set(test.geoid) or set(calibration.geoid) & set(test.geoid):
        raise ValueError("Spatial holdout was contaminated")
    return train, calibration, test


def metrics(y, probabilities) -> dict:
    y, probabilities = np.asarray(y), np.clip(probabilities, 1e-8, 1 - 1e-8)
    return {"brier": float(brier_score_loss(y, probabilities)),
            "log_loss": float(log_loss(y, probabilities, labels=[0, 1])),
            "average_precision": float(average_precision_score(y, probabilities)) if y.sum() else None,
            "roc_auc": float(roc_auc_score(y, probabilities)) if len(np.unique(y)) == 2 else None}


def reliability(y, probabilities) -> list[dict]:
    table = pd.DataFrame({"y": y, "p": probabilities})
    # Fixed bins avoid selecting thresholds using held-out labels.
    table["bin"] = pd.cut(table.p, [0, .02, .05, .1, .2, .5, 1], include_lowest=True)
    return [{"bin": str(key), "n": len(group), "mean_probability": float(group.p.mean()),
             "observed_frequency": float(group.y.mean())}
            for key, group in table.groupby("bin", observed=True) if len(group)]


def paired_week_bootstrap(test, predictions, baseline, seed=42, draws=1000) -> dict:
    """Resample whole target weeks; keep all same-week tracts together."""
    rng = np.random.default_rng(seed)
    weeks = test.cutoff.unique()
    groups = [np.flatnonzero(test.cutoff.to_numpy() == week) for week in weeks]
    y = test.target.to_numpy()
    difference = (np.asarray(predictions) - y)**2 - (np.asarray(baseline) - y)**2
    samples = []
    for _ in range(draws):
        indices = np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        samples.append(float(difference[indices].mean()))
    return {"method": "paired target-week block bootstrap of model-minus-baseline Brier",
            "draws": draws, "seed": seed, "blocks": len(weeks),
            "p025_p50_p975": np.quantile(samples, [.025, .5, .975]).tolist(),
            "limitation": "Few, non-independent fire-season weeks and two counties; exploratory interval, not generalization evidence"}


def evaluate(data: Dataset, output: Path) -> dict:
    panel = make_panel(data)
    train, calibration, test = split_panel(panel)
    partitions = {}
    for name, frame in (("train", train), ("calibration", calibration), ("test", test)):
        partitions[name] = {"rows": len(frame), "positives": int(frame.target.sum()),
            "tracts": frame.geoid.nunique(), "counties": sorted(frame.county_fips.unique()),
            "first_cutoff": frame.cutoff.min().isoformat(), "last_cutoff": frame.cutoff.max().isoformat(),
            "last_label_end": frame.label_end.max().isoformat()}
    result = {"bundle_id": data.manifest["bundle_id"],
        "target": "At least one accepted VIIRS thermal detection in the tract during the next 7 days",
        "interpretation": "Retrospective satellite-detection hindcast; not ignition, burned-area, default, or loss prediction",
        "features": FEATURES, "horizon_days": 7, "holdout_counties": sorted(HOLDOUT_COUNTIES),
        "partitions": partitions, "random_state": 42,
        "availability_mode": "reconstructed archive", "status": "evaluated_research_only"}
    if any(v["positives"] < 5 or v["rows"] - v["positives"] < 5 for v in partitions.values()):
        result.update(status="insufficient_support", reason="At least five positive and negative labels required in every partition")
        output.mkdir(parents=True, exist_ok=True)
        (output / "model_evaluation.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    baseline = np.full(len(test), train.target.mean())
    result["baseline"] = metrics(test.target, baseline)
    # Two stronger comparisons: recent-detection persistence and an area/season ablation.
    recent_train = train.log_count_7d.gt(0)
    persistence = {}
    for recent in (False, True):
        group = train.loc[recent_train.eq(recent), "target"]
        persistence[recent] = float((group.sum() + 1) / (len(group) + 2))
    persistence_p = test.log_count_7d.gt(0).map(persistence).to_numpy()
    climate_features = ["log_area_km2", "season_sin", "season_cos"]
    climate = make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000, random_state=42))
    climate.fit(train[climate_features], train.target)
    climate_cal = climate.predict_proba(calibration[climate_features])[:, 1]
    climate_sigmoid = LogisticRegression(C=1, max_iter=1000, random_state=42)
    climate_sigmoid.fit(logit(np.clip(climate_cal, 1e-8, 1-1e-8)).reshape(-1, 1), calibration.target)
    climate_raw = climate.predict_proba(test[climate_features])[:, 1]
    climate_p = climate_sigmoid.predict_proba(logit(np.clip(climate_raw, 1e-8, 1-1e-8)).reshape(-1, 1))[:, 1]
    result["additional_baselines"] = {"recent_detection_persistence": metrics(test.target, persistence_p),
                                       "area_and_season_calibrated": metrics(test.target, climate_p)}
    models = {
        "logistic": make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000, random_state=42)),
        "gradient_boosting": HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=7,
            min_samples_leaf=30, l2_regularization=1, early_stopping=False, random_state=42),
    }
    result["models"] = {}
    predictions = test[["geoid", "county_fips", "cutoff", "label_end", "target"]].reset_index(drop=True)
    for name, estimator in models.items():
        estimator.fit(train[FEATURES], train.target)
        cal_p = np.clip(estimator.predict_proba(calibration[FEATURES])[:, 1], 1e-8, 1 - 1e-8)
        # Fit sigmoid calibration on a later, spatially disjoint-from-test partition only.
        sigmoid = LogisticRegression(C=1, max_iter=1000, random_state=42)
        sigmoid.fit(logit(cal_p).reshape(-1, 1), calibration.target)
        raw = estimator.predict_proba(test[FEATURES])[:, 1]
        p = sigmoid.predict_proba(logit(np.clip(raw, 1e-8, 1 - 1e-8)).reshape(-1, 1))[:, 1]
        predictions[name + "_probability"] = p
        result["models"][name] = {"raw": metrics(test.target, raw), "sigmoid_calibrated": metrics(test.target, p),
            "reliability": reliability(test.target.to_numpy(), p),
            "brier_difference_bootstrap": paired_week_bootstrap(test, p, baseline),
            "brier_difference_vs_area_season": paired_week_bootstrap(test, p, climate_p),
            "calibration_parameters": {"slope": float(sigmoid.coef_[0, 0]), "intercept": float(sigmoid.intercept_[0])}}
        if name == "logistic":
            result["logistic_standardized_coefficients"] = dict(zip(FEATURES, estimator[-1].coef_[0].tolist(), strict=True))
    result["selection_policy"] = "Fixed logistic as interpretable research model; comparisons are exploratory, with no selection by test performance"
    result["development_note"] = "Area/season and persistence baselines added during exploratory development. This is not a preregistered confirmatory evaluation."
    result["operationally_validated"] = False
    predictions["baseline_probability"] = baseline
    predictions["persistence_probability"] = persistence_p
    predictions["area_season_probability"] = climate_p
    output.mkdir(parents=True, exist_ok=True)
    predictions.to_parquet(output / "heldout_predictions.parquet", index=False)
    (output / "model_evaluation.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
