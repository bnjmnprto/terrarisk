"""Read-only research API. No ingestion, credentials, or model fitting in request paths."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from io import StringIO
import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
import pandas as pd
from pydantic import AwareDatetime
import psycopg

from terrarisk.config import BUFFERS_M, CASE_END, CASE_START, DISCLAIMER, ROOT, snapshot_dir
from terrarisk.db import PostGISReplay
from terrarisk.spatial import AvailabilityError, Dataset, observed_window, utc
from terrarisk.uncertainty import allocation_sensitivity


DEFAULT_CUTOFF = datetime(2020, 8, 22, 23, 59, 59, tzinfo=timezone.utc)


def validate_cutoff(cutoff):
    cutoff = utc(cutoff)
    if not utc(CASE_START + "T00:00Z") <= cutoff <= utc(CASE_END + "T23:59:59Z"):
        raise HTTPException(422, "Cutoff must lie within the historical case-study window")
    return cutoff


def create_app(data_dir: Path | None = None, dsn: str | None = None, report_dir: Path | None = None) -> FastAPI:
    directory = data_dir or snapshot_dir()
    reports = report_dir or ROOT / "reports"
    database_url = dsn if dsn is not None else os.environ.get("TERRARISK_DATABASE_URL")

    @asynccontextmanager
    async def lifespan(application):
        application.state.data = Dataset.load(directory)
        application.state.engine = PostGISReplay(database_url, application.state.data) if database_url else application.state.data
        yield
        cached_replay.cache_clear()

    application = FastAPI(title="TERRARISK Research API", version="0.1.0", lifespan=lifespan,
                          description=DISCLAIMER)

    @application.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        # FastAPI's optional documentation UI loads its own CDN assets and initializer.
        if not request.url.path.startswith(("/docs", "/redoc")):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
            )
        return response

    @lru_cache(maxsize=24)
    def cached_replay(cutoff, days, radius, mode):
        try:
            return application.state.engine.replay(cutoff, days, radius, mode)
        except AvailabilityError as exc:
            raise HTTPException(409, str(exc)) from exc
        except (psycopg.Error, RuntimeError) as exc:
            raise HTTPException(503, "The configured analytical database is unavailable or the bundle is not loaded") from exc

    @application.get("/health")
    def health():
        return {"status": "alive", "version": "0.1.0"}

    @application.get("/ready")
    def ready(request: Request):
        if database_url:
            try:
                with psycopg.connect(database_url, connect_timeout=3) as connection:
                    row = connection.execute("SELECT 1 FROM terrarisk.bundles WHERE bundle_id=%s",
                        (request.app.state.data.manifest["bundle_id"],)).fetchone()
                if not row:
                    raise HTTPException(503, "Bundle has not been loaded into PostGIS")
            except psycopg.Error as exc:
                raise HTTPException(503, "PostGIS unavailable") from exc
        return {"status": "ready", "bundle_id": request.app.state.data.manifest["bundle_id"],
                "engine": "postgis" if database_url else "shapely_reference"}

    @application.get("/api/catalog")
    def catalog(request: Request):
        return {**request.app.state.data.manifest, "case_start": CASE_START, "case_end": CASE_END,
                "buffers_m": BUFFERS_M, "disclaimer": DISCLAIMER,
                "engine": "postgis" if database_url else "shapely_reference"}

    @application.get("/api/tracts")
    def tracts(request: Request):
        geometry = request.app.state.data.tracts[["geoid", "county", "geometry"]].copy()
        # Display simplification only; analytical intersections use the full source polygons.
        geometry.geometry = geometry.geometry.simplify(25, preserve_topology=True)
        return json.loads(geometry.to_crs(4326).to_json(drop_id=True))

    @application.get("/api/replay")
    def replay(cutoff: AwareDatetime = DEFAULT_CUTOFF, lookback_days: int = Query(7, ge=1, le=30),
               buffer_m: int = 750, mode: Literal["reconstructed", "strict"] = "reconstructed"):
        cutoff = validate_cutoff(cutoff)
        if buffer_m not in BUFFERS_M:
            raise HTTPException(422, "Unsupported proximity-buffer radius")
        return cached_replay(cutoff.isoformat(), lookback_days, buffer_m, mode)

    @application.get("/api/observations")
    def observations(request: Request, cutoff: AwareDatetime = DEFAULT_CUTOFF,
                     lookback_days: int = Query(7, ge=1, le=30)):
        cutoff = validate_cutoff(cutoff)
        points = observed_window(request.app.state.data.fires, cutoff, lookback_days)
        return {"count": len(points), "cutoff": cutoff.isoformat(),
                "points": points[["longitude", "latitude", "frp"]].to_numpy().tolist()}

    @application.get("/api/timeline")
    def timeline(request: Request, cutoff: AwareDatetime = DEFAULT_CUTOFF):
        cutoff = validate_cutoff(cutoff)
        selected = request.app.state.data.fires
        selected = selected[(selected.observed_at >= utc(CASE_START + "T00:00Z")) & (selected.observed_at <= cutoff)]
        counts = selected.groupby(selected.observed_at.dt.strftime("%Y-%m-%d")).size().to_dict()
        return {"cutoff": cutoff.isoformat(), "days": [
            {"date": day.strftime("%Y-%m-%d"), "detections": int(counts.get(day.strftime("%Y-%m-%d"), 0))}
            for day in pd.date_range(utc(CASE_START + "T00:00Z"), cutoff.normalize(), freq="D")]}

    @application.get("/api/sensitivity")
    def sensitivity(cutoff: AwareDatetime = DEFAULT_CUTOFF, lookback_days: int = Query(7, ge=1, le=30),
                    concentration: float = Query(20, ge=1, le=100), stress_fraction: float = Query(.1, ge=0, le=1),
                    mode: Literal["reconstructed", "strict"] = "reconstructed"):
        cutoff = validate_cutoff(cutoff)
        results = []
        for radius in BUFFERS_M:
            result = cached_replay(cutoff.isoformat(), lookback_days, radius, mode)
            simulation = allocation_sensitivity(pd.DataFrame(result["tracts"]), concentration=concentration,
                                                stress_fraction=stress_fraction)
            results.append({"buffer_m": radius, "area_allocated_lending_proxy": result["summary"]["area_allocated_lending_proxy"],
                            **simulation})
        return {"bundle_id": application.state.data.manifest["bundle_id"], "cutoff": cutoff.isoformat(),
                "lookback_days": lookback_days, "replay_mode": mode, "results": results, "disclaimer": DISCLAIMER}

    @application.get("/api/model-evaluation")
    def model_evaluation():
        path = reports / "model_evaluation.json"
        if not path.exists():
            raise HTTPException(503, "Model evaluation has not been generated")
        result = json.loads(path.read_text())
        if result["bundle_id"] != application.state.data.manifest["bundle_id"]:
            raise HTTPException(409, "Evaluation belongs to a different source bundle; regenerate it")
        return result

    @application.get("/api/export")
    def export(cutoff: AwareDatetime = DEFAULT_CUTOFF, lookback_days: int = Query(7, ge=1, le=30), buffer_m: int = 750,
               mode: Literal["reconstructed", "strict"] = "reconstructed"):
        result = replay(cutoff, lookback_days, buffer_m, mode)
        rows = pd.DataFrame(result["tracts"])
        rows["bundle_id"] = result["bundle_id"]
        rows["cutoff"] = result["cutoff"]
        rows["buffer_m"] = buffer_m
        rows["lookback_days"] = lookback_days
        rows["interpretation"] = result["interpretation"]
        rows["replay_mode"] = result["replay_mode"]
        stream = StringIO()
        rows.to_csv(stream, index=False)
        return Response(stream.getvalue(), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="terrarisk_historical_lending_proxy.csv"'})

    @application.get("/", include_in_schema=False)
    def home():
        return FileResponse(ROOT / "web" / "index.html")

    application.mount("/assets", StaticFiles(directory=ROOT / "web"), name="assets")
    return application


app = create_app()
