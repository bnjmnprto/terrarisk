import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point, box

from terrarisk.spatial import AvailabilityError, Dataset, area_fractions, assign_tracts, observed_window
from terrarisk.uncertainty import allocation_sensitivity


def test_known_circle_area_and_overlap_union():
    tracts = [box(-2000, -2000, 2000, 2000)]
    one = area_fractions(tracts, [Point(0, 0)], 375)[0]
    # Independent analytic circle expectation, allowing polygon approximation error.
    assert one == pytest.approx(np.pi * 375**2 / 4000**2, rel=.002)
    assert area_fractions(tracts, [Point(0, 0), Point(0, 0)], 375)[0] == one


def test_empty_monotonic_and_bounded_geometry():
    t = [box(-400, -400, 400, 400), box(10000, 10000, 11000, 11000)]
    assert np.array_equal(area_fractions(t, [], 375), [0, 0])
    answers = [area_fractions(t, [Point(0, 0)], r) for r in (375, 750, 1500)]
    assert all((a >= 0).all() and (a <= 1).all() for a in answers)
    assert all((a <= b).all() for a, b in zip(answers, answers[1:]))
    assert answers[-1][0] == 1
    assert answers[-1][1] == 0


def test_boundary_point_assignment_is_deterministic():
    tracts = gpd.GeoDataFrame({"geoid": ["b", "a"]}, geometry=[box(0, 0, 1, 1), box(-1, 0, 0, 1)], crs=3310)
    fires = gpd.GeoDataFrame({"detection_id": ["shared", "outside"]}, geometry=[Point(0, .5), Point(5, 5)], crs=3310)
    chosen = assign_tracts(fires, tracts)
    assert chosen.iloc[0] == "a"
    assert pd.isna(chosen.iloc[1])


def test_replay_excludes_future_and_left_boundary():
    times = pd.to_datetime(["2020-08-01T00:00Z", "2020-08-07T00:00Z", "2020-08-08T00:00Z", "2020-08-08T00:01Z"])
    assert len(observed_window(pd.DataFrame({"observed_at": times}), "2020-08-08T00:00Z", 7)) == 2
    with pytest.raises(ValueError, match="timezone"):
        observed_window(pd.DataFrame({"observed_at": times}), "2020-08-08", 7)


def test_strict_mode_fails_closed():
    d = Dataset({"strict_available_at": "2026-10-20T00:00Z"}, None, None, None)
    with pytest.raises(AvailabilityError):
        d.ensure_available("2020-08-22T00:00Z", "strict")
    d.ensure_available("2020-08-22T00:00Z", "reconstructed")


def test_conditional_sensitivity_is_reproducible_and_not_loss_forecast():
    rows = pd.DataFrame({"overlap_fraction": [.3, 0], "originations": [10, 5],
                         "amount_lower": [1950000, 975000], "amount_upper": [2050000, 1025000]})
    a = allocation_sensitivity(rows)
    assert a == allocation_sensitivity(rows)
    assert a["kind"] == "conditional_assumption_sensitivity"
    low, middle, high = a["allocated_lending_p05_p50_p95"]
    assert 0 < low < middle < high < 2050000
    assert a["illustrative_stress_amount_p05_p50_p95"][1] == pytest.approx(middle * .1)
    rows["overlap_fraction"] = 0
    assert allocation_sensitivity(rows)["allocated_lending_p05_p50_p95"] == [0, 0, 0]


@pytest.mark.parametrize("kwargs", [{"days": 0}, {"days": 31}])
def test_invalid_window(kwargs):
    with pytest.raises(ValueError):
        observed_window(pd.DataFrame(), "2020-08-22T00:00Z", **kwargs)
