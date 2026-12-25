# ruff: noqa: E501  (pinned sentences are verbatim, one per line)
"""The Node-run core of site/match-clocks.js against the Python reference."""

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


def run_node(tmp_path: Path, payloads: dict, **cases: list) -> dict:
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"payloads": payloads, **cases}))
    done = subprocess.run(
        [NODE, str(RUNNER), str(fixture)], capture_output=True, text=True
    )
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
