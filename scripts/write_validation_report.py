"""Build an evidence report; stale receipts never count as current passing gates."""

from datetime import datetime
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from terrarisk.config import ROOT, snapshot_dir
from terrarisk.prepare import verify_bundle


def code_fingerprint():
    digest = hashlib.sha256()
    paths = []
    for directory in ["src", "web", "sql", "tests", "scripts", ".github"]:
        paths.extend(p for p in (ROOT / directory).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts)
    paths.extend(ROOT / name for name in ["pyproject.toml", "uv.lock",
        "requirements-runtime.lock", "Dockerfile", "compose.yaml", "package.json",
        "Makefile", ".dockerignore", ".env.example"])
    for path in sorted(paths):
        digest.update(str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def junit_counts(path):
    if not path.exists():
        return None
    cases = ET.parse(path).getroot().findall(".//testcase")
    failed = sum(case.find("failure") is not None or case.find("error") is not None
                 for case in cases)
    skipped = sum(case.find("skipped") is not None for case in cases)
    return {"passed": len(cases) - failed - skipped, "failed": failed, "skipped": skipped}


def ci_gate(receipt, fingerprint, bundle_id=None):
    if not receipt:
        return "not_recorded"
    if receipt.get("code_fingerprint") != fingerprint:
        return "stale_source"
    if bundle_id is not None and receipt.get("bundle_id") != bundle_id:
        return "stale_data"
    jobs = {job["name"]: job for job in receipt.get("jobs", [])}
    required = {"research", "postgis", "container"}
    if receipt.get("conclusion") != "success" or not required.issubset(jobs):
        return "not_passed"
    if any(jobs[name].get("conclusion") != "success" for name in required):
        return "not_passed"
    for suite in ["research", "postgis", "browser"]:
        counts = receipt.get("tests", {}).get(suite, {})
        if counts.get("passed", 0) <= 0 or counts.get("failed") != 0 or counts.get("skipped") != 0:
            return "not_passed"
    return "passed"


def main():
    reports = ROOT / "reports"
    research = junit_counts(reports / "pytest.xml")
    browser = junit_counts(reports / "browser.xml")
    tap = (reports / "web-tests.tap").read_text()
    node_pass = int(re.search(r"^# pass (\d+)", tap, re.M)[1])
    node_fail = int(re.search(r"^# fail (\d+)", tap, re.M)[1])
    coverage = json.loads((reports / "coverage.json").read_text())["totals"]["percent_covered"]
    manifest = verify_bundle(snapshot_dir())
    reproduction = json.loads((reports / "reproduction.json").read_text())
    if (research["failed"] or node_fail or (browser and browser["failed"])
            or not reproduction["byte_identical"] or reproduction["bundle_id"] != manifest["bundle_id"]):
        raise ValueError("A research verification gate failed")
    for name, expected in reproduction["files"].items():
        actual = hashlib.sha256((snapshot_dir() / name).read_bytes()).hexdigest()
        if actual != expected["sha256"]:
            raise ValueError("The retained reconstruction receipt belongs to another bundle")
    fingerprint = code_fingerprint()
    ci_path = reports / "ci_verification.json"
    receipt = json.loads(ci_path.read_text()) if ci_path.exists() else {}
    gate = ci_gate(receipt, fingerprint, manifest["bundle_id"])
    review_path = reports / "browser_review.json"
    review = json.loads(review_path.read_text()) if review_path.exists() else {}
    visual = (review.get("code_fingerprint") == fingerprint
              and review.get("bundle_id") == manifest["bundle_id"]
              and bool(review.get("screenshots")))
    if visual:
        visual = all(hashlib.sha256((ROOT / row["path"]).read_bytes()).hexdigest() == row["sha256"]
                     for row in review["screenshots"])
    date = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    status = {
        "verified_on": date, "code_fingerprint": fingerprint, "bundle_id": manifest["bundle_id"],
        "python_research_tests": research, "browser_reference_tests": browser,
        "node_passed": node_pass, "node_failed": node_fail, "coverage_percent": coverage,
        "retained_source_rebuild_receipt_byte_identical": True,
        "source_rebuild_scope": "Initial research checkpoint; current bundled bytes still match",
        "ci_execution": gate, "ci_run_url": receipt.get("run_url"),
        "postgis_integration": "passed_in_ci" if gate == "passed" else "not_currently_verified",
        "container_and_compose": "passed_in_ci" if gate == "passed" else "not_currently_verified",
        "browser_postgis_tests": receipt.get("tests", {}).get("browser") if gate == "passed" else None,
        "visual_browser_qa": "screenshots_reviewed" if visual else "not_currently_verified",
        "remote_deployment": "not_attempted",
        "portfolio_release_verified": (gate == "passed" and visual and bool(browser)
                                       and browser["passed"] > 0 and browser["skipped"] == 0),
        "production_ready": False,
    }
    (reports / "validation.json").write_text(json.dumps(status, indent=2) + "\n")
    browser_text = f"{browser['passed']} passed, {browser['failed']} failed" if browser else "Not recorded"
    ci_text = f"[{gate}]({receipt['run_url']})" if receipt.get("run_url") else gate
    report = f"""# Verification evidence — {date}

Status: **{'verified portfolio research release' if status['portfolio_release_verified'] else 'research release; verification in progress'}**.

| Check | Executed evidence |
|---|---|
| Python research tests | {research['passed']} passed, {research['failed']} failed; integration suites are selected separately |
| JavaScript helpers | {node_pass} passed, {node_fail} failed; module syntax checked separately |
| Python line coverage | {coverage:.1f}% of instrumented statements; coverage is not a correctness claim |
| Real source bundle | Eight original receipts; current derived file hashes verified |
| Historical reconstruction receipt | Initial checkpoint rebuilt the three Parquet files byte for byte; current bundle matches that receipt; this does not claim a fresh original-data download |
| Chromium reference-backend flows | {browser_text}; see browser.xml |
| GitHub Actions | {ci_text}; receipt must match the current code fingerprint |
| PostGIS and full Compose application | {status['postgis_integration']}; database parity and browser-through-database checks are distinct |
| Rendered screenshot review | {status['visual_browser_qa']}; desktop, tablet, and phone widths; see browser_review.json |
| Live hosting | No remote application deployed |

The CI receipt records the tested commit and the three actual job conclusions.
Changing source code makes that receipt stale until a new matching run is saved.
Screenshot hashes and source fingerprints prevent an old visual review from
silently becoming evidence for a new implementation.

Core code fingerprint:

    {fingerprint}

Data bundle:

    {manifest['bundle_id']}

## Scope and limits

HMDA measures historical reported lending activity, not current bank exposures.
Thermal detections and assumed buffers do not identify burned properties or losses.
The model is an exploratory satellite-detection hindcast, with 24 positive test
labels and six target weeks. Its incremental Brier interval against the stronger
area/season baseline includes zero. Conditional sensitivity quantiles are not
confidence intervals or credit-loss estimates.

The initial source reconstruction receipt remains archived evidence. The monthly
public-data pipeline builds review candidates without changing the frozen case.
Chromium checks and rendered screenshot inspection do not certify accessibility,
production security, multi-user capacity, or a live deployment. Production hosting,
authentication, operational monitoring, backups, and load validation remain
deployment-specific work described in the runbook.
"""
    (reports / "validation.md").write_text(report)
    print(json.dumps(status, indent=2))


if __name__ == "__main__":
    main()
