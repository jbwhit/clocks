"""Post-release uncertainty diagnostic runner, strict loader, and coverage summaries."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, NamedTuple, cast

import numpy as np
from numpy.typing import NDArray

from clocks._population_study import (
    _decode,
    _expect_same,
    _fields,
    _strict_bool,
    _strict_float,
    _strict_int,
    load_population_study,
    wilson_interval,
)
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import (
    _nonnegative_seed,
    _simulate_echolocation_observations,
    _validate_echolocation_truth,
    _weighted_quantile,
    build_echolocation_filter,
    build_head_lattice,
)
from clocks._validation import finite_float, finite_float_array

if TYPE_CHECKING:
    from matplotlib.figure import Figure

    from clocks._style import Palette

COVERAGE_LEVEL = 0.95
COVERAGE_SIZE = (7.5, 4.2)
DIAGNOSTIC_PATH = Path("assets") / "echolocation_population_uncertainty.json"

_SCHEMA_VERSION = 1
_DIAGNOSTIC_STUDY = "echolocation_population_uncertainty_diagnostic"
_STUDY_VERSION = 1
_VALID_STATUSES = {"diagnostic", "reproduction"}

_QUANTILE_LOWER = 0.025
_QUANTILE_UPPER = 0.975
if not (
    math.isclose(_QUANTILE_LOWER, (1.0 - COVERAGE_LEVEL) / 2.0, rel_tol=1e-12)
    and math.isclose(_QUANTILE_UPPER, (1.0 + COVERAGE_LEVEL) / 2.0, rel_tol=1e-12)
):
    raise ValueError(
        "quantile constants must match COVERAGE_LEVEL "
        f"({COVERAGE_LEVEL!r}), got ({_QUANTILE_LOWER!r}, {_QUANTILE_UPPER!r})"
    )
_POS_STD_REL_TOL = 1e-12
_POS_STD_ABS_TOL = 1e-15
_ESS_UPPER_TOL = 1e-9

_CONTROL_FIELDS = {
    "n_observations",
    "noise_std",
    "n_particles",
    "ess_target",
    "rejuvenation_steps",
    "proposal_scale",
}
_HEADER_FIELDS = {
    "schema_version",
    "study",
    "study_version",
    "status",
    "manifest_semantic_sha256",
    "release_sha256",
    "generating_revision",
    "controls",
    "max_mean_diff_vs_release",
    "environment",
    "cases",
}
_CASE_FIELDS = {
    "case_id",
    "case_index",
    "stratum_index",
    "range_r",
    "mass",
    "mean",
    "std",
    "pos_std",
    "mass_std",
    "radial_95_lower",
    "radial_95_upper",
    "radial_95_covered",
    "marginal_95_lower",
    "marginal_95_upper",
    "marginal_95_covered",
    "covered_3sigma",
    "ess",
    "distinct",
}
_VERSION_RE = re.compile(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?", re.ASCII)
_ENVIRONMENT_PATTERNS: Mapping[str, re.Pattern[str]] = {
    "python": _VERSION_RE,
    "numpy": _VERSION_RE,
    "scipy": _VERSION_RE,
    "os": re.compile(r"Darwin|Linux|Windows", re.ASCII),
    "os_release": re.compile(
        r"\d+(?:\.\d+){0,2}(?:-\d+)?(?:-(?:generic|azure|aws|gcp|lowlatency))?",
        re.ASCII,
    ),
    "machine": re.compile(r"arm64|x86_64|aarch64|AMD64", re.ASCII),
}
_ENVIRONMENT_FIELDS = set(_ENVIRONMENT_PATTERNS)
_REVISION_RE = re.compile(r"[0-9a-f]{40}", re.ASCII)
_SHA256_RE = re.compile(r"[0-9a-f]{64}", re.ASCII)


@dataclass(frozen=True)
class DiagnosticCase:
    """One validated per-case record of an uncertainty diagnostic file."""

    case_id: str
    case_index: int
    stratum_index: int
    range_r: float
    mass: float
    mean: tuple[float, float, float, float]
    std: tuple[float, float, float, float]
    pos_std: float
    mass_std: float
    radial_95_lower: float
    radial_95_upper: float
    radial_95_covered: bool
    marginal_95_lower: tuple[float, float, float, float]
    marginal_95_upper: tuple[float, float, float, float]
    marginal_95_covered: tuple[bool, bool, bool, bool]
    covered_3sigma: bool
    ess: float
    distinct: int


@dataclass(frozen=True)
class UncertaintyDiagnostic:
    """A validated diagnostic or reproduction file: its header and cases."""

    header: Mapping[str, object]
    cases: tuple[DiagnosticCase, ...]


class BandCoverage(NamedTuple):
    """One range band's 95% distance and mass coverage counts and Wilson intervals."""

    lower: float
    upper: float
    n: int
    radial_covered: int
    mass_covered: int
    radial_wilson: tuple[float, float]
    mass_wilson: tuple[float, float]


