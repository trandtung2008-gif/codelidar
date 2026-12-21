"""Validate independent volume answers and explicitly characterize method limits."""
import numpy as np
import pytest

from hamlo.analysis.shaft_volume import calculate_shaft_volumes
from verification.probe_geometry_followup import cylinder, run_cases


@pytest.fixture(scope="module")
def cases():
    return run_cases()


@pytest.mark.parametrize("step", [.5, .25])
def test_tapered_volume_matches_known_trapezoid_error(cases, step):
    row = cases["volume"][f"taper_step_{step}"]
    assert row["coverage"] == 1.
    assert row["measured_m3"] == pytest.approx(row["predicted_trapezoid_m3"], abs=1e-10)


def test_taper_refinement_reduces_polygon_integration_error(cases):
    a,b = [cases["volume"][f"taper_step_{step}"] for step in (.5,.25)]
    assert (a["measured_m3"]-a["polygon_integral_m3"]) == pytest.approx(
        4*(b["measured_m3"]-b["polygon_integral_m3"]),abs=1e-10)


def test_nondivisible_height_preserves_requested_endpoints(cases):
    row = cases["volume"]["nondivisible_z"]
    assert row["levels"][0] == 0. and row["levels"][-1] == 1.1
    assert len(row["levels"]) == 4 and row["actual_step"] <= .5
    assert row["measured_m3"] == pytest.approx(row["expected_m3"],abs=1e-10)


def test_common_arc_intersection_and_file_permutation(cases):
    row = cases["volume"]["different_missing_arcs"]
    assert row["closed_missing"]
    assert row["coverage"] == pytest.approx(row["expected_coverage"])
    np.testing.assert_allclose(row["measured_m3"],row["expected_m3"],atol=1e-10)
    np.testing.assert_allclose(row["measured_m3"],row["reversed_m3"][::-1],atol=1e-10)


def test_height_gap_never_bridges_closed_volume(cases):
    row = cases["volume"]["height_gap"]
    assert 0 < row["coverage"] < 1
    lo,hi = row["closed_bounds"]
    assert hi <= .4 or lo >= .6
    assert 0 in row["interval_coverage"]


def test_no_common_z_means_missing_volume(cases):
    row = cases["volume"]["no_common_height"]
    assert row["coverage"] == 0 and row["common_missing"] and row["closed_missing"]


def test_volume_translation_invariance(cases):
    row = cases["volume"]["translated"]
    assert row["measured_m3"] == pytest.approx(row["expected_m3"],abs=1e-10)


@pytest.mark.parametrize("args", [
    (1.,0.,.5,(0.,0.),2.,.4), (0.,1.,0.,(0.,0.),2.,.4),
    (0.,1.,-.5,(0.,0.),2.,.4), (0.,1.,np.nan,(0.,0.),2.,.4),
    (0.,1.,.5,(0.,0.),2.,2.), (0.,1.,.5,(0.,0.),2.,0.),
    (0.,1.,.00001,(0.,0.),2.,.4), (0.,np.inf,.5,(0.,0.),2.,.4),
])
def test_invalid_volume_parameters_fail_before_computation(args):
    with pytest.raises(ValueError):
        calculate_shaft_volumes([cylinder()],*args)


def test_characterization_partial_coverage_is_not_acceptance(cases):
    rows=cases["section_characterization"]
    assert rows["full_ring"]["program_pass"] and rows["full_ring"]["occupied_bins_of_72"] == 72
    for name in ("dense_narrow_arc","half_ring","uneven_density"):
        assert rows[name]["status"] == "KNOWN_LIMITATION"
        assert rows[name]["program_pass"] and rows[name]["occupied_bins_of_72"] < 72
    assert rows["dense_narrow_arc"]["largest_gap_deg"] > 350


def test_characterization_wall_band_excludes_large_true_offsets(cases):
    for row in cases["wall_characterization"].values():
        assert row["obstacles_retained_as_wall"] == 0
        if abs(row["signed_radius_offset_mm"]) == 200:
            assert row["status"] == "KNOWN_LIMITATION" and row["retained_patch_points"] == 0
        else:
            assert row["retained_patch_points"] == row["patch_points"]
