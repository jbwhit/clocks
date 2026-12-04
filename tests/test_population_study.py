import copy
import decimal
import json
import math
import statistics
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import matplotlib.colors
import matplotlib.pyplot as plt
import numpy as np
import pytest
from _population_fixtures import (
    encode,
    release_document,
    reproduction_document,
    stratum_passes,
)

import clocks._population_study as study
from clocks._population_study import (
    CaseOutcome,
    bands_sentence,
    compare_reproduction,
    load_population_study,
    load_reproduction,
    overall_rate,
    overall_sentence,
    population_study_figure,
    read_population_study,
    run_case,
    score,
    stratum_summary,
    wilson_interval,
)
from clocks._reliability import (
    RELIABILITY_RANGE_STRATUM_EDGES,
    generate_release_manifest,
    load_manifest,
)
from clocks._scenarios import ECHO_R_HEAD
from clocks._style import THEMES, style

_MANIFEST = generate_release_manifest()
ROOT = Path(__file__).resolve().parents[1]
CONTROLS = _MANIFEST["controls"]
ACCEPTANCE = _MANIFEST["acceptance"]
ZERO = (0.0, 0.0, 0.0)


def test_the_committed_release_loads(tmp_path: Path) -> None:
    assets = ROOT / "assets"
    manifest = load_manifest(assets / "echolocation_population_manifest.json")
    release = assets / "echolocation_population_study.json"
    assert len(read_population_study(release, manifest).cases) == 384

    document = json.loads(release.read_bytes())
    document["cases"][0]["mass_error"] += 0.01
    changed = tmp_path / release.name
    changed.write_bytes(encode(document))
    with pytest.raises(ValueError, match=r"cases\[0\]\.mass_error must be"):
        read_population_study(changed, manifest)


def test_records_carry_the_manifests_truth_position() -> None:
    assets = ROOT / "assets"
    manifest = load_manifest(assets / "echolocation_population_manifest.json")
    release = read_population_study(
        assets / "echolocation_population_study.json", manifest
    )
    assert tuple(case.truth_position for case in release.cases) == tuple(
        tuple(case["position"]) for case in manifest["cases"]
    )

    indices = [17, 100, 382]
    reproduction = load_reproduction(
        encode(reproduction_document(release_document(), indices)), _MANIFEST
    )
    assert tuple(case.truth_position for case in reproduction.cases) == tuple(
        tuple(_MANIFEST["cases"][i]["position"]) for i in indices
    )


def test_score_classifies_inclusively_at_both_cutoffs():
    m = 0.0
    assert score((1.0, 0, 0, m), ZERO, 0.0, ACCEPTANCE)[2] is True
    just_over = math.nextafter(1.0, 2.0)
    assert score((just_over, 0, 0, m), ZERO, 0.0, ACCEPTANCE)[2] is False
    assert score((0, 0, 0, 0.04), ZERO, 0.0, ACCEPTANCE)[2] is True
    assert (
        score((0, 0, 0, math.nextafter(0.04, 1.0)), ZERO, 0.0, ACCEPTANCE)[2] is False
    )


def test_score_uses_every_truth_coordinate_and_the_mass_sign():
    pos, mass, passed = score(
        (1.0, -2.25, 3.0, 0.03125), (0.5, -1.25, 2.0), 0.0625, ACCEPTANCE
    )
    assert pos == 1.5
    assert mass == 0.03125
    assert passed is False


def test_score_subtracts_in_ieee_not_decimal():
    mean = (1.0, 2**-26, 0.0, 0.0)
    pos, _, passed = score(mean, (-(2.0**-54), 0.0, 0.0), 0.0, ACCEPTANCE)
    assert pos == 1.0
    assert passed is True


