# ruff: noqa: E501  (pinned sentences are verbatim, one per line)
"""The Node-run core of site/match-clocks.js.

Its numbers are checked against the Python reference, and its action
transitions against literal expectations.
"""

import copy
import itertools
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from clocks._match_clocks import (
    WIDGET_TEXT,
    classify,
    format_residual,
    m_of,
    match_clocks_payload,
    reference_outside,
    reference_rates,
    reference_residuals,
    reference_state,
    state_from_residuals,
    x_of,
)
from clocks._replay import Replay, load_replay

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tests/js/match_clocks_core_runner.js"
CORE = ROOT / "site/match-clocks.js"
NODE = shutil.which("node")
nxt = math.nextafter
MASKS = [list(mask) for mask in itertools.product([False, True], repeat=3)]
CENTRE_ONLY = [False, True, False]
CENTRE_RIGHT = [False, True, True]
NONE_IN_USE = [False, False, False]
FOUR_DOTS = [(120, 156), (208, 182), (204, 183), (216, 192)]


def _node_problem() -> str | None:
    if NODE is None:
        return "node not found"
    out = subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout
    major = int(out.strip().lstrip("v").split(".")[0])
    return None if major >= 18 else f"node {out.strip()} is older than 18"


@pytest.fixture(scope="module", autouse=True)
def require_node() -> None:
    problem = _node_problem()
    if problem is None:
        return
    if os.environ.get("CLOCKS_REQUIRE_NODE") == "1":
        pytest.fail(f"{problem}; CLOCKS_REQUIRE_NODE=1 requires node 18 or later")
    pytest.skip(
        "node 18 or later not found; CI sets CLOCKS_REQUIRE_NODE=1 to require it"
    )


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(ROOT / "assets/replays/demo_1d.npz")


@pytest.fixture(scope="module")
def p(replay: Replay) -> dict:
    return match_clocks_payload(replay)


@pytest.fixture(scope="module")
def second(p: dict) -> dict:
    other = {
        "clocks": [-4.0, 1.0, 6.0],
        "track_offset": 1.5,
        "targets": [1.0, 1.0, 1.0],
        "sigma": 0.004,
        "weak_field_limit": 0.08,
        "centre": 1,
        "grid": {
            "x": {"offset": -120, "scale": 20, "count": 241},
            "m": {"offset": 20, "scale": 2000, "count": 221},
        },
        "examples": copy.deepcopy(p["examples"]),
        "text": copy.deepcopy(p["text"]),
    }
    assert x_of(150, other) == 1.5 and m_of(80, other) == 0.05
    assert not reference_outside(150, 80, other)
    other["targets"] = reference_rates(150, 80, other)
    return other


def _run_runner(
    tmp_path: Path, fixture: dict, *core: Path
) -> subprocess.CompletedProcess[str]:
    path = tmp_path / "fixture.json"
    path.write_text(json.dumps(fixture))
    command = [NODE, str(RUNNER), str(path), *map(str, core)]
    return subprocess.run(command, capture_output=True, text=True)


def run_node(tmp_path: Path, payloads: dict, **cases: list) -> dict:
    done = _run_runner(tmp_path, {"payloads": payloads, **cases})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _grid_pairs(payload: dict, step: int) -> list[tuple[int, int]]:
    x_count = payload["grid"]["x"]["count"]
    m_count = payload["grid"]["m"]["count"]
    return [divmod(k, m_count) for k in range(0, x_count * m_count, step)]


def _cases_for(name: str, payload: dict, pairs: list[tuple[int, int]]) -> dict:
    """Fixture cases and Python answers for pairs; rates only where valid."""
    outside = [reference_outside(i, j, payload) for i, j in pairs]
    valid = [pair for pair, bad in zip(pairs, outside) if not bad]
    z = {pair: reference_residuals(*pair, payload) for pair in valid}
    expected_states = [
        "outside" if bad else state_from_residuals(z[(i, j)], tuple(mask))
        for (i, j), bad in zip(pairs, outside)
        for mask in MASKS
    ]
    return {
        "outside": [{"p": name, "i": i, "j": j} for i, j in pairs],
        "expected_outside": outside,
        "valid": valid,
        "rates": [{"p": name, "i": i, "j": j} for i, j in valid],
        "expected_rates": [reference_rates(i, j, payload) for i, j in valid],
        "residuals": [{"p": name, "i": i, "j": j} for i, j in valid],
        "expected_residuals": [z[pair] for pair in valid],
        "states": [
            {"p": name, "i": i, "j": j, "inUse": mask}
            for i, j in pairs
            for mask in MASKS
        ],
        "expected_states": expected_states,
    }


