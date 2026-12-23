from __future__ import annotations

import copy
import json
import math
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import pytest
from _uncertainty_fixtures import (
    MANIFEST,
    MANIFEST_PATH,
    RELEASE,
    RELEASE_BYTES,
    RELEASE_PATH,
    RELEASE_SHA256,
    case_record,
    diagnostic_document,
    encode,
    synthetic_diagnostic,
)

from clocks._population_study import wilson_interval
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import ECHO_M_TRUE, echo_mass_position
from clocks._uncertainty_diagnostic import (
    COVERAGE_LEVEL,
    DIAGNOSTIC_PATH,
    BandCoverage,
    DiagnosticCase,
    MassSplit,
    UncertaintyDiagnostic,
    band_coverage,
    cloud_diagnostics,
    load_uncertainty_diagnostic,
    mass_split_coverage,
    read_uncertainty_diagnostic,
    run_diagnostic_case,
)

_CONTROLS = MANIFEST["controls"]
_RAW_MANIFEST_SHA256 = (
    "3ea0247f8dc1fa4e09b59e9d472d0c4ab005f4a4c4ed9ee07bb96bc189ae11e2"
)
_THREAD_ENV_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)

_ANALYTIC_PARTICLES = np.array(
    [
        [1.0, 0.0, 0.0, 0.02],
        [2.0, 1.0, 0.0, 0.04],
        [3.0, -0.2, 0.0, 0.05],
        [5.0, 0.0, 0.0, 0.09],
    ],
    dtype=np.float64,
)
_ANALYTIC_WEIGHTS = np.array([0.01, 0.49, 0.49, 0.01], dtype=np.float64)
_ANALYTIC_MEAN = np.average(_ANALYTIC_PARTICLES, weights=_ANALYTIC_WEIGHTS, axis=0)
_ANALYTIC_STD = np.sqrt(
    np.average(
        (_ANALYTIC_PARTICLES - _ANALYTIC_MEAN) ** 2,
        weights=_ANALYTIC_WEIGHTS,
        axis=0,
    )
)


def test_cloud_diagnostics_on_an_analytic_cloud() -> None:
    assert COVERAGE_LEVEL == 0.95
    assert (
        DIAGNOSTIC_PATH == Path("assets") / "echolocation_population_uncertainty.json"
    )

    expected_mean = (2.51, 0.392, 0.0, 0.0452)
    expected_std = (
        0.5743692192309752,
        0.5966037210745505,
        0.0,
        0.007138627319029899,
    )
    expected_pos_std = 0.8281521599319778
    expected_marginal_lower = [2.0, -0.2, 0.0, 0.04]
    expected_marginal_upper = [3.0, 1.0, 0.0, 0.05]
    expected_radial_lower = 2.23606797749979
    expected_radial_upper = 3.0066592756745814

    assert tuple(float(v) for v in _ANALYTIC_MEAN) == pytest.approx(
        expected_mean, abs=1e-15
    )
    assert tuple(float(v) for v in _ANALYTIC_STD) == pytest.approx(
        expected_std, abs=1e-15
    )

    cases = [
        (
            (2.5, 0.0, 0.0),
            0.045,
            True,
            [True, True, True, True],
            True,
        ),
        (
            (1.5, 0.0, 0.0),
            0.03,
            False,
            [False, True, True, False],
            True,
        ),
        (
            (2.5, 0.0, 0.1),
            0.045,
            True,
            [True, True, False, True],
            False,
        ),
    ]

    for truth_pos, truth_mass, exp_radial, exp_marginals, exp_3sigma in cases:
        result = cloud_diagnostics(
            _ANALYTIC_PARTICLES,
            _ANALYTIC_WEIGHTS,
            _ANALYTIC_MEAN,
            _ANALYTIC_STD,
            truth_pos,
            truth_mass,
        )
        assert set(result) == {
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
        }
        assert result["mean"] == pytest.approx(list(expected_mean), abs=1e-15)
        assert result["std"] == pytest.approx(list(expected_std), abs=1e-15)
        assert result["pos_std"] == pytest.approx(expected_pos_std, abs=1e-15)
        assert result["pos_std"] == math.hypot(*_ANALYTIC_STD[:3])
        assert result["mass_std"] == float(_ANALYTIC_STD[3])
        assert result["marginal_95_lower"] == expected_marginal_lower
        assert result["marginal_95_upper"] == expected_marginal_upper
        assert result["radial_95_lower"] == pytest.approx(
            expected_radial_lower, abs=1e-12
        )
        assert result["radial_95_upper"] == pytest.approx(
            expected_radial_upper, abs=1e-12
        )
        assert result["radial_95_covered"] is exp_radial
        assert result["marginal_95_covered"] == exp_marginals
        assert result["covered_3sigma"] is exp_3sigma

        scaled = cloud_diagnostics(
            _ANALYTIC_PARTICLES,
            _ANALYTIC_WEIGHTS * 7.0,
            _ANALYTIC_MEAN,
            _ANALYTIC_STD,
            truth_pos,
            truth_mass,
        )
        for key in (
            "radial_95_lower",
            "radial_95_upper",
            "radial_95_covered",
            "marginal_95_lower",
            "marginal_95_upper",
            "marginal_95_covered",
            "covered_3sigma",
        ):
            assert scaled[key] == result[key]


