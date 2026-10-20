-- Owned schema only. Never DROP SCHEMA or alter unrelated application data.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE SCHEMA IF NOT EXISTS terrarisk;

CREATE TABLE IF NOT EXISTS terrarisk.bundles (
    bundle_id text PRIMARY KEY,
    manifest jsonb NOT NULL,
    strict_available_at timestamptz NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS terrarisk.tracts (
    bundle_id text NOT NULL REFERENCES terrarisk.bundles,
    geoid char(11) NOT NULL CHECK (geoid ~ '^[0-9]{11}$'),
    county_fips char(5) NOT NULL,
    county text NOT NULL,
    vintage int NOT NULL CHECK (vintage = 2010),
    geom geometry(MultiPolygon, 3310) NOT NULL,
    PRIMARY KEY (bundle_id, geoid),
    CHECK (ST_IsValid(geom) AND ST_Area(geom) > 0)
);
CREATE INDEX IF NOT EXISTS tracts_geom_gist ON terrarisk.tracts USING gist(geom);

CREATE TABLE IF NOT EXISTS terrarisk.detections (
    bundle_id text NOT NULL REFERENCES terrarisk.bundles,
    detection_id text NOT NULL,
    observed_at timestamptz NOT NULL,
    available_at timestamptz NOT NULL,
    source_id text NOT NULL,
    frp double precision NOT NULL CHECK (frp >= 0 AND frp < 'Infinity'::float8),
    confidence char(1) NOT NULL CHECK (confidence IN ('n', 'h')),
    geom geometry(Point, 3310) NOT NULL,
    tract_geoid char(11),
    PRIMARY KEY (bundle_id, observed_at, detection_id),
    FOREIGN KEY (bundle_id, tract_geoid) REFERENCES terrarisk.tracts(bundle_id, geoid)
) PARTITION BY RANGE (observed_at);
CREATE TABLE IF NOT EXISTS terrarisk.detections_2019 PARTITION OF terrarisk.detections
    FOR VALUES FROM ('2019-01-01 00:00:00+00') TO ('2020-01-01 00:00:00+00');
CREATE TABLE IF NOT EXISTS terrarisk.detections_2020 PARTITION OF terrarisk.detections
    FOR VALUES FROM ('2020-01-01 00:00:00+00') TO ('2021-01-01 00:00:00+00');
CREATE INDEX IF NOT EXISTS detections_geom_gist ON terrarisk.detections USING gist(geom);
CREATE INDEX IF NOT EXISTS detections_time_brin ON terrarisk.detections USING brin(observed_at);
CREATE INDEX IF NOT EXISTS detections_bundle_time ON terrarisk.detections(bundle_id, observed_at);

CREATE TABLE IF NOT EXISTS terrarisk.lending (
    bundle_id text NOT NULL,
    geoid char(11) NOT NULL,
    lei text NOT NULL,
    activity_year int NOT NULL CHECK (activity_year = 2019),
    originations int NOT NULL CHECK (originations > 0),
    reported_amount numeric(20, 2) NOT NULL CHECK (reported_amount > 0),
    amount_lower numeric(20, 2) NOT NULL CHECK (amount_lower >= 0),
    amount_upper numeric(20, 2) NOT NULL,
    PRIMARY KEY (bundle_id, geoid, lei, activity_year),
    FOREIGN KEY (bundle_id, geoid) REFERENCES terrarisk.tracts(bundle_id, geoid),
    CHECK (amount_lower <= reported_amount AND reported_amount <= amount_upper)
);