class MassSplit(NamedTuple):
    """Coverage counts split at the log-uniform mass distribution median."""

    threshold: float
    light_n: int
    light_radial: int
    light_mass: int
    heavy_n: int
    heavy_radial: int
    heavy_mass: int


def _radial_norms(positions: NDArray[np.float64]) -> NDArray[np.float64]:
    """Euclidean norms via NumPy's ``axis=-1`` ufunc path."""
    # Particles and truth share np.linalg.norm on purpose; _scenarios.py uses math.hypot
    # for truth radius, which can differ by 1 ULP and flip a flag in Task 10's rerun.
    return np.linalg.norm(positions, axis=-1)


def _truth_radius(truth_position: Sequence[float] | NDArray[np.floating]) -> float:
    return float(_radial_norms(np.asarray(truth_position, dtype=np.float64)))


def _radial_covered(
    lower: float, upper: float, truth_position: Sequence[float] | NDArray[np.floating]
) -> bool:
    radius = _truth_radius(truth_position)
    return bool(lower <= radius <= upper)


def _marginal_covered(
    lower: Sequence[float], upper: Sequence[float], truth: Sequence[float]
) -> tuple[bool, bool, bool, bool]:
    return tuple(  # type: ignore[return-value]
        bool(lo <= t <= hi) for lo, t, hi in zip(lower, truth, upper, strict=True)
    )


def _covered_3sigma(
    mean: Sequence[float], std: Sequence[float], truth: Sequence[float]
) -> bool:
    return bool(
        all(abs(m - t) <= 3.0 * s for m, t, s in zip(mean, truth, std, strict=True))
    )


def cloud_diagnostics(
    particles: object,
    weights: object,
    mean: object,
    std: object,
    truth_position: object,
    truth_mass: object,
) -> dict[str, object]:
    """Summarize one weighted terminal particle cloud against a 3-D point-mass truth."""
    particles_array = finite_float_array("particles", particles, ndim=2)
    if particles_array.shape[1] != 4:
        raise ValueError(
            f"particles must have shape (N, 4), got {particles_array.shape}"
        )
    weights_array = finite_float_array("weights", weights, ndim=1)
    if weights_array.shape[0] != particles_array.shape[0]:
        raise ValueError(
            "weights length must match particles rows, "
            f"got {weights_array.shape[0]} vs {particles_array.shape[0]}"
        )
    mean_array = finite_float_array("mean", mean, ndim=1)
    if mean_array.shape != (4,):
        raise ValueError(f"mean must have shape (4,), got {mean_array.shape}")
    std_array = finite_float_array("std", std, ndim=1)
    if std_array.shape != (4,):
        raise ValueError(f"std must have shape (4,), got {std_array.shape}")
    if np.any(std_array < 0.0):
        raise ValueError("std entries must be nonnegative")
    truth_pos_array = finite_float_array("truth_position", truth_position, ndim=1)
    if truth_pos_array.shape != (3,):
        raise ValueError(
            f"truth_position must have shape (3,), got {truth_pos_array.shape}"
        )
    if isinstance(truth_mass, (bool, np.bool_)):
        raise ValueError("truth_mass must be a finite real number")
    mass_value = finite_float("truth_mass", truth_mass)

    mean_list = [float(v) for v in mean_array]
    std_list = [float(v) for v in std_array]
    pos_std = math.hypot(*std_list[:3])
    mass_std = std_list[3]

    radii = _radial_norms(particles_array[:, :3])
    radial_95_lower = _weighted_quantile(radii, weights_array, _QUANTILE_LOWER)
    radial_95_upper = _weighted_quantile(radii, weights_array, _QUANTILE_UPPER)
    radial_95_covered = _radial_covered(
        radial_95_lower, radial_95_upper, truth_pos_array
    )

    marginal_95_lower = [
        _weighted_quantile(particles_array[:, index], weights_array, _QUANTILE_LOWER)
        for index in range(4)
    ]
    marginal_95_upper = [
        _weighted_quantile(particles_array[:, index], weights_array, _QUANTILE_UPPER)
        for index in range(4)
    ]
    truth = (
        float(truth_pos_array[0]),
        float(truth_pos_array[1]),
        float(truth_pos_array[2]),
        mass_value,
    )
    marginal_95_covered = list(
        _marginal_covered(marginal_95_lower, marginal_95_upper, truth)
    )
    covered_3sigma = _covered_3sigma(mean_list, std_list, truth)

    return {
        "mean": mean_list,
        "std": std_list,
        "pos_std": pos_std,
        "mass_std": mass_std,
        "radial_95_lower": radial_95_lower,
        "radial_95_upper": radial_95_upper,
        "radial_95_covered": radial_95_covered,
        "marginal_95_lower": marginal_95_lower,
        "marginal_95_upper": marginal_95_upper,
        "marginal_95_covered": marginal_95_covered,
        "covered_3sigma": covered_3sigma,
    }


