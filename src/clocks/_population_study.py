"""Scorer, readers, comparison and summaries for the population study."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import (
    MAX_EMAX,
    MIN_EMIN,
    ROUND_HALF_EVEN,
    Context,
    Decimal,
    DivisionByZero,
    InvalidOperation,
    Overflow,
)
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING

import numpy as np
from scipy.stats import norm

from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import run_echolocation_case

if TYPE_CHECKING:
    from matplotlib.figure import Figure

    from clocks._style import Palette

DIAGNOSTIC_CASE_IDS: tuple[str, ...] = tuple(
    f"echolocation-population-v1-release-s0{n}-c000" for n in range(6)
)


@dataclass(frozen=True)
class CaseOutcome:
    """One scored case: the posterior mean, both errors and both verdicts."""

    mean: tuple[float, float, float, float]
    position_error: float
    mass_error: float
    passed: bool
    scenario_passed: bool


@dataclass(frozen=True)
class CaseRecord:
    """One stored case of a result file."""

    case_id: str
    case_index: int
    stratum_index: int
    range_r: float
    mass: float
    truth_position: tuple[float, float, float]
    mean: tuple[float, float, float, float]
    position_error: float
    mass_error: float
    passed: bool
    scenario_passed: bool


@dataclass(frozen=True)
class PopulationStudy:
    """A validated release file: its header and all 384 cases."""

    header: Mapping[str, object]
    cases: tuple[CaseRecord, ...]


@dataclass(frozen=True)
class Reproduction:
    """A validated reproduction file: its header and a subset of the cases."""

    header: Mapping[str, object]
    cases: tuple[CaseRecord, ...]


@dataclass(frozen=True)
class CaseComparison:
    """Reproduction minus release for one case, with each side's verdicts."""

    case_id: str
    mean_difference: tuple[float, ...]
    position_error_difference: float
    mass_error_difference: float
    release_passed: bool
    reproduction_passed: bool
    release_scenario_passed: bool
    reproduction_scenario_passed: bool


@dataclass(frozen=True)
class StratumSummary:
    """One range stratum's pass count, rate and Wilson interval."""

    lower: float
    upper: float
    n: int
    successes: int
    rate: float
    wilson_lower: float
    wilson_upper: float


def score(
    mean: Sequence[float],
    truth_position: Sequence[float],
    truth_mass: float,
    acceptance: Mapping[str, object],
) -> tuple[float, float, bool]:
    """Return ``(position_error, mass_error, passed)``, the study's only verdict.

    Residuals are IEEE subtractions; the norm is computed in an isolated
    40-digit decimal context, so the caller's decimal context cannot matter.
    """
    if acceptance["threshold_policy"] != "inclusive":
        raise ValueError(
            f"unsupported threshold_policy {acceptance['threshold_policy']!r}; "
            "only 'inclusive' is defined"
        )
    context = _isolated_context()
    squares = [
        context.multiply(r, r)
        for r in (
            Decimal.from_float(float(float(mean[i]) - float(truth_position[i])))
            for i in range(3)
        )
    ]
    total = context.add(context.add(squares[0], squares[1]), squares[2])
    position_error = float(context.sqrt(total))
    mass_error = abs(float(mean[3]) - float(truth_mass))
    passed = bool(
        position_error <= acceptance["position_error_max"]  # type: ignore[operator]
        and mass_error <= acceptance["mass_error_max"]  # type: ignore[operator]
    )
    return position_error, mass_error, passed


def wilson_interval(
    successes: int, n: int, confidence: float = 0.95
) -> tuple[float, float]:
    """Wilson score interval for ``successes`` out of ``n``, clipped to [0, 1]."""
    for name, value in (("successes", successes), ("n", n)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an int, got {value!r}")
    if n <= 0:
        raise ValueError(f"n must be positive, got {n}")
    if not 0 <= successes <= n:
        raise ValueError(f"successes must be in [0, {n}], got {successes}")
    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, float)
        or not math.isfinite(confidence)
        or not 0.0 < confidence < 1.0
    ):
        raise ValueError(f"confidence must be a float in (0, 1), got {confidence!r}")
    # The lower-tail form: (1 - confidence) / 2 stays finite near 1.0, where
    # the upper-tail quantile would overflow to NaN.
    z = -float(norm.ppf((1.0 - confidence) / 2.0))
    k = float(successes)
    center = (k + z * z / 2.0) / (n + z * z)
    half = z * math.sqrt(k * (n - k) / n + z * z / 4.0) / (n + z * z)
    return max(0.0, center - half), min(1.0, center + half)


