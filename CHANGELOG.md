# Changelog

## Portfolio research release — 2026-12-02

- Added opt-in Chromium tests against real data, with the same flows running
  through the PostGIS-backed Compose application in CI.
- Fixed stale export links during replay calculation, superseded uncertainty
  responses, and retained uncertainty results after request failures.
- Fixed a collapsed date control on phone layouts and added a regression check
  for usable input widths.
- Added rendered previews, a five-minute demonstration, and a browser QA guide.
- Made verification receipts source-specific: changed code invalidates prior CI
  and screenshot evidence until the matching checks are recorded again.
- Preserved the frozen NASA/HMDA/Census case and its research interpretation.

## Initial research checkpoint — 2026-10-20

- Implemented real-data acquisition, immutable receipts, GeoParquet preparation,
  spatial reference/PostGIS replay, conditional allocation sensitivity, a purged
  and county-held-out detection hindcast, FastAPI, and the interactive application.
- Verified the initial research tests and byte-identical source reconstruction.
- Uploaded the separate private repository; its initial research, PostGIS, and
  reference-container CI jobs passed.
