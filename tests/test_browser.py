"""Exercise the real application and data in Chromium, including delayed responses.

Opt in with TERRARISK_BROWSER_TESTS=1. A supplied BASE_URL tests a running
Compose stack; otherwise the fixture starts the reference API on a free port.
"""

import csv
import importlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen

import pytest

from terrarisk.config import ROOT


pytestmark = [pytest.mark.browser, pytest.mark.skipif(
    os.environ.get("TERRARISK_BROWSER_TESTS") != "1",
    reason="Browser gate is opt-in: set TERRARISK_BROWSER_TESTS=1 and install the browser extra",
)]


@pytest.fixture(scope="module")
def live_url(tmp_path_factory):
    supplied = os.environ.get("TERRARISK_BROWSER_BASE_URL")
    if supplied:
        yield supplied.rstrip("/")
        return
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    log = tmp_path_factory.mktemp("api") / "server.log"
    with log.open("w") as output:
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "terrarisk.api:app",
            "--host", "127.0.0.1", "--port", str(port)], cwd=ROOT,
            stdout=output, stderr=subprocess.STDOUT)
        try:
            for _ in range(200):
                if server.poll() is not None:
                    pytest.fail("Application startup failed: " + log.read_text())
                try:
                    with urlopen(url + "/ready", timeout=1) as response:
                        assert response.status == 200
                    break
                except (URLError, TimeoutError):
                    time.sleep(.1)
            else:
                pytest.fail("Application did not become ready: " + log.read_text())
            yield url
        finally:
            server.terminate()
            server.wait(timeout=10)


@pytest.fixture(scope="module")
def browser():
    api = importlib.import_module("playwright.sync_api")
    options = {"headless": True}
    executable = os.environ.get("TERRARISK_BROWSER_EXECUTABLE")
    if executable:
        options["executable_path"] = executable
    launch_config = os.environ.get("TERRARISK_BROWSER_LAUNCH_CONFIG")
    if launch_config:
        options.update(json.loads(Path(launch_config).read_text()))
    with api.sync_playwright() as playwright:
        with playwright.chromium.launch(**options) as chromium:
            directory = os.environ.get("TERRARISK_BROWSER_OUTPUT_DIR")
            if directory:
                output = Path(directory)
                output.mkdir(parents=True, exist_ok=True)
                (output / "runtime.json").write_text(json.dumps({
                    "chromium_version": chromium.version,
                    "playwright_version": version("playwright"),
                }, indent=2) + "\n")
            yield chromium


@pytest.fixture
def expect():
    return importlib.import_module("playwright.sync_api").expect


