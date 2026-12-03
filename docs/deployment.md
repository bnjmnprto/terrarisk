# Deployment preparation and remaining gates

This document prepares a deployment. No remote service was published, no
cloud account was provisioned, and no existing GitHub repository was changed.

## Local research mode

The included verified data bundle supports the default Shapely reference
backend. `uv run --frozen uvicorn terrarisk.api:app --host 127.0.0.1 --port 8000`
serves the API and application together. `/ready` identifies the backend and
bundle; `/health` is liveness only. Cutoff/buffer/window/mode parameters are
validated, database errors fail explicitly, and model reports from another
bundle are rejected.

## Database, container, and browser gates

The repository has separate research, PostGIS, and container/application jobs.
The container job tests a reference image, starts the complete Compose stack,
and runs the browser suite with a required PostGIS backend. Consult the current
[verification receipt](../reports/validation.md); a configured job or a stale
source fingerprint is not passing evidence.

To reproduce the complete stack on a Docker host:

1. Run `Research, PostGIS, and application checks` on the source being reviewed.
   Require the research, PostGIS, and container jobs to pass. The monthly refresh
   job produces a separate data-review candidate and does not replace this gate.
2. Locally create `.env` from `.env.example` and generate a URL-safe password
   (for example, a random hex string). Run `docker compose config`, then
   `docker compose up --build`. Confirm `/ready` reports `postgis`.
3. Review exact tract-by-tract reference/PostGIS parity at all three test
   cutoffs/radii and the idempotent-loader check. Use a **disposable** database
   for tests:

```bash
export TERRARISK_TEST_DSN='postgresql://user:password@localhost:5432/terrarisk_test'
uv run --frozen --extra dev pytest -m postgis -v
```

4. Check real browser flows: replay slider/date, play/pause, every buffer and
   observation window, tract selection with keyboard and pointer, strict-mode
   rejection clearing old values, scenario recomputation, CSV export, source
   ledger, and evaluation tables. Test narrow screens and reduced-motion mode.
   The [Chromium suite](browser_qa.md) exercises these flows against the real
   application. Rendered screenshot review is recorded separately. Screen-reader
   certification and real-device Safari behavior are not established by that suite.

## Production layout

Use a container host with PostgreSQL/PostGIS and private database networking.
The analytical API requires normal Python libraries and PostgreSQL TCP; it
does not run as a Cloudflare Worker. A separate static frontend can be hosted
elsewhere only with an explicitly configured trusted API origin and access
policy. The initial release serves both from FastAPI to avoid that complexity.

* Run schema migrations with a migration owner. Use `sql/002_reader_role.sql`
  and a separate credentialed reader for API traffic. Compose's database owner
  is for local development, not the production serving role.
* Use TLS to the database and a TLS reverse proxy/authentication boundary for
  private employer previews. Keep credentials in a secret manager, never Git.
* Configure request rate/concurrency limits and a statement timeout. The code
  uses a 30-second SQL timeout and a bounded in-process replay cache. Independent
  workers have independent caches. Benchmark before increasing concurrency.
* Pin container images and GitHub Actions to reviewed digests/commit SHAs before
  production. Current image/action tags are convenient preparation defaults,
  not an immutable OS/supply-chain lock. `uv.lock` and `requirements-runtime.lock`
  pin Python dependencies; source/derived hashes pin this research dataset.
* Mount a content-identified data bundle read-only. Validate it before startup.
  Keep model reports matched to that bundle. Do not download or fit models in
  HTTP request paths. Deploy a new version only after its gate results pass.
* Collect request latency, errors, bundle version, and data quality counts.
  Never log DSN credentials. Monitor source failure and record validation.
  A zero-detection interval must not be advertised as no wildfire.
* Back up the PostgreSQL data and source-version ledger. Exercise restoration
  and rollback with a specific prior bundle, source commit, and image digest.

## Scheduling and scale

The supplied workflow runs the fixed historical acquisition monthly or on
manual dispatch and uploads a review candidate. It does not automatically
replace the committed bundle or publish model results. Source hashes reveal
archive revisions. A true live feed needs FIRMS authentication, documented
latency/version history, completeness/coverage monitoring, append-only
availability records, and a separately tested operational target.

Distributed orchestration, tile servers, Rasterio/xarray rasters, and GPU models
are deferred until they solve a measured data/serving need. They are not used
as decorative architecture components in this point-observation case study.
