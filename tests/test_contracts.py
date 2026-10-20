"""Small invented rows here are fixtures only; production has no synthetic fallback."""

import json

import pandas as pd
import pytest

from terrarisk.ingest import fetch_one, sha256
from terrarisk.prepare import ContractError, normalize_geoid, prepare_hmda, verify_bundle


def loan(**changes):
    row = dict(activity_year="2019", lei="TEST_ONLY", county_code="06055",
               census_tract="06055200100", action_taken="1", loan_purpose="1", lien_status="1",
               occupancy_type="1", construction_method="1", total_units="1", reverse_mortgage="2",
               **{"open-end_line_of_credit": "2", "business_or_commercial_purpose": "2"},
               loan_amount="205000")
    row.update(changes)
    return row


@pytest.mark.parametrize("value,expected", [("6055200100.0", "06055200100"),
                                         ("06055200100", "06055200100"),
                                         ("NA", None), ("06055200100.4", None), ("1e10", None)])
def test_geoid(value, expected):
    assert normalize_geoid(value) == expected


def test_cohort_accounting_and_no_public_row_deduplication():
    frame = pd.DataFrame([loan(), loan(), loan(loan_purpose="31"), loan(census_tract="NA")])
    result, audit = prepare_hmda(frame, {"06055200100"}, "06055")
    assert result.originations.sum() == 2
    assert result.reported_amount.sum() == 410000
    assert result.amount_lower.sum() == 400000
    assert result.amount_upper.sum() == 420000
    assert audit["source_rows"] == audit["excluded_outside_cohort"] + audit["cohort_rows"]
    assert audit["retained_originations"] + audit["unmatched_tract_rows"] == audit["cohort_rows"]


@pytest.mark.parametrize("field,value", [("occupancy_type", "2"), ("reverse_mortgage", "1"),
    ("total_units", "5-24"), ("construction_method", "2"), ("lien_status", "2"),
    ("open-end_line_of_credit", "1"), ("business_or_commercial_purpose", "1")])
def test_cohort_exclusions(field, value):
    result, audit = prepare_hmda(pd.DataFrame([loan(), loan(**{field: value})]), {"06055200100"}, "06055")
    assert result.originations.sum() == 1
    assert audit["excluded_outside_cohort"] == 1


@pytest.mark.parametrize("changes", [{"activity_year": "2020"}, {"county_code": "06097"}])
def test_source_scope_mismatch_fails(changes):
    with pytest.raises(ContractError):
        prepare_hmda(pd.DataFrame([loan(**changes)]), {"06055200100"}, "06055")


def test_missing_column_fails():
    with pytest.raises(ContractError, match="Missing"):
        prepare_hmda(pd.DataFrame([loan()]).drop(columns="loan_amount"), set(), "06055")


def test_invalid_amount_is_audited():
    result, audit = prepare_hmda(pd.DataFrame([loan(), loan(loan_amount="Exempt")]), {"06055200100"}, "06055")
    assert audit["invalid_amount_rows"] == 1
    assert result.originations.sum() == 1


def test_tract_in_another_case_county_does_not_silently_match():
    result, audit = prepare_hmda(pd.DataFrame([loan(), loan(census_tract="06097200100")]),
                                {"06055200100", "06097200100"}, "06055")
    assert result.originations.sum() == 1
    assert audit["unmatched_tract_rows"] == 1


def test_cached_download_hash_must_match(tmp_path):
    target = tmp_path / "fixture.csv"
    target.write_text("x,y\n1,2\n")
    spec = {"filename": "fixture.csv", "url": "https://example.invalid/fixture", "format": "csv"}
    receipt = {**spec, "sha256": sha256(target)}
    target.with_suffix(".csv.receipt.json").write_text(json.dumps(receipt))
    assert fetch_one(spec, tmp_path) == receipt
    target.write_text("corrupt")
    with pytest.raises(ValueError, match="changed"):
        fetch_one(spec, tmp_path)


def test_bundle_rejects_modified_bytes(tmp_path):
    (tmp_path / "fixture.parquet").write_bytes(b"not a real parquet; hash fixture only")
    (tmp_path / "manifest.json").write_text(json.dumps({"data_mode": "real_public_data", "tract_vintage": 2010,
        "files": {"fixture.parquet": {"sha256": "wrong"}}, "bundle_id": "wrong"}))
    with pytest.raises(ContractError, match="hash mismatch"):
        verify_bundle(tmp_path)