def _assert_close(got: list[list[float]], want: list[list[float]]) -> None:
    assert len(got) == len(want)
    for g, w in zip(got, want):
        assert g == pytest.approx(w, abs=1e-12, rel=0)


def _check_pairs(tmp_path: Path, payloads: dict, name: str, pairs: list) -> None:
    c = _cases_for(name, payloads[name], pairs)
    out = run_node(
        tmp_path,
        payloads,
        **{k: c[k] for k in ("outside", "rates", "residuals", "states")},
    )
    assert out["outside"] == c["expected_outside"]
    assert out["states"] == c["expected_states"]
    _assert_close(out["rates"], c["expected_rates"])
    _assert_close(out["residuals"], c["expected_residuals"])


def test_grid_agrees_with_python(tmp_path, p):
    _check_pairs(tmp_path, {"d": p}, "d", _grid_pairs(p, 5))


def test_second_payload_agrees_with_python(tmp_path, second):
    _check_pairs(tmp_path, {"s": second}, "s", _grid_pairs(second, 11))


def _boundary_pairs(p: dict) -> list[tuple[int, int]]:
    limit = p["weak_field_limit"]
    d = p["track_offset"]
    pairs = []
    for i, j in _grid_pairs(p, 1):
        x, m = x_of(i, p), m_of(j, p)
        ratios = [m / math.sqrt((x - c) * (x - c) + d * d) for c in p["clocks"]]
        if any(abs(r - limit / 2) < 1e-9 for r in ratios):
            pairs.append((i, j))
    return pairs + [(112, 250), (112, 251), (109, 167)]


def test_weak_field_boundary_agrees_with_python(tmp_path, p):
    pairs = _boundary_pairs(p)
    assert not reference_outside(112, 250, p) and reference_outside(112, 251, p)
    assert not reference_outside(109, 167, p)
    assert (112, 250) in pairs
    c = _cases_for("d", p, pairs)
    out = run_node(
        tmp_path,
        {"d": p},
        **{k: c[k] for k in ("outside", "rates", "residuals", "states")},
        formatted=[{"p": "d", "i": i, "j": j, "k": p["centre"]} for i, j in c["valid"]],
    )
    assert out["outside"] == c["expected_outside"]
    assert out["states"] == c["expected_states"]
    _assert_close(out["rates"], c["expected_rates"])
    _assert_close(out["residuals"], c["expected_residuals"])
    want = [format_residual(z[p["centre"]]) for z in c["expected_residuals"]]
    assert out["formatted"] == want
    assert out["formatted"][c["valid"].index((109, 167))] == "+1.01"


SYNTHETIC_RESIDUALS = [
    [1.0, -1.0, 0.0],
    [-1.0, 0.0, 1.0],
    [nxt(1, 2), 0.0, 0.0],
    [0.0, nxt(-1, -2), 0.0],
    [0.0, 0.0, nxt(1, 2)],
    [nxt(1, 0), nxt(-1, 0), 0.0],
]


def test_states_from_synthetic_residuals(tmp_path, p):
    cases = [{"z": z, "inUse": mask} for z in SYNTHETIC_RESIDUALS for mask in MASKS]
    out = run_node(tmp_path, {"d": p}, states=cases)
    want = [state_from_residuals(c["z"], tuple(c["inUse"])) for c in cases]
    assert out["states"] == want
    first = out["states"][: len(MASKS)]
    assert first[MASKS.index([True, True, True])] == "fits"
    assert first[MASKS.index([True, False, False])] == "fits"
    assert first[MASKS.index([False, True, False])] == "fits"
    assert first[MASKS.index([False, False, True])] == "fits"


SCALARS = [
    1.0,
    -1.0,
    nxt(1, 2),
    nxt(1, 0),
    nxt(-1, -2),
    nxt(-1, 0),
    1.00116,
    -1.00116,
    0.0,
    -0.0,
    0.004,
    -0.004,
    -0.5,
]


