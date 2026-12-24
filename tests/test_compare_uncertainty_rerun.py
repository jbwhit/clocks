"""Tests for the step-3 uncertainty rerun record and comparison script."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

import pytest
from _uncertainty_fixtures import (
    MANIFEST,
    OTHER_REVISION,
    RELEASE_BYTES,
    REVISION,
    diagnostic_document,
    encode,
)

from clocks._uncertainty_diagnostic import load_uncertainty_diagnostic

ROOT = Path(__file__).resolve().parents[1]
COMMITTED_RERUN_PATH = (
    ROOT / "docs" / "audits" / "2026-12-23-uncertainty-rerun" / "rerun_population.json"
)
EXPECTED_VERIFIER_SHA256 = (
    "a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc"
)

_SCRIPT = ROOT / "scripts" / "compare_uncertainty_rerun.py"
_SPEC = importlib.util.spec_from_file_location("compare_uncertainty_rerun", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
compare = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = compare
_SPEC.loader.exec_module(compare)


def _rerun_from_diagnostic_doc(
    doc: Mapping[str, object],
) -> list[dict[str, object]]:
    """Build a synthetic verifier-format rerun list matching ``doc``."""
    cases = cast(Sequence[Mapping[str, object]], doc["cases"])
    records: list[dict[str, object]] = []
    for case in cases:
        r_lo = float(cast(float, case["radial_95_lower"]))
        r_hi = float(cast(float, case["radial_95_upper"]))
        r_mid = 0.5 * (r_lo + r_hi)
        records.append(
            {
                "case_id": str(case["case_id"]),
                "mean": list(cast(Sequence[float], case["mean"])),
                "r_q": [r_lo, r_mid, r_mid, r_mid, r_hi],
                "marg95_lo": list(cast(Sequence[float], case["marginal_95_lower"])),
                "marg95_hi": list(cast(Sequence[float], case["marginal_95_upper"])),
                "r_cov95": bool(case["radial_95_covered"]),
                "marg95": list(cast(Sequence[bool], case["marginal_95_covered"])),
                "covered_3sigma": bool(case["covered_3sigma"]),
            }
        )
    return records


def _verdict_line(stdout: str) -> str:
    lines = [line for line in stdout.splitlines() if line.startswith("verdict:")]
    assert len(lines) == 1, f"expected one verdict line in stdout:\n{stdout}"
    return lines[0]


def _run_main_variant(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    diag_doc: Mapping[str, object],
    rerun_records: Sequence[Mapping[str, Any]],
    *,
    revision: str = REVISION,
    patch_sha: bool = True,
    expected_sha: str | None = None,
    rerun_bytes_override: bytes | None = None,
) -> tuple[int, str, str, str, str]:
    diag_path = tmp_path / f"{name}_diagnostic.json"
    rerun_path = tmp_path / f"{name}_rerun.json"
    diag_bytes = encode(diag_doc)
    rerun_bytes = (
        rerun_bytes_override
        if rerun_bytes_override is not None
        else json.dumps(rerun_records).encode("utf-8")
    )
    diag_path.write_bytes(diag_bytes)
    rerun_path.write_bytes(rerun_bytes)
    diag_digest = hashlib.sha256(diag_bytes).hexdigest()
    rerun_digest = hashlib.sha256(rerun_bytes).hexdigest()
    with monkeypatch.context() as scoped:
        if expected_sha is not None:
            scoped.setattr(compare, "RERUN_SHA256", expected_sha)
        elif patch_sha:
            scoped.setattr(compare, "RERUN_SHA256", rerun_digest)
        code = compare.main([str(diag_path), str(rerun_path), "--revision", revision])
    captured = capsys.readouterr()
    return code, captured.out, captured.err, diag_digest, rerun_digest


# --- committed rerun record ------------------------------------------------


def test_committed_rerun_is_the_verifiers() -> None:
    """The only test of the real committed digest and manifest membership."""
    raw = COMMITTED_RERUN_PATH.read_bytes()
    assert compare.RERUN_SHA256 == EXPECTED_VERIFIER_SHA256
    assert hashlib.sha256(raw).hexdigest() == compare.RERUN_SHA256

    records = json.loads(raw)
    assert isinstance(records, list)
    rerun_ids = [record["case_id"] for record in records]
    manifest_ids = [
        str(case["case_id"])
        for case in cast(Sequence[Mapping[str, object]], MANIFEST["cases"])
    ]
    assert len(rerun_ids) == 384
    assert len(set(rerun_ids)) == 384
    assert set(rerun_ids) == set(manifest_ids)
    assert rerun_ids == manifest_ids


# --- compare_rerun ---------------------------------------------------------


def test_compare_rerun_agrees_with_a_matching_rerun() -> None:
    doc = diagnostic_document()
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    rerun = _rerun_from_diagnostic_doc(doc)

    result = compare.compare_rerun(diagnostic, rerun)

    assert isinstance(result, compare.RerunComparison)
    assert result == compare.RerunComparison(
        n_cases=384,
        max_mean_diff=0.0,
        max_bound_diff=0.0,
        flag_disagreements=(),
        missing=(),
        extra=(),
    )


def test_compare_rerun_matches_by_case_id_out_of_order() -> None:
    doc = diagnostic_document()
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    rerun = list(reversed(_rerun_from_diagnostic_doc(doc)))

    result = compare.compare_rerun(diagnostic, rerun)

    assert result == compare.RerunComparison(
        n_cases=384,
        max_mean_diff=0.0,
        max_bound_diff=0.0,
        flag_disagreements=(),
        missing=(),
        extra=(),
    )


@pytest.mark.parametrize(
    "kind",
    [
        "mean_nextafter",
        "radial_95_covered",
        "marginal_95_covered[0]",
        "marginal_95_covered[1]",
        "marginal_95_covered[2]",
        "marginal_95_covered[3]",
        "covered_3sigma",
        "missing_case",
        "extra_case",
    ],
)
def test_compare_rerun_reports(kind: str) -> None:
    doc = diagnostic_document()
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    rerun = _rerun_from_diagnostic_doc(doc)
    target = rerun[7]
    target_id = str(target["case_id"])

    if kind == "mean_nextafter":
        mean = cast(list[float], target["mean"])
        original = mean[0]
        bumped = math.nextafter(original, math.inf)
        assert bumped != original
        mean[0] = bumped

        result = compare.compare_rerun(diagnostic, rerun)

        assert result.n_cases == 384
        assert result.max_mean_diff > 0.0
        assert result.max_mean_diff == abs(bumped - original)
        assert result.max_bound_diff == 0.0
        assert result.flag_disagreements == ()
        assert result.missing == ()
        assert result.extra == ()
    elif kind == "radial_95_covered":
        target["r_cov95"] = not bool(target["r_cov95"])
        result = compare.compare_rerun(diagnostic, rerun)
        assert result == compare.RerunComparison(
            n_cases=384,
            max_mean_diff=0.0,
            max_bound_diff=0.0,
            flag_disagreements=(f"{target_id}:radial_95_covered",),
            missing=(),
            extra=(),
        )
    elif kind.startswith("marginal_95_covered["):
        index = int(kind[-2])
        flags = cast(list[bool], target["marg95"])
        flags[index] = not flags[index]
        result = compare.compare_rerun(diagnostic, rerun)
        assert result == compare.RerunComparison(
            n_cases=384,
            max_mean_diff=0.0,
            max_bound_diff=0.0,
            flag_disagreements=(f"{target_id}:marginal_95_covered[{index}]",),
            missing=(),
            extra=(),
        )
    elif kind == "covered_3sigma":
        target["covered_3sigma"] = not bool(target["covered_3sigma"])
        result = compare.compare_rerun(diagnostic, rerun)
        assert result == compare.RerunComparison(
            n_cases=384,
            max_mean_diff=0.0,
            max_bound_diff=0.0,
            flag_disagreements=(f"{target_id}:covered_3sigma",),
            missing=(),
            extra=(),
        )
    elif kind == "missing_case":
        dropped = rerun.pop(7)
        result = compare.compare_rerun(diagnostic, rerun)
        assert result == compare.RerunComparison(
            n_cases=383,
            max_mean_diff=0.0,
            max_bound_diff=0.0,
            flag_disagreements=(),
            missing=(str(dropped["case_id"]),),
            extra=(),
        )
    elif kind == "extra_case":
        extra_id = "echolocation-population-v1-release-extra-c999"
        extra_record = copy.deepcopy(rerun[0])
        extra_record["case_id"] = extra_id
        rerun.append(extra_record)
        result = compare.compare_rerun(diagnostic, rerun)
        assert result == compare.RerunComparison(
            n_cases=384,
            max_mean_diff=0.0,
            max_bound_diff=0.0,
            flag_disagreements=(),
            missing=(),
            extra=(extra_id,),
        )
    else:
        raise AssertionError(f"unexpected kind: {kind}")


def test_compare_rerun_bound_tolerance() -> None:
    doc = diagnostic_document()
    cases = cast(list[dict[str, object]], doc["cases"])
    cases[0]["radial_95_lower"] = 0.0
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    assert diagnostic.cases[0].radial_95_lower == 0.0

    rerun_ok = _rerun_from_diagnostic_doc(doc)
    cast(list[float], rerun_ok[0]["r_q"])[0] = 1e-12
    cmp_ok = compare.compare_rerun(diagnostic, rerun_ok)
    assert cmp_ok.max_bound_diff == 1e-12
    assert cmp_ok.max_bound_diff <= compare.BOUND_TOLERANCE
    assert cmp_ok.max_mean_diff == 0.0
    assert cmp_ok.flag_disagreements == ()
    assert (
        compare._verdict_failures(
            rerun_sha256=compare.RERUN_SHA256,
            status="diagnostic",
            generating_revision=REVISION,
            expected_revision=REVISION,
            comparison=cmp_ok,
        )
        == []
    )

    over = math.nextafter(1e-12, math.inf)
    assert over > 1e-12
    rerun_bad = _rerun_from_diagnostic_doc(doc)
    cast(list[float], rerun_bad[0]["r_q"])[0] = over
    cmp_bad = compare.compare_rerun(diagnostic, rerun_bad)
    assert cmp_bad.max_bound_diff == over
    assert cmp_bad.max_bound_diff > compare.BOUND_TOLERANCE
    bad_failures = compare._verdict_failures(
        rerun_sha256=compare.RERUN_SHA256,
        status="diagnostic",
        generating_revision=REVISION,
        expected_revision=REVISION,
        comparison=cmp_bad,
    )
    assert len(bad_failures) == 1
    assert "max_bound_diff" in bad_failures[0]


@pytest.mark.parametrize(
    ("field", "index", "is_mean"),
    [
        ("mean", 0, True),
        ("mean", 1, True),
        ("mean", 2, True),
        ("mean", 3, True),
        ("r_q", 0, False),
        ("r_q", 4, False),
        ("marg95_lo", 0, False),
        ("marg95_lo", 1, False),
        ("marg95_lo", 2, False),
        ("marg95_lo", 3, False),
        ("marg95_hi", 0, False),
        ("marg95_hi", 1, False),
        ("marg95_hi", 2, False),
        ("marg95_hi", 3, False),
    ],
)
def test_compare_rerun_checks_every_mean_and_bound_slot(
    field: str, index: int, is_mean: bool
) -> None:
    doc = diagnostic_document()
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    rerun = _rerun_from_diagnostic_doc(doc)
    arr = cast(list[float], rerun[3][field])
    original = arr[index]
    bumped = math.nextafter(original, math.inf)
    assert bumped != original
    arr[index] = bumped

    result = compare.compare_rerun(diagnostic, rerun)

    if is_mean:
        assert result.max_mean_diff == abs(bumped - original)
        assert result.max_bound_diff == 0.0
    else:
        assert result.max_mean_diff == 0.0
        assert result.max_bound_diff == abs(bumped - original)


@pytest.mark.parametrize(
    ("mutate", "match"),
    [
        (lambda r: r.append(copy.deepcopy(r[0])), "duplicate case_id"),
        (lambda r: r[0].__setitem__("case_id", 123), "case_id"),
        (lambda r: cast(list[Any], r[0]["r_q"]).__setitem__(0, math.nan), "finite"),
        (lambda r: cast(list[Any], r[0]["mean"]).__setitem__(0, 1), "finite"),
        (lambda r: r[0].__setitem__("r_cov95", 1), "boolean"),
        (lambda r: r[0].__setitem__("r_q", [1.0, 2.0]), "length 5"),
        (lambda r: r[0].__setitem__("marg95", [True, True]), "length 4"),
    ],
    ids=[
        "duplicate_case_id",
        "non_str_case_id",
        "nan_bound",
        "int_mean",
        "int_flag",
        "short_r_q",
        "short_marg95",
    ],
)
def test_compare_rerun_rejects_malformed_input(mutate: Any, match: str) -> None:
    doc = diagnostic_document()
    diagnostic = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    rerun = _rerun_from_diagnostic_doc(doc)
    mutate(rerun)

    with pytest.raises(ValueError, match=match):
        compare.compare_rerun(diagnostic, rerun)


# --- main CLI --------------------------------------------------------------


def test_compare_main_exit_status(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    base_doc = diagnostic_document()
    base_rerun = _rerun_from_diagnostic_doc(base_doc)

    # Matching baseline exits 0 and prints every required field.
    code, out, err, diag_sha, rerun_sha = _run_main_variant(
        tmp_path, monkeypatch, capsys, "baseline", base_doc, base_rerun
    )
    assert code == 0
    assert err == ""
    assert f"diagnostic sha256: {diag_sha}" in out
    assert f"rerun sha256: {rerun_sha}" in out
    assert "status: diagnostic" in out
    assert f"generating_revision: {REVISION}" in out
    assert "n_cases: 384" in out
    assert "max_mean_diff: 0.0" in out
    assert "max_bound_diff: 0.0" in out
    assert "flag_disagreements: []" in out
    assert "missing: []" in out
    assert "extra: []" in out
    assert _verdict_line(out) == "verdict: PASS"

    # Zero-endpoint 1e-12 bound difference exits 0.
    tol_doc = diagnostic_document()
    cast(list[dict[str, object]], tol_doc["cases"])[0]["radial_95_lower"] = 0.0
    tol_rerun = _rerun_from_diagnostic_doc(tol_doc)
    cast(list[float], tol_rerun[0]["r_q"])[0] = 1e-12
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "bound_at_tol", tol_doc, tol_rerun
    )
    assert code == 0
    assert err == ""
    assert "max_bound_diff: 1e-12" in out
    assert _verdict_line(out) == "verdict: PASS"

    # Mean nextafter exits 1 (reaching the numerical decision, not digest).
    mean_rerun = copy.deepcopy(base_rerun)
    mean0 = cast(list[float], mean_rerun[0]["mean"])
    bumped_mean = math.nextafter(mean0[0], math.inf)
    assert bumped_mean != mean0[0]
    mean0[0] = bumped_mean
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "mean_nextafter", base_doc, mean_rerun
    )
    assert code == 1
    assert err == ""
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "max_mean_diff" in verdict
    assert "rerun sha256" not in verdict

    # Bound nextafter(1e-12, inf) at zero endpoint exits 1.
    over_rerun = _rerun_from_diagnostic_doc(tol_doc)
    over = math.nextafter(1e-12, math.inf)
    assert over > 1e-12
    cast(list[float], over_rerun[0]["r_q"])[0] = over
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "bound_over_tol", tol_doc, over_rerun
    )
    assert code == 1
    assert err == ""
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "max_bound_diff" in verdict
    assert "rerun sha256" not in verdict

    # Each of the six flags flipped one at a time exits 1.
    target_id = str(base_rerun[4]["case_id"])
    flag_specs: list[tuple[str, str]] = [
        ("radial_95_covered", "r_cov95"),
        ("marginal_95_covered[0]", "marg95:0"),
        ("marginal_95_covered[1]", "marg95:1"),
        ("marginal_95_covered[2]", "marg95:2"),
        ("marginal_95_covered[3]", "marg95:3"),
        ("covered_3sigma", "covered_3sigma"),
    ]
    for idx, (label, spec) in enumerate(flag_specs):
        flag_rerun = copy.deepcopy(base_rerun)
        if spec.startswith("marg95:"):
            slot = int(spec.split(":")[1])
            flags = cast(list[bool], flag_rerun[4]["marg95"])
            flags[slot] = not flags[slot]
        else:
            flag_rerun[4][spec] = not bool(flag_rerun[4][spec])
        code, out, err, _, _ = _run_main_variant(
            tmp_path, monkeypatch, capsys, f"flag_{idx}", base_doc, flag_rerun
        )
        assert code == 1
        assert err == ""
        assert f"{target_id}:{label}" in out
        verdict = _verdict_line(out)
        assert verdict.startswith("verdict: FAIL")
        assert "flag disagreements" in verdict
        assert "rerun sha256" not in verdict

    # Missing case exits 1.
    missing_rerun = copy.deepcopy(base_rerun)
    dropped = missing_rerun.pop(2)
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "missing", base_doc, missing_rerun
    )
    assert code == 1
    assert err == ""
    assert str(dropped["case_id"]) in out
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "missing" in verdict
    assert "n_cases" in verdict
    assert "rerun sha256" not in verdict

    # Extra case exits 1.
    extra_rerun = copy.deepcopy(base_rerun)
    extra_id = "echolocation-population-v1-release-extra-c999"
    extra_entry = copy.deepcopy(extra_rerun[0])
    extra_entry["case_id"] = extra_id
    extra_rerun.append(extra_entry)
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "extra", base_doc, extra_rerun
    )
    assert code == 1
    assert err == ""
    assert extra_id in out
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "extra" in verdict
    assert "rerun sha256" not in verdict


def test_compare_main_checks_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    base_doc = diagnostic_document()
    base_rerun = _rerun_from_diagnostic_doc(base_doc)

    # 1. Wrong --revision exits 1 (all other checks passing).
    code, out, err, _, _ = _run_main_variant(
        tmp_path,
        monkeypatch,
        capsys,
        "wrong_revision",
        base_doc,
        base_rerun,
        revision=OTHER_REVISION,
    )
    assert code == 1
    assert err == ""
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "generating_revision" in verdict
    assert "rerun sha256" not in verdict
    assert "status" not in verdict

    # 2. Reproduction-status file (all 384 cases matching, so only status fails).
    repro_doc = diagnostic_document(
        status="reproduction",
        cases=copy.deepcopy(cast(list[dict[str, object]], base_doc["cases"])),
        generating_revision=REVISION,
    )
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "reproduction_384", repro_doc, base_rerun
    )
    assert code == 1
    assert err == ""
    assert "status: reproduction" in out
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "status" in verdict
    assert "rerun sha256" not in verdict
    assert "generating_revision" not in verdict
    assert "n_cases" not in verdict

    # Default subset reproduction also exits 1.
    subset_repro = diagnostic_document(
        status="reproduction", generating_revision=REVISION
    )
    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "reproduction_subset", subset_repro, base_rerun
    )
    assert code == 1
    assert err == ""
    assert "status" in _verdict_line(out)

    # 3a. Altered rerun byte against the real (unpatched) RERUN_SHA256 exits 1.
    assert compare.RERUN_SHA256 == EXPECTED_VERIFIER_SHA256
    code, out, err, _, rerun_sha = _run_main_variant(
        tmp_path,
        monkeypatch,
        capsys,
        "against_real_sha",
        base_doc,
        base_rerun,
        patch_sha=False,
    )
    assert rerun_sha != compare.RERUN_SHA256
    assert code == 1
    assert err == ""
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "rerun sha256" in verdict
    assert "status" not in verdict
    assert "generating_revision" not in verdict
    assert "max_mean_diff" not in verdict
    assert "max_bound_diff" not in verdict
    assert "flag disagreements" not in verdict

    # 3b. Single trailing byte added to valid rerun JSON trips digest check alone.
    clean_bytes = json.dumps(base_rerun).encode("utf-8")
    clean_digest = hashlib.sha256(clean_bytes).hexdigest()
    altered_bytes = clean_bytes + b" "
    assert hashlib.sha256(altered_bytes).hexdigest() != clean_digest
    code, out, err, _, _ = _run_main_variant(
        tmp_path,
        monkeypatch,
        capsys,
        "altered_single_byte",
        base_doc,
        base_rerun,
        expected_sha=clean_digest,
        rerun_bytes_override=altered_bytes,
    )
    assert code == 1
    assert err == ""
    verdict = _verdict_line(out)
    assert verdict.startswith("verdict: FAIL")
    assert "rerun sha256" in verdict
    assert "max_mean_diff" not in verdict
    assert "max_bound_diff" not in verdict


def test_compare_main_rejects_invalid_diagnostic_and_bad_revision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    doc = diagnostic_document()
    rerun = _rerun_from_diagnostic_doc(doc)
    # Tamper a flag in the diagnostic so strict loading against manifest fails.
    cases = cast(list[dict[str, object]], doc["cases"])
    cases[0]["radial_95_covered"] = not bool(cases[0]["radial_95_covered"])

    code, out, err, _, _ = _run_main_variant(
        tmp_path, monkeypatch, capsys, "invalid_diag", doc, rerun
    )
    assert code == 1
    assert out == ""
    assert "compare_uncertainty_rerun: error:" in err
    assert "radial_95_covered" in err

    # Non-40-hex --revision is refused by argparse.
    diag_path = tmp_path / "dummy_diag.json"
    rerun_path = tmp_path / "dummy_rerun.json"
    with pytest.raises(SystemExit) as exc:
        compare.main([str(diag_path), str(rerun_path), "--revision", "not-a-sha"])
    assert exc.value.code == 2
