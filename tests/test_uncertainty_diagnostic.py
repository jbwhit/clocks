from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import assert_shown, off_palette, one
from _uncertainty_fixtures import (
    MANIFEST,
    MANIFEST_PATH,
    RELEASE,
    RELEASE_BYTES,
    RELEASE_PATH,
    RELEASE_SHA256,
    REPO_ROOT,
    case_record,
    diagnostic_document,
    encode,
    synthetic_diagnostic,
)
from matplotlib.collections import LineCollection
from matplotlib.colors import to_hex, to_rgba_array
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from test_generated_assets import (
    POPULATION_RELEASE_HASH,
    POPULATION_UNCERTAINTY_HASH,
    UNCERTAINTY_GENERATING_REVISION,
)

from clocks._echo_study import load_study
from clocks._population_study import DIAGNOSTIC_CASE_IDS, wilson_interval
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import ECHO_M_TRUE, echo_mass_position
from clocks._style import THEMES, style
from clocks._uncertainty_diagnostic import (
    COVERAGE_LEVEL,
    DIAGNOSTIC_PATH,
    BandCoverage,
    DiagnosticCase,
    MassSplit,
    UncertaintyDiagnostic,
    band_coverage,
    cloud_diagnostics,
    coverage_figure,
    coverage_mass_split_sentence,
    coverage_summary_sentence,
    load_uncertainty_diagnostic,
    mass_split_coverage,
    read_uncertainty_diagnostic,
    run_diagnostic_case,
    uncertainty_verdict_sentence,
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


def test_cloud_diagnostics_separates_95_from_90_percent_intervals() -> None:
    # Four particles strictly ascending in every coordinate (x, y, z, M) and in
    # Euclidean radius r = (1, 3, 7, 9), with weights (0.03, 0.47, 0.47, 0.03).
    # Sorted cumulative weights are [0.03, 0.50, 0.97, 1.00] for all five
    # quantities:
    #   - central 95% (q = 0.025, 0.975) picks indices 0 and 3:
    #       marginal [1, 0, 0, 0.02]..[4, 4, 7, 0.09], radial [1.0, 9.0]
    #   - central 90% (q = 0.05, 0.95) picks indices 1 and 2:
    #       marginal [2, 1, 2, 0.04]..[3, 2, 6, 0.05], radial [3.0, 7.0]
    # Weighted moments:
    #   mean = (0.03*1 + 0.47*2 + 0.47*3 + 0.03*4,
    #           0.03*0 + 0.47*1 + 0.47*2 + 0.03*4,
    #           0.03*0 + 0.47*2 + 0.47*6 + 0.03*7,
    #           0.03*0.02 + 0.47*0.04 + 0.47*0.05 + 0.03*0.09)
    #        = (2.50, 1.53, 3.97, 0.0456)
    #   var  = (0.37, 0.4891, 4.5091, 0.00010264), pos_std = sqrt(5.3682).
    particles = np.array(
        [
            [1.0, 0.0, 0.0, 0.02],
            [2.0, 1.0, 2.0, 0.04],
            [3.0, 2.0, 6.0, 0.05],
            [4.0, 4.0, 7.0, 0.09],
        ],
        dtype=np.float64,
    )
    weights = np.array([0.03, 0.47, 0.47, 0.03], dtype=np.float64)
    mean = np.average(particles, weights=weights, axis=0)
    std = np.sqrt(np.average((particles - mean) ** 2, weights=weights, axis=0))

    expected_mean = (2.5, 1.53, 3.97, 0.0456)
    expected_std = (
        math.sqrt(0.37),
        math.sqrt(0.4891),
        math.sqrt(4.5091),
        math.sqrt(0.00010264),
    )
    expected_pos_std = math.sqrt(5.3682)
    assert tuple(float(v) for v in mean) == pytest.approx(expected_mean, abs=1e-15)
    assert tuple(float(v) for v in std) == pytest.approx(expected_std, abs=1e-15)

    # Both truths lie inside the central 95% interval and outside the central
    # 90% interval on radius and all four marginals:
    #   lower-tail truth r = sqrt(1.5^2 + 0.5^2 + 1.0^2) = sqrt(3.5) ≈ 1.871
    #   upper-tail truth r = sqrt(3.5^2 + 3.0^2 + 6.5^2) = sqrt(63.5) ≈ 7.969
    for truth_pos, truth_mass in (
        ((1.5, 0.5, 1.0), 0.03),
        ((3.5, 3.0, 6.5), 0.07),
    ):
        result = cloud_diagnostics(particles, weights, mean, std, truth_pos, truth_mass)
        assert result["mean"] == pytest.approx(list(expected_mean), abs=1e-15)
        assert result["std"] == pytest.approx(list(expected_std), abs=1e-15)
        assert result["pos_std"] == pytest.approx(expected_pos_std, abs=1e-15)
        assert result["mass_std"] == pytest.approx(expected_std[3], abs=1e-15)
        assert result["radial_95_lower"] == 1.0
        assert result["radial_95_upper"] == 9.0
        assert result["radial_95_covered"] is True
        assert result["marginal_95_lower"] == [1.0, 0.0, 0.0, 0.02]
        assert result["marginal_95_upper"] == [4.0, 4.0, 7.0, 0.09]
        assert result["marginal_95_covered"] == [True, True, True, True]
        assert result["covered_3sigma"] is True

        scaled = cloud_diagnostics(
            particles, weights * 11.0, mean, std, truth_pos, truth_mass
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


def _negate_std_y(doc: dict) -> None:
    case = doc["cases"][0]
    case["std"][1] = -case["std"][1]
    truth_case = MANIFEST["cases"][0]
    truth = (*truth_case["position"], truth_case["mass"])
    case["covered_3sigma"] = all(
        abs(m - t) <= 3.0 * s
        for m, t, s in zip(case["mean"], truth, case["std"], strict=True)
    )


def _bump_pos_std(doc: dict) -> None:
    std = doc["cases"][0]["std"]
    doc["cases"][0]["pos_std"] = math.hypot(*std[:3]) * (1.0 + 1e-9)


def _invert_radial(doc: dict) -> None:
    case = doc["cases"][0]
    case["radial_95_lower"] = case["radial_95_upper"] + 0.1
    case["radial_95_covered"] = False


def _invert_marginal(doc: dict) -> None:
    case = doc["cases"][0]
    case["marginal_95_lower"][1] = case["marginal_95_upper"][1] + 0.1
    case["marginal_95_covered"][1] = False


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


def _repro_case_index_out_of_range(bad_index: int) -> dict:
    doc = diagnostic_document(status="reproduction")
    doc["cases"][0]["case_index"] = bad_index
    return doc


_BASE_DIAGNOSTIC = diagnostic_document()


@pytest.mark.parametrize(
    "ess",
    [6000.000000000001, 6000.0 + 1e-9],
    ids=["uniform-weights-rounding", "exact-upper-tolerance"],
)
def test_loader_accepts_ess_within_upper_tolerance(ess: float) -> None:
    doc = copy.deepcopy(_BASE_DIAGNOSTIC)
    doc["cases"][0]["ess"] = ess
    loaded = load_uncertainty_diagnostic(encode(doc), MANIFEST, RELEASE_BYTES)
    assert loaded.cases[0].ess == ess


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
        "duplicate key",
    ),
    (
        "nan-constant",
        lambda: (
            json.dumps(_BASE_DIAGNOSTIC)
            .replace(repr(_BASE_DIAGNOSTIC["cases"][0]["mean"][0]), "NaN", 1)
            .encode("utf-8")
        ),
        "non-finite constant NaN",
    ),
    (
        "infinity-constant",
        lambda: (
            json.dumps(_BASE_DIAGNOSTIC)
            .replace(repr(_BASE_DIAGNOSTIC["cases"][0]["mean"][0]), "Infinity", 1)
            .encode("utf-8")
        ),
        "non-finite constant Infinity",
    ),
    ("invalid-json", lambda: b"{", "invalid JSON"),
    ("non-object-top-level", lambda: b"[]", "diagnostic must be an object"),
    (
        "extra-top-key",
        lambda: encode({**copy.deepcopy(_BASE_DIAGNOSTIC), "extra": 1}),
        r"diagnostic has unknown fields: \['extra'\]",
    ),
    (
        "missing-top-key",
        lambda: encode(
            {k: v for k, v in copy.deepcopy(_BASE_DIAGNOSTIC).items() if k != "status"}
        ),
        r"diagnostic is missing fields: \['status'\]",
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
    (
        "extra-case-key",
        _set(["cases", 0, "extra"], 1),
        r"cases\[0\] has unknown fields: \['extra'\]",
    ),
    (
        "missing-case-key",
        _drop(["cases", 0, "ess"]),
        r"cases\[0\] is missing fields: \['ess'\]",
    ),
    (
        "case-index-bool",
        _set(["cases", 1, "case_index"], True),
        r"cases\[1\]\.case_index must be an integer",
    ),
    (
        "mean-0-int",
        _set(["cases", 0, "mean", 0], 1),
        r"cases\[0\]\.mean\[0\] must be a finite number",
    ),
    (
        "schema-version-2",
        _set(["schema_version"], 2),
        "schema_version must be 1, got 2",
    ),
    (
        "study-version-2",
        _set(["study_version"], 2),
        "study_version must be 1, got 2",
    ),
    (
        "wrong-study",
        _set(["study"], "echolocation_population"),
        "study must be 'echolocation_population_uncertainty_diagnostic'",
    ),
    ("status-release", _set(["status"], "release"), "status must be one of"),
    (
        "revision-short",
        _set(["generating_revision"], "a" * 39),
        "generating_revision must be 40 lowercase hex characters",
    ),
    (
        "revision-long",
        _set(["generating_revision"], "a" * 41),
        "generating_revision must be 40 lowercase hex characters",
    ),
    (
        "revision-uppercase",
        _set(["generating_revision"], "A" * 40),
        "generating_revision must be 40 lowercase hex characters",
    ),
    (
        "controls-changed",
        _set(["controls", "n_particles"], 5999),
        r"controls\.n_particles must be 6000, got 5999",
    ),
    (
        "diagnostic-max-mean-diff-subnormal",
        _set(["max_mean_diff_vs_release"], 5e-324),
        "max_mean_diff_vs_release must be 0.0 in a diagnostic",
    ),
    (
        "diagnostic-nonzero-mean-diff",
        _diagnostic_nonzero_mean,
        "max_mean_diff_vs_release must be 0.0 in a diagnostic",
    ),
    (
        "diagnostic-383-cases",
        lambda d: d["cases"].pop(),
        "cases must hold 384 entries, got 383",
    ),
    (
        "diagnostic-out-of-order",
        _swap_first_two,
        r"cases\[0\]\.case_index must be 0, got 1",
    ),
    (
        "manifest-case-id-mismatch",
        _set(["cases", 0, "case_id"], MANIFEST["cases"][1]["case_id"]),
        r"cases\[0\]\.case_id must be 'echolocation-population-v1-release-s00-c000', "
        r"got 'echolocation-population-v1-release-s00-c001'",
    ),
    (
        "manifest-stratum-index-mismatch",
        _set(["cases", 0, "stratum_index"], 1),
        r"cases\[0\]\.stratum_index must be 0, got 1",
    ),
    (
        "manifest-range-r-mismatch",
        lambda d: d["cases"][0].update(range_r=d["cases"][0]["range_r"] + 0.1),
        r"cases\[0\]\.range_r must equal the manifest's ",
    ),
    (
        "manifest-mass-mismatch",
        lambda d: d["cases"][0].update(mass=d["cases"][0]["mass"] + 1e-4),
        r"cases\[0\]\.mass must equal the manifest's ",
    ),
    (
        "mean-mass-zero",
        _set(["cases", 0, "mean", 3], 0.0),
        r"cases\[0\]\.mean\[3\] \(the mass\) must be positive",
    ),
    (
        "mean-mass-negative-zero",
        _set(["cases", 0, "mean", 3], -0.0),
        r"cases\[0\]\.mean\[3\] \(the mass\) must be positive",
    ),
    (
        "mean-mass-negative",
        _set(["cases", 0, "mean", 3], -0.01),
        r"cases\[0\]\.mean\[3\] \(the mass\) must be positive",
    ),
    (
        "negative-std",
        _negate_std_y,
        r"cases\[0\]\.std\[1\] must be nonnegative",
    ),
    (
        "pos-std-outside-tolerance",
        _bump_pos_std,
        r"cases\[0\]\.pos_std must match hypot\(\*std\[:3\]\)",
    ),
    (
        "mass-std-mismatch",
        lambda d: d["cases"][0].update(mass_std=d["cases"][0]["std"][3] + 1e-6),
        r"cases\[0\]\.mass_std must equal std\[3\]",
    ),
    (
        "radial-lower-gt-upper",
        _invert_radial,
        r"cases\[0\]\.radial_95_lower .* must not exceed radial_95_upper",
    ),
    (
        "radial-lower-negative",
        _set(["cases", 0, "radial_95_lower"], -0.1),
        r"cases\[0\]\.radial_95_lower must be nonnegative",
    ),
    (
        "marginal-lower-gt-upper",
        _invert_marginal,
        r"cases\[0\]\.marginal_95_lower\[1\] .* must not exceed marginal_95_upper\[1\]",
    ),
    (
        "flip-radial-covered",
        _flip(["cases", 0, "radial_95_covered"]),
        r"cases\[0\]\.radial_95_covered must be True, got False",
    ),
    (
        "flip-marginal-0",
        _flip(["cases", 0, "marginal_95_covered", 0]),
        r"cases\[0\]\.marginal_95_covered must be \[True, True, True, True\]",
    ),
    (
        "flip-marginal-1",
        _flip(["cases", 0, "marginal_95_covered", 1]),
        r"cases\[0\]\.marginal_95_covered must be \[True, True, True, True\]",
    ),
    (
        "flip-marginal-2",
        _flip(["cases", 0, "marginal_95_covered", 2]),
        r"cases\[0\]\.marginal_95_covered must be \[True, True, True, True\]",
    ),
    (
        "flip-marginal-3",
        _flip(["cases", 0, "marginal_95_covered", 3]),
        r"cases\[0\]\.marginal_95_covered must be \[True, True, True, True\]",
    ),
    (
        "flip-3sigma",
        _flip(["cases", 0, "covered_3sigma"]),
        r"cases\[0\]\.covered_3sigma must be True, got False",
    ),
    (
        "ess-zero-float",
        _set(["cases", 0, "ess"], 0.0),
        r"cases\[0\]\.ess must lie in \(0, 6000 \+ 1e-09\]",
    ),
    (
        "ess-zero-int",
        _set(["cases", 0, "ess"], 0),
        r"cases\[0\]\.ess must be a finite number",
    ),
    (
        "ess-above-upper-tolerance",
        _set(["cases", 0, "ess"], math.nextafter(6000.0 + 1e-9, math.inf)),
        r"cases\[0\]\.ess must lie in \(0, 6000 \+ 1e-09\]",
    ),
    (
        "ess-above-n-particles",
        _set(["cases", 0, "ess"], 6000.1),
        r"cases\[0\]\.ess must lie in \(0, 6000 \+ 1e-09\]",
    ),
    (
        "distinct-zero",
        _set(["cases", 0, "distinct"], 0),
        r"cases\[0\]\.distinct must lie in \[1, 6000\]",
    ),
    (
        "distinct-6001",
        _set(["cases", 0, "distinct"], 6001),
        r"cases\[0\]\.distinct must lie in \[1, 6000\]",
    ),
    (
        "distinct-bool",
        _set(["cases", 0, "distinct"], True),
        r"cases\[0\]\.distinct must be an integer",
    ),
]

_ALL_LOADER_REFUSALS: list[tuple[str, Callable[[], bytes], str]] = [
    *_LOADER_REFUSALS,
    *[(name, _from_edit(mut), match) for name, mut, match in _DOC_EDIT_REFUSALS],
    (
        "reproduction-mismatched-diff",
        lambda: encode(_repro_mismatched_diff()),
        "max_mean_diff_vs_release must equal recomputed",
    ),
    (
        "reproduction-ulp-mismatched-diff",
        lambda: encode(_repro_ulp_mismatched_diff()),
        "max_mean_diff_vs_release must equal recomputed",
    ),
    (
        "reproduction-empty-subset",
        lambda: encode(diagnostic_document(status="reproduction", cases=[])),
        "cases must not be empty in a reproduction",
    ),
    (
        "reproduction-unsorted-subset",
        lambda: encode(_repro_unsorted()),
        r"cases\[1\]\.case_index is out of order or duplicated",
    ),
    (
        "reproduction-duplicate-index",
        lambda: encode(_repro_duplicate_index()),
        r"cases\[1\]\.case_index is out of order or duplicated",
    ),
    (
        "reproduction-case-index-negative",
        lambda: encode(_repro_case_index_out_of_range(-1)),
        r"cases\[0\]\.case_index -1 is outside the manifest",
    ),
    (
        "reproduction-case-index-too-large",
        lambda: encode(_repro_case_index_out_of_range(len(MANIFEST["cases"]))),
        rf"cases\[0\]\.case_index {len(MANIFEST['cases'])} is outside the manifest",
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
        "manifest_semantic_sha256 must be",
    ),
    (
        "wrong-release-sha256",
        _set(["release_sha256"], "0" * 64),
        "release_sha256 must equal",
    ),
    (
        "uppercase-release-sha256",
        _set(["release_sha256"], RELEASE_SHA256.upper()),
        "release_sha256 must be 64 lowercase hex characters",
    ),
    (
        "env-python-path",
        _set(["environment", "python"], "/usr/bin/python3"),
        r"environment\.python does not match the allowed format",
    ),
    (
        "env-python-local-suffix",
        _set(["environment", "python"], "3.12.1+alice"),
        r"environment\.python does not match the allowed format",
    ),
    (
        "env-user-at-host",
        _set(["environment", "os"], "user@host"),
        r"environment\.os does not match the allowed format",
    ),
    (
        "env-os-release-hostname",
        _set(["environment", "os_release"], "6.10-workstation.local"),
        r"environment\.os_release does not match the allowed format",
    ),
    (
        "env-os-release-username",
        _set(["environment", "os_release"], "6.8.0-1017-alice"),
        r"environment\.os_release does not match the allowed format",
    ),
    (
        "env-machine-hostname",
        _set(["environment", "machine"], "my-mac.local"),
        r"environment\.machine does not match the allowed format",
    ),
    (
        "env-os-lowercase",
        _set(["environment", "os"], "darwin"),
        r"environment\.os does not match the allowed format",
    ),
    (
        "env-seventh-key",
        _set(["environment", "hostname"], "workstation"),
        r"environment has unknown fields: \['hostname'\]",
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


def test_mass_split_coverage_puts_exact_threshold_in_heavy() -> None:
    lo, hi = MANIFEST["population"]["mass"]["bounds"]
    threshold = math.sqrt(lo * hi)
    assert threshold == 0.04

    base = synthetic_diagnostic([(3, 3, 3)])
    cases = (
        dataclasses.replace(
            base.cases[0],
            mass=math.nextafter(threshold, -math.inf),
            radial_95_covered=True,
            marginal_95_covered=(True, True, True, False),
        ),
        dataclasses.replace(
            base.cases[1],
            mass=threshold,
            radial_95_covered=False,
            marginal_95_covered=(True, True, True, True),
        ),
        dataclasses.replace(
            base.cases[2],
            mass=math.nextafter(threshold, math.inf),
            radial_95_covered=True,
            marginal_95_covered=(True, True, True, False),
        ),
    )
    split = mass_split_coverage(
        UncertaintyDiagnostic(header=base.header, cases=cases),
        MANIFEST,
    )
    assert split == MassSplit(
        threshold=0.04,
        light_n=1,
        light_radial=1,
        light_mass=0,
        heavy_n=2,
        heavy_radial=1,
        heavy_mass=1,
    )


# --- coverage sentences and figure -----------------------------------------

_DESIGN_BANDS: tuple[tuple[int, int, int], ...] = (
    (64, 61, 61),
    (64, 61, 60),
    (64, 52, 49),
    (64, 53, 53),
    (64, 50, 50),
    (64, 64, 64),
)
_DESIGN_COUNTS = synthetic_diagnostic(_DESIGN_BANDS)
_RANGE_STUDY_PATH = REPO_ROOT / "assets" / "echolocation_range_study.json"


def _committed_range_study() -> dict:
    return load_study(_RANGE_STUDY_PATH)


def test_coverage_summary_sentence_on_design_counts() -> None:
    assert coverage_summary_sentence(_DESIGN_COUNTS) == (
        "Across all 384 population cases, the 95% interval covered the true "
        "distance in 341 cases (89%) and the true mass in 337 (88%). Coverage "
        "stayed near 95% in the two closest bands (94% to 95%), dipped to 77% "
        "to 83% in the middle three bands, and hit 100% (all 64 cases) in the "
        "farthest band."
    )

    # D9: equal rounded endpoints collapse to a single percent.
    equal_endpoints = synthetic_diagnostic(
        [
            (64, 61, 61),
            (64, 61, 61),
            (64, 51, 51),
            (64, 51, 51),
            (64, 51, 51),
            (64, 64, 64),
        ]
    )
    assert coverage_summary_sentence(equal_endpoints) == (
        "Across all 384 population cases, the 95% interval covered the true "
        "distance in 339 cases (88%) and the true mass in 339 (88%). Coverage "
        "stayed near 95% in the two closest bands (95%), dipped to 80% in the "
        "middle three bands, and hit 100% (all 64 cases) in the farthest band."
    )


@pytest.mark.parametrize(
    ("bands", "match"),
    [
        pytest.param(
            [
                (64, 61, 61),
                (64, 61, 60),
                (64, 52, 49),
                (64, 53, 53),
                (64, 50, 50),
                (64, 63, 64),
            ],
            "the farthest band must cover every case on both distance and mass",
            id="band-5-radial-63",
        ),
        pytest.param(
            [
                (64, 61, 61),
                (64, 61, 60),
                (64, 52, 49),
                (64, 53, 53),
                (64, 50, 50),
                (64, 64, 63),
            ],
            "the farthest band must cover every case on both distance and mass",
            id="band-5-mass-63",
        ),
        pytest.param(
            [
                (64, 61, 61),
                (64, 57, 60),
                (64, 52, 49),
                (64, 53, 53),
                (64, 50, 50),
                (64, 64, 64),
            ],
            r"the two closest bands must all have coverage in \[0\.90, 1\.00\]",
            id="band-1-radial-57",
        ),
        pytest.param(
            [
                (64, 61, 61),
                (64, 61, 57),
                (64, 52, 49),
                (64, 53, 53),
                (64, 50, 50),
                (64, 64, 64),
            ],
            r"the two closest bands must all have coverage in \[0\.90, 1\.00\]",
            id="band-1-mass-57",
        ),
        pytest.param(
            [
                (64, 61, 61),
                (64, 61, 60),
                (64, 52, 49),
                (64, 58, 53),
                (64, 50, 50),
                (64, 64, 64),
            ],
            r"the middle three bands must all have coverage below 0\.90",
            id="band-3-radial-58",
        ),
        pytest.param(
            [
                (64, 61, 61),
                (64, 61, 60),
                (64, 52, 49),
                (64, 53, 58),
                (64, 50, 50),
                (64, 64, 64),
            ],
            r"the middle three bands must all have coverage below 0\.90",
            id="band-3-mass-58",
        ),
        pytest.param(
            [
                (63, 60, 60),
                (64, 61, 60),
                (64, 52, 49),
                (64, 53, 53),
                (64, 50, 50),
                (64, 64, 64),
            ],
            "range bands must all have equal size",
            id="unequal-sizes",
        ),
        pytest.param(
            list(_DESIGN_BANDS[:5]),
            "coverage_summary_sentence requires 6 bands",
            id="five-bands",
        ),
    ],
)
def test_coverage_summary_sentence_guards(
    bands: Sequence[tuple[int, int, int]], match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        coverage_summary_sentence(synthetic_diagnostic(bands))


def test_coverage_mass_split_sentence() -> None:
    lo, hi = MANIFEST["population"]["mass"]["bounds"]
    threshold = math.sqrt(lo * hi)
    light_indices = [
        int(case["case_index"])
        for case in MANIFEST["cases"]
        if case["mass"] < threshold
    ]
    heavy_indices = [
        int(case["case_index"])
        for case in MANIFEST["cases"]
        if case["mass"] >= threshold
    ]
    assert len(light_indices) == 182
    assert len(heavy_indices) == 202

    # Choose 33 light misses and 10 heavy misses; compute expected counts independently.
    radial_misses = set(light_indices[:33]) | set(heavy_indices[:10])
    cases = [
        case_record(index, radial_covered=(index not in radial_misses))
        for index in range(len(MANIFEST["cases"]))
    ]
    loaded = load_uncertainty_diagnostic(
        encode(diagnostic_document(cases=cases)), MANIFEST, RELEASE_BYTES
    )
    expected_heavy_n = len(heavy_indices)
    expected_heavy_cov = sum(i not in radial_misses for i in heavy_indices)
    expected_light_n = len(light_indices)
    expected_light_cov = sum(i not in radial_misses for i in light_indices)
    expected = (
        f"Splitting at {threshold:g}, the median of the study’s mass "
        "distribution, shows where the misses fall: the 95% distance interval "
        f"covered the true distance in {expected_heavy_cov} of "
        f"{expected_heavy_n} heavier-mass cases "
        f"({100 * expected_heavy_cov / expected_heavy_n:.0f}%), against "
        f"{expected_light_cov} of {expected_light_n} lighter-mass cases "
        f"({100 * expected_light_cov / expected_light_n:.0f}%)."
    )
    assert coverage_mass_split_sentence(loaded, MANIFEST) == expected
    assert expected == (
        "Splitting at 0.04, the median of the study’s mass distribution, "
        "shows where the misses fall: the 95% distance interval covered the "
        "true distance in 192 of 202 heavier-mass cases (95%), against 149 "
        "of 182 lighter-mass cases (82%)."
    )

    # A second miss choice verifies the numbers are computed, not fixed.
    alt_misses = set(light_indices[:50]) | set(heavy_indices[:12])
    alt_cases = [
        case_record(index, radial_covered=(index not in alt_misses))
        for index in range(len(MANIFEST["cases"]))
    ]
    alt_loaded = load_uncertainty_diagnostic(
        encode(diagnostic_document(cases=alt_cases)), MANIFEST, RELEASE_BYTES
    )
    assert coverage_mass_split_sentence(alt_loaded, MANIFEST) == (
        "Splitting at 0.04, the median of the study’s mass distribution, "
        "shows where the misses fall: the 95% distance interval covered the "
        "true distance in 190 of 202 heavier-mass cases (94%), against 132 "
        "of 182 lighter-mass cases (73%)."
    )

    # Refusal: light rate == heavy rate (100% vs 100%).
    all_covered = load_uncertainty_diagnostic(
        encode(
            diagnostic_document(
                cases=[
                    case_record(i, radial_covered=True)
                    for i in range(len(MANIFEST["cases"]))
                ]
            )
        ),
        MANIFEST,
        RELEASE_BYTES,
    )
    with pytest.raises(
        ValueError,
        match=(
            "lighter-mass distance coverage .* must be strictly below "
            "heavier-mass coverage"
        ),
    ):
        coverage_mass_split_sentence(all_covered, MANIFEST)

    # Refusal: light rate > heavy rate.
    heavy_misses_only = set(heavy_indices[:20])
    light_higher = load_uncertainty_diagnostic(
        encode(
            diagnostic_document(
                cases=[
                    case_record(i, radial_covered=(i not in heavy_misses_only))
                    for i in range(len(MANIFEST["cases"]))
                ]
            )
        ),
        MANIFEST,
        RELEASE_BYTES,
    )
    with pytest.raises(
        ValueError,
        match=(
            "lighter-mass distance coverage .* must be strictly below "
            "heavier-mass coverage"
        ),
    ):
        coverage_mass_split_sentence(light_higher, MANIFEST)

    # Refusal: empty light group and empty heavy group.
    only_heavy = UncertaintyDiagnostic(
        header=loaded.header,
        cases=tuple(c for c in loaded.cases if c.mass >= threshold),
    )
    with pytest.raises(
        ValueError,
        match=r"both mass-split groups must be non-empty.*light_n=0",
    ):
        coverage_mass_split_sentence(only_heavy, MANIFEST)

    only_light = UncertaintyDiagnostic(
        header=loaded.header,
        cases=tuple(c for c in loaded.cases if c.mass < threshold),
    )
    with pytest.raises(
        ValueError,
        match=r"both mass-split groups must be non-empty.*heavy_n=0",
    ):
        coverage_mass_split_sentence(only_light, MANIFEST)

    # Refusal: non-log-uniform manifest (D8).
    uniform_manifest = json.loads(MANIFEST_PATH.read_bytes())
    uniform_manifest["population"]["mass"]["distribution"] = "uniform"
    with pytest.raises(
        ValueError,
        match="mass_split_coverage requires a 'log_uniform' mass distribution",
    ):
        coverage_mass_split_sentence(loaded, uniform_manifest)


def test_uncertainty_verdict_sentence() -> None:
    study = _committed_range_study()
    assert uncertainty_verdict_sentence(study, _DESIGN_COUNTS) == (
        "The uncertainty checks add a caution: median position spread widens "
        "with range, yet inside both far ranges larger errors tend to come with "
        "smaller spreads. Across the population, the 95% intervals covered 89% "
        "of distances and 88% of masses."
    )


def _study_far_not_above_closest() -> dict:
    study = _committed_range_study()
    closest_med = statistics.median(
        run["pos_std"] for run in study["results"] if run["range_r"] == 2.0
    )
    far_med = statistics.median(
        run["pos_std"] for run in study["results"] if run["range_r"] == 8.0
    )
    scale = closest_med / far_med
    for run in study["results"]:
        if run["range_r"] == 8.0:
            run["pos_std"] *= scale
    new_far_med = statistics.median(
        run["pos_std"] for run in study["results"] if run["range_r"] == 8.0
    )
    if new_far_med > closest_med:
        for run in study["results"]:
            if run["range_r"] == 8.0:
                run["pos_std"] = math.nextafter(run["pos_std"], 0.0)
    assert (
        statistics.median(
            run["pos_std"] for run in study["results"] if run["range_r"] == 8.0
        )
        <= closest_med
    )
    return study


def _study_nonpositive_trend() -> dict:
    study = _committed_range_study()
    shifts = {2.6: 10.0, 3.5: 9.0, 4.6: 8.0}
    for run in study["results"]:
        if run["range_r"] in shifts:
            run["pos_std"] += shifts[run["range_r"]]
    closest_med = statistics.median(
        run["pos_std"] for run in study["results"] if run["range_r"] == 2.0
    )
    far_med = statistics.median(
        run["pos_std"] for run in study["results"] if run["range_r"] == 8.0
    )
    assert far_med > closest_med
    return study


def _study_with_positive_far_correlation(
    range_r: float, error_key: str, spread_key: str
) -> dict:
    study = _committed_range_study()
    at_range = [run for run in study["results"] if run["range_r"] == range_r]
    ordered_by_error = sorted(at_range, key=lambda r: r[error_key])
    sorted_spreads = sorted(run[spread_key] for run in at_range)
    for run, spread in zip(ordered_by_error, sorted_spreads, strict=True):
        run[spread_key] = spread
    return study


_OVERALL_RADIAL_HIGH = synthetic_diagnostic(
    [
        (200, 200, 190),
        (200, 200, 190),
        (10, 8, 8),
        (10, 8, 8),
        (10, 8, 8),
        (200, 200, 190),
    ]
)
_OVERALL_MASS_HIGH = synthetic_diagnostic(
    [
        (200, 190, 200),
        (200, 190, 200),
        (10, 8, 8),
        (10, 8, 8),
        (10, 8, 8),
        (200, 190, 200),
    ]
)
_OVERALL_RADIAL_949 = synthetic_diagnostic(
    [
        (320, 305, 300),
        (320, 305, 300),
        (10, 8, 8),
        (10, 8, 8),
        (10, 8, 8),
        (330, 315, 320),
    ]
)
_OVERALL_MASS_949 = synthetic_diagnostic(
    [
        (320, 300, 305),
        (320, 300, 305),
        (10, 8, 8),
        (10, 8, 8),
        (10, 8, 8),
        (330, 320, 315),
    ]
)


@pytest.mark.parametrize(
    ("build_study", "diagnostic", "match"),
    [
        pytest.param(
            _study_far_not_above_closest,
            _DESIGN_COUNTS,
            "farthest median position spread must exceed closest",
            id="far-med-pos-std-not-above-closest",
        ),
        pytest.param(
            _study_nonpositive_trend,
            _DESIGN_COUNTS,
            "median position spread must be positively correlated with range",
            id="nonpositive-trend",
        ),
        pytest.param(
            lambda: _study_with_positive_far_correlation(
                6.1, "position_error", "pos_std"
            ),
            _DESIGN_COUNTS,
            (
                r"position error-vs-spread Spearman correlation at range "
                r"6\.1 must be negative"
            ),
            id="far-6.1-position-nonnegative",
        ),
        pytest.param(
            lambda: _study_with_positive_far_correlation(6.1, "mass_error", "mass_std"),
            _DESIGN_COUNTS,
            r"mass error-vs-spread Spearman correlation at range 6\.1 must be negative",
            id="far-6.1-mass-nonnegative",
        ),
        pytest.param(
            lambda: _study_with_positive_far_correlation(
                8.0, "position_error", "pos_std"
            ),
            _DESIGN_COUNTS,
            (
                r"position error-vs-spread Spearman correlation at range "
                r"8 must be negative"
            ),
            id="far-8.0-position-nonnegative",
        ),
        pytest.param(
            lambda: _study_with_positive_far_correlation(8.0, "mass_error", "mass_std"),
            _DESIGN_COUNTS,
            r"mass error-vs-spread Spearman correlation at range 8 must be negative",
            id="far-8.0-mass-nonnegative",
        ),
        pytest.param(
            _committed_range_study,
            _OVERALL_RADIAL_HIGH,
            r"overall radial coverage .* must print below 95%",
            id="overall-radial-ge-95",
        ),
        pytest.param(
            _committed_range_study,
            _OVERALL_MASS_HIGH,
            r"overall mass coverage .* must print below 95%",
            id="overall-mass-ge-95",
        ),
        pytest.param(
            _committed_range_study,
            _OVERALL_RADIAL_949,
            r"overall radial coverage \(0\.9490, printed as 95%\) must print below 95%",
            id="overall-radial-0.949-rounds-to-95",
        ),
        pytest.param(
            _committed_range_study,
            _OVERALL_MASS_949,
            r"overall mass coverage \(0\.9490, printed as 95%\) must print below 95%",
            id="overall-mass-0.949-rounds-to-95",
        ),
        pytest.param(
            _committed_range_study,
            synthetic_diagnostic(
                [
                    (64, 61, 61),
                    (64, 61, 60),
                    (64, 52, 49),
                    (64, 58, 53),
                    (64, 50, 50),
                    (64, 64, 64),
                ]
            ),
            r"Band 3 radial coverage .* must be below 0\.90",
            id="band-3-radial-ge-90",
        ),
        pytest.param(
            _committed_range_study,
            synthetic_diagnostic(
                [
                    (64, 61, 61),
                    (64, 61, 60),
                    (64, 52, 49),
                    (64, 53, 58),
                    (64, 50, 50),
                    (64, 64, 64),
                ]
            ),
            r"Band 3 mass coverage .* must be below 0\.90",
            id="band-3-mass-ge-90",
        ),
        pytest.param(
            _committed_range_study,
            synthetic_diagnostic(list(_DESIGN_BANDS[:5])),
            "uncertainty_verdict_sentence requires 6 bands",
            id="five-bands",
        ),
    ],
)
def test_uncertainty_verdict_sentence_guards(
    build_study: Callable[[], dict],
    diagnostic: UncertaintyDiagnostic,
    match: str,
) -> None:
    if diagnostic is _OVERALL_RADIAL_HIGH:
        radial_rate = sum(c.radial_95_covered for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        mass_rate = sum(c.marginal_95_covered[3] for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        assert radial_rate == pytest.approx(0.990, abs=1e-3)
        assert mass_rate == pytest.approx(0.943, abs=1e-3)
    if diagnostic is _OVERALL_MASS_HIGH:
        radial_rate = sum(c.radial_95_covered for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        mass_rate = sum(c.marginal_95_covered[3] for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        assert radial_rate == pytest.approx(0.943, abs=1e-3)
        assert mass_rate == pytest.approx(0.990, abs=1e-3)
    if diagnostic is _OVERALL_RADIAL_949:
        radial_rate = sum(c.radial_95_covered for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        mass_rate = sum(c.marginal_95_covered[3] for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        assert radial_rate == 0.949
        assert mass_rate == 0.944
    if diagnostic is _OVERALL_MASS_949:
        radial_rate = sum(c.radial_95_covered for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        mass_rate = sum(c.marginal_95_covered[3] for c in diagnostic.cases) / len(
            diagnostic.cases
        )
        assert radial_rate == 0.944
        assert mass_rate == 0.949

    with pytest.raises(ValueError, match=match):
        uncertainty_verdict_sentence(build_study(), diagnostic)


def test_uncertainty_verdict_sentence_passes_at_0_944() -> None:
    overall_944 = synthetic_diagnostic(
        [
            (320, 300, 300),
            (320, 300, 300),
            (10, 8, 8),
            (10, 8, 8),
            (10, 8, 8),
            (330, 320, 320),
        ]
    )
    total = len(overall_944.cases)
    assert sum(c.radial_95_covered for c in overall_944.cases) / total == 0.944
    assert sum(c.marginal_95_covered[3] for c in overall_944.cases) / total == 0.944

    sentence = uncertainty_verdict_sentence(_committed_range_study(), overall_944)
    assert sentence.endswith(
        "Across the population, the 95% intervals covered 94% of distances and "
        "94% of masses."
    )


def test_uncertainty_verdict_sentence_takes_unequal_bands() -> None:
    unequal = synthetic_diagnostic(
        [
            (100, 93, 93),
            (100, 93, 93),
            (10, 8, 8),
            (10, 8, 8),
            (10, 8, 8),
            (100, 100, 100),
        ]
    )
    total = len(unequal.cases)
    assert total == 330
    assert sum(c.radial_95_covered for c in unequal.cases) == 310
    assert sum(c.marginal_95_covered[3] for c in unequal.cases) == 310
    assert 310 / 330 == pytest.approx(0.939, abs=1e-3)

    sentence = uncertainty_verdict_sentence(_committed_range_study(), unequal)
    assert sentence == (
        "The uncertainty checks add a caution: median position spread widens "
        "with range, yet inside both far ranges larger errors tend to come with "
        "smaller spreads. Across the population, the 95% intervals covered 94% "
        "of distances and 94% of masses."
    )


@pytest.mark.parametrize("theme", THEMES)
def test_coverage_figure_artists(theme: str) -> None:
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    bands = band_coverage(_DESIGN_COUNTS)
    with style(theme) as colors:
        fig = coverage_figure(_DESIGN_COUNTS, colors)
        try:
            fig.canvas.draw()
            assert tuple(fig.get_size_inches()) == (7.5, 4.2)
            assert len(fig.axes) == 1
            (ax,) = fig.axes

            assert ax.get_xscale() == "log"
            assert ax.get_xlim() == (edges[0], edges[-1])
            np.testing.assert_allclose(ax.get_xticks(), edges)
            assert [t.get_text() for t in ax.get_xticklabels()] == [
                f"{edge:.2f}" for edge in edges
            ]
            assert isinstance(ax.xaxis.get_minor_locator(), NullLocator)
            assert len(ax.get_xticks(minor=True)) == 0
            assert ax.get_xlabel() == "range (head circumradii)"

            dividers = [
                line
                for line in ax.get_lines()
                if line.get_gid() is None and len(set(line.get_xdata())) == 1
            ]
            assert sorted(
                float(line.get_xdata()[0]) for line in dividers
            ) == pytest.approx(sorted(edges))
            for line in dividers:
                assert to_hex(line.get_color()) == to_hex(colors.grid)

            assert ax.get_ylim() == (0.0, 1.05)
            assert ax.get_ylabel() == "cases inside 95% interval"
            np.testing.assert_allclose(ax.get_yticks(), [0.0, 0.25, 0.5, 0.75, 1.0])
            assert [t.get_text() for t in ax.get_yticklabels()] == [
                "0%",
                "25%",
                "50%",
                "75%",
                "100%",
            ]

            nominal = one(ax, "nominal-95")
            assert isinstance(nominal, Line2D)
            assert_shown(nominal, "line")
            np.testing.assert_allclose(
                nominal.get_ydata(), [COVERAGE_LEVEL, COVERAGE_LEVEL]
            )
            assert to_hex(nominal.get_color()) == to_hex(colors.threshold)
            assert nominal.get_linestyle() == "--"
            assert nominal.get_label() == "95% nominal"

            for i, band in enumerate(bands):
                mid = math.sqrt(band.lower * band.upper)
                radial_x = mid / 1.04
                mass_x = mid * 1.04

                r_mark = one(ax, f"radial-rate-{i}")
                assert isinstance(r_mark, Line2D)
                assert_shown(r_mark, "marks")
                np.testing.assert_allclose(
                    r_mark.get_xydata(),
                    [[radial_x, band.radial_covered / band.n]],
                    rtol=1e-12,
                    atol=0,
                )
                assert r_mark.get_linestyle() == "None"
                assert r_mark.get_marker() == "o"
                assert to_hex(r_mark.get_color()) == to_hex(colors.belief)

                r_bar = one(ax, f"radial-interval-{i}")
                assert isinstance(r_bar, LineCollection)
                assert_shown(r_bar, "segments")
                np.testing.assert_allclose(
                    r_bar.get_segments(),
                    [
                        [
                            [radial_x, band.radial_wilson[0]],
                            [radial_x, band.radial_wilson[1]],
                        ]
                    ],
                    rtol=1e-12,
                    atol=0,
                )
                assert {to_hex(c) for c in to_rgba_array(r_bar.get_colors())} == {
                    to_hex(colors.belief)
                }

                m_mark = one(ax, f"mass-rate-{i}")
                assert isinstance(m_mark, Line2D)
                assert_shown(m_mark, "marks")
                np.testing.assert_allclose(
                    m_mark.get_xydata(),
                    [[mass_x, band.mass_covered / band.n]],
                    rtol=1e-12,
                    atol=0,
                )
                assert m_mark.get_linestyle() == "None"
                assert m_mark.get_marker() == "D"
                assert to_hex(m_mark.get_color()) == to_hex(colors.belief_alt)

                m_bar = one(ax, f"mass-interval-{i}")
                assert isinstance(m_bar, LineCollection)
                assert_shown(m_bar, "segments")
                np.testing.assert_allclose(
                    m_bar.get_segments(),
                    [[[mass_x, band.mass_wilson[0]], [mass_x, band.mass_wilson[1]]]],
                    rtol=1e-12,
                    atol=0,
                )
                assert {to_hex(c) for c in to_rgba_array(m_bar.get_colors())} == {
                    to_hex(colors.belief_alt)
                }

            legend = ax.get_legend()
            assert legend is not None
            assert legend._loc == Legend.codes["lower left"]
            assert [t.get_text() for t in legend.get_texts()] == [
                "distance",
                "mass",
                "95% nominal",
            ]
            leg_box = legend.get_window_extent()
            ax_box = ax.get_window_extent()
            assert (leg_box.x0 + leg_box.x1) / 2 < (ax_box.x0 + ax_box.x1) / 2
            assert (leg_box.y0 + leg_box.y1) / 2 < (ax_box.y0 + ax_box.y1) / 2

            assert off_palette(fig, colors) == set()
        finally:
            plt.close(fig)


def test_coverage_figure_keeps_matplotlib_lazy() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "from clocks._uncertainty_diagnostic import ("
                "coverage_figure, coverage_summary_sentence, "
                "coverage_mass_split_sentence, uncertainty_verdict_sentence"
                "); "
                "assert 'matplotlib' not in sys.modules; "
                "assert 'clocks._echo_study' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


# --- committed uncertainty diagnostic pins ---------------------------------


@pytest.fixture(scope="module")
def committed_diagnostic() -> UncertaintyDiagnostic:
    # Every committed_* pin below reads this fixture, so it refuses any file
    # other than the accepted one even when those tests run on their own.
    path = REPO_ROOT / DIAGNOSTIC_PATH
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        POPULATION_UNCERTAINTY_HASH
    )
    return read_uncertainty_diagnostic(path, MANIFEST, RELEASE_PATH)


def test_committed_diagnostic_matches_the_release(
    committed_diagnostic: UncertaintyDiagnostic,
) -> None:
    header = committed_diagnostic.header
    assert header["status"] == "diagnostic"
    assert len(committed_diagnostic.cases) == 384
    assert header["max_mean_diff_vs_release"] == 0.0
    assert header["release_sha256"] == RELEASE_SHA256 == POPULATION_RELEASE_HASH
    assert header["manifest_semantic_sha256"] == MANIFEST["semantic_sha256"]
    assert header["generating_revision"] == UNCERTAINTY_GENERATING_REVISION
    for diag_case, release_case in zip(
        committed_diagnostic.cases, RELEASE.cases, strict=True
    ):
        assert diag_case.case_id == release_case.case_id
        assert diag_case.mean == release_case.mean


def test_committed_band_coverage(
    committed_diagnostic: UncertaintyDiagnostic,
) -> None:
    bands = band_coverage(committed_diagnostic)
    assert len(bands) == 6
    assert tuple(band.n for band in bands) == (64, 64, 64, 64, 64, 64)
    assert tuple(band.radial_covered for band in bands) == (61, 61, 52, 53, 50, 64)
    assert tuple(band.mass_covered for band in bands) == (61, 60, 49, 53, 50, 64)
    assert sum(band.radial_covered for band in bands) == 341
    assert sum(band.mass_covered for band in bands) == 337

    sigma3_by_band = tuple(
        sum(
            1
            for case in committed_diagnostic.cases
            if case.stratum_index == stratum and case.covered_3sigma
        )
        for stratum in range(6)
    )
    assert sigma3_by_band == (63, 64, 60, 62, 62, 64)
    assert sum(sigma3_by_band) == 375


def test_committed_mass_split(
    committed_diagnostic: UncertaintyDiagnostic,
) -> None:
    split = mass_split_coverage(committed_diagnostic, MANIFEST)
    assert split == MassSplit(
        threshold=0.04,
        light_n=182,
        light_radial=149,
        light_mass=146,
        heavy_n=202,
        heavy_radial=192,
        heavy_mass=191,
    )


def test_committed_spot_check_cases(
    committed_diagnostic: UncertaintyDiagnostic,
) -> None:
    by_id = {case.case_id: case for case in committed_diagnostic.cases}

    s00_c027 = by_id["echolocation-population-v1-release-s00-c027"]
    assert s00_c027.radial_95_covered is False
    assert s00_c027.marginal_95_covered == (False, False, False, False)
    assert s00_c027.covered_3sigma is False

    s03_c005 = by_id["echolocation-population-v1-release-s03-c005"]
    assert s03_c005.radial_95_covered is False
    assert s03_c005.marginal_95_covered == (False, False, False, False)
    assert s03_c005.covered_3sigma is True

    default_ids = tuple(
        f"echolocation-population-v1-release-s0{stratum}-c000" for stratum in range(6)
    )
    assert default_ids == DIAGNOSTIC_CASE_IDS
    for case_id in default_ids:
        case = by_id[case_id]
        assert case.radial_95_covered is True, case_id
        assert case.marginal_95_covered[3] is True, case_id
        assert case.covered_3sigma is True, case_id


def test_committed_coverage_sentences(
    committed_diagnostic: UncertaintyDiagnostic,
) -> None:
    assert coverage_summary_sentence(committed_diagnostic) == (
        "Across all 384 population cases, the 95% interval covered the true "
        "distance in 341 cases (89%) and the true mass in 337 (88%). Coverage "
        "stayed near 95% in the two closest bands (94% to 95%), dipped to 77% "
        "to 83% in the middle three bands, and hit 100% (all 64 cases) in the "
        "farthest band."
    )
    assert coverage_mass_split_sentence(committed_diagnostic, MANIFEST) == (
        "Splitting at 0.04, the median of the study’s mass distribution, "
        "shows where the misses fall: the 95% distance interval covered the "
        "true distance in 192 of 202 heavier-mass cases (95%), against 149 "
        "of 182 lighter-mass cases (82%)."
    )
    assert uncertainty_verdict_sentence(
        _committed_range_study(), committed_diagnostic
    ) == (
        "The uncertainty checks add a caution: median position spread widens "
        "with range, yet inside both far ranges larger errors tend to come with "
        "smaller spreads. Across the population, the 95% intervals covered 89% "
        "of distances and 88% of masses."
    )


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