# Derived from the scorer's rule on the development Mac; checked by CI on Linux.
_PINNED = [
    ((1.0, 2**-26, math.nextafter(2**-53, math.inf)), "0x1.0000000000000p+0"),
    ((0.6, 0.8, 0.0), "0x1.0000000000000p+0"),
    ((1.0, 2**-26, 2**-27), "0x1.0000000000001p+0"),
    # The 2**-30 case guards against math.hypot and reduced decimal precision.
    ((2**-30, 2**-56, 2**-83), "0x1.0000000000001p-30"),
    # The 2**-25 case guards against rounding up at reduced decimal precision.
    ((2**-25, 2**-51, 2**-78), "0x1.0000000000000p-25"),
    # This round-up case catches math.hypot and decimal precisions 17–36 and 39.
    ((1.0, 2**-26, float.fromhex("0x1.000000a273ea3p-53")), "0x1.0000000000001p+0"),
    # This round-down case catches decimal precisions 37 and 38.
    ((1.0, 2**-26, float.fromhex("0x1.fffffffff5d9cp-54")), "0x1.0000000000000p+0"),
]


@pytest.mark.parametrize(("residual", "expected_hex"), _PINNED)
def test_score_pins_exact_bits(residual, expected_hex):
    pos, _, _ = score((*residual, 0.0), ZERO, 0.0, ACCEPTANCE)
    assert pos.hex() == expected_hex


def test_score_differs_from_the_binary64_shortcut():
    x, y, z = 1.0, 2**-26, 2**-27
    shortcut = math.sqrt(x * x + y * y + z * z)
    assert shortcut.hex() == "0x1.0000000000000p+0"
    assert score((x, y, z, 0.0), ZERO, 0.0, ACCEPTANCE)[0].hex() != shortcut.hex()


def test_score_reads_its_cutoffs_from_acceptance():
    synthetic = {
        "position_error_max": 0.5,
        "mass_error_max": 0.01,
        "threshold_policy": "inclusive",
    }
    assert score((0.7, 0, 0, 0.0), ZERO, 0.0, synthetic)[2] is False
    assert score((0.7, 0, 0, 0.0), ZERO, 0.0, ACCEPTANCE)[2] is True
    assert score((0, 0, 0, 0.02), ZERO, 0.0, synthetic)[2] is False
    assert score((0, 0, 0, 0.02), ZERO, 0.0, ACCEPTANCE)[2] is True
    exclusive = {**synthetic, "threshold_policy": "exclusive"}
    with pytest.raises(ValueError, match="threshold_policy"):
        score((0, 0, 0, 0.0), ZERO, 0.0, exclusive)


@pytest.mark.parametrize(
    "preexisting_trap", [False, True], ids=["untrapped", "trapped"]
)
def test_score_ignores_the_callers_decimal_context(monkeypatch, preexisting_trap):
    args = ((1.0, 2**-26, 2**-27, 0.0), ZERO, 0.0, ACCEPTANCE)
    hostile = decimal.Context(
        prec=5, rounding=decimal.ROUND_CEILING, traps=[decimal.FloatOperation]
    )
    monkeypatch.setitem(
        decimal.DefaultContext.traps, decimal.FloatOperation, preexisting_trap
    )
    monkeypatch.setitem(decimal.DefaultContext.flags, decimal.Rounded, True)
    saved_default = decimal.DefaultContext.copy()
    saved_thread = decimal.getcontext()
    try:
        with decimal.localcontext():
            clean = score(*args)
        decimal.DefaultContext.prec = 5
        decimal.DefaultContext.rounding = decimal.ROUND_CEILING
        decimal.DefaultContext.traps[decimal.FloatOperation] = True
        decimal.DefaultContext.clear_flags()
        decimal.setcontext(hostile)
        flags_before = dict(decimal.getcontext().flags)
        result = score(*args)
        flags_after = dict(decimal.getcontext().flags)
    finally:
        decimal.DefaultContext.prec = saved_default.prec
        decimal.DefaultContext.rounding = saved_default.rounding
        decimal.DefaultContext.traps = saved_default.traps
        decimal.DefaultContext.flags = saved_default.flags
        decimal.setcontext(saved_thread)
    assert decimal.DefaultContext.traps[decimal.FloatOperation] is preexisting_trap
    assert decimal.DefaultContext.flags == saved_default.flags
    assert result == clean
    assert result[0].hex() == clean[0].hex()
    assert flags_before == flags_after


