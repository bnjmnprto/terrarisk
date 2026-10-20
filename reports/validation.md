# Validation checkpoint — 20 October 2026

Status: **verified local research checkpoint; service deployment gates remain open**.

| Check | Evidence / status |
|---|---|
| Python automated tests | 64 passed, 0 failed, 4 explicit PostGIS skips |
| JavaScript helper tests | 5 passed, 0 failed |
| JavaScript module syntax | `node --check web/app.js` and `web/core.js` passed |
| Python line coverage | 79.5% of instrumented Python statements; coverage is not a correctness claim |
| Real public data | Eight original receipts; all derived file hashes verified |
| Source reconstruction | All three Parquet files rebuilt byte for byte from the cached verified originals |
| Spatial/reference core | Circle-area expectation, duplicate-buffer union, monotonicity, boundaries, future exclusion, strict availability |
| Cohort accounting | Matched originations/amounts reconcile; one unmatched tract record explicitly excluded |
| Actual model execution | Temporal purge and county holdout; calibration, baselines, ablation, bootstrap; held-out scores independently reconciled |
| API/application assets | Real HTTP flow/error/export checks; static assets served; Node presentation math and syntax verified |
| PostGIS execution | **Not executed**; four tests skip without `TERRARISK_TEST_DSN` |
| Container/Compose execution | **Not executed**; Docker unavailable |
| Visual browser QA | **Not executed**; required browser-control capability unavailable |
| GitHub Actions | Workflows prepared; no remote run claimed |
| Publication | No application deployed; no existing GitHub project modified |

The database limitation is an environment constraint, not a passing integration
test. Browser layout and interactions require real browser QA. The API test client
and Node helpers do not substitute for that check. The test run records one
upstream Starlette deprecation warning about its HTTPX test transport; it did not
fail the checks, and dependency versions are locked.

Core code fingerprint: `1bc814bac1e1df9a37ef09782b6938c35cf77c9116e8339c31b3ff4493428609`.

Data bundle: `88d94aa6799c9264b34546cf3181febe76c8730bf8b443e5b6a29e6601b99e47`.

## What this checkpoint does not establish

It does not establish current bank exposures, financial losses, operational
forecast validity, independent fire-perimeter accuracy, production security,
multi-user load capacity, successful PostGIS execution, a passing cloud build,
or a verified browser presentation. The model's incremental Brier interval
against the area/season baseline includes zero, and only six test weeks exist.

Run the open gates in `docs/deployment.md` before a public employer demonstration.
The detailed pytest/TAP outputs, coverage JSON, held-out predictions, case study,
source ledger, and benchmark support review without fabricated success claims.