def test_cloud_diagnostics_coverage_is_inclusive() -> None:
    # P1 lies on the lower radial bound, lower x/z/mass bounds, and upper y/z bounds.
    at_lower = cloud_diagnostics(
        _ANALYTIC_PARTICLES,
        _ANALYTIC_WEIGHTS,
        _ANALYTIC_MEAN,
        _ANALYTIC_STD,
        (2.0, 1.0, 0.0),
        0.04,
    )
    assert at_lower["radial_95_covered"] is True
    assert at_lower["marginal_95_covered"] == [True, True, True, True]

    # P2 lies on the upper radial bound, upper x/z/mass bounds, and lower y/z bounds.
    at_upper = cloud_diagnostics(
        _ANALYTIC_PARTICLES,
        _ANALYTIC_WEIGHTS,
        _ANALYTIC_MEAN,
        _ANALYTIC_STD,
        (3.0, -0.2, 0.0),
        0.05,
    )
    assert at_upper["radial_95_covered"] is True
    assert at_upper["marginal_95_covered"] == [True, True, True, True]

    # Exact 3-sigma boundary is inclusive; one ULP past fails.
    exact_3sigma = cloud_diagnostics(
        _ANALYTIC_PARTICLES,
        _ANALYTIC_WEIGHTS,
        (2.5, 0.0, 0.0, 0.045),
        (0.5, 0.5, 0.0, 0.01),
        (4.0, -1.5, 0.0),
        0.075,
    )
    assert exact_3sigma["covered_3sigma"] is True

    just_outside = cloud_diagnostics(
        _ANALYTIC_PARTICLES,
        _ANALYTIC_WEIGHTS,
        (2.5, 0.0, 0.0, 0.045),
        (0.5, 0.5, 0.0, 0.01),
        (math.nextafter(4.0, math.inf), 0.0, 0.0),
        0.045,
    )
    assert just_outside["covered_3sigma"] is False

    # One ULP past radial and mass bounds is not covered.
    just_below_r = math.nextafter(float(at_lower["radial_95_lower"]), -math.inf)
    just_below_m = math.nextafter(0.04, -math.inf)
    outside = cloud_diagnostics(
        _ANALYTIC_PARTICLES,
        _ANALYTIC_WEIGHTS,
        _ANALYTIC_MEAN,
        _ANALYTIC_STD,
        (just_below_r, 0.0, 0.0),
        just_below_m,
    )
    assert outside["radial_95_covered"] is False
    assert outside["marginal_95_covered"][3] is False