def run_case(
    truth_position: Sequence[float],
    truth_mass: float,
    observation_seed: int,
    inference_seed: int,
    controls: Mapping[str, object],
    acceptance: Mapping[str, object],
) -> CaseOutcome:
    """Run one echolocation case and score it with :func:`score`."""
    result = run_echolocation_case(
        truth_position=truth_position,
        truth_mass=truth_mass,
        observation_seed=observation_seed,
        inference_seed=inference_seed,
        **controls,
    )
    mean = tuple(float(v) for v in np.asarray(result.mean, dtype=np.float64))
    position_error, mass_error, passed = score(
        mean, truth_position, truth_mass, acceptance
    )
    return CaseOutcome(
        mean=mean,  # type: ignore[arg-type]
        position_error=position_error,
        mass_error=mass_error,
        passed=passed,
        scenario_passed=bool(result.passed),
    )


def _isolated_context() -> Context:
    return Context(
        prec=40,
        rounding=ROUND_HALF_EVEN,
        Emin=MIN_EMIN,
        Emax=MAX_EMAX,
        capitals=1,
        clamp=0,
        flags=[],
        traps=[InvalidOperation, DivisionByZero, Overflow],
    )


_HEADER_FIELDS = {
    "schema_version",
    "study",
    "study_version",
    "status",
    "manifest_semantic_sha256",
    "generating_revision",
    "controls",
    "acceptance",
    "environment",
    "cases",
}
_ENVIRONMENT_FIELDS = {"python", "numpy", "scipy", "os", "os_release", "machine"}
_CASE_FIELDS = {
    "case_id",
    "case_index",
    "stratum_index",
    "range_r",
    "mass",
    "mean",
    "position_error",
    "mass_error",
    "passed",
    "scenario_passed",
}
_REVISION = re.compile(r"[0-9a-f]{40}")


def load_population_study(
    data: bytes, manifest: Mapping[str, object]
) -> PopulationStudy:
    """Validate release-file bytes against the manifest; raise ValueError."""
    header, cases = _parse_result(data, manifest, "release")
    return PopulationStudy(header=header, cases=cases)


def read_population_study(
    path: Path, manifest: Mapping[str, object]
) -> PopulationStudy:
    """Read and validate a release file."""
    return load_population_study(Path(path).read_bytes(), manifest)


def load_reproduction(data: bytes, manifest: Mapping[str, object]) -> Reproduction:
    """Validate reproduction-file bytes against the manifest; raise ValueError."""
    header, cases = _parse_result(data, manifest, "reproduction")
    return Reproduction(header=header, cases=cases)


def compare_reproduction(
    reproduction: Reproduction, release: PopulationStudy
) -> tuple[CaseComparison, ...]:
    """Per reproduced case, reproduction minus release, in case_index order."""
    rows = []
    for repro in reproduction.cases:
        # Both files were validated against the same manifest, so the index
        # and id agree by construction.
        base = release.cases[repro.case_index]
        rows.append(
            CaseComparison(
                case_id=repro.case_id,
                mean_difference=tuple(a - b for a, b in zip(repro.mean, base.mean)),
                position_error_difference=repro.position_error - base.position_error,
                mass_error_difference=repro.mass_error - base.mass_error,
                release_passed=base.passed,
                reproduction_passed=repro.passed,
                release_scenario_passed=base.scenario_passed,
                reproduction_scenario_passed=repro.scenario_passed,
            )
        )
    return tuple(rows)


def stratum_summary(study: PopulationStudy) -> tuple[StratumSummary, ...]:
    """Pass counts, rates and Wilson intervals for the six range strata."""
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    summaries = []
    for stratum in range(len(edges) - 1):
        members = [c for c in study.cases if c.stratum_index == stratum]
        n = len(members)
        successes = sum(1 for c in members if c.passed)
        low, high = wilson_interval(successes, n)
        summaries.append(
            StratumSummary(
                lower=edges[stratum],
                upper=edges[stratum + 1],
                n=n,
                successes=successes,
                rate=successes / n,
                wilson_lower=low,
                wilson_upper=high,
            )
        )
    return tuple(summaries)


def overall_rate(study: PopulationStudy) -> float:
    """The equal-weighted mean of the six stratum rates."""
    rates = [s.rate for s in stratum_summary(study)]
    return math.fsum(rates) / len(rates)


def bands_sentence(study: PopulationStudy) -> str:
    """The six bands' pass counts with their Wilson intervals, as one sentence."""
    bands = "; ".join(
        f"{s.lower:.2f} to {s.upper:.2f}: {s.successes}/{s.n} "
        f"({s.wilson_lower:.2f} to {s.wilson_upper:.2f})"
        for s in stratum_summary(study)
    )
    return (
        f"By range band, in head circumradii, the runs that passed were {bands}"
        ", each with a nominal 95% pointwise Wilson interval."
    )


