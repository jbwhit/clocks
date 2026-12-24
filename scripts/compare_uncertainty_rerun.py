"""Compare a population uncertainty diagnostic against the verifier's 384-case rerun.

Implements design step 3 (plan decision D1): loads a diagnostic file strictly
against the committed population manifest and frozen release, compares every
matched case by ``case_id`` against the verifier's rerun JSON, prints both
SHA-256 digests, status, generating revision, every comparison field and a
verdict line, and exits 0 only when every identity, completeness, numerical
and flag check passes.

Usage:
    uv run --frozen python scripts/compare_uncertainty_rerun.py \\
        DIAGNOSTIC RERUN --revision <40hex>
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from clocks._population_study import _decode, _strict_bool, _strict_float
from clocks._reliability import load_manifest
from clocks._uncertainty_diagnostic import (
    UncertaintyDiagnostic,
    load_uncertainty_diagnostic,
)

RERUN_SHA256 = "a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc"
EXPECTED_CASES = 384
BOUND_TOLERANCE = 1e-12

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "assets" / "echolocation_population_manifest.json"
RELEASE_PATH = REPO_ROOT / "assets" / "echolocation_population_study.json"

_REVISION_RE = re.compile(r"[0-9a-f]{40}", re.ASCII)


class RerunComparison(NamedTuple):
    """Per-case comparison summary between a diagnostic and the verifier's rerun."""

    n_cases: int
    max_mean_diff: float
    max_bound_diff: float
    flag_disagreements: tuple[str, ...]
    missing: tuple[str, ...]
    extra: tuple[str, ...]