def run_diagnostic_case(
    truth_position: object,
    truth_mass: object,
    observation_seed: int,
    inference_seed: int,
    controls: Mapping[str, object],
) -> dict[str, object]:
    """Run one echolocation case and return cloud diagnostics, ESS, and distinct."""
    obs_seed = _nonnegative_seed("observation_seed", observation_seed)
    inf_seed = _nonnegative_seed("inference_seed", inference_seed)
    position, mass, _ = _validate_echolocation_truth(
        truth_position, truth_mass, build_head_lattice()
    )
    missing = _CONTROL_FIELDS - set(controls)
    if missing:
        raise ValueError(f"controls is missing fields: {sorted(missing)}")
    unknown = set(controls) - _CONTROL_FIELDS
    if unknown:
        raise ValueError(f"controls has unknown fields: {sorted(unknown)}")

    _, _, filter_observations = _simulate_echolocation_observations(
        truth_position=position,
        truth_mass=mass,
        observation_seed=obs_seed,
        n_observations=cast(int, controls["n_observations"]),
        noise_std=cast(float, controls["noise_std"]),
    )
    pf = build_echolocation_filter(
        inf_seed,
        n_particles=cast(int, controls["n_particles"]),
        noise_std=cast(float, controls["noise_std"]),
        ess_target=cast(float, controls["ess_target"]),
        rejuvenation_steps=cast(int, controls["rejuvenation_steps"]),
        proposal_scale=cast(float, controls["proposal_scale"]),
    )
    for observation in filter_observations:
        pf.update(observation)

    estimate = pf.estimate()
    terminal_state = pf.state
    diagnostics = cloud_diagnostics(
        terminal_state.particles,
        terminal_state.weights,
        estimate["mean"],
        estimate["std"],
        position,
        mass,
    )
    diagnostics["ess"] = float(estimate["ess"])
    diagnostics["distinct"] = int(estimate["distinct"])
    return diagnostics