@pytest.mark.parametrize(
    ("truth_pos", "truth_mass", "obs_seed", "inf_seed", "match"),
    [
        ((0.0, 0.0, 4.0), 0.05, -1, 8, "observation_seed"),
        ((0.0, 0.0, 4.0), 0.05, 7, -1, "inference_seed"),
        ((1.0, 0.0, 0.0), 0.05, 7, 8, "exterior minimum"),
        ((0.0, 0.0, 4.0), 0.0, 7, 8, "truth_mass"),
        ((0.0, 0.0, 4.0), -0.05, 7, 8, "truth_mass"),
    ],
    ids=[
        "negative-obs-seed",
        "negative-inf-seed",
        "interior-truth",
        "zero-mass",
        "negative-mass",
    ],
)
def test_run_diagnostic_case_validates_inputs(
    monkeypatch: pytest.MonkeyPatch,
    truth_pos: tuple[float, float, float],
    truth_mass: float,
    obs_seed: int,
    inf_seed: int,
    match: str,
) -> None:
    import clocks._uncertainty_diagnostic as diagnostic_mod

    def fail(*args: object, **kwargs: object) -> object:
        raise AssertionError("build_echolocation_filter should not be called")

    monkeypatch.setattr(diagnostic_mod, "build_echolocation_filter", fail)
    with pytest.raises(ValueError, match=match):
        run_diagnostic_case(truth_pos, truth_mass, obs_seed, inf_seed, _CONTROLS)


def test_importing_the_module_loads_no_matplotlib() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, clocks._uncertainty_diagnostic; "
                "assert 'matplotlib' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


# --- strict loader ---------------------------------------------------------


def test_loader_accepts_the_fixture(tmp_path: Path) -> None:
    diag_doc = diagnostic_document()
    diag_bytes = encode(diag_doc)
    loaded = load_uncertainty_diagnostic(diag_bytes, MANIFEST, RELEASE_BYTES)
    assert isinstance(loaded, UncertaintyDiagnostic)
    assert loaded.header["status"] == "diagnostic"
    assert loaded.header["max_mean_diff_vs_release"] == 0.0
    assert len(loaded.cases) == 384
    first = loaded.cases[0]
    assert isinstance(first, DiagnosticCase)
    assert isinstance(first.mean, tuple)
    assert isinstance(first.std, tuple)
    assert isinstance(first.marginal_95_lower, tuple)
    assert isinstance(first.marginal_95_upper, tuple)
    assert isinstance(first.marginal_95_covered, tuple)
    assert first.mean == RELEASE.cases[0].mean

    diag_path = tmp_path / "diagnostic.json"
    diag_path.write_bytes(diag_bytes)
    assert read_uncertainty_diagnostic(diag_path, MANIFEST, RELEASE_PATH) == loaded

    # Reproduction: sorted 3-case subset with non-zero recomputed mean diff.
    shifted_mean = list(RELEASE.cases[130].mean)
    shifted_mean[0] += 0.025
    repro_cases = [
        case_record(5),
        case_record(130, mean=shifted_mean),
        case_record(380),
    ]
    expected_diff = abs(shifted_mean[0] - RELEASE.cases[130].mean[0])
    assert expected_diff > 0.0
    repro_doc = diagnostic_document(status="reproduction", cases=repro_cases)
    assert repro_doc["max_mean_diff_vs_release"] == expected_diff
    repro = load_uncertainty_diagnostic(encode(repro_doc), MANIFEST, RELEASE_BYTES)
    assert repro.header["status"] == "reproduction"
    assert [c.case_index for c in repro.cases] == [5, 130, 380]
    assert repro.header["max_mean_diff_vs_release"] == expected_diff


def _set(path: Sequence[str | int], value: object) -> Callable[[dict], None]:
    def mutate(doc: dict) -> None:
        target: object = doc
        for key in path[:-1]:
            target = target[key]  # type: ignore[index]
        target[path[-1]] = value  # type: ignore[index]

    return mutate


def _drop(path: Sequence[str | int]) -> Callable[[dict], None]:
    def mutate(doc: dict) -> None:
        target: object = doc
        for key in path[:-1]:
            target = target[key]  # type: ignore[index]
        del target[path[-1]]  # type: ignore[attr-defined]

    return mutate


def _flip(path: Sequence[str | int]) -> Callable[[dict], None]:
    def mutate(doc: dict) -> None:
        target: object = doc
        for key in path[:-1]:
            target = target[key]  # type: ignore[index]
        target[path[-1]] = not target[path[-1]]  # type: ignore[index]

    return mutate


def _swap_first_two(doc: dict) -> None:
    doc["cases"][0], doc["cases"][1] = doc["cases"][1], doc["cases"][0]