def test_wilson_interval_values():
    lo50, hi50 = wilson_interval(32, 64, confidence=0.5)
    lo95, hi95 = wilson_interval(32, 64)
    assert hi50 - lo50 < hi95 - lo95
    assert (lo50, hi50) == pytest.approx((0.457993, 0.542007), abs=1e-6)
    lo, hi = wilson_interval(0, 64)
    assert lo == 0.0
    assert hi == pytest.approx(0.056624, abs=1e-6)
    lo, hi = wilson_interval(64, 64)
    assert lo == pytest.approx(0.943376, abs=1e-6)
    assert hi == 1.0
    assert (lo95, hi95) == pytest.approx((0.381021, 0.618979), abs=1e-6)
    lo, hi = wilson_interval(32, 64, confidence=math.nextafter(1.0, 0.0))
    assert 0 < lo < 0.5 < hi < 1


@pytest.mark.parametrize(
    ("successes", "n", "confidence"),
    [
        (True, 64, 0.95),
        (1.0, 64, 0.95),
        (0, True, 0.95),
        (0, 64.0, 0.95),
        (0, 0, 0.95),
        (65, 64, 0.95),
        (-1, 64, 0.95),
        (0, 64, 1.0),
        (0, 64, 0.0),
        (0, 64, float("nan")),
    ],
)
def test_wilson_interval_rejects_bad_input(successes, n, confidence):
    with pytest.raises(ValueError):
        wilson_interval(successes, n, confidence)


