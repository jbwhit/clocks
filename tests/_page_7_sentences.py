"""Fixture studies for page 7's sentences, built with the real sentence copy.

Both the source pins on the page's prose patterns and the rendered-check
fixtures need page 7's eleven sentences, in rendered order, from studies whose
verdicts differ, and from the impersonator the page solves. These studies have
the page's seed counts and particle budgets, so the sentences carry ``2,000``
and ``20,000``.
"""

from dataclasses import replace
from pathlib import Path

from clocks._impersonator import (
    Impersonator,
    counting_sentence,
    demo_setup,
    impersonate,
    match_sentence,
    separation_sentence,
    world_sentence,
)
from clocks._model_study import (
    MAIN_PARTICLES,
    MAIN_SEEDS,
    TENFOLD_PARTICLES,
    TENFOLD_SEEDS,
    CaseStudy,
    clip_sentence,
    one_mass_case,
    ranking_sentence,
    spread_sentence,
    summarize,
    two_mass_case,
    verdict_sentence,
)
from clocks._replay import Replay, load_replay

CLIP_ARCHIVE = (
    Path(__file__).resolve().parents[1]
    / "assets"
    / "replays"
    / "demo_model_comparison.npz"
)


def _study(
    case_name: str, main: list[list[float]], tenfold: list[list[float]]
) -> CaseStudy:
    case = one_mass_case() if case_name == "one" else two_mass_case()
    return CaseStudy(
        case=case,
        main=summarize(main, MAIN_SEEDS, MAIN_PARTICLES),
        tenfold=summarize(tenfold, TENFOLD_SEEDS, TENFOLD_PARTICLES),
    )


def unanimous_one() -> CaseStudy:
    """One mass leads every run at both budgets: the unanimous verdict."""
    main = [[0.87, 0.11, 0.02]] * 20 + [[0.75, 0.18, 0.07]] * 10
    return _study("one", main, [[0.85, 0.13, 0.02]] * 4)


def majority_one() -> CaseStudy:
    """One mass leads most runs, two masses one: the majority verdict, one other."""
    main = [[0.8, 0.15, 0.05]] * 29 + [[0.3, 0.6, 0.1]]
    return _study("one", main, [[0.85, 0.13, 0.02]] * 4)


def majority_two_others_one() -> CaseStudy:
    """One mass leads most runs, the others one each: the majority verdict, two."""
    main = [[0.8, 0.15, 0.05]] * 28 + [[0.3, 0.6, 0.1], [0.2, 0.3, 0.5]]
    return _study("one", main, [[0.85, 0.13, 0.02]] * 4)


def split_two() -> CaseStudy:
    """Two masses lead at main, but half at tenfold: the split verdict, two."""
    main = [[0.0, 0.64, 0.36]] * 20 + [[0.0, 0.3, 0.7]] * 10
    tenfold = [[0.0, 0.6, 0.4]] * 2 + [[0.0, 0.34, 0.66]] * 2
    return _study("two", main, tenfold)


def unanimous_two() -> CaseStudy:
    """Two masses lead every run, rounding to 1.00: the unanimous verdict."""
    return _study("two", [[0.0, 0.996, 0.004]] * 30, [[0.0, 0.996, 0.004]] * 4)


def majority_two() -> CaseStudy:
    """Two masses lead most runs, three some: the majority verdict, as on page 7."""
    main = [[0.0, 0.64, 0.36]] * 28 + [[0.0, 0.3, 0.7]] * 2
    tenfold = [[0.0, 0.6, 0.4]] * 3 + [[0.0, 0.34, 0.66]]
    return _study("two", main, tenfold)


def three_way_split_one() -> CaseStudy:
    """One mass leads main without a majority: the split verdict, three leaders."""
    main = [[0.8, 0.15, 0.05]] * 14 + [[0.3, 0.6, 0.1]] * 9 + [[0.2, 0.3, 0.5]] * 7
    tenfold = [[0.85, 0.13, 0.02]] * 3 + [[0.3, 0.6, 0.1]]
    return _study("one", main, tenfold)


def clip_replay() -> Replay:
    return load_replay(CLIP_ARCHIVE)


def shipped_impersonator() -> Impersonator:
    """The world the page solves, with its sixth clock."""
    return impersonate(demo_setup())


def slower_impersonator() -> Impersonator:
    """The same world, read at a sixth clock where it ticks slower."""
    return impersonate(replace(demo_setup(), sixth=-3.5))


def sentences(
    one: CaseStudy, two: CaseStudy, replay: Replay, impersonator: Impersonator
) -> list[str]:
    """Page 7's eleven computed sentences, in rendered order: seven from the
    runs, then four from the solved world."""
    return [
        spread_sentence(one),
        ranking_sentence(one),
        verdict_sentence(one),
        clip_sentence(two, replay),
        spread_sentence(two),
        ranking_sentence(two),
        verdict_sentence(two),
        counting_sentence(impersonator),
        world_sentence(impersonator),
        match_sentence(impersonator),
        separation_sentence(impersonator),
    ]