def test_classify_and_format_agree_with_python(tmp_path, p):
    out = run_node(tmp_path, {"d": p}, classified=SCALARS, formatted=SCALARS)
    assert out["classified"] == [classify(z) for z in SCALARS]
    assert out["formatted"] == [format_residual(z) for z in SCALARS]
    assert out["classified"][:2] == [True, True]
    assert out["classified"][2] is False


def test_index_from_fraction(tmp_path, p):
    pairs = [
        (-0.5, 321, 0),
        (1.7, 321, 320),
        (0.35, 321, 112),
        (0.35125, 321, 112),
        (0.351875, 321, 113),
        (1.2, 241, 240),
        (0.5, 241, 120),
    ]
    cases = [{"f": f, "count": count} for f, count, _ in pairs]
    out = run_node(tmp_path, {"d": p}, indices=cases)
    assert out["indices"] == [want for _, _, want in pairs]


def test_conversion_reads_every_grid_field(tmp_path, p):
    synthetic = copy.deepcopy(p)
    synthetic["grid"] = {
        "x": {"offset": -50, "scale": 10, "count": 101},
        "m": {"offset": 3, "scale": 1000, "count": 50},
    }
    cases = [
        {"p": "s", "kind": "x", "index": 7},
        {"p": "s", "kind": "m", "index": 4},
        {"p": "d", "kind": "x", "index": 112},
        {"p": "d", "kind": "m", "index": 64},
    ]
    out = run_node(tmp_path, {"s": synthetic, "d": p}, conversions=cases)
    assert out["conversions"][:2] == [-4.3, 0.007]
    assert out["conversions"][:2] == [x_of(7, synthetic), m_of(4, synthetic)]
    assert out["conversions"][2:] == [x_of(112, p), m_of(64, p)]


def test_dots_cap_and_recency(tmp_path, p):
    first = [[k, 0] for k in range(500)]
    stages = [first, [[250, 0]], [[500, 0]], [[250, 1]]]
    out = run_node(tmp_path, {"d": p}, dots=[{"stages": stages}])
    after_fill, after_resave, after_new, after_sibling = out["dots"][0]
    keys = lambda dots: [dot["i"] for dot in dots]  # noqa: E731
    assert keys(after_fill) == list(range(500))
    assert keys(after_resave) == [*range(250), *range(251, 500), 250]
    assert len(after_resave) == 500 and keys(after_resave).count(250) == 1
    assert keys(after_new) == [*range(1, 250), *range(251, 500), 250, 500]
    assert keys(after_new)[0] == 1 and 0 not in keys(after_new)
    assert all(dot["j"] == 0 for dot in after_new)
    # A dot is keyed by (i, j): a sibling sharing i is a new dot, not a re-save.
    pairs = [(dot["i"], dot["j"]) for dot in after_sibling]
    assert pairs[-3:] == [(250, 0), (500, 0), (250, 1)]
    assert pairs == [(i, 0) for i in keys(after_new)[1:]] + [(250, 1)]


def _dots(pairs: list[tuple[int, int]]) -> list[dict]:
    return [{"i": i, "j": j} for i, j in pairs]


def test_dot_states_follow_the_clocks(tmp_path, p):
    dots = _dots(FOUR_DOTS)
    masks = [CENTRE_ONLY, CENTRE_RIGHT, CENTRE_ONLY, NONE_IN_USE]
    cases = [{"p": "d", "dots": dots, "inUse": mask} for mask in masks]
    out = run_node(tmp_path, {"d": p}, dotStates=cases)
    want = [
        [
            "filled" if reference_state(i, j, tuple(mask), p) == "fits" else "hollow"
            for i, j in FOUR_DOTS
        ]
        for mask in masks
    ]
    assert out["dotStates"] == want
    assert out["dotStates"] == [
        ["filled"] * 4,
        ["hollow", "filled", "filled", "filled"],
        ["filled"] * 4,
        ["hollow"] * 4,
    ]


def _saved(template: str, **values: object) -> str:
    return template.format(**values)


