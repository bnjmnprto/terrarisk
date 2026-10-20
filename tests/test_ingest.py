import json

import httpx
import pytest

from terrarisk.ingest import fetch_one, sha256


def fake_client(monkeypatch, handler):
    real_client = httpx.Client
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: real_client(transport=transport, **kwargs))


def spec():
    return {"id": "fixture_only", "filename": "fixture.csv", "url": "https://example.invalid/test", "format": "csv"}


def test_download_records_hash_and_immutable_version(monkeypatch, tmp_path):
    fake_client(monkeypatch, lambda request: httpx.Response(200, content=b"x,y\n1,2\n"))
    first = fetch_one(spec(), tmp_path)
    assert first["sha256"] == sha256(tmp_path / "fixture.csv")
    assert (tmp_path / "objects" / first["sha256"]).read_bytes() == b"x,y\n1,2\n"
    second = fetch_one(spec(), tmp_path, refresh=True)
    assert first["retrieved_at"] == second["retrieved_at"]


def test_refresh_preserves_old_bytes_and_receipt(monkeypatch, tmp_path):
    responses = iter([b"x,y\n1,2\n", b"x,y\n3,4\n"])
    fake_client(monkeypatch, lambda request: httpx.Response(200, content=next(responses)))
    first = fetch_one(spec(), tmp_path)
    second = fetch_one(spec(), tmp_path, refresh=True)
    assert first["sha256"] != second["sha256"]
    assert (tmp_path / "objects" / first["sha256"]).read_bytes() == b"x,y\n1,2\n"
    assert json.loads((tmp_path / "fixture.csv.receipt.json").read_text())["sha256"] == second["sha256"]


def test_unavailable_source_fails_without_fallback(monkeypatch, tmp_path):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(503)
    fake_client(monkeypatch, handler)
    monkeypatch.setattr("terrarisk.ingest.time.sleep", lambda seconds: None)
    with pytest.raises(httpx.HTTPStatusError):
        fetch_one(spec(), tmp_path)
    assert len(requests) == 3
    assert not (tmp_path / "fixture.csv").exists()


def test_html_error_page_is_not_accepted_as_csv(monkeypatch, tmp_path):
    fake_client(monkeypatch, lambda request: httpx.Response(200, content=b"<html>error,not,csv</html>"))
    with pytest.raises(ValueError, match="Unexpected"):
        fetch_one(spec(), tmp_path)
