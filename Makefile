.PHONY: setup verify test test-browser serve pipeline model benchmark db-load
setup:
	uv sync --frozen --extra dev
verify:
	uv run --frozen terrarisk verify
test:
	uv run --frozen --extra dev pytest -m 'not postgis and not browser' --cov=terrarisk --cov-report=term-missing
	node --test tests/web.test.mjs
	node --check web/app.js
	node --check web/core.js
test-browser:
	uv sync --frozen --extra dev --extra browser
	uv run --frozen playwright install --only-shell chromium
	TERRARISK_BROWSER_TESTS=1 uv run --frozen --extra dev --extra browser pytest tests/test_browser.py -m browser -v
serve:
	uv run --frozen uvicorn terrarisk.api:app --host 127.0.0.1 --port 8000
pipeline:
	uv run --frozen terrarisk pipeline
model:
	uv run --frozen terrarisk evaluate
benchmark:
	uv run --frozen terrarisk benchmark
db-load:
	uv run --frozen terrarisk db-load