T = WIDGET_TEXT
SUMMARY_CASES = [
    ([], CENTRE_ONLY, T["saved_none"], ""),
    (
        [(120, 156)],
        CENTRE_ONLY,
        _saved(T["saved_one"], x="-2.00", m="0.0830"),
        _saved(T["surviving_one"], x="-2.00", m="0.0830"),
    ),
    (
        FOUR_DOTS,
        CENTRE_ONLY,
        _saved(
            T["saved_many"], count=4, x0="-2.00", x1="2.80", m0="0.0830", m1="0.1010"
        ),
        _saved(
            T["surviving_many"],
            count=4,
            x0="-2.00",
            x1="2.80",
            m0="0.0830",
            m1="0.1010",
        ),
    ),
    (
        [(120, 156), (208, 182)],
        CENTRE_RIGHT,
        _saved(
            T["saved_many"], count=2, x0="-2.00", x1="2.40", m0="0.0830", m1="0.0960"
        ),
        _saved(T["surviving_one"], x="2.40", m="0.0960"),
    ),
    (
        FOUR_DOTS,
        CENTRE_RIGHT,
        _saved(
            T["saved_many"], count=4, x0="-2.00", x1="2.80", m0="0.0830", m1="0.1010"
        ),
        _saved(
            T["surviving_many"], count=3, x0="2.20", x1="2.80", m0="0.0960", m1="0.1010"
        ),
    ),
    (
        [(120, 156)],
        CENTRE_RIGHT,
        _saved(T["saved_one"], x="-2.00", m="0.0830"),
        T["surviving_zero"],
    ),
    (
        FOUR_DOTS,
        NONE_IN_USE,
        _saved(
            T["saved_many"], count=4, x0="-2.00", x1="2.80", m0="0.0830", m1="0.1010"
        ),
        T["surviving_none_in_use"],
    ),
    ([], NONE_IN_USE, T["saved_none"], T["surviving_none_in_use"]),
]


def test_summary_text(tmp_path, p):
    cases = [
        {"p": "d", "dots": _dots(dots), "inUse": mask}
        for dots, mask, _, _ in SUMMARY_CASES
    ]
    out = run_node(tmp_path, {"d": p}, summaries=cases)
    want = [{"saved": s, "surviving": v} for _, _, s, v in SUMMARY_CASES]
    assert out["summaries"] == want


def test_state_sentence(tmp_path, p):
    guesses = [
        (208, 182, CENTRE_ONLY, T["state_fits_one"]),
        (208, 182, CENTRE_RIGHT, T["state_fits_many"]),
        (160, 27, CENTRE_ONLY, T["state_misses"]),
        (160, 64, NONE_IN_USE, T["state_none"]),
        (112, 251, NONE_IN_USE, T["state_outside"]),
    ]
    cases = [{"p": "d", "i": i, "j": j, "inUse": m} for i, j, m, _ in guesses]
    out = run_node(tmp_path, {"d": p}, stateSentences=cases)
    assert out["stateSentences"] == [text for *_, text in guesses]
    assert reference_state(160, 27, tuple(CENTRE_ONLY), p) == "misses"
    assert reference_state(208, 182, tuple(CENTRE_RIGHT), p) == "fits"


ANNOUNCEMENTS = [
    (
        1,
        [],
        "Step 1: x = 0.00, M = 0.0185. This guess misses at least one clock in use. No saved fits yet.",
    ),
    (
        2,
        [(160, 64)],
        "Step 2: x = 0.00, M = 0.0370. This guess fits the clock in use, within the noise. One saved fit still fits the clocks in use, at x = 0.00, M = 0.0370. One saved fit, at x = 0.00, M = 0.0370.",
    ),
    (
        3,
        [(160, 64), (120, 156)],
        "Step 3: x = -2.00, M = 0.0830. This guess fits the clock in use, within the noise. 2 saved fits still fit the clocks in use, x from -2.00 to 0.00, M from 0.0370 to 0.0830. 2 saved fits, x from -2.00 to 0.00, M from 0.0370 to 0.0830.",
    ),
]