def _bump_pos_std(doc: dict) -> None:
    std = doc["cases"][0]["std"]
    doc["cases"][0]["pos_std"] = math.hypot(*std[:3]) * (1.0 + 1e-9)


def _invert_radial(doc: dict) -> None:
    case = doc["cases"][0]
    case["radial_95_lower"] = case["radial_95_upper"] + 0.1


def _invert_marginal(doc: dict) -> None:
    case = doc["cases"][0]
    case["marginal_95_lower"][1] = case["marginal_95_upper"][1] + 0.1


def _diagnostic_nonzero_mean(doc: dict) -> None:
    shifted_mean = list(RELEASE.cases[0].mean)
    shifted_mean[0] += 0.01
    doc["cases"][0] = case_record(0, mean=shifted_mean)
    doc["max_mean_diff_vs_release"] = abs(shifted_mean[0] - RELEASE.cases[0].mean[0])


def _repro_mismatched_diff() -> dict:
    shifted_mean = list(RELEASE.cases[128].mean)
    shifted_mean[0] += 0.02
    cases = [case_record(0), case_record(128, mean=shifted_mean), case_record(320)]
    return diagnostic_document(
        status="reproduction",
        cases=cases,
        max_mean_diff_vs_release=0.0,
    )


def _repro_ulp_mismatched_diff() -> dict:
    shifted_mean = list(RELEASE.cases[128].mean)
    shifted_mean[0] += 0.02
    cases = [case_record(0), case_record(128, mean=shifted_mean), case_record(320)]
    actual = abs(shifted_mean[0] - RELEASE.cases[128].mean[0])
    return diagnostic_document(
        status="reproduction",
        cases=cases,
        max_mean_diff_vs_release=math.nextafter(actual, math.inf),
    )


def _repro_unsorted() -> dict:
    return diagnostic_document(
        status="reproduction",
        cases=[case_record(128), case_record(0), case_record(320)],
    )


def _repro_duplicate_index() -> dict:
    return diagnostic_document(
        status="reproduction",
        cases=[case_record(0), case_record(0)],
    )


_BASE_DIAGNOSTIC = diagnostic_document()

_LOADER_REFUSALS: list[tuple[str, Callable[[], bytes], str]] = [
    (
        "duplicate-key",
        lambda: (
            json.dumps(_BASE_DIAGNOSTIC)
            .replace(
                '{"schema_version": 1,',
                '{"schema_version": 1, "schema_version": 1,',
                1,
            )
            .encode("utf-8")
        ),
        "duplicate",
    ),
    (
        "nan-constant",
        lambda: (
            json.dumps(_BASE_DIAGNOSTIC)
            .replace(repr(_BASE_DIAGNOSTIC["cases"][0]["mean"][0]), "NaN", 1)
            .encode("utf-8")
        ),
        "NaN",
    ),
    (
        "infinity-constant",
        lambda: (
            json.dumps(_BASE_DIAGNOSTIC)
            .replace(repr(_BASE_DIAGNOSTIC["cases"][0]["mean"][0]), "Infinity", 1)
            .encode("utf-8")
        ),
        "Infinity",
    ),
    ("invalid-json", lambda: b"{", "invalid JSON"),
    ("non-object-top-level", lambda: b"[]", "object"),
    (
        "extra-top-key",
        lambda: encode({**copy.deepcopy(_BASE_DIAGNOSTIC), "extra": 1}),
        "unknown",
    ),
    (
        "missing-top-key",
        lambda: encode(
            {k: v for k, v in copy.deepcopy(_BASE_DIAGNOSTIC).items() if k != "status"}
        ),
        "missing",
    ),
]


def _from_edit(
    mutate: Callable[[dict], None],
) -> Callable[[], bytes]:
    def build() -> bytes:
        doc = copy.deepcopy(_BASE_DIAGNOSTIC)
        mutate(doc)
        return encode(doc)

    return build


