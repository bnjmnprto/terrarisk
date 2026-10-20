# Data dictionary

| Field | Meaning / units | Important limit |
|---|---|---|
| `bundle_id` | SHA-256 identity of the derived file ledger | Identifies input data, not a model validation certificate |
| `detection_id` | Hash of satellite/time/source coordinates | Identifies an observation, not an incident |
| `observed_at` | UTC satellite acquisition timestamp | Not first ignition or publication time |
| `available_at` | Verified exact source retrieval time | Conservative version-availability bound |
| `latitude`, `longitude` | WGS84 approximate pixel center | Not a property location |
| `frp` | Fire radiative power, MW | Not damage severity or dollar loss |
| `confidence` | VIIRS nominal/high flag | Not a calibrated probability of wildfire |
| `geoid` | Eleven-character tract ID | Leading zeros and vintage must be preserved |
| `vintage` | 2010 tract definitions | Boundary file edition is 2019 |
| `area_m2` | Polygon area in EPSG:3310 | Cartographic generalization affects small features |
| `lei` | Reporting institution identifier | Does not establish present ownership |
| `originations` | Matched qualifying 2019 records | Annual flow, not outstanding loan count |
| `reported_amount` | Sum of modified public amounts, USD | Bin-midpoint disclosure, not exact principal |
| `amount_lower`, `amount_upper` | Conservative aggregate midpoint-bin bounds, USD | Does not address retention, repayment, or credit risk |
| `overlap_fraction` | Assumed-buffer intersection / tract area | Not the fraction of properties burned |
| `allocated_lending_proxy` | `reported_amount * overlap_fraction`, USD | Uniform-area allocation assumption |
| `intersecting_tract_lending` | Entire reported amount where overlap > 0, USD | Not all affected or exposed |
| `illustrative_stress_amount_*` | Assumed multiplier × simulated allocation, USD | Not realized/expected losses |
| model `target` | Next-seven-day accepted detection indicator | Includes the sensor observation process |
| model `*_probability` | Retrospective held-out detection probability | Unvalidated outside this case |

Raw source files remain private to the local acquisition cache by default and
are omitted from Git. The small serving bundle contains real observations,
public tract boundaries, and tract/institution lending aggregates only.
