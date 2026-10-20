# Development stages

| Stage | Gate / evidence | Status in this checkpoint |
|---|---|---|
| Portfolio and brief | Read-only code/SQL/test review at recorded tree hashes; recovered TERRARISK scope | Complete |
| Public data contracts | Real source receipts, cohort accounting, tract vintage/CRS, source and bundle hashes | Passed |
| Reproducible research core | Source rebuild matches all three Parquet files byte for byte; spatial/time/uncertainty tests | Passed |
| Statistical evaluation | Real held-out predictions, proper scores, calibration, baselines/ablation, weak-support refusal | Passed as exploratory research; no operational validation |
| API/application code | HTTP flow/error tests; Node syntax/helper checks; matching bundle/version metadata | Automated checks passed; visual browser gate pending |
| PostGIS integration | Real database migration/load, three reference parity cases, idempotent load | Pending; four explicit skips in this environment |
| Container/deployment | Build, health/readiness, actual database-backed application and browser QA | Prepared, not executed or deployed |

Do not expand to more hazards or advertise a production system until the open
database/container/browser gates pass. The next research expansion should be
multi-year/event-blocked wildfire observation evaluation with independent labels
and coverage covariates, not an unvalidated loss model. A genuine current-exposure
case requires legitimate collateral/balance data rather than relabeling HMDA.
