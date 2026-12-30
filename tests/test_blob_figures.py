import dataclasses
import math
from collections.abc import Callable
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, band_edges, off_palette, one
from matplotlib.collections import LineCollection, PathCollection, PolyCollection
from matplotlib.colors import to_hex, to_rgba, to_rgba_array
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from numpy.typing import NDArray

from clocks import _blob_figures
from clocks._blob_figures import (
    _POINT_POLISH_MAX_RELATIVE_MOVE,
    POINT_COMPARISON_SIZE,
    RIDGE_SIZE,
    TWIN_PROFILE,
    TWIN_PROFILES_SIZE,
    PointImpostor,
    _point_jacobian,
    _polish_point_fit,
    fit_point_impostor,
    joint_gap,
    point_comparison_figure,
    point_impostor_sentence,
    point_repeated_readings_sentence,
    ridge_correlation,
    ridge_figure,
    ridge_sentence,
    twin_gap_sentence,
    twin_gaps,
    twin_profiles_figure,
)
from clocks._figures import PROFILE_POINTS
from clocks._replay import Replay, load_replay
from clocks._style import THEMES, style
from clocks.physics import PhysicsDomainError, clock_rates, clock_rates_density_gaussian
from clocks.types import ClockArray, MassConfig

SPEC_TWIN = (1.495, 1.0, 0.0191)


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_density.npz"
    )


def _archive_rates(replay: Replay) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=replay.meta["track_offset"],
    )
    truth = clock_rates_density_gaussian(replay.arrays["true_params"], clocks)
    twin = clock_rates_density_gaussian(np.array(SPEC_TWIN), clocks)
    return truth, twin


def test_twin_profile_is_the_spec_literal() -> None:
    assert TWIN_PROFILE == SPEC_TWIN


def test_the_truth_is_the_density_demo(replay: Replay) -> None:
    np.testing.assert_allclose(
        replay.arrays["true_params"], (1.5, 2.0, 0.01), rtol=1e-12, atol=0
    )
    np.testing.assert_array_equal(
        replay.arrays["clock_positions"][:, 0], (-6, -3, 0, 3, 6)
    )


def test_twin_gaps_stay_under_one_noise_sd(replay: Replay) -> None:
    gaps = twin_gaps(replay)
    largest = np.max(np.abs(gaps))
    assert largest < 1
    assert largest == pytest.approx(0.5220811, abs=1e-6)
    truth, twin = _archive_rates(replay)
    np.testing.assert_allclose(
        gaps, (twin - truth) / replay.meta["noise_std"], rtol=0, atol=1e-9
    )


def test_joint_gap_stays_under_one_noise_sd(replay: Replay) -> None:
    gap = joint_gap(replay)
    assert gap < 1
    assert gap == pytest.approx(0.8188850, abs=1e-6)


def test_twin_gap_sentence(replay: Replay) -> None:
    truth, twin = _archive_rates(replay)
    gaps = (twin - truth) / replay.meta["noise_std"]
    i = np.abs(gaps).argmax()
    clock_positions = replay.arrays["clock_positions"]
    assert twin_gap_sentence(replay) == (
        "The largest gap between the two profiles’ noise-free rates at any one "
        f"clock is about {abs(gaps[i]):.2f} noise standard deviations, at the "
        f"clock at x = {clock_positions[i, 0]:g}; across all "
        f"{clock_positions.shape[0]} clocks, their predicted rate vectors are about "
        f"{math.sqrt(sum(gaps**2)):.2f} noise standard deviations apart."
    )


