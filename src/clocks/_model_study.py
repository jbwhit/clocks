"""The seed study behind "How Many Masses?": data fixed, only the filter seed varies.

Both cases reuse the packaged model-comparison demo's scenario, so the page's
runs differ from the animated clip only in the inference seed (and, for the
one-mass case, in the truth).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.figure import Figure
from numpy.typing import NDArray

from clocks import (
    InferenceConfig,
    MassConfig,
    NoiseConfig,
    PriorConfig,
    SimulationConfig,
    infer,
    simulate,
)
from clocks._demos import demo_model_comparison as demo
from clocks._replay import Replay
from clocks._style import Palette

MODEL_KS = demo.MODEL_KS
MAIN_SEEDS: tuple[int, ...] = tuple(range(30))
MAIN_PARTICLES = 2000
TENFOLD_SEEDS = (100, 101, 102, 103)
TENFOLD_PARTICLES = 20000
ONE_MASS_X = 1.5
ONE_MASS_M = 0.05
COUNT_WORDS = {1: "one mass", 2: "two masses", 3: "three masses"}
_SUM_TOLERANCE = 1e-9
_MAX_TENFOLD_RUNS = 4


@dataclass(frozen=True)
class Case:
    """A simulated truth, and how many masses it holds."""

    name: str
    truth: MassConfig
    true_k: int


@dataclass(frozen=True, eq=False)  # eq=False: it holds arrays
class Spread:
    """One block of runs: each candidate's median and range, and who led."""

    seeds: tuple[int, ...]
    n_particles: int
    rows: NDArray[np.float64]
    median: NDArray[np.float64]
    minimum: NDArray[np.float64]
    maximum: NDArray[np.float64]
    led: tuple[int, ...]


@dataclass(frozen=True)
class CaseStudy:
    """A case's runs at the page's budget and at ten times the particles."""

    case: Case
    main: Spread
    tenfold: Spread


def one_mass_case() -> Case:
    return Case(
        name="one mass",
        truth=MassConfig(
            positions=np.array([[ONE_MASS_X]]), masses=np.array([ONE_MASS_M])
        ),
        true_k=1,
    )


def two_mass_case() -> Case:
    packaged = demo.scenario()
    truth = MassConfig(
        positions=packaged.true_params[:2].reshape(2, 1),
        masses=packaged.true_params[2:],
    )
    return Case(name="two masses", truth=truth, true_k=2)


def run_case(case: Case, seeds: Sequence[int], n_particles: int) -> NDArray[np.float64]:
    """Posterior over each K, one row per inference seed, on one simulation."""
    packaged = demo.scenario()
    noise = NoiseConfig(packaged.noise_std)
    simulation = simulate(
        SimulationConfig(
            clock_array=packaged.clock_array,
            ground_truth=case.truth,
            noise=noise,
            n_observations=packaged.n_observations,
            seed=packaged.seed,
        )
    )
    rows = []
    for seed in seeds:
        result = infer(
            simulation.observations,
            InferenceConfig(
                clock_array=packaged.clock_array,
                noise=noise,
                prior=PriorConfig(*packaged.prior_ranges),
                n_particles=n_particles,
                n_masses=MODEL_KS,
                seed=seed,
            ),
        )
        rows.append([result.posterior_by_model[k] for k in MODEL_KS])
    return np.array(rows, dtype=np.float64)


def summarize(
    rows: NDArray[np.float64] | Sequence[Sequence[float]],
    seeds: Sequence[int],
    n_particles: int,
) -> Spread:
    """Median, range and leader counts of ``rows``, after checking every row.

    A run leads for the K with the largest probability; a tie goes to the
    lowest K (NumPy ``argmax``).
    """
    if len(rows) == 0:
        raise ValueError("no runs to summarize")
    values = np.asarray(rows, dtype=np.float64)
    if len(values) != len(seeds):
        raise ValueError(f"{len(values)} rows but {len(seeds)} seeds")
    if values.ndim != 2:
        raise ValueError(f"rows must be 2-D, got shape {values.shape}")
    if values.shape[1] != len(MODEL_KS):
        raise ValueError(
            f"rows have {values.shape[1]} columns, expected {len(MODEL_KS)}"
        )
    for seed, row in zip(seeds, values):
        _check_row(seed, row)
    leaders = np.bincount(values.argmax(axis=1), minlength=len(MODEL_KS))
    return Spread(
        seeds=tuple(seeds),
        n_particles=n_particles,
        rows=values,
        median=np.median(values, axis=0),
        minimum=values.min(axis=0),
        maximum=values.max(axis=0),
        led=tuple(int(n) for n in leaders),
    )


