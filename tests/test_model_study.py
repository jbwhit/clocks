"""Tests for the model-comparison seed study behind page 7."""

from dataclasses import replace
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, one
from matplotlib.markers import MarkerStyle

import clocks._model_study as model_study
from clocks import InferenceConfig, NoiseConfig
from clocks._demos import demo_model_comparison as demo
from clocks._model_study import (
    CaseStudy,
    clip_sentence,
    model_spread_figure,
    one_mass_case,
    ranking_sentence,
    run_case,
    spread_sentence,
    study,
    summarize,
    two_mass_case,
    verdict_sentence,
)
from clocks._style import THEMES, style


def _study(
    main_rows,
    tenfold_rows,
    main_particles=1500,
    tenfold_particles=12000,
    case=None,
):
    case = two_mass_case() if case is None else case
    return CaseStudy(
        case=case,
        main=summarize(main_rows, range(len(main_rows)), main_particles),
        tenfold=summarize(tenfold_rows, range(len(tenfold_rows)), tenfold_particles),
    )


def _replay(posterior_last_row, **meta):
    posterior = np.array([[0.9, 0.05, 0.05], list(posterior_last_row)])
    return SimpleNamespace(
        meta=meta,
        arrays={"model_ks": np.array([2, 3, 1]), "model_posterior": posterior},
    )


def _led_rows(counts):
    """Rows whose leading K is 1, 2 or 3 in the given numbers."""
    templates = ([0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8])
    return [row for row, count in zip(templates, counts) for _ in range(count)]


def test_summarize_reports_each_candidates_median_extremes_and_leads():
    rows = [[0.7, 0.2, 0.1], [0.5, 0.3, 0.2], [0.9, 0.08, 0.02], [0.1, 0.2, 0.7]]

    spread = summarize(rows, range(4), 2000)

    np.testing.assert_allclose(spread.median, [0.6, 0.2, 0.15])
    np.testing.assert_allclose(spread.minimum, [0.1, 0.08, 0.02])
    np.testing.assert_allclose(spread.maximum, [0.9, 0.3, 0.7])
    assert spread.led == (3, 0, 1)


def test_summarize_counts_a_tie_for_the_lower_count():
    assert summarize([[0.0, 0.5, 0.5]], [0], 2000).led == (0, 1, 0)


@pytest.mark.parametrize(
    "bad_row",
    [
        [np.nan, 0.5, 0.5],
        [-0.1, 0.1, 1.0],
        [0.5, 0.2, 0.2],
        [1.0 + 5e-10, 0.0, 0.0],
    ],
)
def test_summarize_refuses_a_failed_or_malformed_run(bad_row):
    with pytest.raises(ValueError, match="seed 9"):
        summarize([[0.6, 0.3, 0.1], bad_row], [7, 9], 2000)


@pytest.mark.parametrize(
    ("rows", "seeds", "message"),
    [
        ([], [], "no runs to summarize"),
        ([[0.6, 0.3, 0.1]] * 3, [1, 2], "3 rows but 2 seeds"),
        ([[0.5, 0.5]], [1], "rows have 2 columns, expected 3"),
        ([0.2, 0.3, 0.5], [1, 2, 3], r"rows must be 2-D, got shape \(3,\)"),
    ],
)
def test_summarize_refuses_inconsistent_shapes(rows, seeds, message):
    with pytest.raises(ValueError, match=f"^{message}$"):
        summarize(rows, seeds, 1500)


def test_spread_sentence_is_the_exact_copy():
    main = [
        [0.71, 0.18, 0.11],
        [0.52, 0.33, 0.15],
        [0.93, 0.05, 0.02],
        [0.20, 0.21, 0.59],
        [0.40, 0.47, 0.13],
    ]
    sentence = spread_sentence(_study(main, [[0.5, 0.3, 0.2]]))

    assert sentence == (
        "Over 5 runs with 1,500 particles per candidate, the median estimated "
        "probability, rounded to two decimals, was 0.52 for one mass, "
        "0.21 for two and 0.13 for three; the runs ranged from "
        "0.20 to 0.93, 0.05 to 0.47 "
        "and 0.02 to 0.59."
    )

    edge = spread_sentence(_study([[0.004, 0.0, 0.996], [0.004, 0.0, 0.996]], main))
    assert edge == (
        "Over 2 runs with 1,500 particles per candidate, the median estimated "
        "probability, rounded to two decimals, was 0.00 for one mass, "
        "0.00 for two and 1.00 for three; the runs ranged from "
        "0.00 to 0.00, 0.00 to 0.00 "
        "and 1.00 to 1.00."
    )