def overall_sentence(study: PopulationStudy) -> str:
    """The equal-weighted success rate, stating that its bootstrap is not computed."""
    return (
        "Weighting the six bands equally, the stratified estimate of the success "
        f"rate over the whole declared population is {overall_rate(study):.2f}; "
        "the preregistered stratified-bootstrap interval for it is not computed."
    )


def population_study_figure(study: PopulationStudy, colors: Palette) -> Figure:
    """Each range band's success rate with its Wilson interval and pass count.

    Call it inside ``with style(theme) as colors:``. Matplotlib is imported here,
    so importing this module (for example in a spawn worker) does not start it.
    """
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullLocator

    edges = RELIABILITY_RANGE_STRATUM_EDGES
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for edge in edges:
        ax.axvline(edge, color=colors.grid, linewidth=0.8, zorder=0)
    for i, s in enumerate(stratum_summary(study)):
        middle = math.sqrt(s.lower * s.upper)
        ax.vlines(
            middle,
            s.wilson_lower,
            s.wilson_upper,
            color=colors.belief,
            linewidth=1.5,
            gid=f"interval-{i}",
        )
        ax.plot(
            [middle],
            [s.rate],
            linestyle="none",
            marker="o",
            markersize=5,
            color=colors.belief,
            gid=f"rate-{i}",
        )
        ax.text(
            middle,
            1.0,
            f"{s.successes}/{s.n}",
            transform=ax.get_xaxis_transform(),
            color=colors.muted,
            ha="center",
            va="bottom",
            clip_on=False,
            gid=f"count-{i}",
        )
    ax.set_xscale("log")
    ax.set_xlim(edges[0], edges[-1])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticks(list(edges))
    ax.set_xticklabels([f"{edge:.2f}" for edge in edges])
    ax.set_ylim(-0.05, 1.05)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_xlabel("range (head circumradii)")
    ax.set_ylabel("success rate")
    return fig


def _parse_result(
    data: bytes, manifest: Mapping[str, object], status: str
) -> tuple[Mapping[str, object], tuple[CaseRecord, ...]]:
    document = _decode(data)
    top = _fields(document, "result", _HEADER_FIELDS)
    _expect_same(top["schema_version"], manifest["schema_version"], "schema_version")
    _expect_same(top["study"], manifest["study"], "study")
    _expect_same(top["study_version"], manifest["study_version"], "study_version")
    _expect_same(top["status"], status, "status")
    _expect_same(
        top["manifest_semantic_sha256"],
        manifest["semantic_sha256"],
        "manifest_semantic_sha256",
    )
    revision = top["generating_revision"]
    if not isinstance(revision, str) or not _REVISION.fullmatch(revision):
        raise ValueError(
            f"generating_revision must be 40 lowercase hex characters, got {revision!r}"
        )
    _expect_same(top["controls"], manifest["controls"], "controls")
    _expect_same(top["acceptance"], manifest["acceptance"], "acceptance")
    environment = _fields(top["environment"], "environment", _ENVIRONMENT_FIELDS)
    for key, value in environment.items():
        if not isinstance(value, str) or not value:
            raise ValueError(f"environment.{key} must be a non-empty string")
    raw_cases = top["cases"]
    if not isinstance(raw_cases, list):
        raise ValueError("cases must be a list")
    manifest_cases = manifest["cases"]
    if status == "release":
        if len(raw_cases) != len(manifest_cases):
            raise ValueError(
                f"cases must hold {len(manifest_cases)} entries, got {len(raw_cases)}"
            )
    elif not raw_cases:
        raise ValueError("cases must not be empty in a reproduction")
    records = []
    previous = -1
    for position, raw in enumerate(raw_cases):
        path = f"cases[{position}]"
        record = _parse_case(
            raw, path, manifest, status, position if status == "release" else None
        )
        # _parse_case ties each case_id to its manifest index, so a duplicate
        # id is also a repeated index and is refused here.
        if record.case_index <= previous:
            raise ValueError(f"{path}.case_index is out of order or duplicated")
        previous = record.case_index
        records.append(record)
    header = {k: v for k, v in top.items() if k != "cases"}
    return MappingProxyType(header), tuple(records)