def test_example_announce(tmp_path, p):
    assert [(e["i"], e["j"]) for e in p["examples"]] == [
        (160, 27),
        (160, 64),
        (120, 156),
    ]
    cases = [
        {"p": "d", "n": n, "dots": _dots(dots), "inUse": CENTRE_ONLY}
        for n, dots, _ in ANNOUNCEMENTS
    ]
    out = run_node(tmp_path, {"d": p}, announcements=cases)
    assert out["announcements"] == [text for *_, text in ANNOUNCEMENTS]
    rebuilt = [
        T["example_announce"].format(
            n=1,
            x="0.00",
            m="0.0185",
            state=T["state_misses"],
            surviving="",
            saved=T["saved_none"],
        ),
        T["example_announce"].format(
            n=2,
            x="0.00",
            m="0.0370",
            state=T["state_fits_one"],
            surviving=T["surviving_one"].format(x="0.00", m="0.0370"),
            saved=T["saved_one"].format(x="0.00", m="0.0370"),
        ),
        T["example_announce"].format(
            n=3,
            x="-2.00",
            m="0.0830",
            state=T["state_fits_one"],
            surviving=T["surviving_many"].format(
                count=2, x0="-2.00", x1="0.00", m0="0.0370", m1="0.0830"
            ),
            saved=T["saved_many"].format(
                count=2, x0="-2.00", x1="0.00", m0="0.0370", m1="0.0830"
            ),
        ),
    ]
    assert out["announcements"] == [re.sub(r"\s+", " ", s).strip() for s in rebuilt]


def test_guess_state_at_exact_cutoff(tmp_path, p):
    r = reference_rates(160, 64, p)
    sigma = 2.0**-8
    synthetic = copy.deepcopy(p)
    synthetic["sigma"] = sigma
    synthetic["targets"] = [r[0] - sigma, r[1] + sigma, r[2]]
    tighter = copy.deepcopy(synthetic)
    tighter["sigma"] = sigma / 2
    assert reference_residuals(160, 64, synthetic) == [1.0, -1.0, 0.0]
    all_in_use = [True, True, True]
    cases = [{"p": name, "i": 160, "j": 64, "inUse": all_in_use} for name in ("s", "t")]
    out = run_node(tmp_path, {"s": synthetic, "t": tighter}, states=cases)
    assert out["states"] == ["fits", "misses"]
    assert out["states"][0] == reference_state(160, 64, (True, True, True), synthetic)
    assert out["states"][1] == reference_state(160, 64, (True, True, True), tighter)


def _show(n: int) -> dict:
    return {"do": "show", "n": n}


def _slide(key: str, index: int) -> dict:
    return {"do": "slide", "key": key, "index": index}


def _toggle(k: int, checked: bool) -> dict:
    return {"do": "toggle", "k": k, "checked": checked}


CLEAR = {"do": "clear"}


def _drag_start(pointer_id: int, pointer_type: str, x: int = 0, y: int = 0) -> dict:
    start = {"do": "dragStart", "pointerId": pointer_id, "pointerType": pointer_type}
    return {**start, "x": x, "y": y}


def _drag_move(x: int, y: int) -> dict:
    return {"do": "dragMove", "x": x, "y": y}


def _drag_update(i: int) -> dict:
    return {"do": "dragUpdate", "i": i}


def _state(i: int, j: int, mask: list, dots: list, step: int) -> dict:
    return {"i": i, "j": j, "inUse": mask, "dots": _dots(dots), "step": step}


SHOW_SEQUENCE = [_show(1), _show(2), _show(3)]
KEYBOARD_ROUTE = [
    _show(3),
    _slide("i", 208),
    *[_slide("j", j) for j in range(157, 183)],
    _toggle(2, True),
    _toggle(2, False),
    CLEAR,
]
MISS_THEN_FIT = [_show(2), _slide("i", 172), _slide("i", 165)]
TOGGLE_NEVER_SAVES = [_show(2), CLEAR, _toggle(2, True), _toggle(2, False)]
CLEAR_AFTER_SHOW = [_show(2), CLEAR]
CLEAR_WITH_TWO_CLOCKS = [_show(2), _toggle(2, True), CLEAR]
SHOW_RESETS_CLOCKS = [_toggle(0, True), _toggle(2, True), _toggle(1, False), _show(2)]
MISS_WITH_TWO_CLOCKS = [_show(2), CLEAR, _toggle(2, True), _slide("i", 165)]
# Offsets from the start point (100, 200).
TOUCH_DRAG = [
    _drag_start(7, "touch", 100, 200),
    _drag_move(107, 200),
    _drag_move(108, 208),
    _drag_move(108, 191),
    _drag_move(108, 207),
    _drag_move(100, 250),
]
TOUCH_DRAG_LEFT = [_drag_start(8, "touch", 100, 200), _drag_move(92, 207)]
POINTER_STARTS = [
    _drag_start(1, "mouse"),
    _drag_start(2, "pen"),
    _drag_start(3, "touch"),
    _drag_start(4, ""),
]
# Moves and updates alternate, as on the page.
INTERLEAVED_DRAG = [
    _show(2),
    _drag_start(9, "touch", 100, 200),
    _drag_move(120, 200),
    _drag_update(161),
    _drag_move(121, 200),
    _drag_update(161),
]
MOUSE_DRAG = [
    _show(2),
    _drag_start(1, "mouse"),
    _drag_update(160),
    CLEAR,
    _drag_update(160),
    _drag_update(161),
    _drag_update(172),
]
DRAG_MISS_WITH_TWO_CLOCKS = [
    _show(2),
    CLEAR,
    _toggle(2, True),
    _drag_start(2, "mouse"),
    _drag_update(165),
]
ACTION_CASES = [
    SHOW_SEQUENCE,
    KEYBOARD_ROUTE,
    MISS_THEN_FIT,
    TOGGLE_NEVER_SAVES,
    CLEAR_AFTER_SHOW,
    CLEAR_WITH_TWO_CLOCKS,
    SHOW_RESETS_CLOCKS,
    MISS_WITH_TWO_CLOCKS,
    TOUCH_DRAG,
    TOUCH_DRAG_LEFT,
    POINTER_STARTS,
    INTERLEAVED_DRAG,
    MOUSE_DRAG,
    DRAG_MISS_WITH_TWO_CLOCKS,
]


