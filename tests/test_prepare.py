import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import box

from terrarisk.prepare import ContractError, prepare_firms


def fires_fixture(tmp_path, **changes):
    row = dict(latitude=38.5, longitude=-121.5, acq_date="2019-02-01", acq_time="0500",
               satellite="N", instrument="VIIRS", confidence="n", frp=10, type=0)
    row.update(changes)
    path = tmp_path / "fixture.csv"
    pd.DataFrame([row]).to_csv(path, index=False)
    return path


def context():
    tracts = gpd.GeoDataFrame({"geoid": ["06055200100"]}, geometry=[box(-122, 38, -121, 39)], crs=4326)
    return {"id": "fixture_only", "observation_year": 2019, "retrieved_at": "2026-10-20T00:00Z"}, tracts


def test_acquisition_time_and_deduplication(tmp_path):
    path = fires_fixture(tmp_path)
    frame = pd.read_csv(path, dtype={"acq_time": str})
    pd.concat([frame, frame]).to_csv(path, index=False)
    fires, quality = prepare_firms(path, *context())
    assert len(fires) == 1
    assert fires.observed_at.iloc[0] == pd.Timestamp("2019-02-01T05:00Z")
    assert quality["duplicate_observations_removed"] == 1


def test_conflicting_duplicate_acquisition_is_rejected(tmp_path):
    path = fires_fixture(tmp_path)
    frame = pd.read_csv(path, dtype={"acq_time": str})
    other = frame.copy()
    other["frp"] = 999
    pd.concat([frame, other]).to_csv(path, index=False)
    with pytest.raises(ContractError, match="Conflicting"):
        prepare_firms(path, *context())


@pytest.mark.parametrize("change", [{"acq_date": "2020-02-01"}, {"frp": -1},
    {"instrument": "MODIS"}, {"confidence": "l"}, {"type": 2}])
def test_bad_observations_never_enter_bundle(tmp_path, change):
    path = fires_fixture(tmp_path, **change)
    with pytest.raises(ContractError):
        prepare_firms(path, *context())
