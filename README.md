# TERRARISK

**Satellite observations, historical lending geography, and uncertainty you can inspect.**

**Verified portfolio research release:** 69 research tests, 4 PostGIS tests,
10 Chromium tests through the Compose stack, and 5 JavaScript helper tests passed.
[Executed evidence](reports/validation.md) · [Demonstration](docs/demo_walkthrough.md)

TERRARISK is an employer-facing research platform built around California's
2020 North Bay wildfire season. It combines real NASA LANCE/FIRMS VIIRS S-NPP
observations, publicly modified 2019 HMDA originations, and Census tract
boundaries. Python implements validated acquisition, a readable spatial
reference engine, and a satellite-detection hindcast. PostgreSQL/PostGIS provides
the database spatial SQL implementation. FastAPI serves an interactive map,
historical replay, scenario sensitivity, model diagnostics, and a source ledger.

The bundled reference engine and API work without database setup or source
downloads. The release workflow checks the research core, real PostGIS parity,
container startup, and browser flows through a full Compose stack. The
[verification report](reports/validation.md) records the tested source fingerprint
and actual gate results. This is a portfolio research application with deployment
preparation; a remotely hosted production service is a separate step.

![Historical replay of the bundled public-data case](docs/images/replay-desktop.png)

For a quick review, follow the [five-minute demonstration](docs/demo_walkthrough.md),
then read the [architecture](docs/architecture.md), [model card](docs/model_card.md),
and [verification evidence](reports/validation.md).

## What the case study measures

* Five counties: Lake, Napa, Solano, Sonoma, and Yolo.
* Replay window: 1 August–15 September 2020, UTC.
* Financial cohort: 2019 reported originations meeting the documented
  home-purchase, first-lien, owner-occupied, site-built, 1–4 unit criteria.
* 291 tracts using 2010 definitions from the Census 2019 cartographic product.
* 18,779 accepted satellite observations across 2019–2020 near the study area.
* 12,228 spatially matched cohort originations; one eligible record has no
  matching tract and is excluded and audited.

The detection hindcast is deliberately narrow: 24 positive test labels across
six target weeks and two held-out counties. Logistic regression improves the
point estimate over the area/season baseline, but the exploratory Brier-difference
interval includes zero. Incremental predictive value remains uncertain. See the
[case study](reports/case_study.md) for the measured results and assumptions.

**HMDA is a flow of reported mortgage activity. It is not current holdings,
outstanding balances, property-level collateral, or realized losses.** Thermal
detections are observations, not fire counts. Assumed proximity buffers are
neither physical sensor footprints nor burned-area perimeters. The interface,
API, exports, and reports carry these distinctions.

## Start on your laptop

Use Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Linux and macOS are supported by the dependency lock:

```bash
git clone https://github.com/bnjmnprto/terrarisk.git
cd terrarisk
uv sync --frozen --extra dev
uv run --frozen terrarisk verify
uv run --frozen uvicorn terrarisk.api:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. API documentation is at `/docs`. No NASA key, paid
service, database, map tiles, or live download is needed for this bundled case.
Dependency installation needs network access; subsequent research commands
can use the included verified public extract offline. The optional Swagger UI at
`/docs` loads its JavaScript and stylesheet from a CDN.

```bash
uv run --frozen --extra dev pytest -m 'not postgis and not browser'
node --test tests/web.test.mjs
uv run --frozen terrarisk replay --cutoff 2020-08-22T23:59:59Z
uv run --frozen terrarisk evaluate
uv run --frozen terrarisk benchmark
uv run --frozen python scripts/write_research_report.py
```

The Node tests need Node 20 or later and have no npm dependencies.

The Chromium gate checks actual controls, downloads, response races, failures,
and 1440/768/390-pixel layouts. To run it against a locally started reference API:

```bash
make test-browser
```

The test fixture starts and stops that API automatically. CI also runs the same
suite against the PostGIS-backed Docker Compose application. See
[browser verification](docs/browser_qa.md) for setup, evidence, and coverage limits.

## Rebuild from public originals

```bash
uv run --frozen terrarisk pipeline
```

This fetches eight public originals, validates them, builds the GeoParquet bundle,
checks its hashes, and evaluates the research model. Cached originals must still
match their receipts. `pipeline --refresh` explicitly rechecks the public feeds;
byte versions are retained in `data/raw/objects`. A changed prior bundle is
archived under `data/bundles` before replacement. No failed input is replaced
with demo data. Raw originals are not committed or required to serve the app.

Monthly/manual GitHub Actions refreshes produce candidate artifacts for review.
They do not commit changed data or deploy the app. Refreshing current public
archives does not recover the exact versions available in 2020.

## Components

| Component | Responsibility |
|---|---|
| `src/terrarisk/ingest.py`, `prepare.py` | Atomic downloads, receipts, source/cohort contracts, accounting, real-only Parquet |
| `src/terrarisk/spatial.py`, `sql/replay.sql` | Matching Python/PostGIS contracts, metric geometry, union before allocation |
| `src/terrarisk/model.py` | Seven-day detection target, purged time splits, held-out counties, baseline/ablation comparison, calibration |
| `src/terrarisk/uncertainty.py` | Explicitly assumed within-tract allocation and public-rounding sensitivity |
| `src/terrarisk/api.py`, `web/` | Read-only API, interactive replay/map, uncertainty lab, evaluation, source ledger |
| `tests/`, `.github/workflows/` | Offline research checks plus separate PostGIS/container gates |
| `Dockerfile`, `compose.yaml`, `sql/002_reader_role.sql` | Container and database preparation, reader-role grants |

See [architecture](docs/architecture.md), [methodology](docs/methodology.md),
[data dictionary](docs/data_dictionary.md), [sources](docs/sources.md),
[model card](docs/model_card.md), [portfolio review](docs/portfolio_review.md),
and [interview walkthrough](docs/interview_walkthrough.md).

## PostgreSQL/PostGIS and deployment

The database loader owns only the `terrarisk` schema. It commits a complete
bundle transactionally, serializes competing loads with an advisory lock, and
skips an already completed bundle. Partitioned detections have spatial and time
indexes. SQL assigns shared-boundary observations deterministically.

For local Docker development, create `.env` from `.env.example`, set a generated
URL-safe password, then run:

```bash
docker compose up --build
```

The loader waits for PostgreSQL; the API waits for a successful load. Only the
loopback application port is exposed. For a separately managed database:

```bash
export TERRARISK_DATABASE_URL='postgresql://user:password@host:5432/terrarisk'
uv run --frozen terrarisk db-load
```

Use a separate reader login for production serving. A configured database failure returns
an error; it never silently substitutes the reference engine. See the
[deployment runbook](docs/deployment.md) for exact verification commands and the
additional requirements for a hosted service.

## Why this extends the existing portfolio

The read-only audit of the Maryland healthcare and Markowitz projects is in
`docs/portfolio_review.md`, with reviewed tree fingerprints. TERRARISK adds
temporal data-version semantics, metric spatial SQL, explicit spatial allocation
assumptions, geographic and temporal evaluation separation, calibrated
probabilities, and an API with failure-path tests. It does not claim that using
these tools alone establishes production readiness or employer endorsement.