def load_uncertainty_diagnostic(
    data: bytes,
    manifest: Mapping[str, object],
    release_bytes: bytes,
) -> UncertaintyDiagnostic:
    """Validate diagnostic or reproduction bytes against the manifest and release."""
    document = _decode(data)
    top = _fields(document, "diagnostic", _HEADER_FIELDS)
    _expect_same(top["schema_version"], _SCHEMA_VERSION, "schema_version")
    _expect_same(top["study"], _DIAGNOSTIC_STUDY, "study")
    _expect_same(top["study_version"], _STUDY_VERSION, "study_version")

    status = top["status"]
    if type(status) is not str or status not in _VALID_STATUSES:
        raise ValueError(
            f"status must be one of {sorted(_VALID_STATUSES)}, got {status!r}"
        )

    _expect_same(
        top["manifest_semantic_sha256"],
        manifest["semantic_sha256"],
        "manifest_semantic_sha256",
    )

    release_sha256 = top["release_sha256"]
    if type(release_sha256) is not str or _SHA256_RE.fullmatch(release_sha256) is None:
        raise ValueError(
            "release_sha256 must be 64 lowercase hex characters, "
            f"got {release_sha256!r}"
        )
    expected_release_sha256 = hashlib.sha256(release_bytes).hexdigest()
    if release_sha256 != expected_release_sha256:
        raise ValueError(
            f"release_sha256 must equal {expected_release_sha256!r}, "
            f"got {release_sha256!r}"
        )

    revision = top["generating_revision"]
    if type(revision) is not str or _REVISION_RE.fullmatch(revision) is None:
        raise ValueError(
            f"generating_revision must be 40 lowercase hex characters, got {revision!r}"
        )

    _expect_same(top["controls"], manifest["controls"], "controls")
    max_mean_diff = _strict_float(
        top["max_mean_diff_vs_release"], "max_mean_diff_vs_release"
    )
    if max_mean_diff < 0.0:
        raise ValueError(
            f"max_mean_diff_vs_release must be nonnegative, got {max_mean_diff!r}"
        )

    environment = _fields(top["environment"], "environment", _ENVIRONMENT_FIELDS)
    for key, pattern in _ENVIRONMENT_PATTERNS.items():
        value = environment[key]
        if type(value) is not str or pattern.fullmatch(value) is None:
            raise ValueError(
                f"environment.{key} does not match the allowed format, got {value!r}"
            )

    release = load_population_study(release_bytes, manifest)

    raw_cases = top["cases"]
    if not isinstance(raw_cases, list):
        raise ValueError("cases must be a list")
    manifest_cases = cast(Sequence[Mapping[str, object]], manifest["cases"])
    if status == "diagnostic":
        if len(raw_cases) != len(manifest_cases):
            raise ValueError(
                f"cases must hold {len(manifest_cases)} entries, got {len(raw_cases)}"
            )
    elif not raw_cases:
        raise ValueError("cases must not be empty in a reproduction")

    controls = cast(Mapping[str, object], manifest["controls"])
    n_particles = _strict_int(controls["n_particles"], "controls.n_particles")
    records: list[DiagnosticCase] = []
    previous = -1
    for position, raw in enumerate(raw_cases):
        path = f"cases[{position}]"
        record = _parse_diagnostic_case(
            raw,
            path,
            manifest_cases,
            n_particles,
            position if status == "diagnostic" else None,
        )
        if record.case_index <= previous:
            raise ValueError(f"{path}.case_index is out of order or duplicated")
        previous = record.case_index
        records.append(record)

    recomputed_max_diff = max(
        abs(a - b)
        for record in records
        for a, b in zip(record.mean, release.cases[record.case_index].mean, strict=True)
    )
    if status == "diagnostic" and (max_mean_diff != 0.0 or recomputed_max_diff != 0.0):
        raise ValueError(
            "max_mean_diff_vs_release must be 0.0 in a diagnostic, "
            f"got stored {max_mean_diff!r} and recomputed {recomputed_max_diff!r}"
        )
    if max_mean_diff != recomputed_max_diff:
        raise ValueError(
            f"max_mean_diff_vs_release must equal recomputed {recomputed_max_diff!r}, "
            f"got {max_mean_diff!r}"
        )

    header = {k: v for k, v in top.items() if k != "cases"}
    return UncertaintyDiagnostic(header=MappingProxyType(header), cases=tuple(records))


def read_uncertainty_diagnostic(
    path: Path,
    manifest: Mapping[str, object],
    release_path: Path,
) -> UncertaintyDiagnostic:
    """Read and validate a diagnostic or reproduction file from disk."""
    return load_uncertainty_diagnostic(
        Path(path).read_bytes(),
        manifest,
        Path(release_path).read_bytes(),
    )


def _parse_float4(value: object, path: str) -> tuple[float, float, float, float]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{path} must be a list of four numbers")
    return tuple(  # type: ignore[return-value]
        _strict_float(entry, f"{path}[{index}]") for index, entry in enumerate(value)
    )


def _parse_bool4(value: object, path: str) -> tuple[bool, bool, bool, bool]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{path} must be a list of four booleans")
    return tuple(  # type: ignore[return-value]
        _strict_bool(entry, f"{path}[{index}]") for index, entry in enumerate(value)
    )