def test_ranking_sentence_is_the_exact_copy():
    sentence = ranking_sentence(_study(_led_rows((6, 3, 1)), _led_rows((0, 2, 5))))

    assert sentence == (
        "One mass led in 6 of the 10 runs, two masses in 3 and three in 1; "
        "with 12,000 particles, in 0, 2 and 5 of 7."
    )


MAJ = (
    "; these finite-particle estimates do not establish the exact ranking "
    "or the size of the gap."
)
SPLIT_ONE_TWO = (
    "The runs disagree on which count ranks first: one mass and two masses "
    "each led in at least one run."
)
SPLIT_ALL = (
    "The runs disagree on which count ranks first: one mass, two masses "
    "and three masses each led in at least one run."
)
CASES = [
    ((30, 0, 0), (4, 0, 0), "Every run, at both budgets, ranked one mass first."),
    ((0, 30, 0), (0, 4, 0), "Every run, at both budgets, ranked two masses first."),
    ((0, 0, 30), (0, 0, 4), "Every run, at both budgets, ranked three masses first."),
    # majority, one other: the page's own case, and a single dissenting run
    (
        (0, 28, 2),
        (0, 3, 1),
        "Most runs at each budget ranked two masses first, "
        "but three masses also led in at least one run" + MAJ,
    ),
    (
        (0, 30, 0),
        (0, 3, 1),
        "Most runs at each budget ranked two masses first, "
        "but three masses also led in at least one run" + MAJ,
    ),
    (
        (29, 1, 0),
        (4, 0, 0),
        "Most runs at each budget ranked one mass first, "
        "but two masses also led in at least one run" + MAJ,
    ),
    # majority, two others ("each")
    (
        (28, 1, 1),
        (4, 0, 0),
        "Most runs at each budget ranked one mass first, "
        "but two masses and three masses each also led in at least one run" + MAJ,
    ),
    # smallest strict main majority; dissenters from different budgets, listed
    # in MODEL_KS order although two masses dissent first at main
    (
        (0, 14, 16),
        (1, 0, 3),
        "Most runs at each budget ranked three masses first, "
        "but one mass and two masses each also led in at least one run" + MAJ,
    ),
    # split: exact half at main only; exact half at tenfold only
    ((15, 15, 0), (4, 0, 0), SPLIT_ONE_TWO),
    ((29, 1, 0), (2, 2, 0), SPLIT_ONE_TWO),
    # split: majority at tenfold only; majority at main only
    ((10, 10, 10), (3, 1, 0), SPLIT_ALL),
    ((20, 5, 5), (1, 1, 2), SPLIT_ALL),
    # split: a strict majority at each budget, for different counts
    ((6, 3, 1), (0, 2, 5), SPLIT_ALL),
]


@pytest.mark.parametrize(("main_counts", "tenfold_counts", "expected"), CASES)
def test_verdict_sentence_follows_the_leads(main_counts, tenfold_counts, expected):
    study_ = _study(_led_rows(main_counts), _led_rows(tenfold_counts))

    assert verdict_sentence(study_) == expected


def test_clip_sentence_compares_the_clip_with_the_main_range():
    main = [[0.2, 0.30, 0.5], [0.1, 0.45, 0.45], [0.3, 0.05, 0.65]]
    fixture = _study(main, [[0.5, 0.3, 0.2]])
    clip = _replay(
        (0.123, 0.877, 0.0),
        seed=7,
        demo="demo_model_comparison",
        n_particles=1500,
        n_observations=80,
    )

    assert clip_sentence(fixture, clip) == (
        "The animated run above, inference seed 7, ended at 0.12 for "
        "two masses and 0.88 for three; the 3 runs below, at the same "
        "budget, ranged from 0.05 to 0.45 for two masses."
    )


