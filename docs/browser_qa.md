# Browser verification

The browser suite uses the actual FastAPI application, frozen public-data bundle,
GeoJSON, model report, and CSV download. Local tests start a reference-backend
server; CI points the same tests at the full PostGIS-backed Compose application.
The current results and source fingerprint are in [validation.md](../reports/validation.md).

## Run the gate

```bash
uv sync --frozen --extra dev --extra browser
uv run --frozen playwright install --with-deps --only-shell chromium
TERRARISK_BROWSER_TESTS=1 uv run --frozen --extra dev --extra browser \
  pytest tests/test_browser.py -v --junitxml=reports/browser.xml
```

The browser extra is development-only. It is not installed in the serving image.
The fixture selects an available loopback port and starts/stops its server.
For a running Compose stack, set `TERRARISK_BROWSER_BASE_URL=http://127.0.0.1:8000`
and `TERRARISK_BROWSER_EXPECT_ENGINE=postgis`. To use an already installed compatible
Chromium executable, set `TERRARISK_BROWSER_EXECUTABLE` to its path. The optional
`TERRARISK_BROWSER_LAUNCH_CONFIG` accepts a local JSON object of Playwright launch
options for constrained test environments; CI uses the standard Playwright runtime.

Set `TERRARISK_BROWSER_OUTPUT_DIR` to retain screenshots and browser-version metadata.
The CI artifact `application-browser-checks` includes those files and JUnit results.

## Covered behavior

| Flow | Checks |
|---|---|
| Map and tract inspector | 291 real polygons, API/KPI agreement, pointer and keyboard selection, observation toggle, zoom/reset |
| Replay | Every supported radius/window, date picker, slider, play/pause, hidden future observations |
| Strict mode | A 409 clears old values, observations, and export; reconstruction recovers |
| CSV | Actual browser download, 291 tracts, 12,228 matched originations, bundle identity, interpretation fields |
| Pending replay | Export cannot return the prior selection while recalculation is pending |
| Uncertainty | Changed assumptions invalidate a pending result; a rejected replay prevents old scenarios from reappearing; a failed request removes previous results |
| Responsive views | Replay, uncertainty, model, and source ledger at 1440, 768, and 390 pixels; no document overflow or collapsed replay inputs |
| Runtime | Unhandled JavaScript exceptions fail the test; reduced-motion preference is enabled |

The race tests delay real server responses. One failure-path test injects an HTTP
503 solely inside the test browser. Production data and displayed scientific
results are never replaced with synthetic successes.

## Issues found and corrected

Export could retain an old query during a new replay request. It now loses its
download URL until a valid current result arrives. Sensitivity responses could be
rendered after assumptions changed and labeled with the new inputs. A generation
counter now rejects superseded responses; result labels use captured request and
response metadata. A failed simulation also clears its prior result.

Rendered phone screenshots revealed that a desktop flex shorthand collapsed the
date control. The layout now changes only its growth factor, preserving the mobile
column basis. The responsive test checks field widths as well as page overflow.
Small external-link icons use inline SVG so their appearance does not depend on
an installed symbol font.

## Visual review and limits

Rendered screenshots are inspected separately from automated assertions. The
review receipt records the source fingerprint and hashes of the retained previews.
See the [desktop replay](images/replay-desktop.png), [phone replay](images/replay-mobile.png),
and [model evaluation](images/model-evaluation.png).

This is Chromium functional and rendered-layout verification. It is not a screen
reader audit, an accessibility certification, an actual-device Safari test, a
human usability study, or a multi-user performance test. Those claims are not
made by a passing CI run.
