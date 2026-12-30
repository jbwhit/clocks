import math
import re
import warnings
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, off_palette, one
from _population_fixtures import MANIFEST, encode, release_document, stratum_passes
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D

from clocks import _reach_figure
from clocks._population_study import (
    CaseRecord,
    PopulationStudy,
    load_population_study,
    read_population_study,
    score,
    stratum_summary,
)
from clocks._reach_figure import (
    REACH_SIZE,
    BandErrors,
    angle_and_distance_error,
    band_errors,
    band_passes_sentence,
    case_errors,
    direction_sentence,
    distance_sentence,
    population_mass_sentence,
    reach_figure,
    reach_verdict_sentence,
    saturation_sentence,
)
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES, load_manifest
from clocks._scenarios import ECHO_R_HEAD, build_head_lattice
from clocks._style import THEMES, style
from clocks.types import ClockArray

ASSETS = Path(__file__).resolve().parents[1] / "assets"


@pytest.fixture(scope="module")
def manifest() -> Mapping[str, object]:
    return load_manifest(ASSETS / "echolocation_population_manifest.json")


@pytest.fixture(scope="module")
def release(manifest: Mapping[str, object]) -> PopulationStudy:
    return read_population_study(
        ASSETS / "echolocation_population_study.json", manifest
    )


def _study_with_mean(index: int, mean: list[float]) -> PopulationStudy:
    document = release_document()
    truth = MANIFEST["cases"][index]
    position, mass, passed = score(
        mean, truth["position"], truth["mass"], document["acceptance"]
    )
    document["cases"][index].update(
        mean=mean,
        position_error=position,
        mass_error=mass,
        passed=passed,
        scenario_passed=passed,
    )
    return load_population_study(encode(document), MANIFEST)


def test_case_errors_by_hand(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    errors = case_errors(release)
    for values in (errors.range_r, errors.direction_deg, errors.distance_error):
        assert values.shape == (384,)
        assert values.dtype == np.float64
    assert errors.stratum.dtype == np.int64
    np.testing.assert_array_equal(errors.range_r, [c.range_r for c in release.cases])
    np.testing.assert_array_equal(
        errors.stratum, [c.stratum_index for c in release.cases]
    )

    for i in (0, 100, 383):
        truth = np.array(manifest["cases"][i]["position"])
        estimate = np.array(release.cases[i].mean[:3])
        true_norm, est_norm = np.linalg.norm(truth), np.linalg.norm(estimate)
        cosine = np.dot(truth, estimate) / (true_norm * est_norm)
        expected_angle = np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))
        expected_distance = (est_norm - true_norm) / true_norm
        assert errors.direction_deg[i] == pytest.approx(expected_angle, abs=1e-9)
        np.testing.assert_allclose(
            errors.distance_error[i], expected_distance, rtol=1e-12, atol=0
        )


def test_angle_is_stable_when_parallel() -> None:
    theta = 1e-9
    truth = np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    estimate = np.array([[1.0, 0.0, 0.0], [math.cos(theta), math.sin(theta), 0.0]])
    angles, distances = angle_and_distance_error(truth, estimate)
    assert angles[0] == 0.0
    np.testing.assert_allclose(angles[1], math.degrees(theta), rtol=1e-6, atol=0)
    assert np.all(np.isfinite(angles))
    assert np.all(np.isfinite(distances))


@pytest.mark.parametrize("which", ["truth", "estimate"])
def test_angle_helper_names_the_zero_row(which: str) -> None:
    truth = np.ones((3, 3))
    estimate = truth.copy()
    vectors = truth if which == "truth" else estimate
    vectors[1] = 0.0
    with pytest.raises(ValueError, match=r"\brow 1\b"):
        angle_and_distance_error(truth, estimate)


def test_a_zero_estimate_raises() -> None:
    mass = MANIFEST["cases"][7]["mass"]
    study = _study_with_mean(7, [0.0, 0.0, 0.0, mass + 0.01])
    with pytest.raises(ValueError, match=study.cases[7].case_id):
        case_errors(study)