def _transition_cases(*action_lists: list) -> list[dict]:
    return [{"p": "d", "actions": actions} for actions in action_lists]


def _transitions(tmp_path: Path, p: dict, *action_lists: list) -> list[dict]:
    cases = _transition_cases(*action_lists)
    return run_node(tmp_path, {"d": p}, transitions=cases)["transitions"]


def test_initial_state(tmp_path, p):
    (out,) = _transitions(tmp_path, p, [])
    assert out["initial"] == _state(160, 27, CENTRE_ONLY, [], 1)


def test_show_sequence(tmp_path, p):
    (out,) = _transitions(tmp_path, p, SHOW_SEQUENCE)
    results = out["results"]
    assert [r["message"] for r in results] == [text for *_, text in ANNOUNCEMENTS]
    assert [r["state"] for r in results] == [
        _state(160, 27, CENTRE_ONLY, [], 1),
        _state(160, 64, CENTRE_ONLY, [(160, 64)], 2),
        _state(120, 156, CENTRE_ONLY, [(160, 64), (120, 156)], 3),
    ]


def test_keyboard_route_names_survivors(tmp_path, p):
    (out,) = _transitions(tmp_path, p, KEYBOARD_ROUTE)
    on, off, cleared = out["results"][-3:]
    assert on["message"] == (
        "This guess fits every clock in use, within the noise. 12 saved fits still fit the clocks in use, x from 2.40 to 2.40, M from 0.0905 to 0.0960."
    )
    dots = [(dot["i"], dot["j"]) for dot in on["state"]["dots"]]
    assert len(dots) == 25
    survivors = [
        (i, j)
        for i, j in dots
        if reference_state(i, j, tuple(CENTRE_RIGHT), p) == "fits"
    ]
    xs = [x_of(i, p) for i, _ in survivors]
    ms = [m_of(j, p) for _, j in survivors]
    spans = (
        f"x from {min(xs):.2f} to {max(xs):.2f}, M from {min(ms):.4f} to {max(ms):.4f}."
    )
    assert f"{len(survivors)} saved fits still fit" in on["message"]
    assert on["message"].endswith(spans)
    assert off["message"] == (
        "This guess fits the clock in use, within the noise. 25 saved fits still fit the clocks in use, x from -2.00 to 2.40, M from 0.0830 to 0.0960."
    )
    assert off["state"] == _state(208, 182, CENTRE_ONLY, dots, 0)
    assert cleared["message"] == T["cleared"]
    assert cleared["state"] == _state(208, 182, CENTRE_ONLY, [], 0)


