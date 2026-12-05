# ruff: noqa: E501  (the pinned widget text is verbatim, one entry per line)
import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from clocks._grid_posterior import clock_array_of
from clocks._match_clocks import (
    WIDGET_TEXT,
    classify,
    format_residual,
    m_of,
    match_clocks_payload,
    reference_outside,
    reference_residuals,
    reference_state,
    state_from_residuals,
    x_of,
)
from clocks._replay import Replay, load_replay
from clocks.physics import (
    WEAK_FIELD_LIMIT,
    MassConfig,
    PhysicsDomainError,
    clock_rates,
    clock_rates_batch,
)

nxt = math.nextafter
CENTRE_ONLY = (False, True, False)
CENTRE_RIGHT = (False, True, True)


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_1d.npz"
    )


@pytest.fixture(scope="module")
def p(replay: Replay) -> dict:
    return match_clocks_payload(replay)


def _with_box(replay: Replay, box: list[list[float]]) -> Replay:
    meta = copy.deepcopy(dict(replay.meta))
    meta["prior_ranges"] = box
    return Replay(meta=meta, arrays=replay.arrays)


def test_payload_matches_the_archive(replay):
    p = match_clocks_payload(replay)
    assert set(p) == {
        "clocks",
        "track_offset",
        "targets",
        "sigma",
        "weak_field_limit",
        "centre",
        "grid",
        "examples",
        "text",
    }
    assert p["clocks"] == [-5.0, 0.0, 5.0]
    assert p["track_offset"] == 1.0
    assert p["centre"] == 1
    assert p["sigma"] == replay.meta["noise_std"] == 0.005
    assert p["weak_field_limit"] == WEAK_FIELD_LIMIT
    assert p["grid"] == {
        "x": {"offset": -160, "scale": 20, "count": 321},
        "m": {"offset": 10, "scale": 2000, "count": 291},
    }
    assert p["text"] == WIDGET_TEXT
    truth = np.asarray(replay.arrays["true_params"], dtype=float)
    expected = clock_rates_batch(
        truth[:1].reshape(1, 1), truth[1:], clock_array_of(replay)
    )[0]
    assert p["targets"] == expected.tolist()
    assert json.loads(json.dumps(p)) == p


def test_grid_bounds_are_the_prior_box(p):
    assert x_of(0, p) == -8.0
    assert x_of(320, p) == 8.0
    assert m_of(0, p) == 0.005
    assert m_of(290, p) == 0.15


def test_box_edges_must_be_whole_grid_steps(replay):
    with pytest.raises(ValueError, match="-8.01"):
        match_clocks_payload(_with_box(replay, [[-8.01, 8], [0.005, 0.15]]))
    with pytest.raises(ValueError, match="0.0051"):
        match_clocks_payload(_with_box(replay, [[-8, 8], [0.0051, 0.15]]))


def test_grid_follows_another_aligned_box(replay):
    p = match_clocks_payload(_with_box(replay, [[-6, 6], [0.01, 0.12]]))
    assert p["grid"] == {
        "x": {"offset": -120, "scale": 20, "count": 241},
        "m": {"offset": 20, "scale": 2000, "count": 221},
    }
    assert p["examples"] == [
        {"i": 120, "j": 17},
        {"i": 120, "j": 54},
        {"i": 80, "j": 146},
    ]
    for axis in p["grid"].values():
        assert all(type(v) is int for v in axis.values())
    for example in p["examples"]:
        assert all(type(v) is int for v in example.values())


def test_canonical_conversion_is_exact_decimal(p):
    assert x_of(112, p) == -2.4
    assert m_of(250, p) == 0.13
    assert reference_outside(112, 250, p) is False
    assert reference_outside(112, 251, p) is True


