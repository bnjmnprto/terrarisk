# Explain TERRARISK in a technical interview

## A concise description

“I built a reproducible geospatial research platform that joins historical
satellite observations to mortgage-origination geography. The difficult part
was controlling time, geography, and interpretation: avoiding future data,
matching tract vintages, preventing overlapping detections from double counting
area, and separating a lending allocation assumption from actual bank exposure.”

## Read the code in this order

1. **`config.py`**: the bounded question, five counties, dates, metric CRS, and
   interpretation contract. Explain why a narrow testable case is useful.
2. **`ingest.py` and `prepare.py`**: atomic acquisition, retries, hash receipts,
   source-version preservation, eligibility rules, leading zeros, and audit
   reconciliation. Failed real data never becomes synthetic production output.
3. **`spatial.py`**: UTC window selection, deterministic boundary assignment,
   metric buffers, union before intersection, and the area-allocation formula.
   Trace one tract rather than memorizing the whole package.
4. **`sql/replay.sql` and `db.py`**: parameterized spatial SQL, partitions and
   indexes, transactional loading, advisory locking, and the reference/parity
   contract. Point to the actual PostGIS job and its tested source fingerprint.
5. **`uncertainty.py`**: the beta allocation assumption, conservative public
   rounding bounds, reproducible simulations, and why these are conditional
   sensitivity ranges rather than confidence intervals.
6. **`model.py`**: build weekly rows, look back without looking forward, label
   the next seven days, purge split boundaries, hold out entire counties, fit
   and calibrate separately, compare with meaningful baselines, inspect scores.
7. **`api.py` and `web/`**: consistent metadata, rejected strict replay, error
   handling, no silent backend switch, and an application that recomputes real
   values instead of displaying invented charts.
   Explain why export is disabled during replay and why an old sensitivity
   response must not be rendered after its assumptions have changed.

## Questions to be able to answer

**Why PostGIS when GeoPandas works?** The reference is small and readable;
PostGIS provides indexed metric joins, database constraints, shared SQL semantics,
and a serving architecture that can grow. The second implementation must earn
trust through parity tests, not just appear in a diagram.

**Why not buffer in EPSG:4326?** Degrees are not metres. California Albers gives
metres and equal-area calculations appropriate for this regional research case.

**Why union buffers first?** Satellites can repeatedly observe one area and
adjacent buffers overlap. Summing buffer intersections would multiply area and
the associated lending proxy. A union counts each location once.

**Why not call the dollar amount “exposure”?** Public HMDA records report annual
activity. Loans can be sold, paid down, refinanced, or originated at properties
whose precise locations are not disclosed. Retained balances and damage/default
outcomes are absent. “Area-allocated historical origination proxy” describes the
calculation without silently inventing a bank portfolio.

**What does strict replay do?** It checks the exact input versions against a
decision cutoff. The downloaded archives do not establish their 2020 availability,
so the strict historical request fails. Observation-time reconstruction is still
useful, but it answers a different, explicitly labeled question.

**Why use logistic regression?** It is interpretable and appropriate as a
regularized rare-event research baseline. A gradient-boosting comparator tests
nonlinearity. Complexity is not a substitute for independent data or evaluation.

**What is the model's biggest limitation?** Only 24 positive test labels, six
weeks, and two held-out counties. A detection target also includes sensor coverage
and missed observations. Strong ranking metrics do not validate wildfire ignition
or financial loss. The incremental Brier interval against area/season includes
zero, which is a more careful conclusion than a headline ROC AUC.

**Why not random cross-validation?** Nearby observations and adjacent windows
can share fire episodes, so random rows would overstate independence. This
design uses time separation, target-window purging, and held-out counties;
multi-year/event-blocked replication is still needed.

**What has actually been verified?** Read `reports/validation.md` and the linked
CI receipt. The code fingerprint, bundle ID, job conclusions, test counts, and
screenshot hashes make the claim inspectable. Distinguish reference-backend
tests, PostGIS parity tests, browser checks through Compose, and rendered image
inspection. A tested application stack does not imply a remotely hosted service.

## A five-minute demonstration

Run the local app. Select 22 August 2020 with a seven-day window. Inspect a tract,
change the proximity radius, and explain why the proxy changes. Request strict
replay and explain its rejection. Run the uncertainty lab and identify each
assumption. Finish with the model partitions, the stronger baselines, and the
source ledger. Discuss the limits before anyone has to infer them from fine print.
