-- Monthly satellite-observation counts and within-county ranks; not numbers of fires.
WITH monthly AS (
    SELECT d.bundle_id, date_trunc('month', d.observed_at) AS month,
           t.county, t.geoid, count(*) AS thermal_observations
    FROM terrarisk.detections d
    JOIN terrarisk.tracts t ON t.bundle_id = d.bundle_id AND t.geoid = d.tract_geoid
    GROUP BY d.bundle_id, date_trunc('month', d.observed_at), t.county, t.geoid
)
SELECT *, dense_rank() OVER (PARTITION BY bundle_id, month, county ORDER BY thermal_observations DESC) AS rank
FROM monthly ORDER BY month, county, rank;

-- Institution concentration in the reported origination cohort, not current holdings.
WITH amounts AS (
    SELECT bundle_id, lei, sum(reported_amount) AS reported_origination_amount
    FROM terrarisk.lending GROUP BY bundle_id, lei
)
SELECT *, reported_origination_amount / sum(reported_origination_amount) OVER (PARTITION BY bundle_id) AS share
FROM amounts ORDER BY bundle_id, reported_origination_amount DESC;

-- Independent validation: out-of-range fractions are a release blocker.
SELECT bundle_id, count(*) AS invalid_geometries
FROM terrarisk.tracts WHERE NOT ST_IsValid(geom) OR ST_SRID(geom) <> 3310
GROUP BY bundle_id;