def test_no_release_case_has_a_zero_estimate(release: PopulationStudy) -> None:
    estimates = [c.mean[:3] for c in release.cases]
    assert np.linalg.norm(estimates, axis=1).min() > 3


def test_band_errors(release: PopulationStudy) -> None:
    errors = case_errors(release)
    bands = band_errors(release)
    assert len(bands) == 6
    for i, (band, summary) in enumerate(
        zip(bands, stratum_summary(release), strict=True)
    ):
        assert (band.lower, band.upper, band.n, band.successes) == (
            summary.lower,
            summary.upper,
            summary.n,
            summary.successes,
        )
        members = errors.stratum == i
        for actual, values in (
            (band.direction, errors.direction_deg),
            (band.distance, errors.distance_error),
        ):
            np.testing.assert_allclose(
                actual, np.percentile(values[members], [25, 50, 75]), rtol=1e-12, atol=0
            )


def test_band_errors_carry_the_wilson_interval(release: PopulationStudy) -> None:
    bands = band_errors(release)
    assert BandErrors._fields[-2:] == ("wilson_lower", "wilson_upper")
    for band, summary in zip(bands, stratum_summary(release), strict=True):
        assert (band.wilson_lower, band.wilson_upper) == (
            summary.wilson_lower,
            summary.wilson_upper,
        )
    assert (bands[2].wilson_lower, bands[2].wilson_upper) == pytest.approx(
        (0.395816, 0.633664), abs=1e-6
    )


def test_band_passes_sentence(release: PopulationStudy) -> None:
    bands = band_errors(release)
    *first, last = counts = [b.successes for b in bands]
    listing = ", ".join(map(str, first)) + f" and {last}"
    acceptance = release.header["acceptance"]
    p, m = acceptance["position_error_max"], acceptance["mass_error_max"]
    actual = band_passes_sentence(release)
    assert actual == (
        f"Nearest band first, {listing} of the {bands[0].n} cases in each band "
        f"passed, where passing means a straight-line position error of at most {p:g} "
        f"in model units (one clock spacing, about {p / ECHO_R_HEAD:.2f} head "
        f"circumradii) and a mass error of at most {m:g}."
    )
    assert counts == [64, 58, 33, 17, 2, 0]
    assert {b.n for b in bands} == {64}
    assert (
        "at most 1 in model units (one clock spacing, about 0.58 head circumradii)"
        in actual
    )
    assert actual.endswith("and a mass error of at most 0.04.")


def test_direction_sentence(release: PopulationStudy) -> None:
    bands = [b.direction for b in band_errors(release)]
    clauses = [f"{mid:.1f}° ({lo:.1f}–{hi:.1f}°)" for lo, mid, hi in bands]
    actual = direction_sentence(release)
    assert actual == (
        "Median angle between the estimated and true directions, nearest band first, "
        "with the middle half of cases in brackets: " + "; ".join(clauses) + "."
    )
    body = actual.partition(": ")[2].removesuffix(".").split("; ")
    assert len(body) == 6
    assert [clause.split()[0] for clause in body] == [
        "0.5°",
        "0.9°",
        "1.5°",
        "2.3°",
        "4.3°",
        "6.7°",
    ]
    assert body[-1] == "6.7° (4.7–11.7°)"


def test_distance_sentence(release: PopulationStudy) -> None:
    assert distance_sentence(release) == (
        "Median signed distance error, as a share of the true distance "
        "(positive means too far), nearest band first, with the middle half "
        "in brackets: +1% (−1 to +3%); +2% (−2 to +6%); +16% (+3 to +50%); "
        "+23% (+11 to +64%); +44% (+27 to +64%); +28% (+16 to +39%)."
    )
    assert direction_sentence(release) == (
        "Median angle between the estimated and true directions, nearest band "
        "first, with the middle half of cases in brackets: 0.5° (0.4–0.9°); "
        "0.9° (0.5–1.6°); 1.5° (0.9–2.5°); 2.3° (1.5–3.8°); 4.3° (2.5–6.7°); "
        "6.7° (4.7–11.7°)."
    )