_DOC_EDIT_REFUSALS: list[tuple[str, Callable[[dict], None], str]] = [
    ("extra-case-key", _set(["cases", 0, "extra"], 1), "unknown"),
    ("missing-case-key", _drop(["cases", 0, "ess"]), "missing"),
    ("case-index-bool", _set(["cases", 1, "case_index"], True), "case_index"),
    ("mean-0-int", _set(["cases", 0, "mean", 0], 1), "mean"),
    ("schema-version-2", _set(["schema_version"], 2), "schema_version"),
    ("study-version-2", _set(["study_version"], 2), "study_version"),
    ("wrong-study", _set(["study"], "echolocation_population"), "study"),
    ("status-release", _set(["status"], "release"), "status"),
    (
        "revision-short",
        _set(["generating_revision"], "a" * 39),
        "generating_revision",
    ),
    (
        "revision-long",
        _set(["generating_revision"], "a" * 41),
        "generating_revision",
    ),
    (
        "revision-uppercase",
        _set(["generating_revision"], "A" * 40),
        "generating_revision",
    ),
    (
        "controls-changed",
        _set(["controls", "n_particles"], 5999),
        "n_particles",
    ),
    (
        "diagnostic-max-mean-diff-subnormal",
        _set(["max_mean_diff_vs_release"], 5e-324),
        "max_mean_diff_vs_release",
    ),
    (
        "diagnostic-nonzero-mean-diff",
        _diagnostic_nonzero_mean,
        "max_mean_diff_vs_release",
    ),
    ("diagnostic-383-cases", lambda d: d["cases"].pop(), "384"),
    ("diagnostic-out-of-order", _swap_first_two, "case_index"),
    ("mean-mass-zero", _set(["cases", 0, "mean", 3], 0.0), "mean"),
    ("mean-mass-negative-zero", _set(["cases", 0, "mean", 3], -0.0), "mean"),
    ("mean-mass-negative", _set(["cases", 0, "mean", 3], -0.01), "mean"),
    ("negative-std", _set(["cases", 0, "std", 1], -0.01), "std"),
    ("pos-std-outside-tolerance", _bump_pos_std, "pos_std"),
    (
        "mass-std-mismatch",
        lambda d: d["cases"][0].update(mass_std=d["cases"][0]["std"][3] + 1e-6),
        "mass_std",
    ),
    ("radial-lower-gt-upper", _invert_radial, "radial_95"),
    ("radial-lower-negative", _set(["cases", 0, "radial_95_lower"], -0.1), "radial_95"),
    ("marginal-lower-gt-upper", _invert_marginal, "marginal_95"),
    (
        "flip-radial-covered",
        _flip(["cases", 0, "radial_95_covered"]),
        "radial_95_covered",
    ),
    (
        "flip-marginal-0",
        _flip(["cases", 0, "marginal_95_covered", 0]),
        "marginal_95_covered",
    ),
    (
        "flip-marginal-1",
        _flip(["cases", 0, "marginal_95_covered", 1]),
        "marginal_95_covered",
    ),
    (
        "flip-marginal-2",
        _flip(["cases", 0, "marginal_95_covered", 2]),
        "marginal_95_covered",
    ),
    (
        "flip-marginal-3",
        _flip(["cases", 0, "marginal_95_covered", 3]),
        "marginal_95_covered",
    ),
    ("flip-3sigma", _flip(["cases", 0, "covered_3sigma"]), "covered_3sigma"),
    ("ess-zero-float", _set(["cases", 0, "ess"], 0.0), "ess"),
    ("ess-zero-int", _set(["cases", 0, "ess"], 0), "ess"),
    ("ess-above-n-particles", _set(["cases", 0, "ess"], 6000.1), "ess"),
    ("distinct-zero", _set(["cases", 0, "distinct"], 0), "distinct"),
    ("distinct-6001", _set(["cases", 0, "distinct"], 6001), "distinct"),
    ("distinct-bool", _set(["cases", 0, "distinct"], True), "distinct"),
]

_ALL_LOADER_REFUSALS: list[tuple[str, Callable[[], bytes], str]] = [
    *_LOADER_REFUSALS,
    *[(name, _from_edit(mut), match) for name, mut, match in _DOC_EDIT_REFUSALS],
    (
        "reproduction-mismatched-diff",
        lambda: encode(_repro_mismatched_diff()),
        "max_mean_diff_vs_release",
    ),
    (
        "reproduction-ulp-mismatched-diff",
        lambda: encode(_repro_ulp_mismatched_diff()),
        "max_mean_diff_vs_release",
    ),
    (
        "reproduction-empty-subset",
        lambda: encode(diagnostic_document(status="reproduction", cases=[])),
        "empty",
    ),
    (
        "reproduction-unsorted-subset",
        lambda: encode(_repro_unsorted()),
        "out of order",
    ),
    (
        "reproduction-duplicate-index",
        lambda: encode(_repro_duplicate_index()),
        "out of order",
    ),
]