def test_twin_gap_sentence_names_the_largest_gap_whatever_its_sign(
    replay: Replay, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The archive's largest gap is positive, so it cannot tell a sentence that
    takes the size of each gap from one that takes the gap as signed. Here
    the largest gap is negative, at the second clock, and the distance across
    all clocks is the one ``joint_gap`` returns for the same gaps."""
    gaps = np.array([0.1, -0.7, 0.2, 0.3, 0.05])
    monkeypatch.setattr(_blob_figures, "twin_gaps", lambda _: gaps)
    assert joint_gap(replay) == pytest.approx(math.sqrt(0.6325), rel=1e-12, abs=0)
    assert twin_gap_sentence(replay) == (
        "The largest gap between the two profiles’ noise-free rates at any one "
        "clock is about 0.70 noise standard deviations, at the clock at x = -3; "
        "across all 5 clocks, their predicted rate vectors are about 0.80 noise "
        "standard deviations apart."
    )


def test_twin_gap_sentence_states_the_joint_gap(
    replay: Replay, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sentence's distance across all clocks is ``joint_gap``'s, not a
    second calculation of its own."""
    monkeypatch.setattr(_blob_figures, "joint_gap", lambda _: 0.25)
    assert twin_gap_sentence(replay).endswith(
        "their predicted rate vectors are about 0.25 noise standard deviations apart."
    )


def test_twin_profiles_figure_draws_both_worlds(replay: Replay) -> None:
    with style("light") as colors:
        fig = twin_profiles_figure(replay, colors)
        try:
            assert tuple(fig.get_size_inches()) == TWIN_PROFILES_SIZE == (7.5, 5.4)
            assert len(fig.axes) == 2
            profile, rates = fig.axes
            assert profile.get_shared_x_axes().joined(profile, rates)
            x_range = tuple(replay.meta["prior_ranges"][0])
            assert profile.get_xlim() == rates.get_xlim() == x_range
            assert profile.get_ylabel() == "mass density"
            assert rates.get_ylabel() == "tick rate"
            assert rates.get_xlabel() == "position along the track"

            for world, params, color in (
                ("truth", replay.arrays["true_params"], colors.truth),
                ("twin", SPEC_TWIN, colors.belief_alt),
            ):
                line = one(profile, f"profile-{world}")
                assert isinstance(line, Line2D)
                assert_shown(line, "line")
                x = line.get_xdata()
                assert len(x) == PROFILE_POINTS
                assert (x[0], x[-1]) == x_range
                mu, sigma, amplitude = params
                np.testing.assert_allclose(
                    line.get_ydata(),
                    amplitude * np.exp(-((x - mu) ** 2) / (2 * sigma**2)),
                    rtol=1e-12,
                    atol=0,
                )
                assert f"σ = {sigma:g}" in line.get_label()
                assert line.get_color() == color

            clock_x = replay.arrays["clock_positions"][:, 0]
            clocks = one(profile, "clocks")
            assert isinstance(clocks, PathCollection)
            assert_shown(clocks, "scatter")
            np.testing.assert_array_equal(
                clocks.get_offsets(), np.column_stack((clock_x, np.zeros_like(clock_x)))
            )
            np.testing.assert_array_equal(
                clocks.get_facecolors(), [to_rgba(colors.ink)]
            )

            truth, twin = _archive_rates(replay)
            for world, expected, color, marker in (
                ("truth", truth, colors.truth, "o"),
                ("twin", twin, colors.belief_alt, "D"),
            ):
                marks = one(rates, f"rates-{world}")
                assert isinstance(marks, Line2D)
                assert_shown(marks, "marks")
                assert marks.get_linestyle() == "None"
                assert marks.get_color() == color
                assert marks.get_marker() == marker
                np.testing.assert_array_equal(marks.get_xdata(), clock_x)
                np.testing.assert_allclose(
                    marks.get_ydata(), expected, rtol=0, atol=1e-12
                )

            noise = one(rates, "noise")
            assert isinstance(noise, LineCollection)
            fig.canvas.draw()
            assert_shown(noise, "segments")
            noise_label = "truth rate ± one observation-noise standard deviation"
            assert noise.get_label() == noise_label
            assert [text.get_text() for text in rates.get_legend().get_texts()] == [
                noise_label,
                "truth rate",
                "twin rate",
            ]
            np.testing.assert_array_equal(
                noise.get_colors(), [to_rgba(colors.threshold)]
            )
            sd = replay.meta["noise_std"]
            lower = np.column_stack((clock_x, truth - sd))
            upper = np.column_stack((clock_x, truth + sd))
            np.testing.assert_allclose(
                noise.get_segments(),
                np.stack((lower, upper), axis=1),
                rtol=0,
                atol=1e-12,
            )
        finally:
            plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_twin_diamonds_are_filled_and_drawn_between_the_bars_and_the_truth(
    replay: Replay, theme: str
) -> None:
    # A caller's marker defaults must not strip the outline off the filled diamond.
    caller = {"lines.markeredgewidth": 0.0, "lines.markeredgecolor": "red"}
    with matplotlib.rc_context(caller), style(theme) as colors:
        fig = twin_profiles_figure(replay, colors)
    try:
        rates = fig.axes[1]
        twin = one(rates, "rates-twin")
        face = to_rgba(twin.get_markerfacecolor())
        assert face[3] == 1
        assert to_hex(face) == to_hex(colors.background)
        assert twin.get_alpha() in (None, 1)
        assert twin.get_markeredgecolor() == colors.belief_alt
        assert twin.get_markeredgewidth() > 0
        assert (
            one(rates, "noise").get_zorder()
            < twin.get_zorder()
            < one(rates, "rates-truth").get_zorder()
        )
    finally:
        plt.close(fig)


def test_ridge_correlation_is_the_drawn_points(replay: Replay) -> None:
    final = replay.arrays["cloud"][-1].astype(float)
    correlation = ridge_correlation(replay)
    assert correlation == pytest.approx(
        np.corrcoef(final[:, 1], final[:, 2])[0, 1], rel=1e-12
    )
    assert correlation == pytest.approx(-0.9525, abs=5e-5)


def test_ridge_sentence(replay: Replay) -> None:
    assert ridge_sentence(replay) == (
        "Across the 500 hypotheses drawn, width and amplitude have a correlation "
        "of -0.95: in this cloud, wider profiles tend to have lower peaks."
    )

    increasing = Replay(
        meta=replay.meta,
        arrays={
            **replay.arrays,
            "cloud": np.array([[[0.0, 1.0, 0.01], [0.0, 2.0, 0.02]]], dtype=np.float32),
        },
    )
    with pytest.raises(ValueError):
        ridge_sentence(increasing)


def test_ridge_figure_draws_the_final_cloud(replay: Replay) -> None:
    with style("light") as colors:
        fig = ridge_figure(replay, colors)
        try:
            assert tuple(fig.get_size_inches()) == RIDGE_SIZE == (7.5, 4.2)
            (ax,) = fig.axes
            assert ax.get_xlabel() == "width σ"
            assert ax.get_ylabel() == "amplitude A"
            cloud, truth = one(ax, "cloud"), one(ax, "truth")
            for artist, color in ((cloud, colors.belief), (truth, colors.truth)):
                assert isinstance(artist, PathCollection)
                assert_shown(artist, "scatter")
                np.testing.assert_array_equal(
                    artist.get_facecolors()[0, :3], to_rgba(color)[:3]
                )
            np.testing.assert_allclose(
                cloud.get_offsets(),
                replay.arrays["cloud"][-1][:, [1, 2]],
                rtol=1e-12,
                atol=0,
            )
            np.testing.assert_array_equal(truth.get_offsets(), [[2.0, 0.01]])

            widths, amplitudes = np.vstack((cloud.get_offsets(), truth.get_offsets())).T
            x_low, x_high = ax.get_xlim()
            y_low, y_high = ax.get_ylim()
            assert x_low < widths.min() <= widths.max() < x_high
            assert y_low < amplitudes.min() <= amplitudes.max() < y_high
        finally:
            plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("builder", (twin_profiles_figure, ridge_figure))
def test_blob_figures_use_only_the_palette(replay: Replay, theme: str, builder) -> None:
    with style(theme) as colors:
        fig = builder(replay, colors)
        try:
            fig.canvas.draw()
            assert off_palette(fig, colors) == set()
        finally:
            plt.close(fig)


def _shifted(replay: Replay, dx: float) -> Replay:
    return Replay(
        meta=replay.meta,
        arrays={
            **replay.arrays,
            "clock_positions": replay.arrays["clock_positions"] + dx,
        },
    )


def _archive_point_fit_problem(
    replay: Replay,
) -> tuple[
    Callable[[NDArray[np.float64]], NDArray[np.float64]],
    Callable[[NDArray[np.float64]], NDArray[np.float64]],
]:
    clock_x = replay.arrays["clock_positions"][:, 0].copy()
    track_offset = float(replay.meta["track_offset"])
    noise_std = float(replay.meta["noise_std"])
    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=track_offset,
    )
    truth, _ = _archive_rates(replay)

    def residuals(params: NDArray[np.float64]) -> NDArray[np.float64]:
        rates = clock_rates(
            MassConfig(np.array([[params[0]]]), np.array([params[1]])),
            clocks,
        )
        return (rates - truth) / noise_std

    def jacobian(params: NDArray[np.float64]) -> NDArray[np.float64]:
        return _point_jacobian(params, clock_x, track_offset, noise_std)

    return residuals, jacobian


