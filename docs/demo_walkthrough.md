# Five-minute TERRARISK demonstration

Start with the README commands and open `http://127.0.0.1:8000`. The included
bundle is fixed; acquisition is not needed for the demonstration.

## 1. State the question

“How do observed wildfire-season satellite signals overlap the geography of a
historical mortgage-origination cohort, and how sensitive is that calculation
to assumptions?” Public HMDA records do not identify a current bank portfolio.

## 2. Replay the archive

Select 22 August 2020, the seven-day window, and a 750-metre proximity assumption.
For the bundled case, the interface reports 8,069 accepted thermal observations
and 29 intersecting tracts. Inspect one polygon, then change the radius. Explain
the union-before-intersection calculation and why a larger assumed buffer can
change the area-allocated lending proxy. A detection is not an individual fire,
and a proximity buffer is not a verified burned area.

Move the date with the slider. Future observation bars remain hidden. Switch to
strict version availability: the application rejects the historical request
because these exact archived bytes were retrieved after the decision window.
Notice that prior values and the export link are cleared. Return to reconstructed
mode before continuing.

## 3. Inspect uncertainty

Open the uncertainty lab and run the sensitivity analysis. Compare the three
radii, then change concentration or the hypothetical stress multiplier. The
previous result disappears until a new simulation completes. Explain the beta
allocation assumption, public amount rounding, and fixed seed. These are
conditional simulation quantiles, not confidence intervals or loss forecasts.

## 4. Read the model result honestly

Open model evaluation. Show the temporal purge, separate calibration period, and
Napa/Sonoma county holdout. The target is a next-week accepted satellite detection.
There are only 24 positive test labels across six weeks. The logistic model's
point score improves over the area/season baseline, while the incremental Brier
interval includes zero. This is evidence for further research, not operational
wildfire, default, or financial-loss prediction.

## 5. Trace a number back to its source

Open Sources & quality. Show an original SHA-256, the tract vintage, and the
eligible-versus-retained lending accounting. One eligible Solano record is
unmatched and excluded. Download the tract CSV and inspect its bundle ID, cutoff,
window, buffer, replay mode, and interpretation fields.

Finish with the [verification report](../reports/validation.md), the actual linked
CI run, and the [architecture](architecture.md). Explain how the same browser
suite exercises a reference server locally and the PostGIS-backed Compose stack
in CI. A passing container test is evidence of a reproducible application stack;
it does not mean that a public service has been deployed.