@pytest.mark.parametrize(
    ("build_bytes", "match"),
    [(builder, match) for _, builder, match in _ALL_LOADER_REFUSALS],
    ids=[name for name, _, _ in _ALL_LOADER_REFUSALS],
)
def test_loader_refuses(build_bytes: Callable[[], bytes], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        load_uncertainty_diagnostic(build_bytes(), MANIFEST, RELEASE_BYTES)


_PROVENANCE_MUTATIONS: list[tuple[str, Callable[[dict], None], str]] = [
    (
        "raw-manifest-digest",
        _set(["manifest_semantic_sha256"], _RAW_MANIFEST_SHA256),
        "manifest_semantic_sha256",
    ),
    (
        "wrong-release-sha256",
        _set(["release_sha256"], "0" * 64),
        "release_sha256",
    ),
    (
        "uppercase-release-sha256",
        _set(["release_sha256"], RELEASE_SHA256.upper()),
        "release_sha256",
    ),
    (
        "env-python-path",
        _set(["environment", "python"], "/usr/bin/python3"),
        "environment.python",
    ),
    (
        "env-python-local-suffix",
        _set(["environment", "python"], "3.12.1+alice"),
        "environment.python",
    ),
    (
        "env-user-at-host",
        _set(["environment", "os"], "user@host"),
        "environment.os",
    ),
    (
        "env-os-release-hostname",
        _set(["environment", "os_release"], "6.10-workstation.local"),
        "environment.os_release",
    ),
    (
        "env-os-release-username",
        _set(["environment", "os_release"], "6.8.0-1017-alice"),
        "environment.os_release",
    ),
    (
        "env-machine-hostname",
        _set(["environment", "machine"], "my-mac.local"),
        "environment.machine",
    ),
    (
        "env-os-lowercase",
        _set(["environment", "os"], "darwin"),
        "environment.os",
    ),
    (
        "env-seventh-key",
        _set(["environment", "hostname"], "workstation"),
        "unknown",
    ),
]


@pytest.mark.parametrize("status", ["diagnostic", "reproduction"])
@pytest.mark.parametrize(
    ("mutate", "match"),
    [(mut, match) for _, mut, match in _PROVENANCE_MUTATIONS],
    ids=[name for name, _, _ in _PROVENANCE_MUTATIONS],
)
def test_loader_refuses_provenance(
    status: str, mutate: Callable[[dict], None], match: str
) -> None:
    doc = diagnostic_document(status=status)
    mutate(doc)
    with pytest.raises(ValueError, match=match):
        load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)


# --- coverage summaries ----------------------------------------------------