def _parse_diagnostic_case(
    raw: object,
    path: str,
    manifest_cases: Sequence[Mapping[str, object]],
    n_particles: int,
    expected_index: int | None,
) -> DiagnosticCase:
    fields = _fields(raw, path, _CASE_FIELDS)
    case_index = _strict_int(fields["case_index"], f"{path}.case_index")
    if expected_index is not None and case_index != expected_index:
        raise ValueError(
            f"{path}.case_index must be {expected_index}, got {case_index}"
        )
    if not 0 <= case_index < len(manifest_cases):
        raise ValueError(f"{path}.case_index {case_index} is outside the manifest")

    truth_case = manifest_cases[case_index]
    case_id = fields["case_id"]
    if type(case_id) is not str or case_id != truth_case["case_id"]:
        raise ValueError(
            f"{path}.case_id must be {truth_case['case_id']!r}, got {case_id!r}"
        )
    stratum_index = _strict_int(fields["stratum_index"], f"{path}.stratum_index")
    if stratum_index != truth_case["stratum_index"]:
        raise ValueError(
            f"{path}.stratum_index must be {truth_case['stratum_index']}, "
            f"got {stratum_index}"
        )
    range_r = _strict_float(fields["range_r"], f"{path}.range_r")
    if range_r != truth_case["range_r"]:
        raise ValueError(
            f"{path}.range_r must equal the manifest's {truth_case['range_r']!r}, "
            f"got {range_r!r}"
        )
    mass = _strict_float(fields["mass"], f"{path}.mass")
    if mass != truth_case["mass"]:
        raise ValueError(
            f"{path}.mass must equal the manifest's {truth_case['mass']!r}, "
            f"got {mass!r}"
        )

    mean = _parse_float4(fields["mean"], f"{path}.mean")
    if not mean[3] > 0.0:
        raise ValueError(f"{path}.mean[3] (the mass) must be positive, got {mean[3]!r}")

    std = _parse_float4(fields["std"], f"{path}.std")
    for index, entry in enumerate(std):
        if entry < 0.0:
            raise ValueError(f"{path}.std[{index}] must be nonnegative, got {entry!r}")

    pos_std = _strict_float(fields["pos_std"], f"{path}.pos_std")
    expected_pos_std = math.hypot(*std[:3])
    if pos_std < 0.0 or not math.isclose(
        pos_std,
        expected_pos_std,
        rel_tol=_POS_STD_REL_TOL,
        abs_tol=_POS_STD_ABS_TOL,
    ):
        raise ValueError(
            f"{path}.pos_std must match hypot(*std[:3]) ({expected_pos_std!r}), "
            f"got {pos_std!r}"
        )

    mass_std = _strict_float(fields["mass_std"], f"{path}.mass_std")
    if mass_std != std[3]:
        raise ValueError(
            f"{path}.mass_std must equal std[3] ({std[3]!r}), got {mass_std!r}"
        )

    radial_95_lower = _strict_float(
        fields["radial_95_lower"], f"{path}.radial_95_lower"
    )
    radial_95_upper = _strict_float(
        fields["radial_95_upper"], f"{path}.radial_95_upper"
    )
    if radial_95_lower < 0.0:
        raise ValueError(
            f"{path}.radial_95_lower must be nonnegative, got {radial_95_lower!r}"
        )
    if radial_95_lower > radial_95_upper:
        raise ValueError(
            f"{path}.radial_95_lower ({radial_95_lower!r}) must not exceed "
            f"radial_95_upper ({radial_95_upper!r})"
        )

    truth_position = tuple(
        float(v) for v in cast(Sequence[float], truth_case["position"])
    )
    truth = (*truth_position, mass)

    radial_95_covered = _strict_bool(
        fields["radial_95_covered"], f"{path}.radial_95_covered"
    )
    expected_radial_covered = _radial_covered(
        radial_95_lower, radial_95_upper, truth_position
    )
    if radial_95_covered is not expected_radial_covered:
        raise ValueError(
            f"{path}.radial_95_covered must be {expected_radial_covered}, "
            f"got {radial_95_covered}"
        )

    marginal_95_lower = _parse_float4(
        fields["marginal_95_lower"], f"{path}.marginal_95_lower"
    )
    marginal_95_upper = _parse_float4(
        fields["marginal_95_upper"], f"{path}.marginal_95_upper"
    )
    for index in range(4):
        if marginal_95_lower[index] > marginal_95_upper[index]:
            raise ValueError(
                f"{path}.marginal_95_lower[{index}] ({marginal_95_lower[index]!r}) "
                f"must not exceed marginal_95_upper[{index}] "
                f"({marginal_95_upper[index]!r})"
            )

    marginal_95_covered = _parse_bool4(
        fields["marginal_95_covered"], f"{path}.marginal_95_covered"
    )
    expected_marginal_covered = _marginal_covered(
        marginal_95_lower, marginal_95_upper, truth
    )
    if marginal_95_covered != expected_marginal_covered:
        raise ValueError(
            f"{path}.marginal_95_covered must be {list(expected_marginal_covered)}, "
            f"got {list(marginal_95_covered)}"
        )

    covered_3sigma = _strict_bool(fields["covered_3sigma"], f"{path}.covered_3sigma")
    expected_3sigma = _covered_3sigma(mean, std, truth)
    if covered_3sigma is not expected_3sigma:
        raise ValueError(
            f"{path}.covered_3sigma must be {expected_3sigma}, got {covered_3sigma}"
        )

    ess = _strict_float(fields["ess"], f"{path}.ess")
    if not 0.0 < ess <= n_particles + _ESS_UPPER_TOL:
        raise ValueError(
            f"{path}.ess must lie in (0, {n_particles} + {_ESS_UPPER_TOL:g}], "
            f"got {ess!r}"
        )

    distinct = _strict_int(fields["distinct"], f"{path}.distinct")
    if not 1 <= distinct <= n_particles:
        raise ValueError(
            f"{path}.distinct must lie in [1, {n_particles}], got {distinct}"
        )

    return DiagnosticCase(
        case_id=case_id,
        case_index=case_index,
        stratum_index=stratum_index,
        range_r=range_r,
        mass=mass,
        mean=mean,
        std=std,
        pos_std=pos_std,
        mass_std=mass_std,
        radial_95_lower=radial_95_lower,
        radial_95_upper=radial_95_upper,
        radial_95_covered=radial_95_covered,
        marginal_95_lower=marginal_95_lower,
        marginal_95_upper=marginal_95_upper,
        marginal_95_covered=marginal_95_covered,
        covered_3sigma=covered_3sigma,
        ess=ess,
        distinct=distinct,
    )