def test_slide_and_toggle_rules(tmp_path, p):
    miss_fit, toggled, clear, clear_two, reset, two_clocks = _transitions(
        tmp_path,
        p,
        MISS_THEN_FIT,
        TOGGLE_NEVER_SAVES,
        CLEAR_AFTER_SHOW,
        CLEAR_WITH_TWO_CLOCKS,
        SHOW_RESETS_CLOCKS,
        MISS_WITH_TWO_CLOCKS,
    )
    miss, fit = miss_fit["results"][1:]
    assert miss["message"] == T["state_misses"]
    assert miss["state"] == _state(172, 64, CENTRE_ONLY, [(160, 64)], 0)
    assert fit["message"] == T["state_fits_one"]
    assert fit["state"] == _state(165, 64, CENTRE_ONLY, [(160, 64), (165, 64)], 0)

    on, off = toggled["results"][2:]
    assert on["message"] == "This guess misses at least one clock in use."
    assert on["state"] == _state(160, 64, CENTRE_RIGHT, [], 0)
    assert off["message"] == "This guess fits the clock in use, within the noise."
    assert off["state"] == _state(160, 64, CENTRE_ONLY, [], 0)

    shown, cleared = clear["results"]
    assert cleared["message"] == T["cleared"]
    assert cleared["state"] == _state(160, 64, CENTRE_ONLY, [], 2)
    assert cleared["state"] == {**shown["state"], "dots": []}

    assert clear_two["results"][-1]["state"] == _state(160, 64, CENTRE_RIGHT, [], 0)

    masks = [r["state"]["inUse"] for r in reset["results"]]
    assert masks == [
        [True, True, False],
        [True, True, True],
        [True, False, True],
        CENTRE_ONLY,
    ]
    shown_again = reset["results"][-1]
    assert shown_again["message"] == ANNOUNCEMENTS[1][-1]
    assert shown_again["state"] == _state(160, 64, CENTRE_ONLY, [(160, 64)], 2)

    missed = two_clocks["results"][-1]
    assert missed["message"] == T["state_misses"]
    assert missed["state"] == _state(165, 64, CENTRE_RIGHT, [], 0)


def test_drag_rules(tmp_path, p):
    starts, touch, left, mouse, two_clocks = _transitions(
        tmp_path,
        p,
        POINTER_STARTS,
        TOUCH_DRAG,
        TOUCH_DRAG_LEFT,
        MOUSE_DRAG,
        DRAG_MISS_WITH_TWO_CLOCKS,
    )
    assert [r["drag"]["sideways"] for r in starts["results"]] == [
        True,
        True,
        False,
        True,
    ]
    assert starts["results"][0]["drag"] == {
        "id": 1,
        "x0": 0,
        "y0": 0,
        "sideways": True,
        "updates": 0,
    }

    moves = touch["results"][1:]
    assert [r["apply"] for r in moves] == [False, False, False, True, True]
    assert [r["drag"]["sideways"] for r in moves] == [False, False, False, True, True]
    assert [r["drag"]["id"] for r in touch["results"]] == [7] * 6
    assert left["results"][-1]["apply"] is True
    assert left["results"][-1]["drag"]["id"] == 8

    updates = mouse["results"][2:]
    first, cleared, again, moved, missed = updates
    assert [r["message"] for r in (first, again, moved, missed)] == [
        T["state_fits_one"],
        None,
        T["state_fits_one"],
        T["state_misses"],
    ]
    assert [r["drag"]["updates"] for r in updates] == [1, 1, 2, 3, 4]
    assert [r["drag"]["id"] for r in updates] == [1] * 5
    assert cleared["state"]["dots"] == []
    assert again["state"] == _state(160, 64, CENTRE_ONLY, [(160, 64)], 0)
    both = [(160, 64), (161, 64)]
    assert moved["state"] == _state(161, 64, CENTRE_ONLY, both, 0)
    assert missed["state"] == _state(172, 64, CENTRE_ONLY, both, 0)

    last = two_clocks["results"][-1]
    assert last["message"] == T["state_misses"]
    assert last["state"] == _state(165, 64, CENTRE_RIGHT, [], 0)
    assert last["drag"]["id"] == 2


def test_drag_updates_carry_through_moves(tmp_path, p):
    (out,) = _transitions(tmp_path, p, INTERLEAVED_DRAG)
    _, *drag = out["results"]
    assert [r["apply"] for r in drag] == [None, True, None, True, None]
    assert [r["drag"]["updates"] for r in drag] == [0, 0, 1, 1, 2]
    first, again = drag[2], drag[4]
    assert first["message"] == T["state_fits_one"]
    assert again["message"] is None


def test_transitions_do_not_mutate(tmp_path, p):
    for actions, out in zip(ACTION_CASES, _transitions(tmp_path, p, *ACTION_CASES)):
        assert [r["unchanged"] for r in out["results"]] == [True] * len(actions)