@pytest.mark.parametrize(
    ("meta_change", "case"),
    [
        ({"demo": "demo_density"}, None),
        ({"n_particles": 2000}, None),
        ({"n_observations": 25}, None),
        ({}, "one"),
    ],
)
def test_clip_sentence_refuses_a_mismatched_archive(meta_change, case):
    meta = {
        "seed": 7,
        "demo": "demo_model_comparison",
        "n_particles": 1500,
        "n_observations": 80,
    }
    meta.update(meta_change)
    fixture = _study(
        [[0.2, 0.3, 0.5]],
        [[0.5, 0.3, 0.2]],
        case=one_mass_case() if case == "one" else None,
    )

    with pytest.raises(ValueError):
        clip_sentence(fixture, _replay((0.1, 0.9, 0.0), **meta))


def test_cases_reuse_the_demos_scenario(monkeypatch):
    packaged = demo.scenario()
    two = two_mass_case()
    np.testing.assert_array_equal(
        two.truth.positions, packaged.true_params[:2].reshape(2, 1)
    )
    np.testing.assert_array_equal(two.truth.masses, packaged.true_params[2:])
    one = one_mass_case()
    np.testing.assert_array_equal(one.truth.positions, [[1.5]])
    np.testing.assert_array_equal(one.truth.masses, [0.05])
    assert (one.true_k, two.true_k) == (1, 2)
    assert (one.name, two.name) == ("one mass", "two masses")

    monkeypatch.setattr(
        demo, "scenario", lambda: replace(packaged, seed=7, n_observations=9)
    )
    simulated = []

    def record_simulate(config):
        simulated.append(config)
        return SimpleNamespace(observations=["observations"])

    monkeypatch.setattr(model_study, "simulate", record_simulate)
    monkeypatch.setattr(
        model_study,
        "infer",
        lambda *_: SimpleNamespace(posterior_by_model={1: 1, 2: 0, 3: 0}),
    )
    run_case(two, (0,), 10)

    assert [(c.seed, c.n_observations) for c in simulated] == [(7, 9)]


def test_run_case_wires_seeds_budget_data_and_settings(monkeypatch):
    packaged = demo.scenario()
    case = two_mass_case()
    simulated, inferred = [], []
    observations = object()

    def record_simulate(config):
        simulated.append(config)
        return SimpleNamespace(observations=observations)

    posteriors = {
        5: {1: 0.2, 2: 0.3, 3: 0.5},
        8: {1: 0.1, 2: 0.6, 3: 0.3},
    }

    def record_infer(obs, config):
        inferred.append((obs, config))
        return SimpleNamespace(posterior_by_model=posteriors[config.seed])

    monkeypatch.setattr(model_study, "simulate", record_simulate)
    monkeypatch.setattr(model_study, "infer", record_infer)

    rows = run_case(case, (5, 8), 321)

    np.testing.assert_array_equal(rows, [[0.2, 0.3, 0.5], [0.1, 0.6, 0.3]])
    assert len(simulated) == 1
    sim = simulated[0]
    assert sim.seed == 42
    assert sim.n_observations == 80
    assert sim.ground_truth is case.truth
    assert sim.noise.observation_std == 0.005
    np.testing.assert_array_equal(
        sim.clock_array.positions, packaged.clock_array.positions
    )
    assert sim.clock_array.track_offset == packaged.clock_array.track_offset

    defaults = InferenceConfig(
        clock_array=sim.clock_array,
        noise=NoiseConfig(0.005),
        prior=None,
        n_particles=1,
        n_masses=1,
    )
    assert [c.seed for _, c in inferred] == [5, 8]
    for obs, config in inferred:
        assert obs is observations
        assert config.n_particles == 321
        assert config.n_masses == (1, 2, 3)
        assert config.prior.position_range == (-8.0, 8.0)
        assert config.prior.mass_range == (0.005, 0.15)
        assert config.clock_array is sim.clock_array
        assert config.noise.observation_std == 0.005
        assert config.resampling == defaults.resampling
        assert config.ess_target == defaults.ess_target
        assert config.rejuvenation_steps == defaults.rejuvenation_steps
        assert config.proposal_scale == defaults.proposal_scale