def band_coverage(diagnostic: UncertaintyDiagnostic) -> tuple[BandCoverage, ...]:
    """Per-band 95% distance and mass coverage counts and Wilson intervals."""
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    n_strata = len(edges) - 1
    by_stratum: dict[int, list[DiagnosticCase]] = {}
    for case in diagnostic.cases:
        if not 0 <= case.stratum_index < n_strata:
            raise ValueError(
                f"stratum_index must be in [0, {n_strata - 1}], "
                f"got {case.stratum_index}"
            )
        by_stratum.setdefault(case.stratum_index, []).append(case)
    bands: list[BandCoverage] = []
    for stratum in sorted(by_stratum):
        members = by_stratum[stratum]
        n = len(members)
        radial_covered = sum(1 for case in members if case.radial_95_covered)
        mass_covered = sum(1 for case in members if case.marginal_95_covered[3])
        bands.append(
            BandCoverage(
                lower=edges[stratum],
                upper=edges[stratum + 1],
                n=n,
                radial_covered=radial_covered,
                mass_covered=mass_covered,
                radial_wilson=wilson_interval(
                    radial_covered, n, confidence=COVERAGE_LEVEL
                ),
                mass_wilson=wilson_interval(mass_covered, n, confidence=COVERAGE_LEVEL),
            )
        )
    return tuple(bands)


def mass_split_coverage(
    diagnostic: UncertaintyDiagnostic,
    manifest: Mapping[str, object],
) -> MassSplit:
    """Split coverage counts at ``sqrt(lo * hi)`` for a log-uniform mass population."""
    population = cast(Mapping[str, object], manifest["population"])
    mass_spec = cast(Mapping[str, object], population["mass"])
    distribution = mass_spec["distribution"]
    if distribution != "log_uniform":
        raise ValueError(
            "mass_split_coverage requires a 'log_uniform' mass distribution, "
            f"got {distribution!r}"
        )
    bounds = cast(Sequence[float], mass_spec["bounds"])
    if len(bounds) != 2:
        raise ValueError(f"population.mass.bounds must have length 2, got {bounds!r}")
    lo = _strict_float(bounds[0], "population.mass.bounds[0]")
    hi = _strict_float(bounds[1], "population.mass.bounds[1]")
    if not 0.0 < lo < hi:
        raise ValueError(
            f"population.mass.bounds must satisfy 0 < lo < hi, got ({lo!r}, {hi!r})"
        )
    threshold = math.sqrt(lo * hi)
    light = [case for case in diagnostic.cases if case.mass < threshold]
    heavy = [case for case in diagnostic.cases if case.mass >= threshold]
    return MassSplit(
        threshold=threshold,
        light_n=len(light),
        light_radial=sum(1 for case in light if case.radial_95_covered),
        light_mass=sum(1 for case in light if case.marginal_95_covered[3]),
        heavy_n=len(heavy),
        heavy_radial=sum(1 for case in heavy if case.radial_95_covered),
        heavy_mass=sum(1 for case in heavy if case.marginal_95_covered[3]),
    )


def _coverage_percent() -> str:
    return f"{100 * COVERAGE_LEVEL:.0f}%"


def _percent_range(rates: Sequence[float]) -> str:
    low = f"{100 * min(rates):.0f}%"
    high = f"{100 * max(rates):.0f}%"
    return low if low == high else f"{low} to {high}"