# Returns in site/match-clocks.js that the broken cores below rewrite.
SLIDE_RETURN = "return { state: next, message: sentenceFor(next, p) };"
CLEAR_RETURN = "return { state: { ...state, dots: [] }, message: p.text.cleared };"
MOVE_RETURN = "return { drag: { ...drag, sideways }, apply: sideways };"


@pytest.mark.parametrize(
    ("old", "new", "actions", "complaint"),
    [
        pytest.param(
            "return { state: next, message };",
            "return { state: next };",
            SHOW_SEQUENCE,
            'show: missing field "message"',
            id="show-message",
        ),
        pytest.param(
            'return { state: next, message: parts.filter((part) => part !== "").join(" ") };',
            "return { state: next };",
            CLEAR_WITH_TWO_CLOCKS,
            'toggle: missing field "message"',
            id="toggle-message",
        ),
        pytest.param(
            SLIDE_RETURN,
            "return { state: next, message: sentenceFor(next, p), extra: 1 };",
            MISS_THEN_FIT,
            'slide: unexpected field "extra"',
            id="slide-extra",
        ),
        pytest.param(
            SLIDE_RETURN,
            "return { message: sentenceFor(next, p) };",
            MISS_THEN_FIT,
            'slide: missing field "state"',
            id="slide-state",
        ),
        pytest.param(
            SLIDE_RETURN,
            "return { state: next, message: undefined };",
            MISS_THEN_FIT,
            'slide: undefined field "message"',
            id="slide-message-undefined",
        ),
        pytest.param(
            CLEAR_RETURN,
            "const cleared = { state: { ...state, dots: [] } };"
            " return state.inUse.filter(Boolean).length === 2"
            " ? cleared : { ...cleared, message: p.text.cleared };",
            CLEAR_WITH_TWO_CLOCKS,
            'clear: missing field "message"',
            id="clear-message",
        ),
        pytest.param(
            CLEAR_RETURN,
            "return Object.defineProperty({ state: { ...state, dots: [] } },"
            ' "message", { value: p.text.cleared, enumerable: false });',
            CLEAR_WITH_TWO_CLOCKS,
            'clear: missing field "message"',
            id="clear-message-hidden",
        ),
        pytest.param(
            MOVE_RETURN,
            f"if (drag.sideways) return {{ apply: sideways }}; {MOVE_RETURN}",
            INTERLEAVED_DRAG,
            'dragMove: missing field "drag"',
            id="move-drag",
        ),
        pytest.param(
            "drag: { ...drag, updates: drag.updates + 1 },",
            "",
            MOUSE_DRAG,
            'dragUpdate: missing field "drag"',
            id="update-drag",
        ),
        pytest.param(
            "return { id: pointerId, x0: x, y0: y, sideways, updates: 0 };",
            "return { id: pointerId, x0: x, y0: y, sideways };",
            MOUSE_DRAG,
            'dragStart: missing field "updates"',
            id="start-updates",
        ),
        pytest.param(
            "return { id: pointerId, x0: x, y0: y, sideways, updates: 0 };",
            "return { id: pointerId, x0: x, y0: y, sideways, updates: 0,"
            ' [Symbol("extra")]: 1 };',
            TOUCH_DRAG,
            'dragStart: unexpected field "Symbol(extra)"',
            id="start-symbol",
        ),
    ],
)
def test_the_runner_refuses_an_incomplete_result(
    tmp_path, p, old, new, actions, complaint
):
    source = CORE.read_text()
    assert source.count(old) == 1
    broken = tmp_path / "match-clocks.js"
    broken.write_text(source.replace(old, new))
    fixture = {"payloads": {"d": p}, "transitions": _transition_cases(actions)}

    done = _run_runner(tmp_path, fixture, broken)

    assert done.returncode != 0
    assert complaint in done.stderr


def test_the_runner_accepts_a_null_message(tmp_path, p):
    fixture = {"payloads": {"d": p}, "transitions": _transition_cases(MOUSE_DRAG)}

    done = _run_runner(tmp_path, fixture, CORE)

    assert done.returncode == 0, done.stderr
    (out,) = json.loads(done.stdout)["transitions"]
    # The second drag update, which does not move the guess.
    assert out["results"][4]["message"] is None
