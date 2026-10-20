"""Transactional, idempotent PostGIS loading and the production replay query."""

import json

import pandas as pd
import psycopg
from psycopg.rows import dict_row

from terrarisk.config import BUFFERS_M, ROOT
from terrarisk.spatial import Dataset, replay_payload, utc


SQL_DIR = ROOT / "sql"


def migrate(dsn: str) -> None:
    with psycopg.connect(dsn) as connection:
        connection.execute((SQL_DIR / "001_schema.sql").read_text())


def load_dataset(dsn: str, data: Dataset) -> None:
    """All rows and the completion record commit together; concurrent loads serialize."""
    bundle_id = data.manifest["bundle_id"]
    with psycopg.connect(dsn) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(728491300)")
        if connection.execute("SELECT 1 FROM terrarisk.bundles WHERE bundle_id=%s", (bundle_id,)).fetchone():
            return
        connection.execute(
            "INSERT INTO terrarisk.bundles(bundle_id,manifest,strict_available_at) VALUES(%s,%s::jsonb,%s)",
            (bundle_id, json.dumps(data.manifest), data.manifest["strict_available_at"]))
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO terrarisk.tracts VALUES(%s,%s,%s,%s,%s,ST_Multi(ST_GeomFromWKB(%s,3310)))",
                [(bundle_id, r.geoid, r.county_fips, r.county, int(r.vintage), bytes(r.geometry.wkb))
                 for r in data.tracts.itertuples()])
            cursor.executemany(
                "INSERT INTO terrarisk.detections(bundle_id,detection_id,observed_at,available_at,source_id,frp,confidence,geom) "
                "VALUES(%s,%s,%s,%s,%s,%s,%s,ST_GeomFromWKB(%s,3310))",
                [(bundle_id, r.detection_id, r.observed_at.to_pydatetime(), r.available_at.to_pydatetime(),
                  r.source_id, float(r.frp), r.confidence, bytes(r.geometry.wkb))
                 for r in data.fires.itertuples()])
            cursor.executemany("INSERT INTO terrarisk.lending VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                [(bundle_id, r.geoid, r.lei, int(r.activity_year), int(r.originations),
                  float(r.reported_amount), float(r.amount_lower), float(r.amount_upper))
                 for r in data.lending.itertuples()])
        # Spatial SQL, deterministic on boundaries; outside points remain unmatched.
        connection.execute("""
            UPDATE terrarisk.detections d SET tract_geoid = (
                SELECT t.geoid FROM terrarisk.tracts t
                WHERE t.bundle_id = d.bundle_id AND ST_Covers(t.geom,d.geom)
                ORDER BY t.geoid LIMIT 1
            ) WHERE d.bundle_id=%s
        """, (bundle_id,))
        connection.execute("ANALYZE terrarisk.tracts")
        connection.execute("ANALYZE terrarisk.detections")


class PostGISReplay:
    def __init__(self, dsn: str, data: Dataset):
        self.dsn, self.data = dsn, data

    def replay(self, cutoff, days=7, radius_m=750, mode="reconstructed") -> dict:
        self.data.ensure_available(cutoff, mode)
        if radius_m not in BUFFERS_M or not 1 <= days <= 30:
            raise ValueError("Invalid buffer or lookback")
        params = dict(bundle_id=self.data.manifest["bundle_id"], cutoff=utc(cutoff).to_pydatetime(),
                      days=days, radius_m=radius_m)
        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            connection.execute("SET statement_timeout = '30s'")
            if not connection.execute("SELECT 1 FROM terrarisk.bundles WHERE bundle_id=%s", (params["bundle_id"],)).fetchone():
                raise RuntimeError("Verified bundle is not loaded into PostGIS")
            records = connection.execute((SQL_DIR / "replay.sql").read_text(), params).fetchall()
            count = connection.execute("""SELECT count(*) AS n FROM terrarisk.detections
                WHERE bundle_id=%(bundle_id)s AND observed_at <= %(cutoff)s
                  AND observed_at > %(cutoff)s::timestamptz-make_interval(days => %(days)s)""", params).fetchone()["n"]
        rows = pd.DataFrame(records)
        return replay_payload(self.data.manifest, rows, cutoff, days, radius_m, mode, count, "postgis")