def coverage_figure(diagnostic: UncertaintyDiagnostic, colors: Palette) -> Figure:
    """Plot per-band 95% distance and mass coverage rates with Wilson bars.

    Call inside ``with style(theme) as colors:``. Matplotlib is imported here
    so importing this module (for example in a spawn worker) never starts it.
    """
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullLocator

    bands = band_coverage(diagnostic)
    if not bands:
        raise ValueError("coverage_figure requires at least one band")

    edges = RELIABILITY_RANGE_STRATUM_EDGES
    level = _coverage_percent()
    fig, ax = plt.subplots(figsize=COVERAGE_SIZE)
    ax.grid(visible=False, axis="x")
    for edge in edges:
        ax.axvline(edge, color=colors.grid, linewidth=0.8, zorder=0)

    for i, band in enumerate(bands):
        mid = math.sqrt(band.lower * band.upper)
        radial_x = mid / 1.04
        mass_x = mid * 1.04
        radial_rate = band.radial_covered / band.n
        mass_rate = band.mass_covered / band.n

        ax.vlines(
            radial_x,
            band.radial_wilson[0],
            band.radial_wilson[1],
            color=colors.belief,
            linewidth=1.5,
            zorder=3,
            gid=f"radial-interval-{i}",
        )
        ax.plot(
            [radial_x],
            [radial_rate],
            linestyle="none",
            marker="o",
            markersize=5.5,
            color=colors.belief,
            zorder=4,
            label="distance" if i == 0 else None,
            gid=f"radial-rate-{i}",
        )
        ax.vlines(
            mass_x,
            band.mass_wilson[0],
            band.mass_wilson[1],
            color=colors.belief_alt,
            linewidth=1.5,
            zorder=3,
            gid=f"mass-interval-{i}",
        )
        ax.plot(
            [mass_x],
            [mass_rate],
            linestyle="none",
            marker="D",
            markersize=5,
            color=colors.belief_alt,
            zorder=4,
            label="mass" if i == 0 else None,
            gid=f"mass-rate-{i}",
        )

    ax.axhline(
        COVERAGE_LEVEL,
        color=colors.threshold,
        linestyle="--",
        zorder=2,
        label=f"{level} nominal",
        gid="nominal-95",
    )

    ax.set_xscale("log")
    ax.set_xlim(edges[0], edges[-1])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticks(list(edges), [f"{edge:.2f}" for edge in edges])
    ax.set_xlabel("range (head circumradii)")

    yticks = [0.0, 0.25, 0.5, 0.75, 1.0]
    ax.set_ylim(0.0, 1.05)
    ax.set_yticks(yticks, [f"{100 * y:.0f}%" for y in yticks])
    ax.set_ylabel(f"cases inside {level} interval")
    ax.legend(loc="lower left")
    return fig


def coverage_summary_sentence(diagnostic: UncertaintyDiagnostic) -> str:
    """State overall and per-band 95% distance and mass coverage."""
    bands = band_coverage(diagnostic)
    if len(bands) != 6:
        raise ValueError(
            f"coverage_summary_sentence requires 6 bands, got {len(bands)}"
        )
    n = bands[0].n
    if any(band.n != n for band in bands):
        raise ValueError(
            f"range bands must all have equal size, got {[band.n for band in bands]}"
        )

    near_rates = [
        rate
        for band in bands[:2]
        for rate in (band.radial_covered / band.n, band.mass_covered / band.n)
    ]
    if not all(0.90 <= rate <= 1.00 for rate in near_rates):
        raise ValueError(
            "the two closest bands must all have coverage in [0.90, 1.00], "
            f"got {[round(rate, 4) for rate in near_rates]}"
        )

    mid_rates = [
        rate
        for band in bands[2:5]
        for rate in (band.radial_covered / band.n, band.mass_covered / band.n)
    ]
    min_near = min(near_rates)
    if not all(rate < 0.90 and rate < min_near for rate in mid_rates):
        raise ValueError(
            "the middle three bands must all have coverage below 0.90 and "
            f"below the closest bands ({min_near:.4f}), "
            f"got {[round(rate, 4) for rate in mid_rates]}"
        )

    farthest = bands[5]
    if farthest.radial_covered != n or farthest.mass_covered != n:
        raise ValueError(
            "the farthest band must cover every case on both distance and "
            f"mass, got {farthest.radial_covered}/{n} and "
            f"{farthest.mass_covered}/{n}"
        )

    total_n = sum(band.n for band in bands)
    total_radial = sum(band.radial_covered for band in bands)
    total_mass = sum(band.mass_covered for band in bands)
    level = _coverage_percent()
    return (
        f"Across all {total_n} population cases, the {level} interval covered "
        f"the true distance in {total_radial} cases "
        f"({100 * total_radial / total_n:.0f}%) and the true mass in "
        f"{total_mass} ({100 * total_mass / total_n:.0f}%). Coverage stayed "
        f"near {level} in the two closest bands "
        f"({_percent_range(near_rates)}), dipped to "
        f"{_percent_range(mid_rates)} in the middle three bands, and hit "
        f"100% (all {n} cases) in the farthest band."
    )