def compare_rerun(
    diagnostic: UncertaintyDiagnostic,
    rerun: Sequence[Mapping[str, Any]],
) -> RerunComparison:
    """Compare ``diagnostic`` against ``rerun`` records matched by ``case_id``."""
    if not isinstance(rerun, Sequence) or isinstance(rerun, (str, bytes)):
        raise ValueError("rerun must be a sequence of case mappings")

    diag_by_id: dict[str, int] = {}
    for index, case in enumerate(diagnostic.cases):
        if case.case_id in diag_by_id:
            raise ValueError(f"duplicate case_id in diagnostic: {case.case_id!r}")
        diag_by_id[case.case_id] = index

    rerun_by_id: dict[str, Mapping[str, Any]] = {}
    for index, entry in enumerate(rerun):
        if not isinstance(entry, Mapping):
            raise ValueError(f"rerun[{index}] must be a mapping")
        case_id = entry.get("case_id")
        if type(case_id) is not str or not case_id:
            raise ValueError(
                f"rerun[{index}].case_id must be a non-empty string, got {case_id!r}"
            )
        if case_id in rerun_by_id:
            raise ValueError(f"duplicate case_id in rerun: {case_id!r}")
        rerun_by_id[case_id] = entry

    missing = tuple(
        case.case_id for case in diagnostic.cases if case.case_id not in rerun_by_id
    )
    extra = tuple(
        sorted(case_id for case_id in rerun_by_id if case_id not in diag_by_id)
    )

    n_cases = 0
    max_mean_diff = 0.0
    max_bound_diff = 0.0
    flag_disagreements: list[str] = []

    for case in diagnostic.cases:
        entry = rerun_by_id.get(case.case_id)
        if entry is None:
            continue
        n_cases += 1
        prefix = f"rerun[{case.case_id!r}]"

        rerun_mean = _float_seq(entry, "mean", 4, prefix)
        r_lo, r_hi = _float_endpoints(entry, "r_q", 5, (0, 4), prefix)
        marg_lo = _float_seq(entry, "marg95_lo", 4, prefix)
        marg_hi = _float_seq(entry, "marg95_hi", 4, prefix)
        r_cov95 = _bool_field(entry, "r_cov95", prefix)
        marg95 = _bool_seq(entry, "marg95", 4, prefix)
        covered_3sigma = _bool_field(entry, "covered_3sigma", prefix)

        for diag_val, rerun_val in zip(case.mean, rerun_mean, strict=True):
            diff = abs(diag_val - rerun_val)
            if diff > max_mean_diff:
                max_mean_diff = diff

        bound_pairs = (
            (case.radial_95_lower, r_lo),
            (case.radial_95_upper, r_hi),
            *zip(case.marginal_95_lower, marg_lo, strict=True),
            *zip(case.marginal_95_upper, marg_hi, strict=True),
        )
        for diag_val, rerun_val in bound_pairs:
            diff = abs(diag_val - rerun_val)
            if diff > max_bound_diff:
                max_bound_diff = diff

        if case.radial_95_covered is not r_cov95:
            flag_disagreements.append(f"{case.case_id}:radial_95_covered")
        for idx, (diag_flag, rerun_flag) in enumerate(
            zip(case.marginal_95_covered, marg95, strict=True)
        ):
            if diag_flag is not rerun_flag:
                flag_disagreements.append(f"{case.case_id}:marginal_95_covered[{idx}]")
        if case.covered_3sigma is not covered_3sigma:
            flag_disagreements.append(f"{case.case_id}:covered_3sigma")

    return RerunComparison(
        n_cases=n_cases,
        max_mean_diff=max_mean_diff,
        max_bound_diff=max_bound_diff,
        flag_disagreements=tuple(flag_disagreements),
        missing=missing,
        extra=extra,
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        diagnostic_bytes = args.diagnostic.read_bytes()
        rerun_bytes = args.rerun.read_bytes()
        diagnostic_sha256 = hashlib.sha256(diagnostic_bytes).hexdigest()
        rerun_sha256 = hashlib.sha256(rerun_bytes).hexdigest()

        manifest = load_manifest(MANIFEST_PATH)
        release_bytes = RELEASE_PATH.read_bytes()
        diagnostic = load_uncertainty_diagnostic(
            diagnostic_bytes, manifest, release_bytes
        )

        rerun_raw = _decode(rerun_bytes)
        if not isinstance(rerun_raw, list):
            raise ValueError("rerun JSON must be a list of case records")
        comparison = compare_rerun(diagnostic, rerun_raw)
    except (OSError, ValueError) as error:
        print(f"compare_uncertainty_rerun: error: {error}", file=sys.stderr)
        return 1

    status = diagnostic.header["status"]
    generating_revision = diagnostic.header["generating_revision"]
    failures = _verdict_failures(
        rerun_sha256=rerun_sha256,
        status=status,
        generating_revision=generating_revision,
        expected_revision=args.revision,
        comparison=comparison,
    )
    verdict = (
        "verdict: PASS" if not failures else "verdict: FAIL: " + "; ".join(failures)
    )
    lines = [
        f"diagnostic sha256: {diagnostic_sha256}",
        f"rerun sha256: {rerun_sha256}",
        f"status: {status}",
        f"generating_revision: {generating_revision}",
        f"n_cases: {comparison.n_cases}",
        f"max_mean_diff: {comparison.max_mean_diff!r}",
        f"max_bound_diff: {comparison.max_bound_diff!r}",
        f"flag_disagreements: {list(comparison.flag_disagreements)}",
        f"missing: {list(comparison.missing)}",
        f"extra: {list(comparison.extra)}",
        verdict,
    ]
    print("\n".join(lines))
    return 0 if not failures else 1


# --- validation helpers ----------------------------------------------------


def _verdict_failures(
    *,
    rerun_sha256: str,
    status: object,
    generating_revision: object,
    expected_revision: str,
    comparison: RerunComparison,
) -> list[str]:
    failures: list[str] = []
    if rerun_sha256 != RERUN_SHA256:
        failures.append(f"rerun sha256 {rerun_sha256} != expected {RERUN_SHA256}")
    if status != "diagnostic":
        failures.append(f"status is {status!r}, expected 'diagnostic'")
    if generating_revision != expected_revision:
        failures.append(
            f"generating_revision {generating_revision!r} "
            f"!= --revision {expected_revision!r}"
        )
    if comparison.n_cases != EXPECTED_CASES:
        failures.append(f"n_cases is {comparison.n_cases}, expected {EXPECTED_CASES}")
    if comparison.missing:
        failures.append(f"{len(comparison.missing)} missing cases")
    if comparison.extra:
        failures.append(f"{len(comparison.extra)} extra cases")
    if comparison.max_mean_diff != 0.0:
        failures.append(f"max_mean_diff is {comparison.max_mean_diff!r}, expected 0.0")
    if not (comparison.max_bound_diff <= BOUND_TOLERANCE):
        failures.append(
            f"max_bound_diff is {comparison.max_bound_diff!r}, "
            f"exceeds {BOUND_TOLERANCE!r}"
        )
    if comparison.flag_disagreements:
        failures.append(f"{len(comparison.flag_disagreements)} flag disagreements")
    return failures


def _require_sequence(
    entry: Mapping[str, Any], key: str, length: int, prefix: str
) -> Sequence[Any]:
    if key not in entry:
        raise ValueError(f"{prefix} is missing {key!r}")
    value = entry[key]
    if (
        not isinstance(value, Sequence)
        or isinstance(value, (str, bytes))
        or len(value) != length
    ):
        raise ValueError(f"{prefix}.{key} must be a sequence of length {length}")
    return value


def _float_seq(
    entry: Mapping[str, Any], key: str, length: int, prefix: str
) -> tuple[float, ...]:
    seq = _require_sequence(entry, key, length, prefix)
    return tuple(
        _strict_float(item, f"{prefix}.{key}[{idx}]") for idx, item in enumerate(seq)
    )


def _float_endpoints(
    entry: Mapping[str, Any],
    key: str,
    length: int,
    indices: tuple[int, int],
    prefix: str,
) -> tuple[float, float]:
    seq = _require_sequence(entry, key, length, prefix)
    lo_idx, hi_idx = indices
    return (
        _strict_float(seq[lo_idx], f"{prefix}.{key}[{lo_idx}]"),
        _strict_float(seq[hi_idx], f"{prefix}.{key}[{hi_idx}]"),
    )


def _bool_field(entry: Mapping[str, Any], key: str, prefix: str) -> bool:
    if key not in entry:
        raise ValueError(f"{prefix} is missing {key!r}")
    return _strict_bool(entry[key], f"{prefix}.{key}")


def _bool_seq(
    entry: Mapping[str, Any], key: str, length: int, prefix: str
) -> tuple[bool, ...]:
    seq = _require_sequence(entry, key, length, prefix)
    return tuple(
        _strict_bool(item, f"{prefix}.{key}[{idx}]") for idx, item in enumerate(seq)
    )


# --- CLI arguments ---------------------------------------------------------


def _revision(value: str) -> str:
    if not _REVISION_RE.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"must be 40 lowercase hex characters, got {value!r}"
        )
    return value


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "diagnostic",
        metavar="DIAGNOSTIC",
        type=Path,
        help="path to the uncertainty diagnostic JSON file",
    )
    parser.add_argument(
        "rerun",
        metavar="RERUN",
        type=Path,
        help="path to the verifier's rerun JSON file",
    )
    parser.add_argument(
        "--revision",
        type=_revision,
        required=True,
        help="expected 40-character lowercase hex generating_revision",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(main())