@pytest.mark.parametrize("params", ((1.4989, 0.051), (2.0, 0.04)))
def test_point_jacobian_matches_finite_differences(
    replay: Replay, params: tuple[float, float]
) -> None:
    clock_x = replay.arrays["clock_positions"][:, 0]
    track_offset = float(replay.meta["track_offset"])
    noise_std = float(replay.meta["noise_std"])
    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=track_offset,
    )
    truth, _ = _archive_rates(replay)

    def residuals(values: NDArray[np.float64]) -> NDArray[np.float64]:
        rates = clock_rates(
            MassConfig(np.array([[values[0]]]), np.array([values[1]])),
            clocks,
        )
        return (rates - truth) / noise_std

    point = np.array(params, dtype=np.float64)
    analytic = _point_jacobian(point, clock_x, track_offset, noise_std)
    assert analytic.shape == (len(clock_x), 2)

    step = 1e-7
    numeric = np.empty_like(analytic)
    for col in range(2):
        delta = np.zeros(2, dtype=np.float64)
        delta[col] = step
        numeric[:, col] = (residuals(point + delta) - residuals(point - delta)) / (
            2.0 * step
        )

    np.testing.assert_allclose(analytic, numeric, rtol=1e-6, atol=0)


def test_fit_point_impostor_on_the_archive(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    assert isinstance(impostor, PointImpostor)
    assert tuple(field.name for field in dataclasses.fields(PointImpostor)) == (
        "position",
        "mass",
        "truth_position",
        "truth_mass",
        "x_range",
        "clock_x",
        "point_gaps",
        "twin_gaps",
        "point_joint_gap",
        "twin_joint_gap",
        "n_observations",
    )
    assert impostor.position == pytest.approx(1.498918, abs=1e-6)
    assert impostor.mass == pytest.approx(0.050992, abs=1e-6)
    assert impostor.truth_mass == pytest.approx(0.050133, abs=1e-6)
    assert impostor.truth_position == 1.5
    assert impostor.point_joint_gap == pytest.approx(0.750282, abs=1e-6)
    assert impostor.twin_joint_gap == pytest.approx(0.818885, abs=1e-6)
    np.testing.assert_allclose(
        impostor.point_gaps,
        (0.0943, 0.4870, -0.2012, -0.1954, 0.4881),
        rtol=0,
        atol=1e-4,
    )
    np.testing.assert_allclose(
        impostor.twin_gaps,
        (0.1536, 0.5170, -0.2411, -0.2215, 0.5221),
        rtol=0,
        atol=1e-4,
    )
    assert impostor.x_range == (-8.0, 8.0)
    np.testing.assert_array_equal(impostor.clock_x, (-6.0, -3.0, 0.0, 3.0, 6.0))
    assert impostor.n_observations == 60
    assert type(impostor.n_observations) is int


def test_fitted_rates_match_an_independent_formula(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    track_offset = float(replay.meta["track_offset"])
    distances = np.hypot(impostor.clock_x - impostor.position, track_offset)
    two_phi = -2.0 * impostor.mass / distances
    assert np.all(np.abs(two_phi) <= 0.1)
    independent_rates = np.sqrt(1.0 + two_phi)

    clocks = ClockArray(
        positions=replay.arrays["clock_positions"],
        track_offset=track_offset,
    )
    library_rates = clock_rates(
        MassConfig(np.array([[impostor.position]]), np.array([impostor.mass])),
        clocks,
    )
    np.testing.assert_allclose(independent_rates, library_rates, rtol=1e-14, atol=0)

    truth, _ = _archive_rates(replay)
    np.testing.assert_allclose(
        impostor.point_gaps,
        (independent_rates - truth) / float(replay.meta["noise_std"]),
        rtol=0,
        atol=1e-12,
    )


def test_fit_is_stationary(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    jac = _point_jacobian(
        np.array([impostor.position, impostor.mass], dtype=np.float64),
        impostor.clock_x,
        float(replay.meta["track_offset"]),
        float(replay.meta["noise_std"]),
    )
    assert float(np.max(np.abs(jac.T @ impostor.point_gaps))) < 1e-6


def test_polish_reaches_the_rounding_floor(replay: Replay) -> None:
    for candidate in (replay, _shifted(replay, 0.5)):
        impostor = fit_point_impostor(candidate)
        jac = _point_jacobian(
            np.array([impostor.position, impostor.mass], dtype=np.float64),
            impostor.clock_x,
            float(candidate.meta["track_offset"]),
            float(candidate.meta["noise_std"]),
        )
        assert float(np.max(np.abs(jac.T @ impostor.point_gaps))) < 1e-10


def test_fit_is_independent_of_the_noise_scale(replay: Replay) -> None:
    archive = fit_point_impostor(replay)
    scaled = Replay(
        meta={**replay.meta, "noise_std": 0.0005},
        arrays=replay.arrays,
    )
    impostor = fit_point_impostor(scaled)
    assert impostor.position == pytest.approx(archive.position, rel=1e-12, abs=0)
    assert impostor.mass == pytest.approx(archive.mass, rel=1e-12, abs=0)
    assert impostor.point_joint_gap == pytest.approx(
        10.0 * archive.point_joint_gap, rel=1e-12, abs=0
    )
    assert impostor.twin_joint_gap == pytest.approx(
        10.0 * archive.twin_joint_gap, rel=1e-12, abs=0
    )
    np.testing.assert_allclose(
        impostor.point_gaps, 10.0 * archive.point_gaps, rtol=1e-12, atol=0
    )
    np.testing.assert_allclose(
        impostor.twin_gaps, 10.0 * archive.twin_gaps, rtol=1e-12, atol=0
    )


def test_fit_on_shifted_clocks_recomputes_the_truth(replay: Replay) -> None:
    shifted = _shifted(replay, 0.5)
    impostor = fit_point_impostor(shifted)
    assert impostor.position == pytest.approx(1.828275, abs=1e-6)
    assert impostor.mass == pytest.approx(0.050604, abs=1e-6)
    assert impostor.point_joint_gap == pytest.approx(0.927405, abs=1e-6)
    assert abs(impostor.position - 1.998918) > 0.1
    assert abs(impostor.point_joint_gap - 0.750282) > 0.1

    jac = _point_jacobian(
        np.array([impostor.position, impostor.mass], dtype=np.float64),
        impostor.clock_x,
        float(shifted.meta["track_offset"]),
        float(shifted.meta["noise_std"]),
    )
    assert float(np.max(np.abs(jac.T @ impostor.point_gaps))) < 1e-6


def test_fit_refuses_an_inadmissible_start(replay: Replay) -> None:
    with pytest.raises(PhysicsDomainError, match="weak-field"):
        fit_point_impostor(_shifted(replay, 1.5))


def test_polish_rejects_a_step_that_raises_the_gradient() -> None:
    start = np.array([1.0, 1.0], dtype=np.float64)
    eps = 1e-7

    def residuals(params: NDArray[np.float64]) -> NDArray[np.float64]:
        u = params[0] - 1.0
        return np.array([1.0 + u * u, u - eps, params[1] - 1.0], dtype=np.float64)

    def jacobian(params: NDArray[np.float64]) -> NDArray[np.float64]:
        u = params[0] - 1.0
        return np.array([[2.0 * u, 0.0], [1.0, 0.0], [0.0, 1.0]], dtype=np.float64)

    res0 = residuals(start)
    jac0 = jacobian(start)
    grad0 = float(np.max(np.abs(jac0.T @ res0)))
    first_candidate = start + np.linalg.lstsq(jac0, -res0, rcond=None)[0]
    assert np.all(
        np.abs(first_candidate - start)
        <= _POINT_POLISH_MAX_RELATIVE_MOVE * np.abs(start)
    )
    grad1 = float(
        np.max(np.abs(jacobian(first_candidate).T @ residuals(first_candidate)))
    )
    assert grad1 > grad0

    polished = _polish_point_fit(residuals, jacobian, start, 1.0)
    np.testing.assert_array_equal(polished, start)


def test_polish_caps_moves_from_the_start(replay: Replay) -> None:
    residuals, jacobian = _archive_point_fit_problem(replay)
    x_low, x_high = replay.meta["prior_ranges"][0]
    position_scale = float(x_high - x_low)
    start = np.array([1.0, 0.045], dtype=np.float64)

    res0 = residuals(start)
    jac0 = jacobian(start)
    grad0 = float(np.max(np.abs(jac0.T @ res0)))
    first_candidate = start + np.linalg.lstsq(jac0, -res0, rcond=None)[0]
    max_move = np.array(
        [
            _POINT_POLISH_MAX_RELATIVE_MOVE * position_scale,
            _POINT_POLISH_MAX_RELATIVE_MOVE * abs(start[1]),
        ],
        dtype=np.float64,
    )
    assert np.any(np.abs(first_candidate - start) > max_move)
    grad1 = float(
        np.max(np.abs(jacobian(first_candidate).T @ residuals(first_candidate)))
    )
    assert grad1 < grad0

    polished = _polish_point_fit(residuals, jacobian, start, position_scale)
    np.testing.assert_array_equal(polished, start)

    # Position cap scales with position_scale; mass cap stays relative to |mass|.
    mixed_start = np.array([1.0, 0.05], dtype=np.float64)
    identity = np.eye(2, dtype=np.float64)
    pos_cap = _POINT_POLISH_MAX_RELATIVE_MOVE * position_scale
    mass_cap = _POINT_POLISH_MAX_RELATIVE_MOVE * abs(mixed_start[1])
    assert pos_cap > 10.0 * _POINT_POLISH_MAX_RELATIVE_MOVE * abs(mixed_start[0])
    assert 2.0 * mass_cap < pos_cap

    # Accepted inside each component's cap.
    for target in (
        np.array([mixed_start[0] + 0.5 * pos_cap, mixed_start[1]]),
        np.array([mixed_start[0], mixed_start[1] + 0.5 * mass_cap]),
    ):
        accepted = _polish_point_fit(
            lambda params, t=target: params - t,
            lambda _params: identity,
            mixed_start,
            position_scale,
        )
        np.testing.assert_allclose(accepted, target, rtol=0, atol=1e-15)

    # Rejected outside each component's cap (mass move exceeds mass_cap even
    # though it is well below pos_cap).
    for target in (
        np.array([mixed_start[0] + 2.0 * pos_cap, mixed_start[1]]),
        np.array([mixed_start[0], mixed_start[1] + 2.0 * mass_cap]),
    ):
        rejected = _polish_point_fit(
            lambda params, t=target: params - t,
            lambda _params: identity,
            mixed_start,
            position_scale,
        )
        np.testing.assert_array_equal(rejected, mixed_start)

    # Cumulative cap from start (not per-step from current): step 1 moves
    # 0.7 * cap (accepted); step 2 moves 0.35 * cap further to 1.05 * cap
    # from start (rejected).
    quad_scale = 4.0
    quad_cap = _POINT_POLISH_MAX_RELATIVE_MOVE * quad_scale
    quad_target = 1.0 + 1.4 * quad_cap
    quad_polished = _polish_point_fit(
        lambda params: np.array([(params[0] - quad_target) ** 2, params[1] - 1.0]),
        lambda params: np.array([[2.0 * (params[0] - quad_target), 0.0], [0.0, 1.0]]),
        np.array([1.0, 1.0], dtype=np.float64),
        quad_scale,
    )
    np.testing.assert_allclose(
        quad_polished,
        np.array([1.0 + 0.7 * quad_cap, 1.0]),
        rtol=0,
        atol=1e-15,
    )


def test_polish_allows_moves_near_x_zero(
    replay: Replay, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Near x = 0, scaling the position cap by the prior width allows polish
    moves that scaling by |x| would block."""
    identity = np.eye(2, dtype=np.float64)
    position_scale = 16.0
    for start_x in (0.0, 1e-12):
        start = np.array([start_x, 0.05], dtype=np.float64)
        target = np.array([1e-8, 0.05], dtype=np.float64)
        assert abs(target[0] - start[0]) > _POINT_POLISH_MAX_RELATIVE_MOVE * abs(
            start[0]
        )
        assert abs(target[0] - start[0]) <= (
            _POINT_POLISH_MAX_RELATIVE_MOVE * position_scale
        )
        polished = _polish_point_fit(
            lambda params, t=target: params - t,
            lambda _params: identity,
            start,
            position_scale,
        )
        np.testing.assert_allclose(polished, target, rtol=0, atol=1e-15)

    # End-to-end through fit_point_impostor with a stalled solver at x = 0.0
    # and a prior width (40.0) larger than the default 16.0: a 2.5e-5 move from
    # x = 0.0 is blocked under |x|, 1.0, or 16.0, and allowed under 40.0.
    wide_prior = [(-20.0, 20.0), *replay.meta["prior_ranges"][1:]]
    near_zero_replay = Replay(
        meta={**replay.meta, "prior_ranges": wide_prior},
        arrays={
            **replay.arrays,
            "true_params": np.array([2.5e-5, 2.0, 0.01], dtype=np.float64),
            "clock_positions": np.array(
                [[-6.0], [-3.0], [3.0], [6.0]], dtype=np.float64
            ),
        },
    )
    baseline = fit_point_impostor(near_zero_replay)
    assert (
        16.0 * _POINT_POLISH_MAX_RELATIVE_MOVE
        < baseline.position
        < 40.0 * _POINT_POLISH_MAX_RELATIVE_MOVE
    )

    real_least_squares = _blob_figures.least_squares

    def stalled_at_zero(*args, **kwargs):
        result = real_least_squares(*args, **kwargs)
        result.x = np.array([0.0, result.x[1]], dtype=np.float64)
        return result

    monkeypatch.setattr(_blob_figures, "least_squares", stalled_at_zero)
    recovered = fit_point_impostor(near_zero_replay)
    assert recovered.position == pytest.approx(baseline.position, rel=1e-10, abs=1e-12)
    assert recovered.mass == pytest.approx(baseline.mass, rel=1e-10, abs=1e-12)

    for bad_scale in (0.0, -1.0, math.nan, math.inf):
        with pytest.raises(
            ValueError, match="position_scale must be finite and positive"
        ):
            _polish_point_fit(
                lambda params: params,
                lambda _params: identity,
                np.array([0.0, 0.05], dtype=np.float64),
                bad_scale,
            )


def test_polish_stops_on_domain_error(replay: Replay) -> None:
    residuals, jacobian = _archive_point_fit_problem(replay)
    x_low, x_high = replay.meta["prior_ranges"][0]
    position_scale = float(x_high - x_low)
    impostor = fit_point_impostor(replay)
    start = np.array([impostor.position + 1e-7, impostor.mass], dtype=np.float64)

    calls = 0

    def raise_on_second(params: NDArray[np.float64]) -> NDArray[np.float64]:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise PhysicsDomainError("weak-field policy requires |2*Phi| <= 0.1")
        return residuals(params)

    stopped_at_start = _polish_point_fit(
        raise_on_second, jacobian, start, position_scale
    )
    assert calls == 2
    np.testing.assert_array_equal(stopped_at_start, start)

    accepted_first = (
        start + np.linalg.lstsq(jacobian(start), -residuals(start), rcond=None)[0]
    )
    assert not np.array_equal(accepted_first, start)

    calls = 0

    def raise_on_third(params: NDArray[np.float64]) -> NDArray[np.float64]:
        nonlocal calls
        calls += 1
        if calls == 3:
            raise PhysicsDomainError("weak-field policy requires |2*Phi| <= 0.1")
        return residuals(params)

    stopped_at_first = _polish_point_fit(
        raise_on_third, jacobian, start, position_scale
    )
    assert calls == 3
    np.testing.assert_array_equal(stopped_at_first, accepted_first)

    calls = 0

    def raise_unexpected_value_error(
        params: NDArray[np.float64],
    ) -> NDArray[np.float64]:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise ValueError("unexpected residual error")
        return residuals(params)

    with pytest.raises(ValueError, match="unexpected residual error"):
        _polish_point_fit(raise_unexpected_value_error, jacobian, start, position_scale)


def test_fit_guards(replay: Replay, monkeypatch: pytest.MonkeyPatch) -> None:
    real_least_squares = _blob_figures.least_squares
    x_low, x_high = replay.meta["prior_ranges"][0]

    def run_with(alter, *, bypass_polish: bool = False) -> str:
        def wrapped(*args, **kwargs):
            result = real_least_squares(*args, **kwargs)
            alter(result)
            return result

        with monkeypatch.context() as mp:
            mp.setattr(_blob_figures, "least_squares", wrapped)
            if bypass_polish:
                mp.setattr(
                    _blob_figures,
                    "_polish_point_fit",
                    lambda _res, _jac, x, _scale: np.asarray(x, dtype=np.float64),
                )
            with pytest.raises(ValueError) as exc_info:
                fit_point_impostor(replay)
            return str(exc_info.value)

    cases = (
        ("did not converge", lambda res: setattr(res, "success", False), False),
        (
            "fitted point-mass position",
            lambda res: setattr(res, "x", np.array([x_high, res.x[1]])),
            True,
        ),
        (
            "fitted point-mass mass",
            lambda res: setattr(res, "x", np.array([res.x[0], 0.0])),
            True,
        ),
        (
            "gradient norm",
            lambda res: setattr(res, "x", np.array([res.x[0] + 1e-3, res.x[1]])),
            True,
        ),
    )
    messages: list[str] = []
    for expected_fragment, alter, bypass_polish in cases:
        message = run_with(alter, bypass_polish=bypass_polish)
        assert expected_fragment in message.lower()
        messages.append(message)

    assert len(set(messages)) == len(cases)
    assert (
        "fitted point-mass position"
        in run_with(
            lambda res: setattr(res, "x", np.array([x_low, res.x[1]])),
            bypass_polish=True,
        ).lower()
    )
    assert (
        "fitted point-mass mass"
        in run_with(
            lambda res: setattr(res, "x", np.array([res.x[0], -0.01])),
            bypass_polish=True,
        ).lower()
    )
    assert (
        "gradient norm after polish"
        in run_with(
            lambda res: setattr(res, "x", np.array([1.0, 0.045])),
            bypass_polish=False,
        ).lower()
    )

    def wrapped_strong_field(*args, **kwargs):
        result = real_least_squares(*args, **kwargs)
        result.x = np.array([result.x[0], 0.2])
        return result

    monkeypatch.setattr(_blob_figures, "least_squares", wrapped_strong_field)
    monkeypatch.setattr(
        _blob_figures,
        "_polish_point_fit",
        lambda _res, _jac, x, _scale: np.asarray(x, dtype=np.float64),
    )
    with pytest.raises(PhysicsDomainError, match="weak-field"):
        fit_point_impostor(replay)


def test_point_impostor_sentence(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    assert point_impostor_sentence(impostor) == (
        "An actual point mass comes even closer than the Gaussian twin. Fitted to "
        "the blob’s noise-free predicted rates at these 5 clocks, it lands at "
        "x = 1.50 with mass 0.0510 (versus the blob’s total mass of 0.0501 at "
        "x = 1.5). Its joint gap is 0.75 noise units against 0.82 for the twin — "
        "closer at every clock."
    )


def test_point_impostor_sentence_omits_every_clock_when_not_true(
    replay: Replay,
) -> None:
    impostor = fit_point_impostor(_shifted(replay, 0.5))
    assert impostor.point_joint_gap < impostor.twin_joint_gap
    assert not np.all(np.abs(impostor.point_gaps) < np.abs(impostor.twin_gaps))
    sentence = point_impostor_sentence(impostor)
    assert sentence.endswith("for the twin.")
    assert "closer at every clock" not in sentence
    assert sentence == (
        "An actual point mass comes even closer than the Gaussian twin. Fitted to "
        "the blob’s noise-free predicted rates at these 5 clocks, it lands at "
        "x = 1.83 with mass 0.0506 (versus the blob’s total mass of 0.0501 at "
        "x = 1.5). Its joint gap is 0.93 noise units against 1.14 for the twin."
    )


def test_point_impostor_sentence_refuses_a_farther_point(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    with pytest.raises(ValueError, match="joint gap"):
        point_impostor_sentence(dataclasses.replace(impostor, point_joint_gap=0.9))
    with pytest.raises(ValueError, match="joint gap"):
        point_impostor_sentence(
            dataclasses.replace(impostor, point_joint_gap=impostor.twin_joint_gap)
        )


def test_point_repeated_readings_sentence(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)
    assert point_repeated_readings_sentence(impostor) == (
        "Across all 5 clocks, both gaps are smaller than one reading’s noise scale. "
        "Averaging 60 readings reduces that scale by √60, putting the fitted point "
        "5.8 and the twin 6.3 average-reading noise units from the truth."
    )


def test_point_repeated_readings_sentence_scales_with_sqrt_n(replay: Replay) -> None:
    impostor = dataclasses.replace(fit_point_impostor(replay), n_observations=240)
    sentence = point_repeated_readings_sentence(impostor)
    assert "√240" in sentence
    assert "11.6" in sentence
    assert "12.7" in sentence
    assert sentence == (
        "Across all 5 clocks, both gaps are smaller than one reading’s noise scale. "
        "Averaging 240 readings reduces that scale by √240, putting the fitted point "
        "11.6 and the twin 12.7 average-reading noise units from the truth."
    )


def test_point_repeated_readings_sentence_refuses(replay: Replay) -> None:
    impostor = fit_point_impostor(replay)

    shifted = fit_point_impostor(_shifted(replay, 0.5))
    assert shifted.point_joint_gap < 1.0 <= shifted.twin_joint_gap
    with pytest.raises(ValueError, match="twin joint gap"):
        point_repeated_readings_sentence(shifted)

    far_point = dataclasses.replace(impostor, point_joint_gap=1.2, twin_joint_gap=0.9)
    with pytest.raises(ValueError, match="point joint gap"):
        point_repeated_readings_sentence(far_point)

    rescaled = fit_point_impostor(
        Replay(meta={**replay.meta, "noise_std": 0.0005}, arrays=replay.arrays)
    )
    assert rescaled.point_joint_gap >= 1.0
    assert rescaled.twin_joint_gap >= 1.0
    with pytest.raises(ValueError, match="point joint gap"):
        point_repeated_readings_sentence(rescaled)

    single_reading = dataclasses.replace(impostor, n_observations=1)
    with pytest.raises(ValueError, match="n_observations"):
        point_repeated_readings_sentence(single_reading)


@pytest.mark.parametrize("theme", THEMES)
def test_point_comparison_figure_artists(replay: Replay, theme: str) -> None:
    impostor = fit_point_impostor(replay)
    with style(theme) as colors:
        fig = point_comparison_figure(impostor, colors)
        try:
            fig.canvas.draw()
            assert tuple(fig.get_size_inches()) == POINT_COMPARISON_SIZE == (7.5, 4.2)
            assert len(fig.axes) == 1
            (ax,) = fig.axes
            assert ax.get_xlim() == impostor.x_range == (-8.0, 8.0)
            np.testing.assert_array_equal(ax.get_xticks(), impostor.clock_x)
            assert ax.get_xlabel() == "position along the track"
            assert ax.get_ylabel() == "rate minus truth (one-reading noise σ)"

            max_gap = float(
                max(
                    np.max(np.abs(impostor.twin_gaps)),
                    np.max(np.abs(impostor.point_gaps)),
                )
            )
            expected_lim = max(1.15, 1.15 * max_gap)
            assert expected_lim == 1.15
            assert ax.get_ylim() == pytest.approx((-expected_lim, expected_lim))

            zero = one(ax, "truth-zero")
            assert isinstance(zero, Line2D)
            assert_shown(zero, "line")
            np.testing.assert_array_equal(zero.get_ydata(), [0.0, 0.0])
            assert to_hex(zero.get_color()) == to_hex(colors.truth)
            assert zero.get_linestyle() == "--"

            centre = one(ax, "truth-centre")
            assert isinstance(centre, Line2D)
            assert_shown(centre, "marks")
            np.testing.assert_array_equal(centre.get_xdata(), [impostor.truth_position])
            np.testing.assert_array_equal(centre.get_ydata(), [0.0])
            assert centre.get_transform() == ax.get_xaxis_transform()
            assert centre.get_marker() == "v"
            assert to_hex(centre.get_color()) == to_hex(colors.truth)
            assert centre.get_label() == "blob centre"
            assert not centre.get_clip_on()

            x_ends = np.array(impostor.x_range, dtype=float)
            one_band = one(ax, "one-reading-band")
            assert isinstance(one_band, PolyCollection)
            assert_shown(one_band, "band")
            low, high = band_edges(one_band, x_ends)
            np.testing.assert_allclose(low, [-1.0, -1.0], rtol=0, atol=1e-12)
            np.testing.assert_allclose(high, [1.0, 1.0], rtol=0, atol=1e-12)
            assert {to_hex(c) for c in to_rgba_array(one_band.get_facecolor())} == {
                to_hex(colors.threshold)
            }
            assert one_band.get_alpha() == pytest.approx(0.10)

            mean_band = one(ax, "mean-reading-band")
            assert isinstance(mean_band, PolyCollection)
            assert_shown(mean_band, "band")
            mean_half = 1.0 / math.sqrt(60)
            low, high = band_edges(mean_band, x_ends)
            np.testing.assert_allclose(
                low, [-mean_half, -mean_half], rtol=0, atol=1e-12
            )
            np.testing.assert_allclose(high, [mean_half, mean_half], rtol=0, atol=1e-12)
            assert {to_hex(c) for c in to_rgba_array(mean_band.get_facecolor())} == {
                to_hex(colors.ordered[0])
            }
            assert mean_band.get_alpha() == pytest.approx(0.18)

            twin_x = impostor.clock_x - 0.22
            point_x = impostor.clock_x + 0.22

            twin_stems = one(ax, "twin-stems")
            assert isinstance(twin_stems, LineCollection)
            assert_shown(twin_stems, "segments")
            expected_twin_segments = np.stack(
                (
                    np.column_stack((twin_x, np.zeros_like(twin_x))),
                    np.column_stack((twin_x, impostor.twin_gaps)),
                ),
                axis=1,
            )
            np.testing.assert_allclose(
                twin_stems.get_segments(), expected_twin_segments, rtol=0, atol=1e-12
            )
            assert {to_hex(c) for c in to_rgba_array(twin_stems.get_colors())} == {
                to_hex(colors.belief_alt)
            }
            assert all(pattern is not None for _, pattern in twin_stems.get_linestyle())

            twin_marks = one(ax, "twin-gaps")
            assert isinstance(twin_marks, Line2D)
            assert_shown(twin_marks, "marks")
            np.testing.assert_allclose(
                twin_marks.get_xdata(), twin_x, rtol=0, atol=1e-12
            )
            np.testing.assert_allclose(
                twin_marks.get_ydata(), impostor.twin_gaps, rtol=0, atol=1e-12
            )
            assert twin_marks.get_linestyle() == "None"
            assert twin_marks.get_marker() == "D"
            assert twin_marks.get_markerfacecolor() == "none"
            assert to_hex(twin_marks.get_markeredgecolor()) == to_hex(colors.belief_alt)
            assert twin_marks.get_markeredgewidth() > 0

            point_stems = one(ax, "point-stems")
            assert isinstance(point_stems, LineCollection)
            assert_shown(point_stems, "segments")
            expected_point_segments = np.stack(
                (
                    np.column_stack((point_x, np.zeros_like(point_x))),
                    np.column_stack((point_x, impostor.point_gaps)),
                ),
                axis=1,
            )
            np.testing.assert_allclose(
                point_stems.get_segments(), expected_point_segments, rtol=0, atol=1e-12
            )
            assert {to_hex(c) for c in to_rgba_array(point_stems.get_colors())} == {
                to_hex(colors.belief)
            }
            assert all(pattern is None for _, pattern in point_stems.get_linestyle())

            point_marks = one(ax, "point-gaps")
            assert isinstance(point_marks, Line2D)
            assert_shown(point_marks, "marks")
            np.testing.assert_allclose(
                point_marks.get_xdata(), point_x, rtol=0, atol=1e-12
            )
            np.testing.assert_allclose(
                point_marks.get_ydata(), impostor.point_gaps, rtol=0, atol=1e-12
            )
            assert point_marks.get_linestyle() == "None"
            assert point_marks.get_marker() == "o"
            assert to_hex(point_marks.get_markerfacecolor()) == to_hex(colors.belief)
            assert to_hex(point_marks.get_color()) == to_hex(colors.belief)

            legend = ax.get_legend()
            assert legend is not None
            assert legend._loc == Legend.codes["lower left"]
            legend_texts = [text.get_text() for text in legend.get_texts()]
            assert "blob centre" in legend_texts

            assert off_palette(fig, colors) == set()
        finally:
            plt.close(fig)

    large_gap_impostor = dataclasses.replace(
        impostor, twin_gaps=impostor.twin_gaps * 3.0
    )
    expected_large = 1.15 * float(np.max(np.abs(large_gap_impostor.twin_gaps)))
    assert expected_large > 1.15
    with style(theme) as colors:
        fig = point_comparison_figure(large_gap_impostor, colors)
        try:
            (ax,) = fig.axes
            assert ax.get_ylim() == pytest.approx((-expected_large, expected_large))
        finally:
            plt.close(fig)
