# Satellite-detection hindcast model card

**Target:** at least one accepted VIIRS detection in a tract during `(t, t+7 days]`.
This is an observation-process target. Zero detections do not establish no fire.
It is not an ignition, burned-area, individual credit, or loss model.

**Inputs:** log counts over the previous 7/28 days, log summed FRP over 7 days,
log tract area, seasonal sine and cosine. Feature calculations use observations
at or before each cutoff. Tract area matters because larger units have more
opportunity to contain an observed detection. Applicant characteristics and
lending amounts do not enter the model.

**Models:** standardized regularized logistic regression and a bounded-depth
histogram gradient-boosting comparator. Fixed hyperparameters and seed 42.
Sigmoid calibration uses a separate subsequent partition. Baselines include
training prevalence, smoothed recent-detection persistence, and a calibrated
area/season-only logistic ablation. These are exploratory comparisons; baseline
choices evolved during development, and there is no preregistered confirmation.

| Partition | Geography | Cutoffs | Rows | Positive labels |
|---|---|---|---:|---:|
| Training | Lake, Solano, Yolo | 2019-02-02–2020-05-23 | 10,488 | 248 |
| Calibration | Lake, Solano, Yolo | 2020-06-06–2020-07-18 | 1,064 | 28 |
| Test | Napa, Sonoma | 2020-08-01–2020-09-05 | 834 | 24 |

Weekly target windows do not overlap; a purge gap separates partition target
ends from the next partition's feature cutoff. Napa/Sonoma rows never enter
fitting or calibration. Their pre-cutoff satellite histories are legitimate
retrospective test predictors, not fitting examples. Exact source-version
availability in 2020 is unverified, so this is an archive hindcast, not a
demonstration of contemporaneous forecasting.

**Evaluation:** Brier score, log loss, average precision, ROC AUC, fixed-bin
reliability, and a paired bootstrap that resamples entire target weeks. The
six test weeks and two counties provide very weak replication for a general
deployment claim. Adjacent weeks/counties may share fire episodes. Bootstrap
intervals are exploratory and cannot resolve that dependence.

**Current finding:** the full logistic model has better test point scores than
the reported baselines, but its Brier-difference interval against the area/season
ablation includes zero. Strong ROC AUC alone does not prove incremental value.
The sample is small, the target is rare, and extrapolation is unvalidated.
Machine-readable values and held-out predictions are in `reports/`.

**Not approved for:** credit approval, mortgage pricing, property valuation,
emergency alerts, fire suppression decisions, or bank capital calculations.
No production model or serialized estimator is deployed. The application
shows reproducible evaluation diagnostics rather than an operational risk score.

**Next evidence gate:** a larger multi-year, geographically blocked evaluation,
precommitted features/tuning policy, independent event/perimeter labels and
observation coverage covariates. A financial-loss model additionally requires
appropriate collateral, balances, insurance, performance outcomes, and validation.
