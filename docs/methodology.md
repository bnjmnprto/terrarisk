# Methodology

## Observation eligibility

Use the NASA LANCE/FIRMS annual United States VIIRS S-NPP archive for 2019 and
2020. Keep nominal/high confidence (`n`, `h`) and type 0 (presumed vegetation
fire). Exclude other thermal-source categories and low confidence. Keep points
inside or within 2 km of the five-county tract union so a maximum 1,500 m
proximity buffer can intersect a study tract even when its center lies outside.
Bounding-box prefiltering adds 0.03 degrees around this small regional area;
the subsequent metric filter determines membership.

The acquisition identity combines satellite, UTC acquisition time, and source
latitude/longitude precision. Identical records are deduplicated; repeated
overpasses remain distinct observations. FRP is fire radiative power in MW,
not damage severity, hectares burned, or a measure of monetary loss.

## Geography and lending cohort

HMDA filters: `activity_year=2019`, `action_taken=1`, `loan_purpose=1`,
`lien_status=1`, `occupancy_type=1`, `construction_method=1`, `total_units` 1–4,
and codes 2 (not applicable to that product feature) for reverse mortgage,
open-end line of credit, and business/commercial purpose. Exempt/missing product
codes do not satisfy this fully specified cohort; this limits coverage and is
not evidence of zero lending. All loan types meeting these criteria are included.

The API downloads originations by county and applies the narrower cohort locally.
Preserve leading zeros in tract IDs. Census's 2019 cartographic tract polygons
use 2010 definitions, matching this HMDA vintage. Do not deduplicate public loan
rows on amounts and tracts; privacy modification removes the true identifier.
After audit, aggregate by tract, institution LEI, and activity year. No applicant
attributes are retained in the serving bundle.

Join failures and invalid amounts are counted. One eligible Solano record with
$745,000 of publicly reported amount has no matching tract and is excluded.
The spatial cohort denominator includes matched records only.

## Area allocation

Let `B` be the **union** of all selected metric proximity buffers. For tract `T_i`,

`f_i = area(T_i ∩ B) / area(T_i)`

For reported origination amount `L_i`, the area-allocation proxy is
`A = sum_i L_i f_i`. This assumes lending is distributed uniformly across tract
area. That assumption is weak for large rural tracts; no collateral locations
or housing distributions are inferred from it. The separate intersecting-tract
amount, `sum_i L_i I(f_i > 0)`, is all reported cohort lending in those tracts;
it does not mean every loan there was affected.

All areas/distances use EPSG:3310. Both engines use 16 line segments per circle
quadrant, union before intersection, and clamp rounding artifacts to [0, 1].
The sensitivity radii 375, 750, and 1,500 m are research proximity assumptions.
375 m is not the radius of a nominal VIIRS pixel. Real scan/track dimensions vary.
Cartographic polygons also generalize physical boundaries; neither geometry
source supports property-level conclusions.

## Temporal replay

An observation enters when `cutoff − lookback < observed_at <= cutoff`.
Naive timestamps are rejected. The API bounds cutoffs to the case window.
Reconstructed replay uses observations in this interval but acknowledges that
the exact archived input versions were retrieved in 2026. Strict replay requires
the cutoff to be at or after all exact input retrieval times and therefore
rejects this historical case. A known general release date does not prove the
availability of the particular revised records downloaded today.

## Conditional uncertainty and scenarios

At each radius, assume tract allocation share follows `Beta(f*k, (1−f)*k)`,
with fixed 0/1 shares at the endpoints. `k` is an explicitly assumed concentration,
not an estimated confidence parameter. Use conservative aggregate loan rounding
bounds of reported amount ± $5,000 per origination. The public amounts are
$10,000-bin midpoints; upper endpoints are treated conservatively as closed.
Draw the aggregate amount uniformly within these bounds, moving rounding
jointly within a tract. Simulate tracts independently with seed 42, 2,000 draws.

Report 5th/50th/95th quantiles as **conditional assumption sensitivity**, never
as confidence or coverage intervals. Radii are separate scenarios, with no
inferred probability weights. The optional stress fraction simply multiplies
the allocation proxy; it is not a fitted loss rate, PD, LGD, property damage,
insurance coverage, or an expected-loss calculation.

Uncertainty about property locations, correlated allocation errors, observation
misses/clouds, historical balance retention, and hazard-to-default mechanisms
is not identified by these data. No causal effect or actual bank exposure is
estimated.
