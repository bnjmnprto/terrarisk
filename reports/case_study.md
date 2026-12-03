# North Bay wildfire-season and mortgage-origination research case

Generated from verified public observations and reported lending; no hypothetical rows are included in the production dataset.

Bundle: `88d94aa6799c9264b34546cf3181febe76c8730bf8b443e5b6a29e6601b99e47`.

## Descriptive replay

Cutoff: 2020-08-22T23:59:59Z; trailing seven days; 750 m assumed proximity radius.

| Measure | Computed value |
|---|---:|
| Accepted observations near the study area | 8,069 |
| Tracts with any assumed buffer overlap | 29 |
| Matched qualifying 2019 originations | 12,228 |
| Publicly reported cohort amount | $5,507,870,000 |
| Area-allocated historical lending proxy | $166,325,012 |
| Entire cohort lending in intersecting tracts | $589,085,000 |

The final two rows answer different aggregate questions. Neither identifies current bank exposures, affected properties, damage, or losses. Uniform-area allocation is a strong and unvalidated within-tract assumption.

## Spatial and allocation sensitivity

Seed 42; 2,000 conditional draws; beta concentration 20. Radii are assumptions, not probabilities or sensor footprints.

| Radius | Area-allocation proxy | Conditional allocation P05–P95 |
|---|---:|---:|
| 375 m | $128,721,630 | $117,662,405–$141,242,567 |
| 750 m | $166,325,012 | $153,420,895–$178,589,368 |
| 1,500 m | $247,939,789 | $233,375,637–$262,021,192 |

These are assumption-sensitivity quantiles, not confidence or prediction intervals. Public-rounding bounds and within-tract allocation vary; unknown property locations, correlated allocation error, and sensor misses are not identified.

## Detection hindcast

Retrospective satellite-detection hindcast; not ignition, burned-area, default, or loss prediction.

| Method | Brier ↓ | Log loss ↓ | Average precision ↑ | ROC AUC ↑ |
|---|---:|---:|---:|---:|
| Training prevalence | 0.0280 | 0.1310 | 0.0288 | 0.5000 |
| recent_detection_persistence | 0.0215 | 0.0924 | 0.3333 | 0.7653 |
| area_and_season_calibrated | 0.0241 | 0.0879 | 0.3061 | 0.9395 |
| logistic calibrated | 0.0177 | 0.0672 | 0.5972 | 0.9651 |
| gradient_boosting calibrated | 0.0240 | 0.0846 | 0.2900 | 0.9390 |

The paired target-week bootstrap Brier-difference interval for the full logistic model versus the area/season baseline is [-0.01736, 0.00048]. Negative favors the full model; this interval includes zero. There are only 24 positive test labels, six weeks, and two held-out counties. Comparisons are exploratory, not confirmatory or operational validation.

## Interpretation and next gate

Exact source versions were retrieved in 2026. This is observation-time archive reconstruction; strict historical version availability is unsupported. The source ledger and README identify the case's cohort, exclusions, geography, and data versions.

Read `validation.md` for the current source-specific research, PostGIS, Compose, browser, and rendered-review evidence. A passing application stack is a portfolio research result; it does not establish a production bank-risk model or a remotely hosted service.