def test_band_coverage_and_mass_split_on_a_fixture() -> None:
    target_radial = (61, 61, 52, 53, 50, 64)
    target_mass = (61, 60, 49, 53, 50, 64)
    cases = []
    for index in range(len(MANIFEST["cases"])):
        stratum, within = divmod(index, 64)
        r_ok = within < target_radial[stratum]
        m_ok = within < target_mass[stratum]
        cases.append(
            case_record(
                index,
                radial_covered=r_ok,
                marginal_covered=(True, True, True, m_ok),
            )
        )
    loaded = load_uncertainty_diagnostic(
        encode(diagnostic_document(cases=cases)), MANIFEST, RELEASE_BYTES
    )

    bands = band_coverage(loaded)
    assert len(bands) == 6
    for i, band in enumerate(bands):
        assert isinstance(band, BandCoverage)
        assert band.lower == RELIABILITY_RANGE_STRATUM_EDGES[i]
        assert band.upper == RELIABILITY_RANGE_STRATUM_EDGES[i + 1]
        assert band.n == 64
        assert band.radial_covered == target_radial[i]
        assert band.mass_covered == target_mass[i]
        assert band.radial_wilson == wilson_interval(target_radial[i], 64)
        assert band.mass_wilson == wilson_interval(target_mass[i], 64)

    split = mass_split_coverage(loaded, MANIFEST)
    assert isinstance(split, MassSplit)
    assert split.threshold == 0.04
    assert split.light_n + split.heavy_n == 384

    light_cases = [c for c in loaded.cases if c.mass < 0.04]
    heavy_cases = [c for c in loaded.cases if c.mass >= 0.04]
    assert split.light_n == len(light_cases)
    assert split.light_radial == sum(1 for c in light_cases if c.radial_95_covered)
    assert split.light_mass == sum(1 for c in light_cases if c.marginal_95_covered[3])
    assert split.heavy_n == len(heavy_cases)
    assert split.heavy_radial == sum(1 for c in heavy_cases if c.radial_95_covered)
    assert split.heavy_mass == sum(1 for c in heavy_cases if c.marginal_95_covered[3])

    # Unequal and subset bands via synthetic_diagnostic work cleanly.
    unequal = synthetic_diagnostic([(10, 8, 7), (20, 19, 18), (5, 5, 4)])
    unequal_bands = band_coverage(unequal)
    assert len(unequal_bands) == 3
    assert [(b.n, b.radial_covered, b.mass_covered) for b in unequal_bands] == [
        (10, 8, 7),
        (20, 19, 18),
        (5, 5, 4),
    ]
    assert unequal_bands[0].radial_wilson == wilson_interval(8, 10)
    assert unequal_bands[2].mass_wilson == wilson_interval(4, 5)

    # Non-log-uniform mass distribution is refused.
    uniform_manifest = json.loads(MANIFEST_PATH.read_bytes())
    uniform_manifest["population"]["mass"]["distribution"] = "uniform"
    with pytest.raises(ValueError, match="log_uniform"):
        mass_split_coverage(loaded, uniform_manifest)


# --- slow integration tests ------------------------------------------------


@pytest.mark.slow
def test_a_release_case_reproduces_its_mean() -> None:
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        pytest.skip(
            "exact release mean reproduction requires Darwin arm64 "
            f"(got {platform.system()} {platform.machine()})"
        )
    wrong_vars = [name for name in _THREAD_ENV_VARS if os.environ.get(name) != "1"]
    if wrong_vars:
        pytest.skip(
            "exact release mean reproduction requires single-threaded BLAS "
            f"(set {', '.join(f'{v}=1' for v in wrong_vars)})"
        )
    case0 = MANIFEST["cases"][0]
    assert case0["case_id"] == "echolocation-population-v1-release-s00-c000"
    result = run_diagnostic_case(
        case0["position"],
        case0["mass"],
        case0["observation_seed"],
        case0["inference_seed"],
        _CONTROLS,
    )
    assert tuple(result["mean"]) == RELEASE.cases[0].mean


@pytest.mark.slow
def test_run_diagnostic_case_on_a_non_release_case() -> None:
    truth_pos = echo_mass_position(3.0)
    truth_mass = ECHO_M_TRUE
    result = run_diagnostic_case(truth_pos, truth_mass, 7, 8, _CONTROLS)

    mean = result["mean"]
    std = result["std"]
    truth = (*[float(v) for v in truth_pos], truth_mass)
    truth_radius = float(
        np.linalg.norm(np.asarray(truth_pos, dtype=np.float64), axis=-1)
    )

    assert result["pos_std"] == math.hypot(*std[:3])
    assert result["mass_std"] == std[3]
    assert 0.0 <= result["radial_95_lower"] <= result["radial_95_upper"]
    assert result["radial_95_covered"] is (
        result["radial_95_lower"] <= truth_radius <= result["radial_95_upper"]
    )
    for index in range(4):
        assert result["marginal_95_lower"][index] <= result["marginal_95_upper"][index]
        assert result["marginal_95_covered"][index] is (
            result["marginal_95_lower"][index]
            <= truth[index]
            <= result["marginal_95_upper"][index]
        )
    assert result["covered_3sigma"] is all(
        abs(m - t) <= 3.0 * s for m, t, s in zip(mean, truth, std, strict=True)
    )
    assert 0.0 < result["ess"] <= 6000
    assert type(result["distinct"]) is int
    assert 1 <= result["distinct"] <= 6000