@pytest.fixture
def page(browser, live_url, request, tmp_path, expect):
    context = browser.new_context(viewport={"width": 1440, "height": 1100},
                                  reduced_motion="reduce", accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(30000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(live_url)
    expect(page.locator("#data-status")).to_have_text("Verified public data", timeout=60000)
    ready = context.request.get(live_url + "/ready").json()
    expected_engine = os.environ.get("TERRARISK_BROWSER_EXPECT_ENGINE", "shapely_reference")
    assert ready["engine"] == expected_engine
    try:
        yield page
    finally:
        directory = Path(os.environ.get("TERRARISK_BROWSER_OUTPUT_DIR", tmp_path))
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(directory / f"{request.node.name}.png"), full_page=True)
        context.close()
    assert not errors, "Unhandled browser exceptions: " + repr(errors)


def change_replay(page, action, expect, status="Verified public data"):
    with page.expect_response(lambda response: urlparse(response.url).path == "/api/replay"):
        action()
    expect(page.locator("#data-status")).to_have_text(status, timeout=60000)


def hold_response(page, pattern):
    """Hold a real API response so tests can change inputs before it arrives."""
    held = []

    def intercept(route):
        held.append((route, route.fetch()))

    page.route(pattern, intercept)
    return held


def first_response(page, held):
    # Pump browser events until the intercepted request has completed on the server.
    for _ in range(1500):
        if held:
            return held[0]
        page.wait_for_timeout(20)
    raise AssertionError("Expected an intercepted API response")


def test_map_inspection_and_export_use_real_data(page, live_url, expect, tmp_path):
    replay = page.request.get(live_url + "/api/replay").json()
    expect(page.locator(".tract")).to_have_count(291)
    expect(page.locator("#kpi-detections")).to_have_text(f"{replay['summary']['detections']:,}")
    tract = page.locator(".tract").nth(1)
    tract.focus()
    tract.press("Enter")
    expect(tract).to_have_attribute("aria-pressed", "true")
    page.locator(".tract").first.click()
    expect(page.locator(".tract").first).to_have_attribute("aria-pressed", "true")
    page.get_by_label("Thermal detections", exact=True).uncheck()
    expect(page.locator("#map-observations")).to_be_hidden()
    page.get_by_label("Thermal detections", exact=True).check()
    original = page.locator("#map").get_attribute("viewBox")
    page.get_by_role("button", name="Zoom in", exact=True).click()
    assert page.locator("#map").get_attribute("viewBox") != original
    page.get_by_role("button", name="Reset map", exact=True).click()
    expect(page.locator("#map")).to_have_attribute("viewBox", original)
    with page.expect_download() as event:
        page.locator("#export").click()
    destination = tmp_path / event.value.suggested_filename
    event.value.save_as(destination)
    with destination.open() as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 291
    assert sum(float(row["originations"]) for row in rows) == 12228
    assert {row["bundle_id"] for row in rows} == {replay["bundle_id"]}
    assert all("not property exposure" in row["interpretation"] for row in rows)


def test_replay_controls_dates_and_play_pause(page, expect):
    for radius in ["375", "750", "1500"]:
        change_replay(page, lambda: page.locator("#radius").select_option(radius), expect)
        assert f"buffer_m={radius}" in page.locator("#export").get_attribute("href")
    for days in ["1", "7", "14", "30"]:
        change_replay(page, lambda: page.locator("#lookback").select_option(days), expect)
        assert f"lookback_days={days}" in page.locator("#export").get_attribute("href")
    change_replay(page, lambda: page.locator("#replay-date").fill("2020-08-03"), expect)
    expect(page.locator("#map-date")).to_have_text("03 AUG 2020")
    assert "future observations hidden" in page.locator("#timeline").text_content()
    change_replay(page, lambda: page.locator("#date-range").press("Home"), expect)
    expect(page.locator("#replay-date")).to_have_value("2020-08-01")
    change_replay(page, lambda: page.locator("#play").click(), expect)
    page.locator("#play").click()
    expect(page.locator("#play")).to_have_attribute("aria-pressed", "false")
    expect(page.locator("#replay-date")).to_have_value("2020-08-02")


def test_strict_rejection_clears_values_and_recovers(page, expect):
    change_replay(page, lambda: page.locator("#mode").select_option("strict"), expect,
                  status="Replay unavailable")
    expect(page.get_by_role("alert")).to_be_visible()
    for field in ["detections", "proxy", "tracts", "cohort"]:
        expect(page.locator("#kpi-" + field)).to_have_text("Unavailable")
    expect(page.locator("#map-observations circle")).to_have_count(0)
    assert page.locator("#export").get_attribute("href") is None
    change_replay(page, lambda: page.locator("#mode").select_option("reconstructed"), expect)
    expect(page.get_by_role("alert")).to_be_hidden()
    assert page.locator("#export").get_attribute("href")


def test_pending_replay_disables_export(page, expect):
    held = hold_response(page, "**/api/replay?**")
    page.locator("#radius").select_option("375")
    route, response = first_response(page, held)
    try:
        expect(page.locator("#export")).to_have_attribute("aria-disabled", "true")
        assert page.locator("#export").get_attribute("href") is None
    finally:
        route.fulfill(response=response)
    expect(page.locator("#data-status")).to_have_text("Verified public data")


def test_sensitivity_discards_results_when_assumptions_change(page, expect):
    page.locator('[data-view="sensitivity"]').click()
    held = hold_response(page, "**/api/sensitivity?**")
    page.locator("#run-sensitivity").click()
    route, response = first_response(page, held)
    page.locator("#stress").select_option("0.2")
    route.fulfill(response=response)
    page.wait_for_load_state("networkidle")
    expect(page.locator("#run-sensitivity")).to_be_enabled()
    expect(page.locator("#sensitivity-results table")).to_have_count(0)
    page.unroute("**/api/sensitivity?**")
    page.locator("#run-sensitivity").click()
    expect(page.locator("#sensitivity-results tbody tr")).to_have_count(3, timeout=60000)
    expect(page.locator("#sensitivity-results")).to_contain_text("20.0%")


def test_sensitivity_cannot_reappear_after_replay_is_rejected(page, expect):
    page.locator('[data-view="sensitivity"]').click()
    held = hold_response(page, "**/api/sensitivity?**")
    page.locator("#run-sensitivity").click()
    route, response = first_response(page, held)
    page.locator('[data-view="replay"]').click()
    change_replay(page, lambda: page.locator("#mode").select_option("strict"), expect,
                  status="Replay unavailable")
    route.fulfill(response=response)
    page.wait_for_load_state("networkidle")
    page.locator('[data-view="sensitivity"]').click()
    expect(page.locator("#sensitivity-results table")).to_have_count(0)
    expect(page.locator("#run-sensitivity")).to_be_disabled()
    expect(page.get_by_role("alert")).to_be_visible()


def test_sensitivity_failure_removes_prior_results(page, expect):
    page.locator('[data-view="sensitivity"]').click()
    page.locator("#run-sensitivity").click()
    expect(page.locator("#sensitivity-results tbody tr")).to_have_count(3, timeout=60000)
    page.route("**/api/sensitivity?**", lambda route: route.fulfill(
        status=503, json={"detail": "Sensitivity temporarily unavailable"}))
    page.locator("#run-sensitivity").click()
    expect(page.get_by_role("alert")).to_contain_text("Sensitivity temporarily unavailable")
    expect(page.locator("#sensitivity-results table")).to_have_count(0)


@pytest.mark.parametrize("width", [1440, 768, 390])
def test_all_sections_fit_and_keep_limitations_visible(page, width, expect):
    page.set_viewport_size({"width": width, "height": 1000})
    for view in ["replay", "sensitivity", "model", "sources"]:
        page.locator(f'[data-view="{view}"]').click()
        expect(page.locator("#view-" + view)).to_be_visible()
        assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
        if view == "replay":
            widths = page.locator(".control-bar input, .control-bar select").evaluate_all(
                "fields => fields.map(field => field.getBoundingClientRect().width)")
            assert all(value >= 100 for value in widths), "A replay control collapsed"
        directory = os.environ.get("TERRARISK_BROWSER_OUTPUT_DIR")
        if directory:
            page.screenshot(path=str(Path(directory) / f"{view}-{width}.png"), full_page=True)
    expect(page.locator("#source-results .source-table tbody tr")).to_have_count(8)
    page.locator('[data-view="model"]').click()
    expect(page.locator("#model-results")).to_contain_text("incremental value remains uncertain")
    assert page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")