def test_examples(p):
    assert p["examples"] == [
        {"i": 160, "j": 27},
        {"i": 160, "j": 64},
        {"i": 120, "j": 156},
    ]
    xs = [x_of(e["i"], p) for e in p["examples"]]
    ms = [m_of(e["j"], p) for e in p["examples"]]
    assert xs == [0, 0, -2]
    assert ms == [0.0185, 0.037, 0.083]
    states = [reference_state(e["i"], e["j"], CENTRE_ONLY, p) for e in p["examples"]]
    assert states == ["misses", "fits", "fits"]
    first = p["examples"][0]
    assert reference_residuals(first["i"], first["j"], p)[p["centre"]] > 2.0
    for e in p["examples"]:
        assert 0 <= e["i"] < 321 and 0 <= e["j"] < 291
        assert not reference_outside(e["i"], e["j"], p)


def test_reference_outside_agrees_with_physics(p, replay):
    clocks = clock_array_of(replay)
    pairs = [(i, j) for i in range(321) for j in range(291)][::7]
    for i, j in pairs:
        config = MassConfig(
            positions=np.array([[x_of(i, p)]]), masses=np.array([m_of(j, p)])
        )
        try:
            clock_rates(config, clocks)
            raised = False
        except PhysicsDomainError:
            raised = True
        assert reference_outside(i, j, p) is raised, (i, j)


def test_acceptance_points(p):
    assert x_of(208, p) == 2.4
    assert m_of(182, p) == 0.096
    assert reference_state(208, 182, CENTRE_ONLY, p) == "fits"
    assert reference_state(208, 182, CENTRE_RIGHT, p) == "fits"
    step3 = p["examples"][2]
    assert reference_state(step3["i"], step3["j"], CENTRE_RIGHT, p) == "misses"


def test_classify_and_format_at_the_cutoff():
    for z in (1.0, -1.0, nxt(1, 0), nxt(-1, 0)):
        assert classify(z) is True
    for z in (nxt(1, 2), nxt(-1, -2)):
        assert classify(z) is False
    expected = [
        (1.0, "+1.00"),
        (-1.0, "-1.00"),
        (nxt(1, 0), "+0.99"),
        (nxt(-1, 0), "-0.99"),
        (nxt(1, 2), "+1.01"),
        (nxt(-1, -2), "-1.01"),
        (-1.00116, "-1.01"),
        (0.0, "+0.00"),
        (-0.0, "+0.00"),
        (0.004, "+0.00"),
        (-0.004, "+0.00"),
        (-0.5, "-0.50"),
    ]
    for z, text in expected:
        assert format_residual(z) == text, z


def test_state_precedence(p):
    assert reference_state(112, 251, (False, False, False), p) == "outside"
    assert reference_state(160, 64, (False, False, False), p) == "none"
    assert state_from_residuals([1.0, -1.0, 0.0], (True, True, True)) == "fits"
    over = [nxt(1, 2), 0.0, 0.0]
    assert state_from_residuals(over, (True, False, False)) == "misses"
    assert state_from_residuals(over, (False, True, False)) == "fits"
    assert state_from_residuals(over, (False, False, False)) == "none"


def test_reachable_near_miss(p):
    assert x_of(109, p) == -2.55
    assert m_of(167, p) == 0.0885
    z = reference_residuals(109, 167, p)[p["centre"]]
    assert 1.001 < z < 1.002
    assert format_residual(z) == "+1.01"
    assert reference_state(109, 167, CENTRE_ONLY, p) == "misses"


def test_reference_follows_a_second_payload(p):
    other = copy.deepcopy(p)
    other["targets"] = [t + 0.01 for t in p["targets"]]
    assert reference_residuals(160, 64, other) != reference_residuals(160, 64, p)