def test_run_case_scores_a_non_release_truth(monkeypatch):
    calls = []

    def recorder(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(mean=np.array([3.6, 0.0, 0.0, 0.08]), passed=True)

    monkeypatch.setattr(study, "run_echolocation_case", recorder)
    seeds = (2**100 + 11, 2**100 + 12)
    outcome = run_case((2.5, 0.0, 0.0), 0.05, *seeds, CONTROLS, ACCEPTANCE)
    assert calls == [
        {
            "truth_position": (2.5, 0.0, 0.0),
            "truth_mass": 0.05,
            "observation_seed": seeds[0],
            "inference_seed": seeds[1],
            **CONTROLS,
        }
    ]
    assert set(CONTROLS) == {
        "n_observations",
        "noise_std",
        "n_particles",
        "ess_target",
        "rejuvenation_steps",
        "proposal_scale",
    }
    assert outcome == CaseOutcome(
        mean=(3.6, 0.0, 0.0, 0.08),
        position_error=1.1,
        mass_error=0.03,
        passed=False,
        scenario_passed=True,
    )


@pytest.mark.slow
def test_run_case_runs_a_real_non_release_case():
    position = (0.0, 0.0, 3.0 * ECHO_R_HEAD)
    outcome = run_case(position, 0.05, 7, 8, CONTROLS, ACCEPTANCE)
    assert all(math.isfinite(v) for v in outcome.mean)
    assert math.isfinite(outcome.position_error)
    assert math.isfinite(outcome.mass_error)
    assert outcome.passed is score(outcome.mean, position, 0.05, ACCEPTANCE)[2]


# --- readers, comparison and summaries -------------------------------------


def _ulp(value):
    return math.nextafter(value, math.inf)


def _set(path, value):
    def mutate(doc):
        target = doc
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value

    return mutate


def _drop(path):
    def mutate(doc):
        target = doc
        for key in path[:-1]:
            target = target[key]
        del target[path[-1]]

    return mutate


def _flip_both(doc):
    case = doc["cases"][0]
    case["passed"] = not case["passed"]
    case["scenario_passed"] = not case["scenario_passed"]


def _swap_cases(doc):
    doc["cases"][0], doc["cases"][1] = doc["cases"][1], doc["cases"][0]


def _case_mean_x(doc):
    return doc["cases"][0]["mean"][0]


_RELEASE = release_document()
# Case 0 passes and case 1 fails in the default fixture; case 64 is stratum 1.
_FAIL_ROW = next(i for i, c in enumerate(_RELEASE["cases"]) if not c["passed"])
_PASS_ROW = next(i for i, c in enumerate(_RELEASE["cases"]) if c["passed"])
assert (_PASS_ROW, _FAIL_ROW) == (0, 1)

_MUTATIONS = [
    ("unknown top-level", lambda d: d.update(extra=1), "unknown"),
    ("missing case field", _drop(["cases", 0, "mean"]), "missing"),
    ("status", _set(["status"], "reproduction"), "status"),
    ("manifest hash", _set(["manifest_semantic_sha256"], "0" * 64), "manifest_sem"),
    ("n_particles", _set(["controls", "n_particles"], 5999), "n_particles"),
    (
        "rejuvenation_steps bool",
        _set(["controls", "rejuvenation_steps"], True),
        "rejuvenation_steps",
    ),
    ("n_particles bool", _set(["controls", "n_particles"], True), "n_particles"),
    ("extra env key", _set(["environment", "host"], "x"), "unknown"),
    ("empty env value", _set(["environment", "python"], ""), "environment.python"),
    ("383 cases", lambda d: d["cases"].pop(), "384"),
    ("swapped order", _swap_cases, "case_index"),
    ("wrong case_id", _set(["cases", 0, "case_id"], "x"), "case_id"),
    (
        "range_r ulp",
        lambda d: d["cases"][0].update(range_r=_ulp(d["cases"][0]["range_r"])),
        "range_r",
    ),
    (
        "mass ulp",
        lambda d: d["cases"][0].update(mass=_ulp(d["cases"][0]["mass"])),
        "mass",
    ),
    ("mean mass zero", _set(["cases", 0, "mean", 3], 0.0), "mean"),
    ("mean mass negative zero", _set(["cases", 0, "mean", 3], -0.0), "mean"),
    ("mean mass negative", _set(["cases", 0, "mean", 3], -0.05), "mean"),
    ("mean of five", lambda d: d["cases"][0]["mean"].append(0.0), "mean"),
    ("mean int", _set(["cases", 0, "mean", 0], 1), "mean"),
    ("mean bool", _set(["cases", 0, "mean", 0], True), "mean"),
    # The int `passed` cases are also caught by the scorer's value check
    # (`1 is not True`), so only the scenario_passed reproduction cases below
    # isolate the type check.
    ("passed int on passing row", _set(["cases", 0, "passed"], 1), "passed"),
    ("passed int on failing row", _set(["cases", 1, "passed"], 0), "passed"),
    (
        "scenario_passed int on passing row",
        _set(["cases", 0, "scenario_passed"], 1),
        "scenario_passed",
    ),
    (
        "scenario_passed int on failing row",
        _set(["cases", 1, "scenario_passed"], 0),
        "scenario_passed",
    ),
    ("unknown case field", _set(["cases", 0, "extra"], 1), "unknown"),
    ("missing top-level field", _drop(["status"]), "missing"),
    ("missing environment field", _drop(["environment", "machine"]), "missing"),
    (
        "environment value not a string",
        _set(["environment", "os"], 5),
        "environment.os",
    ),
    (
        "revision 41 chars",
        _set(["generating_revision"], "a" * 41),
        "generating_revision",
    ),
    (
        "revision uppercase",
        _set(["generating_revision"], "A" * 40),
        "generating_revision",
    ),
    ("acceptance", _set(["acceptance", "position_error_max"], 2.0), "acceptance"),
    ("schema_version 2", _set(["schema_version"], 2), "schema_version"),
    ("schema_version float", _set(["schema_version"], 1.0), "schema_version"),
    ("schema_version bool", _set(["schema_version"], True), "schema_version"),
    ("study", _set(["study"], "other"), "study"),
    ("study_version 2", _set(["study_version"], 2), "study_version"),
    ("study_version bool", _set(["study_version"], True), "study_version"),
    ("case_index bool", _set(["cases", 0, "case_index"], False), "case_index"),
    ("stratum_index bool", _set(["cases", 64, "stratum_index"], True), "stratum_index"),
    ("stratum_index wrong", _set(["cases", 64, "stratum_index"], 0), "stratum_index"),
    ("revision malformed", _set(["generating_revision"], "ABC"), "generating_revision"),
    (
        "position_error ulp",
        lambda d: d["cases"][0].update(
            position_error=_ulp(d["cases"][0]["position_error"])
        ),
        "position_error",
    ),
    (
        "mass_error ulp",
        lambda d: d["cases"][0].update(mass_error=_ulp(d["cases"][0]["mass_error"])),
        "mass_error",
    ),
    ("both flags flipped", _flip_both, "passed"),
    (
        "scenario_passed flipped",
        lambda d: d["cases"][0].update(scenario_passed=False),
        "scenario_passed",
    ),
]


@pytest.mark.parametrize(
    ("mutate", "match"),
    [(m, p) for _, m, p in _MUTATIONS],
    ids=[name for name, _, _ in _MUTATIONS],
)
def test_the_release_reader_refuses_each_mutation(mutate, match):
    doc = copy.deepcopy(_RELEASE)
    mutate(doc)
    with pytest.raises(ValueError, match=match):
        load_population_study(encode(doc), _MANIFEST)


def test_the_reader_refuses_a_non_object_top_level():
    with pytest.raises(ValueError, match="object"):
        load_population_study(b"[]", _MANIFEST)
    with pytest.raises(ValueError, match="object"):
        load_reproduction(b"3", _MANIFEST)


@pytest.mark.parametrize("row", [0, 1], ids=["passing", "failing"])
def test_reproduction_scenario_passed_must_be_a_boolean(row):
    # Only the type check can refuse this: a reproduction's scenario_passed
    # is free, so no value comparison backs it up.
    doc = reproduction_document(_RELEASE, [0, 1])
    doc["cases"][row]["scenario_passed"] = 1 - row
    with pytest.raises(ValueError, match="scenario_passed"):
        load_reproduction(encode(doc), _MANIFEST)


def test_the_release_reader_refuses_bad_json_text():
    text = json.dumps(_RELEASE)
    duplicate = text.replace(
        '{"schema_version": 1,', '{"schema_version": 1, "schema_version": 1,', 1
    )
    assert duplicate != text
    with pytest.raises(ValueError, match="duplicate"):
        load_population_study(duplicate.encode(), _MANIFEST)
    nan = text.replace(f"{_case_mean_x(_RELEASE)!r}", "NaN", 1)
    assert "NaN" in nan
    with pytest.raises(ValueError, match="NaN"):
        load_population_study(nan.encode(), _MANIFEST)
    big = text.replace(f"{_case_mean_x(_RELEASE)!r}", "1e309", 1)
    with pytest.raises(ValueError, match="mean"):
        load_population_study(big.encode(), _MANIFEST)
    with pytest.raises(ValueError, match="invalid JSON"):
        load_population_study(b"{", _MANIFEST)


def test_negative_zero_is_accepted_as_a_zero_coordinate():
    doc = copy.deepcopy(_RELEASE)
    case = doc["cases"][0]
    truth = _MANIFEST["cases"][0]["position"]
    case["mean"][1] = -0.0
    pos, mass_error, passed = score(
        case["mean"], truth, _MANIFEST["cases"][0]["mass"], ACCEPTANCE
    )
    case.update(position_error=pos, mass_error=mass_error, passed=passed)
    case["scenario_passed"] = passed
    load_population_study(encode(doc), _MANIFEST)


def test_a_valid_release_loads(tmp_path):
    data = encode(_RELEASE)
    loaded = load_population_study(data, _MANIFEST)
    assert len(loaded.cases) == 384
    assert loaded.header["status"] == "release"
    assert loaded.cases[3].case_id == _MANIFEST["cases"][3]["case_id"]
    path = tmp_path / "study.json"
    path.write_bytes(data)
    assert read_population_study(path, _MANIFEST) == loaded


def _repro(indices, mutate=None):
    doc = reproduction_document(_RELEASE, indices)
    if mutate:
        mutate(doc)
    return encode(doc)


def test_reproduction_reader():
    indices = [0, 64, 128, 192, 256, 320]
    doc = reproduction_document(_RELEASE, indices)
    doc["cases"][1]["scenario_passed"] = not doc["cases"][1]["passed"]
    loaded = load_reproduction(encode(doc), _MANIFEST)
    assert [c.case_index for c in loaded.cases] == indices
    assert loaded.cases[1].scenario_passed is not loaded.cases[1].passed
    assert loaded.header["status"] == "reproduction"

    with pytest.raises(ValueError, match="status"):
        load_population_study(encode(doc), _MANIFEST)
    with pytest.raises(ValueError, match="status"):
        load_reproduction(encode(_RELEASE), _MANIFEST)
    with pytest.raises(ValueError, match="empty"):
        load_reproduction(_repro([]), _MANIFEST)
    with pytest.raises(ValueError, match="out of order"):
        load_reproduction(_repro([0, 0]), _MANIFEST)
    with pytest.raises(ValueError, match="out of order"):
        load_reproduction(_repro([64, 0]), _MANIFEST)
    with pytest.raises(ValueError, match="case_id"):
        load_reproduction(
            _repro([0], lambda d: d["cases"][0].update(case_id="nope")), _MANIFEST
        )
    with pytest.raises(ValueError, match="case_index"):
        load_reproduction(
            _repro([0], lambda d: d["cases"][0].update(case_index=384)), _MANIFEST
        )


def test_compare_reproduction():
    release_doc = release_document(lambda i: i % 3 == 0)
    release = load_population_study(encode(release_doc), _MANIFEST)
    indices = [0, 1, 2, 5]
    doc = reproduction_document(release_doc, indices)
    # Case 0: move x by +0.125 and mass by -0.005 and re-score.
    case = doc["cases"][0]
    truth = _MANIFEST["cases"][0]
    case["mean"][0] += 0.125
    case["mean"][3] -= 0.005
    pos, mass_error, passed = score(
        case["mean"], truth["position"], truth["mass"], ACCEPTANCE
    )
    case.update(position_error=pos, mass_error=mass_error, passed=passed)
    case["scenario_passed"] = passed
    # Case 1 (release failing): reproduction flips its verdict to passing.
    doc["cases"][1] = reproduction_document(release_document(lambda i: True), [1])[
        "cases"
    ][0]
    # Case 2: a scenario verdict that differs from its own passed.
    doc["cases"][2]["scenario_passed"] = not doc["cases"][2]["passed"]
    rows = compare_reproduction(load_reproduction(encode(doc), _MANIFEST), release)

    assert [r.case_id for r in rows] == [
        _MANIFEST["cases"][i]["case_id"] for i in indices
    ]
    first = rows[0]
    base = release.cases[0]
    assert first.mean_difference == (
        pytest.approx(0.125),
        0.0,
        0.0,
        pytest.approx(-0.005),
    )
    assert first.position_error_difference == pos - base.position_error != 0.0
    assert first.mass_error_difference == mass_error - base.mass_error != 0.0
    assert (rows[1].release_passed, rows[1].reproduction_passed) == (False, True)
    assert rows[2].reproduction_scenario_passed is not rows[2].reproduction_passed
    assert rows[2].release_scenario_passed is rows[2].release_passed
    assert rows[3].mean_difference == (0.0, 0.0, 0.0, 0.0)
    assert rows[3].position_error_difference == 0.0
    assert rows[3].mass_error_difference == 0.0
    assert rows[3].release_passed is release.cases[5].passed
    assert rows[3].release_scenario_passed is release.cases[5].scenario_passed


def test_stratum_summary_and_overall_rate():
    counts = (64, 60, 40, 20, 5, 0)
    summaries = stratum_summary(
        load_population_study(
            encode(release_document(stratum_passes(counts))), _MANIFEST
        )
    )
    assert len(summaries) == 6
    for index, (summary, k) in enumerate(zip(summaries, counts)):
        assert summary.lower == RELIABILITY_RANGE_STRATUM_EDGES[index]
        assert summary.upper == RELIABILITY_RANGE_STRATUM_EDGES[index + 1]
        assert (summary.n, summary.successes, summary.rate) == (64, k, k / 64)
        assert (summary.wilson_lower, summary.wilson_upper) == wilson_interval(k, 64)

    shifted = load_population_study(
        encode(release_document(stratum_passes(counts, offset=17))), _MANIFEST
    )
    assert stratum_summary(shifted) == summaries
    assert overall_rate(shifted) == pytest.approx(
        statistics.mean(s.rate for s in summaries), abs=1e-15
    )
    assert overall_rate(shifted) == pytest.approx(189 / 384)


def _loaded(counts):
    return load_population_study(
        encode(release_document(stratum_passes(counts))), _MANIFEST
    )


_TAIL = ", each with a nominal 95% pointwise Wilson interval."
_HEAD = "By range band, in head circumradii, the runs that passed were "


def test_sentences_are_the_exact_copy():
    mixed = _loaded((64, 60, 40, 20, 5, 0))
    assert bands_sentence(mixed) == (
        _HEAD
        + "2.00 to 2.52: 64/64 (0.94 to 1.00); 2.52 to 3.17: 60/64 (0.85 to 0.98); "
        "3.17 to 4.00: 40/64 (0.50 to 0.73); 4.00 to 5.04: 20/64 (0.21 to 0.43); "
        "5.04 to 6.35: 5/64 (0.03 to 0.17); 6.35 to 8.00: 0/64 (0.00 to 0.06)" + _TAIL
    )
    overall = (
        "Weighting the six bands equally, the stratified estimate of the success "
        "rate over the whole declared population is {}; the preregistered "
        "stratified-bootstrap interval for it is not computed."
    )
    assert overall_sentence(mixed) == overall.format("0.49")

    allpass = _loaded((64,) * 6)
    assert bands_sentence(allpass) == (
        _HEAD
        + "2.00 to 2.52: 64/64 (0.94 to 1.00); 2.52 to 3.17: 64/64 (0.94 to 1.00); "
        "3.17 to 4.00: 64/64 (0.94 to 1.00); 4.00 to 5.04: 64/64 (0.94 to 1.00); "
        "5.04 to 6.35: 64/64 (0.94 to 1.00); 6.35 to 8.00: 64/64 (0.94 to 1.00)" + _TAIL
    )
    assert overall_sentence(allpass) == overall.format("1.00")


@pytest.mark.parametrize("theme", THEMES)
def test_the_figure_draws_each_stratum(theme, request):
    counts = (64, 60, 40, 20, 5, 0)
    loaded = _loaded(counts)
    with style(theme) as colors:
        fig = population_study_figure(loaded, colors)
        request.addfinalizer(lambda: plt.close(fig))
        ax = fig.axes[0]
        by_gid = {a.get_gid(): a for a in ax.get_children() if a.get_gid()}
        edges = RELIABILITY_RANGE_STRATUM_EDGES
        for i, summary in enumerate(stratum_summary(loaded)):
            point = by_gid[f"rate-{i}"]
            np.testing.assert_allclose(
                point.get_xdata(), [math.sqrt(edges[i] * edges[i + 1])]
            )
            np.testing.assert_allclose(point.get_ydata(), [summary.rate])
            assert point.get_color() == colors.belief
            bar = by_gid[f"interval-{i}"]
            (segment,) = bar.get_segments()
            np.testing.assert_allclose(
                segment[:, 1], [summary.wilson_lower, summary.wilson_upper]
            )
            middle = math.sqrt(edges[i] * edges[i + 1])
            assert segment[0, 0] == segment[1, 0] == pytest.approx(middle)
            assert matplotlib.colors.same_color(bar.get_color()[0], colors.belief)
            label = by_gid[f"count-{i}"]
            assert label.get_text() == f"{counts[i]}/64"
            assert label.get_color() == colors.muted
            assert label.get_transform() == ax.get_xaxis_transform()
            assert label.get_position() == (pytest.approx(middle), 1.0)
            assert label.get_clip_on() is False
            assert label.get_va() == "bottom"
        assert ax.get_xscale() == "log"
        assert ax.get_xlim() == (2, 8)
        np.testing.assert_allclose(ax.get_xticks(), edges)
        assert [t.get_text() for t in ax.get_xticklabels()] == [
            "2.00",
            "2.52",
            "3.17",
            "4.00",
            "5.04",
            "6.35",
            "8.00",
        ]
        assert len(ax.get_xticks(minor=True)) == 0
        assert ax.get_ylim() == (-0.05, 1.05)
        np.testing.assert_allclose(ax.get_yticks(), [0, 0.25, 0.5, 0.75, 1])
        assert tuple(fig.get_size_inches()) == (7.5, 4.2)
        assert ax.get_xlabel() == "range (head circumradii)"
        assert ax.get_ylabel() == "success rate"
        edge_lines = [
            line
            for line in ax.get_lines()
            if line.get_gid() is None and len(set(line.get_xdata())) == 1
        ]
        assert sorted(
            float(line.get_xdata()[0]) for line in edge_lines
        ) == pytest.approx(sorted(edges))
        for line in edge_lines:
            assert line.get_color() == colors.grid


def test_importing_the_module_does_not_start_matplotlib():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys, clocks._population_study; print('matplotlib' in sys.modules)",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == "False"
