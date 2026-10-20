# Architecture and scope

TERRARISK 0.1 implements a retrospective North Bay wildfire-season case study:
Lake, Napa, Solano, Sonoma, and Yolo counties, 1 August–15 September 2020.
The financial cohort is **2019 reported originations**: home purchase, first lien,
owner occupied, site built, one to four units, excluding reverse mortgages,
open-end credit, and commercial-purpose loans. It is not a bank balance sheet.

## Data flow

```mermaid
flowchart TD
    A["NASA, CFPB, Census originals"] --> B["Validated immutable receipts"]
    B --> C["Versioned GeoParquet bundle"]
    C --> D["PostgreSQL / PostGIS"]
    C --> E["Python reference engine"]
    D --> F["Replay and spatial SQL"]
    E --> F
    F --> G["FastAPI and interactive application"]
    C --> H["Purged temporal and county holdout evaluation"]
```

## Decisions

* Annual VIIRS S-NPP science archives provide historical observations; they do
  not preserve every version of a near-real-time stream. No historical alert
  latency or contemporaneous availability is inferred.
* Use 2019 Census cartographic tracts with 2010 tract definitions, matching
  2019 HMDA. Do not join these IDs to 2020 tract polygons. Cartographic boundaries
  generalize coastlines and small features; area allocation is a research proxy.
* Store coordinates in EPSG:4326; compute distances and intersections in
  California Albers (EPSG:3310). Distance in longitude/latitude degrees is invalid.
* Union detection buffers before intersecting tracts. Repeated observations
  must not multiply geographic area or lending volume.
* PostgreSQL/PostGIS is the production analytical store. A Shapely implementation
  is a readable reference and portable offline backend; parity is an explicit test.
* Deterministic Python commands and GitHub Actions orchestrate this bounded
  research pipeline. A distributed scheduler is deferred until data scale
  justifies its operational cost. Parquet separates acquisition from serving.
* Serve the application and API together. No paid data, tiles, LLM API, or secret
  is required for the bundled historical application. Deployment preparation
  includes containers and a runbook; this release does not publish a service.

## Time semantics

`observed_at` is the satellite acquisition time. `retrieved_at` is when the exact
source bytes were fetched. A reconstructed replay filters **observations** at its
cutoff, and labels later-retrieved archives as retrospective. Strict replay also
requires every exact input version to have been available by the cutoff. Without
an authenticated historical version ledger, strict replay before retrieval fails
closed. A publication year is not used as a fabricated availability timestamp.

## Gates

1. Source contracts: hashes, schemas, cohort accounting, IDs, CRS, finite values.
2. Spatial and time logic: independent geometric expectations, no future rows,
   deduplication, union-area bounds, and PostGIS/reference parity.
3. Statistics: temporal purge, spatial holdout, baseline comparison, calibration,
   uncertainty semantics, and refusal when data support is insufficient.
4. API/application: validation, error states, actual-data responses, no invented
   values, and accessible controls.
5. Release: offline reproduction, tests, dependency lock, provenance, containers,
   limitations, and an interview walkthrough. Untested work is reported plainly.
