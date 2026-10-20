"""Stage-by-stage commands; all production outputs come from verified public data."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import platform
import time

import numpy as np
import pandas as pd

from terrarisk.config import ROOT, snapshot_dir
from terrarisk.db import load_dataset, migrate
from terrarisk.ingest import fetch_sources
from terrarisk.model import evaluate
from terrarisk.prepare import build_bundle, verify_bundle
from terrarisk.spatial import Dataset
from terrarisk.uncertainty import allocation_sensitivity


@contextmanager
def pipeline_lock():
    directory = ROOT / "data"
    directory.mkdir(exist_ok=True)
    with (directory / ".pipeline.lock").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def benchmark(data, reports):
    latencies = []
    for _ in range(5):
        start = time.perf_counter()
        data.replay("2020-08-22T23:59:59Z", 7, 750)
        latencies.append(time.perf_counter() - start)
    result = {"bundle_id": data.manifest["bundle_id"], "engine": "shapely_reference",
        "query": {"cutoff": "2020-08-22T23:59:59Z", "lookback_days": 7, "buffer_m": 750},
        "repetitions": 5, "cache": "no result cache; geometry already loaded in memory",
        "seconds": latencies, "p50_seconds": float(np.median(latencies)),
        "p95_seconds": float(np.quantile(latencies, .95)),
        "python": platform.python_version(), "platform": platform.platform(),
        "limitation": "Small local research benchmark, not API load or production service performance"}
    write_json(reports / "benchmark.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=snapshot_dir())
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--reports-dir", type=Path, default=ROOT / "reports")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ["fetch", "pipeline"]:
        sub.add_parser(command).add_argument("--refresh", action="store_true")
    for command in ["build", "verify", "evaluate", "benchmark", "db-load"]:
        sub.add_parser(command)
    for command in ["replay", "sensitivity"]:
        child = sub.add_parser(command)
        child.add_argument("--cutoff", default="2020-08-22T23:59:59Z")
        child.add_argument("--lookback-days", type=int, default=7)
        child.add_argument("--buffer-m", type=int, default=750)
        child.add_argument("--mode", choices=["reconstructed", "strict"], default="reconstructed")
        child.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.command in {"fetch", "build", "pipeline"}:
        with pipeline_lock():
            if args.command in {"fetch", "pipeline"}:
                receipts = fetch_sources(args.raw_dir, args.refresh)
                print(f"Verified {len(receipts)} public originals")
            if args.command in {"build", "pipeline"}:
                manifest = build_bundle(args.raw_dir, args.data_dir)
                verify_bundle(args.data_dir)
                print(f"Built real-data bundle {manifest['bundle_id']}")
            if args.command == "pipeline":
                result = evaluate(Dataset.load(args.data_dir), args.reports_dir)
                print(f"Evaluation: {result['status']}")
        return
    manifest = verify_bundle(args.data_dir)
    if args.command == "verify":
        print(f"Verified {manifest['bundle_id']}: all bundle file hashes match")
        return
    data = Dataset.load(args.data_dir)
    if args.command == "evaluate":
        result = evaluate(data, args.reports_dir)
        print(result["status"])
    elif args.command == "benchmark":
        print(json.dumps(benchmark(data, args.reports_dir), indent=2))
    elif args.command == "db-load":
        dsn = os.environ.get("TERRARISK_DATABASE_URL")
        if not dsn:
            parser.error("Set TERRARISK_DATABASE_URL to the intended TERRARISK database")
        migrate(dsn)
        load_dataset(dsn, data)
        print(f"Loaded PostGIS bundle {manifest['bundle_id']}")
    else:
        result = data.replay(args.cutoff, args.lookback_days, args.buffer_m, args.mode)
        if args.command == "sensitivity":
            result = {"bundle_id": manifest["bundle_id"], "cutoff": result["cutoff"],
                      "buffer_m": args.buffer_m, "lookback_days": args.lookback_days,
                      **allocation_sensitivity(pd.DataFrame(result["tracts"]))}
        if args.output:
            write_json(args.output, result)
            print(f"Wrote {args.output}")
        else:
            print(json.dumps(result if args.command == "sensitivity" else result["summary"], indent=2))


if __name__ == "__main__":
    main()
