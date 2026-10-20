-- Parameterized values only; buffer units are metres in EPSG:3310.
WITH eligible AS MATERIALIZED (
    SELECT geom, tract_geoid
    FROM terrarisk.detections
    WHERE bundle_id = %(bundle_id)s
      AND observed_at > %(cutoff)s::timestamptz - make_interval(days => %(days)s)
      AND observed_at <= %(cutoff)s::timestamptz
), footprint AS (
    SELECT ST_UnaryUnion(ST_Collect(ST_Buffer(geom, %(radius_m)s, 16))) AS geom
    FROM eligible
), counts AS (
    SELECT tract_geoid, count(*)::int AS detection_count FROM eligible GROUP BY tract_geoid
), amounts AS (
    SELECT geoid, sum(originations)::int AS originations,
           sum(reported_amount)::float8 AS reported_amount,
           sum(amount_lower)::float8 AS amount_lower, sum(amount_upper)::float8 AS amount_upper
    FROM terrarisk.lending WHERE bundle_id = %(bundle_id)s GROUP BY geoid
), fractions AS (
    SELECT t.geoid, t.county_fips, t.county, t.vintage, ST_Area(t.geom) AS area_m2,
           COALESCE(LEAST(1.0, GREATEST(0.0,
               CASE WHEN ST_Intersects(t.geom, f.geom)
                    THEN ST_Area(ST_Intersection(t.geom, f.geom)) / ST_Area(t.geom)
                    ELSE 0.0 END)), 0.0) AS overlap_fraction
    FROM terrarisk.tracts t CROSS JOIN footprint f WHERE t.bundle_id = %(bundle_id)s
)
SELECT f.*, COALESCE(c.detection_count, 0) AS detection_count,
       COALESCE(a.originations, 0) AS originations,
       COALESCE(a.reported_amount, 0) AS reported_amount,
       COALESCE(a.amount_lower, 0) AS amount_lower, COALESCE(a.amount_upper, 0) AS amount_upper,
       COALESCE(a.reported_amount, 0) * f.overlap_fraction AS allocated_lending_proxy,
       CASE WHEN f.overlap_fraction > 0 THEN COALESCE(a.reported_amount, 0) ELSE 0 END AS intersecting_tract_lending
FROM fractions f LEFT JOIN amounts a USING (geoid) LEFT JOIN counts c ON c.tract_geoid = f.geoid
ORDER BY f.geoid;
