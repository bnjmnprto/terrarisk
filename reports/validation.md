# Verification evidence — 2026-12-02

Status: **verified portfolio research release**.

| Check | Executed evidence |
|---|---|
| Python research tests | 69 passed, 0 failed; integration suites are selected separately |
| JavaScript helpers | 5 passed, 0 failed; module syntax checked separately |
| Python line coverage | 79.5% of instrumented statements; coverage is not a correctness claim |
| Real source bundle | Eight original receipts; current derived file hashes verified |
| Historical reconstruction receipt | Initial checkpoint rebuilt the three Parquet files byte for byte; current bundle matches that receipt; this does not claim a fresh original-data download |
| Chromium reference-backend flows | 10 passed, 0 failed; see browser.xml |
| GitHub Actions | [passed](https://github.com/bnjmnprto/terrarisk/actions/runs/47000041367); receipt must match the current code fingerprint |
| PostGIS and full Compose application | passed_in_ci; database parity and browser-through-database checks are distinct |
| Rendered screenshot review | screenshots_reviewed; desktop, tablet, and phone widths; see browser_review.json |
| Live hosting | No remote application deployed |

The CI receipt records the tested commit and the three actual job conclusions.
Changing source code makes that receipt stale until a new matching run is saved.
Screenshot hashes and source fingerprints prevent an old visual review from
silently becoming evidence for a new implementation.

Core code fingerprint:

    3b2819217c57e1fbfd6a458b9989e1a464c5f3d8929bfb2088bb3305bc8db373

Data bundle:

    88d94aa6799c9264b34546cf3181febe76c8730bf8b443e5b6a29e6601b99e47

## Scope and limits

HMDA measures historical reported lending activity, not current bank exposures.
Thermal detections and assumed buffers do not identify burned properties or losses.
The model is an exploratory satellite-detection hindcast, with 24 positive test
labels and six target weeks. Its incremental Brier interval against the stronger
area/season baseline includes zero. Conditional sensitivity quantiles are not
confidence intervals or credit-loss estimates.

The initial source reconstruction receipt remains archived evidence. The monthly
public-data pipeline builds review candidates without changing the frozen case.
Chromium checks and rendered screenshot inspection do not certify accessibility,
production security, multi-user capacity, or a live deployment. Production hosting,
authentication, operational monitoring, backups, and load validation remain
deployment-specific work described in the runbook.
