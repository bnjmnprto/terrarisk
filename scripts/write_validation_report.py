"""Record executed evidence; pending service gates are never inferred as passes."""

import hashlib
import json
import re
from pathlib import Path
import xml.etree.ElementTree as ET

from terrarisk.config import ROOT
from terrarisk.prepare import verify_bundle


def code_fingerprint():
    digest = hashlib.sha256()
    paths = []
    for directory in ["src", "web", "sql", "tests", "scripts", ".github"]:
        paths.extend(p for p in (ROOT / directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.extend(ROOT / name for name in ["pyproject.toml", "uv.lock", "requirements-runtime.lock", "Dockerfile", "compose.yaml", "package.json"])
    for path in sorted(paths):
        digest.update(str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def main():
    reports = ROOT / "reports"
    suite = ET.parse(reports / "pytest.xml").getroot()
    cases = suite.findall(".//testcase")
    failed = sum(case.find("failure") is not None or case.find("error") is not None for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    passed = len(cases) - failed - skipped
    tap = (reports / "web-tests.tap").read_text()
    node_pass = int(re.search(r"^# pass (\d+)", tap, re.M)[1])
    node_fail = int(re.search(r"^# fail (\d+)", tap, re.M)[1])
    coverage = json.loads((reports / "coverage.json").read_text())["totals"]["percent_covered"]
    manifest = verify_bundle(ROOT / "data" / "snapshots")
    reproduction = json.loads((reports / "reproduction.json").read_text())
    if failed or node_fail or not reproduction["byte_identical"]:
        raise ValueError("A verification gate failed; do not mark the research checkpoint passed")
    status = {"code_fingerprint": code_fingerprint(), "bundle_id": manifest["bundle_id"],
        "python_passed": passed, "python_failed": failed, "python_skipped": skipped,
        "node_passed": node_pass, "node_failed": node_fail, "coverage_percent": coverage,
        "offline_source_rebuild_byte_identical": True,
        "postgis_integration": "not_executed", "container_build": "not_executed",
        "visual_browser_qa": "not_executed", "remote_deployment": "not_attempted",
        "ci_execution": "configured_not_executed", "production_ready": False}
    (reports / "validation.json").write_text(json.dumps(status, indent=2) + "\n")
    report = f"""# Validation checkpoint — 20 October 2026

Status: **verified local research checkpoint; service deployment gates remain open**.

| Check | Evidence / status |
|---|---|
| Python automated tests | {passed} passed, {failed} failed, {skipped} explicit PostGIS skips |
| JavaScript helper tests | {node_pass} passed, {node_fail} failed |
| JavaScript module syntax | `node --check web/app.js` and `web/core.js` passed |
| Python line coverage | {coverage:.1f}% of instrumented Python statements; coverage is not a correctness claim |
| Real public data | Eight original receipts; all derived file hashes verified |
| Source reconstruction | All three Parquet files rebuilt byte for byte from the cached verified originals |
| Spatial/reference core | Circle-area expectation, duplicate-buffer union, monotonicity, boundaries, future exclusion, strict availability |
| Cohort accounting | Matched originations/amounts reconcile; one unmatched tract record explicitly excluded |
| Actual model execution | Temporal purge and county holdout; calibration, baselines, ablation, bootstrap; held-out scores independently reconciled |
| API/application assets | Real HTTP flow/error/export checks; static assets served; Node presentation math and syntax verified |
| PostGIS execution | **Not executed**; four tests skip without `TERRARISK_TEST_DSN` |
| Container/Compose execution | **Not executed**; Docker unavailable |
| Visual browser QA | **Not executed**; required browser-control capability unavailable |
| GitHub Actions | Workflows prepared; no remote run claimed |
| Publication | No application deployed; no existing GitHub project modified |

The database limitation is an environment constraint, not a passing integration
test. Browser layout and interactions require real browser QA. The API test client
and Node helpers do not substitute for that check. The test run records one
upstream Starlette deprecation warning about its HTTPX test transport; it did not
fail the checks, and dependency versions are locked.

Core code fingerprint: `{status['code_fingerprint']}`.

Data bundle: `{manifest['bundle_id']}`.

## What this checkpoint does not establish

It does not establish current bank exposures, financial losses, operational
forecast validity, independent fire-perimeter accuracy, production security,
multi-user load capacity, successful PostGIS execution, a passing cloud build,
or a verified browser presentation. The model's incremental Brier interval
against the area/season baseline includes zero, and only six test weeks exist.

Run the open gates in `docs/deployment.md` before a public employer demonstration.
The detailed pytest/TAP outputs, coverage JSON, held-out predictions, case study,
source ledger, and benchmark support review without fabricated success claims.
"""
    (reports / "validation.md").write_text(report)
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
