"""Regenerate the narrative's numeric tables from the verified real bundle."""

import json

import pandas as pd

from terrarisk.config import ROOT, snapshot_dir
from terrarisk.spatial import Dataset
from terrarisk.uncertainty import allocation_sensitivity


def main():
    reports = ROOT / "reports"
    data = Dataset.load(snapshot_dir())
    evaluation = json.loads((reports / "model_evaluation.json").read_text())
    if evaluation["bundle_id"] != data.manifest["bundle_id"]:
        raise ValueError("Regenerate the model evaluation for this bundle first")
    cutoff = "2020-08-22T23:59:59Z"
    replay = data.replay(cutoff)
    (reports / "replay_20200822.json").write_text(json.dumps(replay, indent=2) + "\n")
    sensitivities = []
    for radius in [375, 750, 1500]:
        result = data.replay(cutoff, radius_m=radius)
        sensitivities.append({"buffer_m": radius, "area_allocated_lending_proxy": result["summary"]["area_allocated_lending_proxy"],
            **allocation_sensitivity(pd.DataFrame(result["tracts"]))})
    (reports / "sensitivity_20200822.json").write_text(json.dumps({"bundle_id": data.manifest["bundle_id"], "cutoff": cutoff,
        "lookback_days": 7, "results": sensitivities}, indent=2) + "\n")
    summary = replay["summary"]
    lines = ["# North Bay wildfire-season and mortgage-origination research case",
        "", "Generated from verified public observations and reported lending; no hypothetical rows are included in the production dataset.",
        "", f"Bundle: `{data.manifest['bundle_id']}`.",
        "", "## Descriptive replay", "", f"Cutoff: {cutoff}; trailing seven days; 750 m assumed proximity radius.",
        "", "| Measure | Computed value |", "|---|---:|",
        f"| Accepted observations near the study area | {summary['detections']:,} |",
        f"| Tracts with any assumed buffer overlap | {summary['intersecting_tracts']:,} |",
        f"| Matched qualifying 2019 originations | {summary['cohort_originations']:,} |",
        f"| Publicly reported cohort amount | ${summary['cohort_reported_amount']:,.0f} |",
        f"| Area-allocated historical lending proxy | ${summary['area_allocated_lending_proxy']:,.0f} |",
        f"| Entire cohort lending in intersecting tracts | ${summary['intersecting_tract_lending']:,.0f} |",
        "", "The final two rows answer different aggregate questions. Neither identifies current bank exposures, affected properties, damage, or losses. Uniform-area allocation is a strong and unvalidated within-tract assumption.",
        "", "## Spatial and allocation sensitivity", "", "Seed 42; 2,000 conditional draws; beta concentration 20. Radii are assumptions, not probabilities or sensor footprints.",
        "", "| Radius | Area-allocation proxy | Conditional allocation P05–P95 |", "|---|---:|---:|"]
    for s in sensitivities:
        q = s["allocated_lending_p05_p50_p95"]
        lines.append(f"| {s['buffer_m']:,} m | ${s['area_allocated_lending_proxy']:,.0f} | ${q[0]:,.0f}–${q[2]:,.0f} |")
    lines.extend(["", "These are assumption-sensitivity quantiles, not confidence or prediction intervals. Public-rounding bounds and within-tract allocation vary; unknown property locations, correlated allocation error, and sensor misses are not identified.",
        "", "## Detection hindcast", "", evaluation["interpretation"] + ".",
        "", "| Method | Brier ↓ | Log loss ↓ | Average precision ↑ | ROC AUC ↑ |", "|---|---:|---:|---:|---:|"])
    methods = {"Training prevalence": evaluation["baseline"], **evaluation["additional_baselines"],
               **{name + " calibrated": v["sigmoid_calibrated"] for name, v in evaluation["models"].items()}}
    for name, m in methods.items():
        lines.append(f"| {name} | {m['brier']:.4f} | {m['log_loss']:.4f} | {m['average_precision']:.4f} | {m['roc_auc']:.4f} |")
    comparison = evaluation["models"]["logistic"]["brier_difference_vs_area_season"]["p025_p50_p975"]
    lines.extend(["", f"The paired target-week bootstrap Brier-difference interval for the full logistic model versus the area/season baseline is [{comparison[0]:.5f}, {comparison[2]:.5f}]. Negative favors the full model; this interval includes zero. There are only 24 positive test labels, six weeks, and two held-out counties. Comparisons are exploratory, not confirmatory or operational validation.",
        "", "## Interpretation and next gate", "", "Exact source versions were retrieved in 2026. This is observation-time archive reconstruction; strict historical version availability is unsupported. The source ledger and README identify the case's cohort, exclusions, geography, and data versions.",
        "", "Read `validation.md` for the current source-specific research, PostGIS, Compose, browser, and rendered-review evidence. A passing application stack is a portfolio research result; it does not establish a production bank-risk model or a remotely hosted service.", ""])
    (reports / "case_study.md").write_text("\n".join(lines))
    print("Regenerated case study, replay, and sensitivity artifacts from verified inputs")


if __name__ == "__main__":
    main()
