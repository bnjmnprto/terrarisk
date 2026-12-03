# Development stages

| Stage | Gate / evidence | How to verify |
|---|---|---|
| Portfolio and brief | Read-only code/SQL/test review at recorded tree hashes; bounded TERRARISK scope | docs/portfolio_review.md |
| Public data contracts | Real receipts, cohort accounting, tract vintage/CRS, source and bundle hashes | verify command and research tests |
| Reproducible research core | Initial byte-identical reconstruction receipt retained; current bundle verified; spatial/time/uncertainty checks | reports/reproduction.json and current research job |
| Statistical evaluation | Held-out predictions, scores, calibration, baselines/ablation, weak-support refusal | Model card, held-out prediction artifact, research job |
| API/application | HTTP flow/error tests, Node helpers, strict-mode recovery, delayed/failed responses | Research and Chromium suites |
| PostGIS integration | Database migration/load, three reference parity cases, idempotent load | Four integration tests in the PostGIS job |
| Container/application | Reference image, Compose startup, actual database-backed browser flows | Container job and browser artifact |
| Rendered review | Desktop/tablet/phone screens, usable controls, explicit interpretation | Browser review receipt and screenshot hashes |
| Portfolio handoff | Current source/data-specific verification, README, demonstration, interview walkthrough | reports/validation.md is the authoritative current status |

The verified case is a portfolio research release. A public production service
requires the additional hosting and operations work in the deployment runbook.
The next research expansion should be
multi-year/event-blocked wildfire observation evaluation with independent labels
and coverage covariates, not an unvalidated loss model. A genuine current-exposure
case requires legitimate collateral/balance data rather than relabeling HMDA.