_EXPECTED_TEXT = {
    "heading": "First, an example",
    "step1": "A light mass right under the centre clock, at x = 0. The centre clock's bar sits right of the band: the guess predicts a faster rate than the target, because a lighter mass slows a clock less.",
    "step2": "The same position, with the mass raised until the centre clock's bar sits in the band. This guess fits the target within the noise.",
    "step3": "The mass moved to x = -2 and raised until the bar is back in the band. A heavier mass farther away also fits the centre clock's target within the band: two very different worlds, and both fit the one clock. Worlds that give a clock exactly the same rate come next, under “Two worlds, one reading”.",
    "show_me": "Show me",
    "show_me_label": "Show me step {n}",
    "invite": "Now try guesses of your own with the centre clock alone, and watch the dots on the map. Then put the right clock in use.",
    "x_label": "Position x",
    "m_label": "Mass M",
    "x_value": "x = {x}",
    "m_value": "M = {m}",
    "rows_heading": "Predicted rate minus target rate, in noise standard deviations σ",
    "band_note": "The shaded band is ±1σ: a bar inside it is within the noise.",
    "clock_label": "Clock at x = {c}",
    "row_off": "{z}σ, not in use",
    "row_fits": "{z}σ, within the noise",
    "row_misses": "{z}σ, misses",
    "row_outside": "No rate: the guess is outside the model.",
    "map_heading": "Guesses that fitted every clock in use",
    "clear": "Clear dots",
    "cleared": "Dots cleared.",
    "state_outside": "Outside the model: this guess puts a clock past the weak-field limit.",
    "state_none": "No clock in use. Put a clock in use to compare.",
    "state_fits_one": "Fits the clock in use, within the noise.",
    "state_fits_many": "Fits every clock in use, within the noise.",
    "state_misses": "Misses at least one clock in use.",
    "example_announce": "Step {n}: x = {x}, M = {m}. {state} {surviving} {saved}",
    "saved_none": "No saved fits yet.",
    "saved_one": "One saved fit, at x = {x}, M = {m}.",
    "saved_many": "{count} saved fits, x from {x0} to {x1}, M from {m0} to {m1}.",
    "surviving_none_in_use": "No clock in use, so no saved fit is checked.",
    "surviving_zero": "None of the saved fits fits the clocks in use.",
    "surviving_one": "One still fits the clocks in use, at x = {x}, M = {m}.",
    "surviving_many": "{count} still fit the clocks in use, x from {x0} to {x1}, M from {m0} to {m1}.",
    "noscript": "The interactive needs JavaScript. The figure under “Which worlds survive”, further down, asks the same question of a noisy reading.",
}


def test_widget_text_is_pinned():
    assert WIDGET_TEXT == _EXPECTED_TEXT
    assert list(WIDGET_TEXT) == list(_EXPECTED_TEXT)


def test_widget_text_avoids_banned_words():
    for key, value in WIDGET_TEXT.items():
        if key not in {"noscript", "step3"}:
            assert "reading" not in value, key
        if key != "step3":
            assert "exact" not in value, key
        for banned in ("%", "outer", "inner"):
            assert banned not in value, (key, banned)
    assert WIDGET_TEXT["step3"].count("reading") == 1
    assert "“Two worlds, one reading”" in WIDGET_TEXT["step3"]
    assert WIDGET_TEXT["step3"].count("exact") == 1


def test_widget_text_positions_match_the_examples(p):
    assert f"at x = {x_of(160, p):g}" in WIDGET_TEXT["step1"]
    assert f"to x = {x_of(120, p):g}" in WIDGET_TEXT["step3"]


def test_clock_on_the_guess_is_outside_not_a_crash(p):
    flat = copy.deepcopy(p)
    flat["track_offset"] = 0.0
    i = 160  # x = 0, exactly on the centre clock
    assert reference_outside(i, 64, flat) is True
    assert reference_state(i, 64, CENTRE_ONLY, flat) == "outside"
    # Singular only for positive mass: physics, and JavaScript's 0/0, agree.
    flat["grid"]["m"]["offset"] = 0
    assert m_of(0, flat) == 0.0
    assert reference_outside(i, 0, flat) is False
