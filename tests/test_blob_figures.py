import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, off_palette, one
from matplotlib.collections import LineCollection, PathCollection
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from numpy.typing import NDArray

from clocks import _blob_figures
from clocks._blob_figures import (
    RIDGE_SIZE,
    TWIN_PROFILE,
    TWIN_PROFILES_SIZE,
    joint_gap,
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
from clocks.physics import clock_rates_density_gaussian
from clocks.types import ClockArray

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