def test_study_runs_both_budgets_with_their_seeds(monkeypatch):
    case = two_mass_case()
    calls = []
    outputs = [
        np.array([[0.6, 0.3, 0.1], [0.2, 0.5, 0.3]] * 15),
        np.array([[0.1, 0.1, 0.8]] * 4),
    ]

    def record_run(case_, seeds, n_particles):
        calls.append((case_, tuple(seeds), n_particles))
        return outputs[len(calls) - 1]

    monkeypatch.setattr(model_study, "run_case", record_run)

    result = study(case)

    assert calls == [
        (case, tuple(range(30)), 2000),
        (case, (100, 101, 102, 103), 20000),
    ]
    assert result.case is case
    assert result.main.n_particles == 2000
    assert result.main.seeds == tuple(range(30))
    np.testing.assert_array_equal(result.main.rows, outputs[0])
    assert result.tenfold.n_particles == 20000
    assert result.tenfold.seeds == (100, 101, 102, 103)
    np.testing.assert_array_equal(result.tenfold.rows, outputs[1])


@pytest.mark.slow
@pytest.mark.parametrize("make_case", [one_mass_case, two_mass_case])
def test_each_case_runs_on_a_small_block(make_case):
    case = make_case()

    rows = run_case(case, range(5), 2000)

    assert rows.shape == (5, 3)
    assert np.isfinite(rows).all()
    np.testing.assert_allclose(rows.sum(axis=1), 1.0, atol=1e-9)
    median = summarize(rows, range(5), 2000).median
    if case.true_k == 1:
        assert median[0] > median[1] > median[2]
    else:
        assert median[0] < 1e-3


_FIGURE_MAIN = [
    [0.52, 0.31, 0.17],
    [0.11, 0.62, 0.27],
    [0.33, 0.14, 0.53],
    [0.21, 0.44, 0.35],
    [0.43, 0.23, 0.34],
]
_FIGURE_TENFOLD = [
    [0.08, 0.72, 0.20],
    [0.04, 0.66, 0.30],
    [0.02, 0.79, 0.19],
    [0.06, 0.58, 0.36],
]


def _draw(study_, theme="light"):
    with style(theme) as colors:
        fig = model_spread_figure(study_, colors)
    return fig, colors


def test_the_figure_draws_exactly_the_studys_values():
    study_ = _study(_FIGURE_MAIN, _FIGURE_TENFOLD)
    fig, _ = _draw(study_)
    ax = fig.axes[0]
    assert tuple(fig.get_size_inches()) == (7.5, 4.2)
    assert ax.get_ylabel() == "posterior probability"
    assert list(ax.get_xticks()) == [1, 2, 3]
    assert ax.get_xlim() == (0.5, 3.5)
    assert ax.get_ylim() == (-0.05, 1.05)
    for k_index, k in enumerate((1, 2, 3)):
        main = one(fig, f"main-runs-{k}")
        tenfold = one(fig, f"tenfold-runs-{k}")
        median = one(fig, f"medians-{k}")
        pairs = sorted(zip(*main.get_data()))
        want = list(
            zip(
                [k - 0.38 + 0.48 * r / 4 for r in range(5)],
                sorted(study_.main.rows[:, k_index]),
            )
        )
        np.testing.assert_allclose(pairs, want)
        np.testing.assert_allclose(
            list(zip(*tenfold.get_data())),
            [(k + 0.18 + 0.08 * i, study_.tenfold.rows[i, k_index]) for i in range(4)],
        )
        np.testing.assert_allclose(median.get_xdata(), [k - 0.38, k + 0.10])
        np.testing.assert_allclose(
            median.get_ydata(), [study_.main.median[k_index]] * 2
        )
        for marks in (main, tenfold):
            assert marks.get_linestyle() == "None"
            assert_shown(marks, "marks")
        assert main.get_alpha() == 0.6
        assert main.get_markersize() == 4
        assert tenfold.get_alpha() in (None, 1.0)
        assert tenfold.get_markersize() == 5
        assert_shown(median, "line")
        assert median.get_linestyle() == "-"
        assert median.get_linewidth() > 0
        for line in (main, tenfold, median):
            xs = np.asarray(line.get_xdata())
            assert ((xs >= k - 0.45) & (xs <= k + 0.45)).all()
    plt.close(fig)


def test_the_figure_refuses_more_tenfold_runs_than_it_has_room_for():
    five = [*_FIGURE_TENFOLD, [0.03, 0.77, 0.20]]
    study_ = _study(_FIGURE_MAIN, five)
    with style("light") as colors, pytest.raises(ValueError, match="holds 4"):
        model_spread_figure(study_, colors)