def _parse_case(
    raw: object,
    path: str,
    manifest: Mapping[str, object],
    status: str,
    expected_index: int | None,
) -> CaseRecord:
    fields = _fields(raw, path, _CASE_FIELDS)
    case_id = fields["case_id"]
    index = _strict_int(fields["case_index"], f"{path}.case_index")
    manifest_cases = manifest["cases"]
    if expected_index is not None and index != expected_index:
        raise ValueError(f"{path}.case_index must be {expected_index}, got {index}")
    if not 0 <= index < len(manifest_cases):
        raise ValueError(f"{path}.case_index {index} is outside the manifest")
    truth = manifest_cases[index]
    if case_id != truth["case_id"]:
        raise ValueError(
            f"{path}.case_id must be {truth['case_id']!r}, got {case_id!r}"
        )
    stratum = _strict_int(fields["stratum_index"], f"{path}.stratum_index")
    if stratum != truth["stratum_index"]:
        raise ValueError(f"{path}.stratum_index must be {truth['stratum_index']}")
    for name in ("range_r", "mass"):
        value = _strict_float(fields[name], f"{path}.{name}")
        if value != truth[name]:
            raise ValueError(f"{path}.{name} must equal the manifest's {truth[name]!r}")
    mean = _parse_mean(fields["mean"], f"{path}.mean")
    position_error = _strict_float(fields["position_error"], f"{path}.position_error")
    mass_error = _strict_float(fields["mass_error"], f"{path}.mass_error")
    passed = _strict_bool(fields["passed"], f"{path}.passed")
    scenario_passed = _strict_bool(fields["scenario_passed"], f"{path}.scenario_passed")
    expected_position, expected_mass, expected_passed = score(
        mean, truth["position"], truth["mass"], manifest["acceptance"]
    )
    if position_error != expected_position:
        raise ValueError(
            f"{path}.position_error must be {expected_position!r}, "
            f"got {position_error!r}"
        )
    if mass_error != expected_mass:
        raise ValueError(
            f"{path}.mass_error must be {expected_mass!r}, got {mass_error!r}"
        )
    if passed is not expected_passed:
        raise ValueError(f"{path}.passed must be {expected_passed}, got {passed}")
    if status == "release" and scenario_passed is not passed:
        raise ValueError(f"{path}.scenario_passed must equal passed in a release")
    return CaseRecord(
        case_id=case_id,
        case_index=index,
        stratum_index=stratum,
        range_r=fields["range_r"],  # type: ignore[arg-type]
        mass=fields["mass"],  # type: ignore[arg-type]
        truth_position=tuple(truth["position"]),
        mean=mean,
        position_error=position_error,
        mass_error=mass_error,
        passed=passed,
        scenario_passed=scenario_passed,
    )


def _parse_mean(value: object, path: str) -> tuple[float, float, float, float]:
    if not isinstance(value, list) or len(value) != 4:
        raise ValueError(f"{path} must be a list of four numbers")
    numbers = tuple(_strict_float(v, f"{path}[{i}]") for i, v in enumerate(value))
    if not numbers[3] > 0.0:
        raise ValueError(f"{path}[3] (the mass) must be positive, got {numbers[3]!r}")
    return numbers  # type: ignore[return-value]


def _decode(data: bytes) -> object:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"result has a duplicate key {key!r}")
            result[key] = value
        return result

    def reject_constant(name: str) -> object:
        raise ValueError(f"result contains the non-finite constant {name}")

    try:
        return json.loads(
            data, object_pairs_hook=reject_duplicates, parse_constant=reject_constant
        )
    except json.JSONDecodeError as error:
        raise ValueError(f"result contains invalid JSON: {error.msg}") from error


def _fields(value: object, path: str, expected: set[str]) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be an object")
    missing = expected - set(value)
    if missing:
        raise ValueError(f"{path} is missing fields: {sorted(missing)}")
    unknown = set(value) - expected
    if unknown:
        raise ValueError(f"{path} has unknown fields: {sorted(unknown)}")
    return value


def _strict_int(value: object, path: str) -> int:
    if type(value) is not int:
        raise ValueError(f"{path} must be an integer, got {value!r}")
    return value


def _strict_bool(value: object, path: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{path} must be a boolean, got {value!r}")
    return value


def _strict_float(value: object, path: str) -> float:
    if type(value) is not float or not math.isfinite(value):
        raise ValueError(f"{path} must be a finite number, got {value!r}")
    return value


def _expect_same(value: object, expected: object, path: str) -> None:
    """Require the same JSON type and value, recursively; ``-0.0`` equals ``0.0``."""
    if isinstance(expected, Mapping):
        fields = _fields(value, path, set(expected))
        for key, item in expected.items():
            _expect_same(fields[key], item, f"{path}.{key}")
        return
    if type(value) is not type(expected) or value != expected:
        raise ValueError(f"{path} must be {expected!r}, got {value!r}")
