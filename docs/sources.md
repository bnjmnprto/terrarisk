# Sources and attribution

Retrieved 20 October 2026. Exact URLs, retrieval timestamps, HTTP validators,
byte sizes, and SHA-256 hashes appear in `data/snapshots/manifest.json`.
There are no invented rows or paid data in the research bundle.

1. **NASA LANCE/FIRMS**: annual VIIRS S-NPP United States 2019/2020 archives.
   [2019 CSV](https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/2019/viirs-snpp_2019_United_States.csv),
   [2020 CSV](https://firms.modaps.eosdis.nasa.gov/data/country/viirs-snpp/2020/viirs-snpp_2020_United_States.csv).
   [NASA field descriptions](https://firms.modaps.eosdis.nasa.gov/content/descriptions/FIRMS_VIIRS_Firehotspots.html)
   define confidence, inferred type, UTC acquisition time, pixel centers, and
   scan/track variation. Product: VIIRS S-NPP 375m active-fire archive, delivered
   by NASA LANCE/FIRMS. Acknowledge NASA LANCE/FIRMS and retain the source ledger
   when redistributing this subset. Follow the [FIRMS citation guidance](https://firms.modaps.eosdis.nasa.gov/citation/)
   and the product's scientific documentation for a publication-specific citation.
2. **CFPB/FFIEC HMDA**: [Data Browser API documentation](https://ffiec.cfpb.gov/documentation/api/data-browser/)
   and [HMDA overview](https://www.consumerfinance.gov/data-research/hmda/).
   Downloads request 2019 originations separately for county FIPS 06033, 06055,
   06095, 06097, and 06113, followed by local cohort filtering.
   The [2019 release notice](https://www.consumerfinance.gov/archive/newsroom/ffiec-announces-availability-2019-data-mortgage-lending/)
   explains that later resubmissions can change subsequent downloads. No exact
   2020 loan-version availability is inferred from that notice.
   [Final public disclosure guidance, 84 FR 649](https://www.federalregister.gov/documents/2019/01/31/2018-28404/disclosure-of-loan-level-hmda-data)
   documents the $10,000 midpoint modification and exclusion of property address,
   true loan identifiers, and exact action dates from the public data.
3. **US Census Bureau**: [2019 California tract cartographic boundaries](https://www2.census.gov/geo/tiger/GENZ2019/shp/cb_2019_06_tract_500k.zip).
   These are generalized mapping polygons, not parcel or structure data. See
   [cartographic boundary documentation](https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html).
4. **Implementation references**:
   [PostGIS buffer units and approximation](https://postgis.net/docs/ST_Buffer.html),
   [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html).

The source datasets retain their publishers' terms and attribution requirements.
Software and source-data permissions are separate. NASA/CFPB/Census do not
endorse TERRARISK. This research build does not claim current bank exposures.