@pytest.mark.parametrize(
    ("case", "labels"),
    [
        (two_mass_case(), ["K = 1", "K = 2 (true)", "K = 3"]),
        (one_mass_case(), ["K = 1 (true)", "K = 2", "K = 3"]),
    ],
)
def test_the_figure_labels_its_counts_and_truth(case, labels):
    fig, _ = _draw(_study(_FIGURE_MAIN, _FIGURE_TENFOLD, case=case))
    ax = fig.axes[0]
    fig.canvas.draw()
    assert [t.get_text() for t in ax.get_xticklabels()] == labels
    assert ax.get_xlabel() == "number of masses"
    legend = fig.legends[0]
    assert [t.get_text() for t in legend.get_texts()] == [
        "5 runs, 1,500 particles",
        "median",
        "4 runs, 12,000 particles",
    ]
    box, axes_box = legend.get_window_extent(), ax.get_window_extent()
    assert box.y0 >= axes_box.y1
    assert box.y1 <= fig.bbox.y1
    plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_the_legend_handles_match_their_labels(theme):
    fig, colors = _draw(_study(_FIGURE_MAIN, _FIGURE_TENFOLD), theme)
    legend = fig.legends[0]
    main, median, tenfold = legend.legend_handles
    assert (main.get_color(), main.get_marker()) == (colors.belief, "o")
    assert median.get_color() == colors.ink
    assert median.get_marker() in ("None", "", None)
    assert (tenfold.get_color(), tenfold.get_marker()) == (colors.belief_alt, "D")
    plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_the_figure_uses_its_palette_roles(theme):
    fig, colors = _draw(_study(_FIGURE_MAIN, _FIGURE_TENFOLD), theme)
    for k in (1, 2, 3):
        main = one(fig, f"main-runs-{k}")
        tenfold = one(fig, f"tenfold-runs-{k}")
        median = one(fig, f"medians-{k}")
        assert (main.get_color(), main.get_marker()) == (colors.belief, "o")
        assert (tenfold.get_color(), tenfold.get_marker()) == (colors.belief_alt, "D")
        assert median.get_color() == colors.ink
    plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_each_median_line_lies_beneath_its_runs(theme):
    """A strip of equal values stays visible: the median line never covers it."""
    fig, _ = _draw(_study([[0.0, 0.4, 0.6]] * 30, [[0.0, 0.5, 0.5]] * 4), theme)
    for k in (1, 2, 3):
        median = one(fig, f"medians-{k}")
        main = one(fig, f"main-runs-{k}")
        assert median.get_zorder() < main.get_zorder(), k
    plt.close(fig)


@pytest.mark.parametrize("theme", THEMES)
def test_coincident_runs_stay_visible(theme):
    main_rows = [[0.0, 0.4, 0.6]] * 30
    tenfold_rows = [[0.0, 0.5, 0.5]] * 4
    fig, _ = _draw(_study(main_rows, tenfold_rows), theme)
    ax = fig.axes[0]
    fig.canvas.draw()
    to_pixels = ax.transData.transform
    x_low, x_high = ax.get_xlim()
    y_low, y_high = ax.get_ylim()
    diamond = MarkerStyle("D")
    unit_width = (
        diamond.get_path().transformed(diamond.get_transform()).get_extents().width
    )
    for k in (1, 2, 3):
        main = one(fig, f"main-runs-{k}")
        tenfold = one(fig, f"tenfold-runs-{k}")
        assert tenfold.get_markeredgewidth() == 0
        drawn = unit_width * tenfold.get_markersize() * fig.dpi / 72
        drawn += tenfold.get_markeredgewidth() * fig.dpi / 72
        ten_px = to_pixels(np.column_stack(tenfold.get_data()))
        assert (np.diff(ten_px[:, 0]) - drawn >= 3).all()
        main_px = to_pixels(np.column_stack(main.get_data()))
        assert (np.diff(np.sort(main_px[:, 0])) >= 1.5).all()
        for line in (main, tenfold):
            xs, ys = (np.asarray(v) for v in line.get_data())
            assert ((xs > x_low) & (xs < x_high) & (ys > y_low) & (ys < y_high)).all()
    lone, _ = _draw(_study([[0.2, 0.5, 0.3]], _FIGURE_TENFOLD), theme)
    for k in (1, 2, 3):
        assert list(one(lone, f"main-runs-{k}").get_xdata()) == pytest.approx(
            [k - 0.14]
        )
    plt.close(fig)
    plt.close(lone)
