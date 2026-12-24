"""Schema-valid uncertainty diagnostic fixtures, built without running inference."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import cast

import numpy as np

from clocks._population_study import load_population_study
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES, load_manifest
from clocks._scenarios import ECHO_R_HEAD
from clocks._uncertainty_diagnostic import DiagnosticCase, UncertaintyDiagnostic

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = REPO_ROOT / "assets" / "echolocation_population_manifest.json"
RELEASE_PATH = REPO_ROOT / "assets" / "echolocation_population_study.json"

MANIFEST = load_manifest(MANIFEST_PATH)
RELEASE_BYTES = RELEASE_PATH.read_bytes()
RELEASE = load_population_study(RELEASE_BYTES, MANIFEST)
RELEASE_SHA256 = hashlib.sha256(RELEASE_BYTES).hexdigest()

REVISION = "0123456789abcdef0123456789abcdef01234567"
OTHER_REVISION = "fedcba9876543210fedcba9876543210fedcba98"
ENVIRONMENT = {
    "python": "3.14.0",
    "numpy": "2.4.2",
    "scipy": "1.17.1",
    "os": "Darwin",
    "os_release": "27.2.0",
    "machine": "arm64",
}
_DEFAULT_STD = (0.4, 0.5, 0.6, 0.01)


def encode(doc: Mapping[str, object]) -> bytes:
    """Encode a diagnostic document as indented UTF-8 JSON ending in one newline."""
    return (json.dumps(doc, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _default_covered_pattern(
    case_index: int,
) -> tuple[bool, tuple[bool, bool, bool, bool]]:
    if case_index == 0:
        return True, (True, True, True, True)
    return (
        case_index % 7 != 1,
        (
            case_index % 13 != 3,
            case_index % 17 != 4,
            case_index % 19 != 5,
            case_index % 11 != 2,
        ),
    )


def case_record(
    case_index: int,
    *,
    radial_covered: bool | None = None,
    marginal_covered: tuple[bool, bool, bool, bool] | None = None,
    mean: Sequence[float] | None = None,
    std: Sequence[float] | None = None,
    ess: float = 4500.0,
    distinct: int = 4000,
) -> dict[str, object]:
    """Build one schema-valid case dict with bounds from a covered pattern."""
    default_radial, default_marginal = _default_covered_pattern(case_index)
    want_radial = default_radial if radial_covered is None else radial_covered
    want_marginal = default_marginal if marginal_covered is None else marginal_covered

    manifest_cases = cast(Sequence[Mapping[str, object]], MANIFEST["cases"])
    truth_case = manifest_cases[case_index]
    truth_pos = tuple(float(v) for v in cast(Sequence[float], truth_case["position"]))
    truth_mass = float(cast(float, truth_case["mass"]))
    truth = (*truth_pos, truth_mass)
    truth_radius = float(
        np.linalg.norm(np.asarray(truth_pos, dtype=np.float64), axis=-1)
    )

    mean_vals = [
        float(v) for v in (RELEASE.cases[case_index].mean if mean is None else mean)
    ]
    std_vals = [float(v) for v in (_DEFAULT_STD if std is None else std)]
    pos_std = math.hypot(*std_vals[:3])
    mass_std = std_vals[3]

    if want_radial:
        radial_95_lower = max(0.0, truth_radius - 0.5)
        radial_95_upper = truth_radius + 0.5
    else:
        radial_95_lower = truth_radius + 0.25
        radial_95_upper = truth_radius + 1.0

    marginal_95_lower: list[float] = []
    marginal_95_upper: list[float] = []
    for index, (truth_val, covered) in enumerate(
        zip(truth, want_marginal, strict=True)
    ):
        half = 0.005 if index == 3 else 0.5
        if covered:
            marginal_95_lower.append(truth_val - half)
            marginal_95_upper.append(truth_val + half)
        else:
            marginal_95_lower.append(truth_val + half)
            marginal_95_upper.append(truth_val + 2.0 * half)

    computed_radial = bool(radial_95_lower <= truth_radius <= radial_95_upper)
    computed_marginal = [
        bool(lo <= t <= hi)
        for lo, t, hi in zip(marginal_95_lower, truth, marginal_95_upper, strict=True)
    ]
    computed_3sigma = bool(
        all(
            abs(m - t) <= 3.0 * s
            for m, t, s in zip(mean_vals, truth, std_vals, strict=True)
        )
    )
    assert computed_radial is want_radial
    assert computed_marginal == list(want_marginal)

    return {
        "case_id": truth_case["case_id"],
        "case_index": truth_case["case_index"],
        "stratum_index": truth_case["stratum_index"],
        "range_r": truth_case["range_r"],
        "mass": truth_case["mass"],
        "mean": mean_vals,
        "std": std_vals,
        "pos_std": pos_std,
        "mass_std": mass_std,
        "radial_95_lower": radial_95_lower,
        "radial_95_upper": radial_95_upper,
        "radial_95_covered": computed_radial,
        "marginal_95_lower": marginal_95_lower,
        "marginal_95_upper": marginal_95_upper,
        "marginal_95_covered": computed_marginal,
        "covered_3sigma": computed_3sigma,
        "ess": float(ess),
        "distinct": int(distinct),
    }


def _max_mean_diff(cases: Sequence[Mapping[str, object]]) -> float:
    if not cases:
        return 0.0
    return max(
        abs(float(a) - b)
        for case in cases
        for a, b in zip(
            cast(Sequence[float], case["mean"]),
            RELEASE.cases[int(cast(int, case["case_index"]))].mean,
            strict=True,
        )
    )


def diagnostic_document(
    status: str = "diagnostic",
    cases: Sequence[dict[str, object]] | None = None,
    **overrides: object,
) -> dict[str, object]:
    """Return a schema-valid diagnostic or reproduction document."""
    if cases is None:
        manifest_cases = cast(Sequence[Mapping[str, object]], MANIFEST["cases"])
        indices: Sequence[int] = (
            (0, 128, 320) if status == "reproduction" else range(len(manifest_cases))
        )
        case_list = [case_record(i) for i in indices]
    else:
        case_list = list(cases)

    max_diff = (
        0.0 if "max_mean_diff_vs_release" in overrides else _max_mean_diff(case_list)
    )

    doc: dict[str, object] = {
        "schema_version": 1,
        "study": "echolocation_population_uncertainty_diagnostic",
        "study_version": 1,
        "status": status,
        "manifest_semantic_sha256": MANIFEST["semantic_sha256"],
        "release_sha256": RELEASE_SHA256,
        "generating_revision": OTHER_REVISION if status == "reproduction" else REVISION,
        "controls": json.loads(
            json.dumps(dict(cast(Mapping[str, object], MANIFEST["controls"])))
        ),
        "max_mean_diff_vs_release": max_diff,
        "environment": dict(ENVIRONMENT),
        "cases": case_list,
    }
    doc.update(overrides)
    return doc


def synthetic_diagnostic(
    bands: Sequence[tuple[int, int, int]],
) -> UncertaintyDiagnostic:
    """Build ``UncertaintyDiagnostic`` from ``(n, radial_covered, mass_covered)``."""
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    if len(bands) > len(edges) - 1:
        raise ValueError(
            f"synthetic_diagnostic supports at most {len(edges) - 1} bands, "
            f"got {len(bands)}"
        )
    cases: list[DiagnosticCase] = []
    case_index = 0
    for stratum_index, (n, radial_covered, mass_covered) in enumerate(bands):
        if n <= 0:
            raise ValueError(f"band {stratum_index} must have n > 0, got {n}")
        if not 0 <= radial_covered <= n:
            raise ValueError(
                f"band {stratum_index} radial_covered must be in [0, {n}], "
                f"got {radial_covered}"
            )
        if not 0 <= mass_covered <= n:
            raise ValueError(
                f"band {stratum_index} mass_covered must be in [0, {n}], "
                f"got {mass_covered}"
            )
        range_r = math.sqrt(edges[stratum_index] * edges[stratum_index + 1])
        truth_radius = range_r * ECHO_R_HEAD
        for within in range(n):
            r_cov = within < radial_covered
            m_cov = within < mass_covered
            radial_lo = max(0.0, truth_radius - 0.5) if r_cov else truth_radius + 0.25
            radial_hi = truth_radius + 0.5 if r_cov else truth_radius + 1.0
            mass_lo = 0.045 if m_cov else 0.055
            mass_hi = 0.055 if m_cov else 0.065
            cases.append(
                DiagnosticCase(
                    case_id=f"synthetic-s{stratum_index:02d}-c{within:03d}",
                    case_index=case_index,
                    stratum_index=stratum_index,
                    range_r=range_r,
                    mass=0.05,
                    mean=(truth_radius, 0.0, 0.0, 0.05),
                    std=(0.1, 0.1, 0.1, 0.005),
                    pos_std=math.hypot(0.1, 0.1, 0.1),
                    mass_std=0.005,
                    radial_95_lower=radial_lo,
                    radial_95_upper=radial_hi,
                    radial_95_covered=r_cov,
                    marginal_95_lower=(truth_radius - 0.5, -0.5, -0.5, mass_lo),
                    marginal_95_upper=(truth_radius + 0.5, 0.5, 0.5, mass_hi),
                    marginal_95_covered=(True, True, True, m_cov),
                    covered_3sigma=True,
                    ess=4500.0,
                    distinct=4000,
                )
            )
            case_index += 1
    header = MappingProxyType(
        {
            "schema_version": 1,
            "study": "echolocation_population_uncertainty_diagnostic",
            "study_version": 1,
            "status": "diagnostic",
            "manifest_semantic_sha256": MANIFEST["semantic_sha256"],
            "release_sha256": RELEASE_SHA256,
            "generating_revision": REVISION,
            "controls": json.loads(
                json.dumps(dict(cast(Mapping[str, object], MANIFEST["controls"])))
            ),
            "max_mean_diff_vs_release": 0.0,
            "environment": dict(ENVIRONMENT),
        }
    )
    return UncertaintyDiagnostic(header=header, cases=tuple(cases))