@pytest.mark.parametrize(
    ("fraction", "expected"),
    [
        (0.0053, "+1"),
        (-0.0172, "−2"),
        (-0.004, "0"),
        (0.004, "0"),
        (0.4388, "+44"),
    ],
)
def test_signed_percent(fraction: float, expected: str) -> None:
    assert _reach_figure._signed_percent(fraction) == expected


def _synthetic_population(
    radii: dict[int, list[tuple[float, float]]],
) -> PopulationStudy:
    cases: list[CaseRecord] = []
    case_index = 0
    for stratum, pairs in radii.items():
        for within, (true_r, est_r) in enumerate(pairs):
            cases.append(
                CaseRecord(
                    case_id=f"synthetic-s0{stratum}-c{within:03d}",
                    case_index=case_index,
                    stratum_index=stratum,
                    range_r=true_r,
                    mass=0.05,
                    truth_position=(true_r * ECHO_R_HEAD, 0.0, 0.0),
                    mean=(est_r * ECHO_R_HEAD, 0.0, 0.0, 0.05),
                    position_error=abs(est_r - true_r) * ECHO_R_HEAD,
                    mass_error=0.0,
                    passed=False,
                    scenario_passed=False,
                )
            )
            case_index += 1
    return PopulationStudy(header={}, cases=tuple(cases))


_BASE_B4 = [(5.2, 7.6), (5.5, 8.0), (5.9, 8.2), (6.2, 8.8)]
_BASE_B5 = [(6.5, 8.8), (6.9, 9.2), (7.3, 9.2), (7.7, 8.8)]


def test_saturation_sentence(release: PopulationStudy) -> None:
    assert saturation_sentence(release) == (
        "A smaller percentage error in the farthest band need not mean better "
        "range sensing. In the two farthest bands, the filter placed the mass "
        "too far out in 126 of 128 cases. Its median estimates were 8.12 and "
        "8.95 head circumradii. Even a fixed guess of 8.95 head circumradii "
        "for every case in both bands would also show a drop: its median "
        "error falls from +57% in the second-farthest band to +26% in the "
        "farthest. The median true distance in the farthest band is closer to "
        "that guess."
    )


