"""The first release deliberately fixes its scientific scope."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COUNTIES = {"06033": "Lake", "06055": "Napa", "06095": "Solano", "06097": "Sonoma", "06113": "Yolo"}
METRIC_CRS = 3310  # California Albers; metres, equal-area intersections.
TRACT_VINTAGE = 2010
LENDING_YEAR = 2019
CASE_START = "2020-08-01"
CASE_END = "2020-09-15"
BUFFERS_M = (375, 750, 1500)
DISCLAIMER = (
    "Reported 2019 mortgage originations are historical lending activity, not current bank "
    "holdings, outstanding balances, property locations, or realized losses. Satellite thermal "
    "anomalies and proximity buffers are not verified wildfire perimeters."
)


def snapshot_dir() -> Path:
    """Resolve at call time so deployments can use a read-only mounted bundle."""
    import os

    return Path(os.environ.get("TERRARISK_DATA_DIR", ROOT / "data" / "snapshots"))