def model_spread_figure(study: CaseStudy, colors: Palette) -> Figure:
    """Each candidate count's probability over the runs, one band per count.

    Call it inside ``with style(theme) as colors:``. Circles are the main runs,
    ranked by value within each count so coincident runs form a strip; the line
    beneath them is their median; diamonds are the tenfold runs, in seed order.
    """
    if len(study.tenfold.rows) > _MAX_TENFOLD_RUNS:
        raise ValueError(
            f"{len(study.tenfold.rows)} tenfold runs, but a band holds "
            f"{_MAX_TENFOLD_RUNS}"
        )
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for column, k in enumerate(MODEL_KS):
        values = np.sort(study.main.rows[:, column], kind="stable")
        runs = len(values)
        ranks = np.arange(runs)
        offsets = 0.48 * ranks / (runs - 1) if runs > 1 else np.array([0.24])
        main = ax.plot(
            k - 0.38 + offsets,
            values,
            linestyle="none",
            marker="o",
            markersize=4,
            alpha=0.6,
            color=colors.belief,
            gid=f"main-runs-{k}",
        )[0]
        median = ax.plot(
            [k - 0.38, k + 0.10],
            [study.main.median[column]] * 2,
            color=colors.ink,
            linewidth=2,
            zorder=1.5,  # beneath the circles, so a strip of equal values shows
            gid=f"medians-{k}",
        )[0]
        tenfold = ax.plot(
            k + 0.18 + 0.08 * np.arange(len(study.tenfold.rows)),
            study.tenfold.rows[:, column],
            linestyle="none",
            marker="D",
            markersize=5,
            markeredgewidth=0,
            color=colors.belief_alt,
            gid=f"tenfold-runs-{k}",
        )[0]
    ax.set_xlim(0.5, 3.5)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xticks(list(MODEL_KS))
    ax.set_xticklabels(
        [f"K = {k}" + (" (true)" if k == study.case.true_k else "") for k in MODEL_KS]
    )
    ax.set_xlabel("number of masses")
    ax.set_ylabel("posterior probability")
    fig.legend(
        [main, median, tenfold],
        [
            f"{len(study.main.rows)} runs, {study.main.n_particles:,} particles",
            "median",
            f"{len(study.tenfold.rows)} runs, {study.tenfold.n_particles:,} particles",
        ],
        loc="outside upper center",
        ncol=3,
        frameon=False,
    )
    return fig


def study(case: Case) -> CaseStudy:
    """Run both budgets serially (about 80 s per case)."""
    main_rows = run_case(case, MAIN_SEEDS, MAIN_PARTICLES)
    tenfold_rows = run_case(case, TENFOLD_SEEDS, TENFOLD_PARTICLES)
    return CaseStudy(
        case=case,
        main=summarize(main_rows, MAIN_SEEDS, MAIN_PARTICLES),
        tenfold=summarize(tenfold_rows, TENFOLD_SEEDS, TENFOLD_PARTICLES),
    )


def spread_sentence(study: CaseStudy) -> str:
    s = study.main
    return (
        f"Over {len(s.seeds)} runs with {_n(s)} particles per candidate, the median "
        f"estimated probability, rounded to two decimals, was {_p(s.median[0])} for "
        f"one mass, {_p(s.median[1])} for two and {_p(s.median[2])} for three; the "
        f"runs ranged from {_p(s.minimum[0])} to {_p(s.maximum[0])}, "
        f"{_p(s.minimum[1])} to {_p(s.maximum[1])} "
        f"and {_p(s.minimum[2])} to {_p(s.maximum[2])}."
    )