def coverage_mass_split_sentence(
    diagnostic: UncertaintyDiagnostic,
    manifest: Mapping[str, object],
) -> str:
    """State distance coverage above and below the study's mass median."""
    split = mass_split_coverage(diagnostic, manifest)
    if split.light_n == 0 or split.heavy_n == 0:
        raise ValueError(
            "both mass-split groups must be non-empty, got "
            f"light_n={split.light_n} and heavy_n={split.heavy_n}"
        )
    light_rate = split.light_radial / split.light_n
    heavy_rate = split.heavy_radial / split.heavy_n
    if not (split.light_radial * split.heavy_n < split.heavy_radial * split.light_n):
        raise ValueError(
            f"lighter-mass distance coverage ({light_rate:.4f}) must be "
            f"strictly below heavier-mass coverage ({heavy_rate:.4f})"
        )
    level = _coverage_percent()
    return (
        f"Splitting at {split.threshold:g}, the median of the study’s mass "
        f"distribution, shows where the misses fall: the {level} distance "
        f"interval covered the true distance in {split.heavy_radial} of "
        f"{split.heavy_n} heavier-mass cases ({100 * heavy_rate:.0f}%), "
        f"against {split.light_radial} of {split.light_n} lighter-mass cases "
        f"({100 * light_rate:.0f}%)."
    )


def uncertainty_verdict_sentence(
    study: Mapping[str, Any],
    diagnostic: UncertaintyDiagnostic,
) -> str:
    """Summarize the range-study spread reversal and population coverage."""
    # D11: _echo_study imports matplotlib at module level; keep imports lazy.
    from clocks._echo_study import _spearman, error_spread_correlations, summarize

    summary = summarize(study["results"])
    if len(summary) < 2:
        raise ValueError(
            f"uncertainty_verdict_sentence needs at least 2 ranges, got {len(summary)}"
        )
    closest, farthest = summary[0], summary[-1]
    if not (farthest["med_pos_std"] > closest["med_pos_std"]):
        raise ValueError(
            "farthest median position spread must exceed closest: "
            f"{farthest['med_pos_std']!r} at {farthest['range_r']:g} vs "
            f"{closest['med_pos_std']!r} at {closest['range_r']:g}"
        )
    ranges = [row["range_r"] for row in summary]
    std_trend = _spearman(
        ranges,
        [row["med_pos_std"] for row in summary],
        "median position spread vs range",
    )
    if not (std_trend > 0.0):
        raise ValueError(
            "median position spread must be positively correlated with range: "
            f"Spearman correlation is {std_trend!r}"
        )

    for far_range in ranges[-2:]:
        far_pos, far_mass = error_spread_correlations(study, far_range)
        if not (far_pos < 0.0):
            raise ValueError(
                "position error-vs-spread Spearman correlation at range "
                f"{far_range:g} must be negative, got {far_pos!r}"
            )
        if not (far_mass < 0.0):
            raise ValueError(
                "mass error-vs-spread Spearman correlation at range "
                f"{far_range:g} must be negative, got {far_mass!r}"
            )

    bands = band_coverage(diagnostic)
    if len(bands) != 6:
        raise ValueError(
            f"uncertainty_verdict_sentence requires 6 bands, got {len(bands)}"
        )
    total_n = sum(band.n for band in bands)
    total_radial = sum(band.radial_covered for band in bands)
    total_mass = sum(band.mass_covered for band in bands)
    overall_radial = total_radial / total_n
    overall_mass = total_mass / total_n
    nominal_percent = int(f"{100 * COVERAGE_LEVEL:.0f}")
    radial_percent = int(f"{100 * overall_radial:.0f}")
    mass_percent = int(f"{100 * overall_mass:.0f}")
    if not (radial_percent < nominal_percent):
        raise ValueError(
            f"overall radial coverage ({overall_radial:.4f}, printed as "
            f"{radial_percent}%) must print below {nominal_percent}%"
        )
    if not (mass_percent < nominal_percent):
        raise ValueError(
            f"overall mass coverage ({overall_mass:.4f}, printed as "
            f"{mass_percent}%) must print below {nominal_percent}%"
        )
    for band_index in range(2, 5):
        band = bands[band_index]
        radial_rate = band.radial_covered / band.n
        mass_rate = band.mass_covered / band.n
        if not (radial_rate < 0.90):
            raise ValueError(
                f"Band {band_index} radial coverage ({radial_rate:.4f}) "
                "must be below 0.90"
            )
        if not (mass_rate < 0.90):
            raise ValueError(
                f"Band {band_index} mass coverage ({mass_rate:.4f}) must be below 0.90"
            )

    level = _coverage_percent()
    return (
        "The uncertainty checks add a caution: median position spread widens "
        "with range, yet inside both far ranges larger errors tend to come "
        f"with smaller spreads. Across the population, the {level} intervals "
        f"covered {radial_percent}% of distances and "
        f"{mass_percent}% of masses."
    )