@pytest.mark.parametrize(
    ("b4", "b5", "patch_target", "match"),
    [
        pytest.param(
            [(5.2, 5.2), (5.5, 5.5), (5.9, 10.5), (6.2, 11.5)],
            _BASE_B5,
            None,
            "Band 4 did not overestimate",
            id="over_b4",
        ),
        pytest.param(
            _BASE_B4,
            [(6.5, 11.0), (6.9, 6.9), (7.3, 7.3), (7.7, 11.0)],
            None,
            "Band 5 did not overestimate",
            id="over_b5",
        ),
        pytest.param(
            [(5.2, 5.8), (5.5, 6.2), (5.9, 6.6), (6.2, 7.0)],
            _BASE_B5,
            None,
            "median signed distance error",
            id="med_err",
        ),
        pytest.param(
            [(5.2, 9.1), (5.5, 9.2), (5.9, 9.3), (6.2, 9.4)],
            _BASE_B5,
            None,
            "median estimated radius",
            id="med_est",
        ),
        pytest.param(
            [(2.0, 5.5), (2.0, 5.5), (12.4, 12.5), (12.4, 12.5)],
            [(6.5, 9.2), (6.9, 9.6), (7.3, 9.6), (7.7, 9.2)],
            None,
            "Band 5 median true radius does not exceed Band 4",
            id="med_true_order",
        ),
        pytest.param(
            [(4.0, 6.5), (4.5, 7.0), (5.0, 7.5), (5.5, 8.0)],
            [(2.0, 8.7), (6.0, 8.9), (12.0, 12.5), (13.0, 8.7)],
            None,
            "Band 5 median true radius is not below r_far",
            id="med_true_vs_rfar",
        ),
        pytest.param(
            [(6.8, 8.9), (6.85, 8.95), (6.95, 9.05), (7.0, 9.1)],
            [(3.0, 10.5), (4.0, 4.1), (10.0, 10.2), (11.0, 9.2)],
            None,
            "constant-distance error",
            id="const_err",
        ),
        pytest.param(
            _BASE_B4,
            [(t, 1.28 * t) for t in (6.5, 6.9, 7.3, 7.7)],
            None,
            "track true distance too closely",
            id="high_correlation",
        ),
        pytest.param(
            _BASE_B4,
            [(7.1, 8.8), (7.1, 9.0), (7.1, 9.2), (7.1, 9.4)],
            None,
            "Band 5 true radii have zero variance",
            id="degenerate_truth",
        ),
        pytest.param(
            _BASE_B4,
            _BASE_B5,
            "pearsonr",
            "correlation is not finite",
            id="nan_correlation",
        ),
    ],
)
def test_saturation_sentence_guards(
    b4: list[tuple[float, float]],
    b5: list[tuple[float, float]],
    patch_target: str | None,
    match: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Verify the synthetic baseline itself satisfies every guard.
    assert "head circumradii" in saturation_sentence(
        _synthetic_population({4: _BASE_B4, 5: _BASE_B5})
    )
    if patch_target is not None:
        monkeypatch.setattr(
            _reach_figure,
            patch_target,
            lambda *_: SimpleNamespace(statistic=float("nan")),
        )
    study = _synthetic_population({4: b4, 5: b5})
    with pytest.raises(ValueError, match=match):
        saturation_sentence(study)


@pytest.mark.parametrize(
    ("b5", "patch_target", "match"),
    [
        pytest.param(
            [
                (6.4, 9.2),
                (6.5, 9.1),
                (6.6, 9.0),
                (6.7, 8.9),
                (6.8, 8.8),
                (6.9, 8.7),
                (7.9, 13.0),
            ],
            None,
            "track true distance too closely",
            id="pearson_only_high",
        ),
        pytest.param(
            [(6.4 + 0.1 * i, 8.8 + 0.05 * i) for i in range(11)] + [(7.9, 8.2)],
            None,
            "track true distance too closely",
            id="spearman_only_high",
        ),
        pytest.param(
            [(6.5, 9.4), (6.9, 9.2), (7.3, 8.8), (7.7, 8.6)],
            None,
            "track true distance too closely",
            id="negative_high_correlation",
        ),
        pytest.param(
            _BASE_B5,
            "spearmanr",
            "correlation is not finite",
            id="nan_spearman",
        ),
    ],
)
def test_saturation_sentence_checks_both_correlations_and_signs(
    b5: list[tuple[float, float]],
    patch_target: str | None,
    match: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if patch_target is not None:
        monkeypatch.setattr(
            _reach_figure,
            patch_target,
            lambda *_: SimpleNamespace(statistic=float("nan")),
        )
    study = _synthetic_population({4: _BASE_B4, 5: b5})
    with pytest.raises(ValueError, match=match):
        saturation_sentence(study)


def test_saturation_sentence_takes_a_constant_far_estimate_as_uncorrelated(
    release: PopulationStudy,
) -> None:
    constant_pos = (8.9481 * ECHO_R_HEAD, 0.0, 0.0)
    cases = tuple(
        replace(case, mean=(*constant_pos, case.mean[3]))
        if case.stratum_index == 5
        else case
        for case in release.cases
    )
    study = replace(release, cases=cases)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sentence = saturation_sentence(study)
    assert caught == []
    assert "8.95" in sentence


def test_reach_verdict_sentence(release: PopulationStudy) -> None:
    assert reach_verdict_sentence(release) == (
        "In this sample, the farthest band where most cases passed was 3.17 to "
        "4.00 head circumradii: 33 of 64 passed (52%; 95% Wilson interval 40% to "
        "63%), leaving it open whether the true rate beats half. The largest "
        "median direction error was 6.7°."
    )


def test_reach_verdict_omits_the_open_clause_when_the_interval_clears_half() -> None:
    study = load_population_study(
        encode(release_document(stratum_passes((64, 45, 0, 0, 0, 0)))), MANIFEST
    )
    assert band_errors(study)[1].wilson_lower > 0.5
    actual = reach_verdict_sentence(study)
    assert "45 of 64 passed (" in actual
    assert "). The largest median direction error was " in actual
    assert "leaving it open" not in actual


def test_population_mass_sentence(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    assert population_mass_sentence(release, manifest) == (
        "In the population study, guessing 0.05 — halfway between its mass "
        "bounds of 0.02 and 0.08 — passes every case on mass, though the filter "
        "is never given those bounds. The same guess as in the range study, "
        "0.0775, passes 212 of 384 cases on mass, against 278 for the filter, "
        "and every case the filter passed on position also passed on mass."
    )


def test_population_mass_sentence_refuses_a_prior_baseline_that_beats_the_filter(
    release: PopulationStudy,
    manifest: Mapping[str, object],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_reach_figure, "ECHO_MASS_RANGE", (0.02, 0.08))
    with pytest.raises(ValueError, match=r"384.*278"):
        population_mass_sentence(release, manifest)


def test_verdict_needs_a_strict_majority() -> None:
    def study_with_counts(counts: tuple[int, ...]) -> PopulationStudy:
        return load_population_study(
            encode(release_document(stratum_passes(counts))), MANIFEST
        )

    study = study_with_counts((64, 32, 0, 0, 0, 0))
    first = stratum_summary(study)[0]
    assert (
        f"was {first.lower:.2f} to {first.upper:.2f} head circumradii: "
        "64 of 64 passed ("
    ) in reach_verdict_sentence(study)
    with pytest.raises(
        ValueError,
        match=(
            "no range band has a majority of cases passing: 32 of 64, 32 of 64, "
            "0 of 64, 0 of 64, 0 of 64, 0 of 64 passed"
        ),
    ):
        reach_verdict_sentence(study_with_counts((32, 32, 0, 0, 0, 0)))


def test_population_mass_sentence_raises_when_false(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    population = manifest["population"]
    wide = {
        **manifest,
        "population": {
            **population,
            "mass": {**population["mass"], "bounds": (0.02, 0.12)},
        },
    }
    guess = (0.02 + 0.12) / 2
    with pytest.raises(
        ValueError,
        match=re.escape(
            f"the midpoint mass guess {guess!r} fails at a population bound: it is "
            "more than the mass tolerance 0.04 from one of 0.02 and 0.12"
        ),
    ):
        population_mass_sentence(release, wide)


def test_population_mass_sentence_refuses_a_case_outside_midpoint_tolerance(
    release: PopulationStudy, manifest: Mapping[str, object]
) -> None:
    """Bounds alone cannot catch a case whose true mass lies outside
    midpoint ± tolerance; the per-case check must refuse it."""
    cases = list(release.cases)
    bad = replace(cases[7], mass=0.095, mass_error=0.0)
    cases[7] = bad
    study = replace(release, cases=tuple(cases))

    with pytest.raises(
        ValueError,
        match=(
            rf"midpoint mass guess 0\.05 fails case {re.escape(bad.case_id)}"
            r".*exceeds mass tolerance 0\.04"
        ),
    ):
        population_mass_sentence(study, manifest)


def test_population_mass_sentence_counts_the_position_threshold_as_passing() -> None:
    """A case exactly on the position threshold passes on position, as the
    scorer's inclusive rule has it; failing on mass, it is the counterexample
    the sentence refuses, and the message gives both errors and tolerances."""
    truth = MANIFEST["cases"][7]
    x, y, z = truth["position"]
    study = _study_with_mean(7, [x + 1.0, y, z, truth["mass"] + 0.05])
    case = study.cases[7]
    assert case.position_error == 1.0  # exactly the tolerance
    assert study.header["acceptance"]["position_error_max"] == 1.0
    assert case.mass_error > study.header["acceptance"]["mass_error_max"] == 0.04
    with pytest.raises(
        ValueError,
        match=(
            rf"case {re.escape(truth['case_id'])} passed on position \(error 1\.0, "
            rf"tolerance 1\.0\) but failed on mass \(error {case.mass_error!r}, "
            r"tolerance 0\.04\)"
        ),
    ):
        population_mass_sentence(study, MANIFEST)


def test_band_passes_needs_equal_bands(release: PopulationStudy) -> None:
    unequal = replace(release, cases=release.cases[1:])
    sizes = [band.n for band in stratum_summary(unequal)]
    assert len(set(sizes)) == 2
    with pytest.raises(
        ValueError,
        match=re.escape(f"the range bands must all have the same size, not {sizes}"),
    ):
        band_passes_sentence(unequal)


def test_band_passes_needs_one_clock_spacing(release: PopulationStudy) -> None:
    acceptance = {**release.header["acceptance"], "position_error_max": 2.0}
    other = replace(release, header={**release.header, "acceptance": acceptance})
    with pytest.raises(
        ValueError,
        match=r"tolerance, 2\.0, must be one clock spacing, 1\.0$",
    ):
        band_passes_sentence(other)


def test_one_clock_spacing_is_the_head_lattices(
    release: PopulationStudy, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ "One clock spacing" is measured on the head lattice, not assumed to be
    1: with a lattice twice as wide, the release's tolerance of 1 is no longer
    one spacing, and a tolerance of 2 is."""
    assert _reach_figure.clock_spacing() == 1.0
    assert release.header["acceptance"]["position_error_max"] == 1.0

    def wide_lattice() -> ClockArray:
        lattice = build_head_lattice()
        return ClockArray(positions=2.0 * lattice.positions, track_offset=0.0)

    monkeypatch.setattr(_reach_figure, "build_head_lattice", wide_lattice)
    assert _reach_figure.clock_spacing() == 2.0
    with pytest.raises(
        ValueError, match=r"tolerance, 1\.0, must be one clock spacing, 2\.0$"
    ):
        band_passes_sentence(release)
    acceptance = {**release.header["acceptance"], "position_error_max": 2.0}
    other = replace(release, header={**release.header, "acceptance": acceptance})
    assert "at most 2 in model units (one clock spacing," in band_passes_sentence(other)


@pytest.mark.parametrize("theme", THEMES)
def test_reach_figure_draws_every_case_and_band(
    release: PopulationStudy, theme: str
) -> None:
    errors, bands = case_errors(release), band_errors(release)
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    with style(theme) as colors:
        fig = reach_figure(release, colors)
        try:
            assert tuple(fig.get_size_inches()) == REACH_SIZE == (7.5, 5.4)
            direction, distance = fig.axes
            assert direction.get_shared_x_axes().joined(direction, distance)
            assert direction.get_ylabel() == "direction error (degrees)"
            assert distance.get_ylabel() == "signed distance error (fraction of true)"
            assert distance.get_xlabel() == "range (head circumradii)"
            fig.canvas.draw()
            assert off_palette(fig, colors) == set()

            for ax, name, values in (
                (direction, "direction", errors.direction_deg),
                (distance, "distance", errors.distance_error),
            ):
                assert ax.get_xscale() == "log"
                assert ax.get_xlim() == (edges[0], edges[-1])
                np.testing.assert_array_equal(ax.get_xticks(), edges)
                rules = [line for line in ax.lines if line.get_color() == colors.grid]
                np.testing.assert_array_equal(
                    [line.get_xdata() for line in rules],
                    np.repeat(np.array(edges)[:, None], 2, axis=1),
                )

                dots = one(ax, f"{name}-cases")
                assert isinstance(dots, PathCollection)
                assert_shown(dots, "scatter")
                np.testing.assert_array_equal(
                    dots.get_facecolors()[0, :3], to_rgba(colors.belief)[:3]
                )
                offsets = dots.get_offsets()
                np.testing.assert_allclose(
                    offsets,
                    np.column_stack((errors.range_r, values)),
                    rtol=1e-12,
                    atol=0,
                )
                for axis_values, (lo, hi) in zip(
                    offsets.T, (ax.get_xlim(), ax.get_ylim()), strict=True
                ):
                    assert lo < axis_values.min() <= axis_values.max() < hi

                for i, band in enumerate(bands):
                    middle = math.sqrt(band.lower * band.upper)
                    lo, median, hi = getattr(band, name)
                    mark = one(ax, f"{name}-median-{i}")
                    assert isinstance(mark, Line2D)
                    assert_shown(mark, "marks")
                    assert mark.get_color() == colors.ink
                    np.testing.assert_allclose(
                        mark.get_xydata(), [[middle, median]], rtol=1e-12, atol=0
                    )
                    iqr = one(ax, f"{name}-iqr-{i}")
                    assert isinstance(iqr, LineCollection)
                    assert_shown(iqr, "segments")
                    np.testing.assert_allclose(
                        iqr.get_segments(),
                        [[[middle, lo], [middle, hi]]],
                        rtol=1e-12,
                        atol=0,
                    )
        finally:
            plt.close(fig)


def test_reach_figure_refuses_a_zero_angle() -> None:
    truth = MANIFEST["cases"][7]
    study = _study_with_mean(7, [*truth["position"], truth["mass"]])
    assert case_errors(study).direction_deg[7] == 0.0
    before = set(plt.get_fignums())
    with style("light") as colors:
        with pytest.raises(ValueError, match=re.escape(study.cases[7].case_id)):
            reach_figure(study, colors)
    assert set(plt.get_fignums()) == before


@pytest.mark.parametrize("theme", THEMES)
def test_reach_figure_axes(release: PopulationStudy, theme: str) -> None:
    errors = case_errors(release)
    with style(theme) as colors:
        fig = reach_figure(release, colors)
        try:
            direction, distance = fig.axes
            assert direction.get_xscale() == "log"
            assert distance.get_xscale() == "log"
            assert direction.get_yscale() == "log"
            assert distance.get_yscale() == "linear"

            dir_lo = float(errors.direction_deg.min())
            dir_hi = float(errors.direction_deg.max())
            assert direction.get_ylim() == pytest.approx(
                (dir_lo / 1.4, dir_hi * 1.4), rel=1e-12, abs=0
            )
            assert direction.get_ylim()[0] < dir_lo <= dir_hi < direction.get_ylim()[1]

            dist_lo = min(0.0, float(errors.distance_error.min()))
            dist_hi = max(0.0, float(errors.distance_error.max()))
            span = (dist_hi - dist_lo) or 1.0
            assert distance.get_ylim() == pytest.approx(
                (dist_lo - 0.06 * span, dist_hi + 0.08 * span), rel=1e-12, abs=0
            )
            assert errors.distance_error.min() == pytest.approx(-0.199466, abs=1e-5)
            assert (
                distance.get_ylim()[0]
                < errors.distance_error.min()
                < 0.0
                < errors.distance_error.max()
                < distance.get_ylim()[1]
            )

            zero = one(distance, "zero-distance")
            assert isinstance(zero, Line2D)
            assert_shown(zero, "line")
            assert zero.get_color() == colors.threshold
            assert zero.get_linestyle() == "--"
            np.testing.assert_array_equal(zero.get_ydata(), [0.0, 0.0])
        finally:
            plt.close(fig)