def ranking_sentence(study: CaseStudy) -> str:
    m, t = study.main.led, study.tenfold.led
    return (
        f"One mass led in {m[0]} of the {len(study.main.seeds)} runs, two masses in "
        f"{m[1]} and three in {m[2]}; with {_n(study.tenfold)} particles, in {t[0]}, "
        f"{t[1]} and {t[2]} of {len(study.tenfold.seeds)}."
    )


def verdict_sentence(study: CaseStudy) -> str:
    """What the runs say ranks first, in one of three forms.

    Unanimous: one count led every run at both budgets. Majority: one count led
    more than half the runs at each budget, and another led at least one.
    Split: anything else.
    """
    leaders = [
        k for j, k in enumerate(MODEL_KS) if study.main.led[j] or study.tenfold.led[j]
    ]
    if len(leaders) == 1:
        return f"Every run, at both budgets, ranked {COUNT_WORDS[leaders[0]]} first."
    winner = _majority_winner(study)
    if winner is not None:
        others = [COUNT_WORDS[k] for k in leaders if k != winner]
        dissent = " and ".join(others) + (" also" if len(others) == 1 else " each also")
        return (
            f"Most runs at each budget ranked {COUNT_WORDS[winner]} first, but "
            f"{dissent} led in at least one run; these finite-particle estimates "
            "do not establish the exact ranking or the size of the gap."
        )
    words = [COUNT_WORDS[k] for k in leaders]
    listed = f"{', '.join(words[:-1])} and {words[-1]}"
    return (
        f"The runs disagree on which count ranks first: {listed} each led in at "
        "least one run."
    )


def _majority_winner(study: CaseStudy) -> int | None:
    """The count that led more than half the runs at each budget, or None."""
    for j, k in enumerate(MODEL_KS):
        if all(2 * s.led[j] > len(s.seeds) for s in (study.main, study.tenfold)):
            return k
    return None


def clip_sentence(study: CaseStudy, replay: Replay) -> str:
    _check_clip_replay(study, replay)
    s = study.main
    ks = [int(k) for k in replay.arrays["model_ks"]]
    last = replay.arrays["model_posterior"][-1]
    c2, c3 = last[ks.index(2)], last[ks.index(3)]
    return (
        f"The animated run above, inference seed {replay.meta['seed']}, ended at "
        f"{_p(c2)} for two masses and {_p(c3)} for three; the {len(s.seeds)} runs "
        f"below, at the same budget, ranged from {_p(s.minimum[1])} to "
        f"{_p(s.maximum[1])} for two masses."
    )


def _check_clip_replay(study: CaseStudy, replay: Replay) -> None:
    """Refuse a clip that is not this study's two-mass run at its budget."""
    meta = replay.meta
    expected = {
        "demo": "demo_model_comparison",
        "n_particles": study.main.n_particles,
        "n_observations": demo.scenario().n_observations,
    }
    for key, value in expected.items():
        if meta[key] != value:
            raise ValueError(f"clip {key} is {meta[key]!r}, expected {value!r}")
    if study.case.true_k != 2:
        raise ValueError(
            f"clip shows two masses, but the study's case is {study.case.name!r}"
        )


def _check_row(seed: int, row: NDArray[np.float64]) -> None:
    if not np.isfinite(row).all():
        raise ValueError(f"seed {seed}: non-finite value in {row.tolist()}")
    if (row < 0).any() or (row > 1).any():
        raise ValueError(f"seed {seed}: value outside [0, 1] in {row.tolist()}")
    if abs(row.sum() - 1.0) > _SUM_TOLERANCE:
        raise ValueError(f"seed {seed}: row sums to {row.sum()!r}, not 1")


def _p(probability: float) -> str:
    return format(probability, ".2f")


def _n(spread: Spread) -> str:
    return f"{spread.n_particles:,}"
