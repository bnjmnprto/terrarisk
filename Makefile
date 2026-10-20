.PHONY: setup verify test serve pipeline model benchmark db-load
setup:
	uv sync --frozen --extra dev
verify:
	uv run --frozen terrarisk verify
test:
	uv run --frozen --extra dev pytest --cov=terrarisk --cov-report=term-missing
	node --test tests/web.test.mjs
	node --check web/app.js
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
