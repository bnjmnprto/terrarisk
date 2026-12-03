"""A successful historical CI run must not certify changed or incompletely tested code."""

from copy import deepcopy
import runpy

import pytest

from terrarisk.config import ROOT


gate = runpy.run_path(ROOT / "scripts" / "write_validation_report.py")["ci_gate"]


@pytest.fixture
def successful_receipt():
    return {"code_fingerprint": "tested-source", "bundle_id": "tested-bundle", "conclusion": "success",
        "jobs": [{"name": name, "conclusion": "success"}
                 for name in ["research", "postgis", "container"]],
        "tests": {name: {"passed": 1, "failed": 0, "skipped": 0}
                  for name in ["research", "postgis", "browser"]}}


def test_ci_receipt_requires_the_same_source(successful_receipt):
    assert gate(successful_receipt, "tested-source") == "passed"
    assert gate(successful_receipt, "changed-source") == "stale_source"
    assert gate(successful_receipt, "tested-source", "changed-bundle") == "stale_data"
    assert gate({}, "tested-source") == "not_recorded"


@pytest.mark.parametrize("problem", ["missing_job", "failed_job", "skipped_tests", "empty_tests"])
def test_incomplete_execution_cannot_pass(successful_receipt, problem):
    receipt = deepcopy(successful_receipt)
    if problem == "missing_job":
        receipt["jobs"].pop()
    elif problem == "failed_job":
        receipt["jobs"][0]["conclusion"] = "failure"
    elif problem == "skipped_tests":
        receipt["tests"]["browser"]["skipped"] = 1
    else:
        receipt["tests"]["postgis"]["passed"] = 0
    assert gate(receipt, "tested-source") == "not_passed"
