"""Tests for the uncertainty diagnostic runner, with real inference blocked.

Every CLI test calls the imported ``main(argv)`` in-process on a temporary git
repository, never the real one and never as a subprocess. Autouse fixtures keep
inference and real processes out of reach:

- ``_no_process_starts`` makes ``BaseProcess.start`` raise;
- ``_single_threaded_env`` sets the four D5 BLAS thread variables to ``"1"``;
- ``dispatch`` blocks ``_run_jobs`` and ``run_diagnostic_case`` by default;
  positive tests opt in to synchronous dispatch through the real ``_work``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import multiprocessing
import multiprocessing.process
import os
import pickle
import platform
import stat
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

import numpy as np
import pytest
import scipy
from _uncertainty_fixtures import (
    MANIFEST,
    MANIFEST_PATH,
    RELEASE,
    RELEASE_BYTES,
    RELEASE_SHA256,
    REVISION,
    case_record,
    diagnostic_document,
    encode,
)

import clocks._uncertainty_diagnostic as uncertainty_diagnostic
from clocks._uncertainty_diagnostic import (
    DIAGNOSTIC_PATH,
    DiagnosticCase,
    load_uncertainty_diagnostic,
)

ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = ROOT / "scripts" / "run_echolocation_uncertainty_diagnostic.py"
_SPEC = importlib.util.spec_from_file_location(
    "run_echolocation_uncertainty_diagnostic", _SCRIPT
)
assert _SPEC is not None and _SPEC.loader is not None
runner = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(runner)

REAL_RUN_JOBS = runner._run_jobs
REAL_WORK = runner._work

MANIFEST_NAME = "echolocation_population_manifest.json"
RELEASE_NAME = "echolocation_population_study.json"
DIAGNOSTIC_NAME = DIAGNOSTIC_PATH.name
MANIFEST_BYTES = MANIFEST_PATH.read_bytes()
ERROR_PREFIX = "run_echolocation_uncertainty_diagnostic: error:"
THREAD_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)
# Written out, not imported from DIAGNOSTIC_CASE_IDS, so the test pins the ids.
DIAGNOSTIC_IDS = [
    "echolocation-population-v1-release-s00-c000",
    "echolocation-population-v1-release-s01-c000",
    "echolocation-population-v1-release-s02-c000",
    "echolocation-population-v1-release-s03-c000",
    "echolocation-population-v1-release-s04-c000",
    "echolocation-population-v1-release-s05-c000",
]
_IDENTITY_KEYS = frozenset(
    {"case_id", "case_index", "stratum_index", "range_r", "mass"}
)
_MANIFEST_CASES = cast(Sequence[Mapping[str, object]], MANIFEST["cases"])
_BY_SEEDS = {
    (
        int(cast(int, case["observation_seed"])),
        int(cast(int, case["inference_seed"])),
    ): (case)
    for case in _MANIFEST_CASES
}


# --- isolation -------------------------------------------------------------


@pytest.fixture(autouse=True)
def _no_process_starts(monkeypatch):
    def refuse(self):
        raise AssertionError(f"a test tried to start a process: {self!r}")

    monkeypatch.setattr(multiprocessing.process.BaseProcess, "start", refuse)


@pytest.fixture(autouse=True)
def _single_threaded_env(monkeypatch):
    for name in THREAD_VARS:
        monkeypatch.setenv(name, "1")


class Dispatch:
    """The test's view of dispatch: refusing by default, synchronous on request."""

    def __init__(self, monkeypatch):
        self._monkeypatch = monkeypatch
        self.jobs: list[dict] | None = None
        self.workers: int | None = None
        self.case_calls: list[dict[str, object]] = []
        self.records: list[dict] = []
        self.case_overrides: dict[int, dict[str, object]] = {}
        self.transform = lambda records: records
        monkeypatch.setattr(runner, "_run_jobs", self._refuse_dispatch)
        monkeypatch.setattr(runner, "run_diagnostic_case", self._refuse_case)
        monkeypatch.setattr(
            uncertainty_diagnostic, "run_diagnostic_case", self._refuse_case
        )

    def synchronous(self) -> Dispatch:
        self._monkeypatch.setattr(runner, "_run_jobs", self._dispatch)
        self._monkeypatch.setattr(runner, "run_diagnostic_case", self._case_stub)
        return self

    @property
    def dispatched(self) -> bool:
        return self.jobs is not None

    def _refuse_dispatch(self, jobs, workers):
        self.jobs = list(jobs)
        pytest.fail(f"a refusal dispatched {len(jobs)} jobs")

    @staticmethod
    def _refuse_case(*args, **kwargs):
        pytest.fail("run_diagnostic_case ran in a test that did not stub it")

    def _dispatch(self, jobs, workers):
        assert isinstance(workers, int) and workers >= 1
        self.jobs = list(jobs)
        self.workers = workers
        records = []
        for job in jobs:
            pickle.dumps(job)
            record = runner._work(job)
            pickle.dumps(record)
            records.append(record)
        self.records = records
        return self.transform(records)

    def _case_stub(
        self,
        truth_position,
        truth_mass,
        observation_seed,
        inference_seed,
        controls,
    ):
        self.case_calls.append(
            {
                "truth_position": truth_position,
                "truth_mass": truth_mass,
                "observation_seed": observation_seed,
                "inference_seed": inference_seed,
                "controls": controls,
            }
        )
        case = _BY_SEEDS[(observation_seed, inference_seed)]
        index = int(cast(int, case["case_index"]))
        overrides = self.case_overrides.get(index, {})
        record = case_record(index, **overrides)  # type: ignore[arg-type]
        return {k: v for k, v in record.items() if k not in _IDENTITY_KEYS}


@pytest.fixture(autouse=True)
def dispatch(monkeypatch):
    return Dispatch(monkeypatch)


# --- temporary repositories ------------------------------------------------


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def _commit(repo: Path, message: str = "fixture") -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD")


def _assets(repo: Path) -> list[str]:
    return sorted(p.name for p in (repo / "assets").iterdir())


def _id(case_index: int) -> str:
    return str(_MANIFEST_CASES[case_index]["case_id"])


def _output(tmp_path: Path, name: str = "reproduction.json") -> Path:
    directory = tmp_path / "out"
    directory.mkdir(exist_ok=True)
    return directory / name


def _corrupt_one_byte(path: Path) -> None:
    data = bytearray(path.read_bytes())
    position = data.index(b'"mass"')
    data[position + 1] = ord("M")
    path.write_bytes(bytes(data))


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Path:
    """A temporary repository with an empty ``assets/``, as current directory."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "Diagnostic Test")
    _git(root, "config", "user.email", "diagnostic-test@example.invalid")
    (root / "README").write_text("fixture repository\n")
    _commit(root, "initial")
    (root / "assets").mkdir()
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def release_repo(repo) -> Path:
    """The repository with the committed manifest and population release."""
    (repo / "assets" / MANIFEST_NAME).write_bytes(MANIFEST_BYTES)
    (repo / "assets" / RELEASE_NAME).write_bytes(RELEASE_BYTES)
    _commit(repo, "manifest and release")
    return repo


@pytest.fixture
def diagnostic_repo(release_repo) -> Path:
    """The repository with manifest, release, and diagnostic committed."""
    (release_repo / DIAGNOSTIC_PATH).write_bytes(encode(diagnostic_document()))
    _commit(release_repo, "diagnostic")
    return release_repo


def _refused(argv: list[str]) -> int:
    code = runner.main(argv)
    assert code == 1, f"{argv} returned {code}, expected 1"
    return code


def _refused_any(argv: list[str]) -> None:
    try:
        code = runner.main(argv)
    except SystemExit as exit_:
        code = exit_.code
    assert code not in (0, None), f"{argv} was not refused"


def _expected_diff_summary(
    diag_cases: Sequence[DiagnosticCase],
    repro_cases: Sequence[DiagnosticCase],
) -> tuple[float, int]:
    diag_by_id = {case.case_id: case for case in diag_cases}
    max_diff = 0.0
    flag_disagreements = 0
    for repro in repro_cases:
        diag = diag_by_id[repro.case_id]
        numeric = [
            *(abs(r - d) for r, d in zip(repro.mean, diag.mean, strict=True)),
            *(abs(r - d) for r, d in zip(repro.std, diag.std, strict=True)),
            abs(repro.pos_std - diag.pos_std),
            abs(repro.mass_std - diag.mass_std),
            abs(repro.radial_95_lower - diag.radial_95_lower),
            abs(repro.radial_95_upper - diag.radial_95_upper),
            *(
                abs(r - d)
                for r, d in zip(
                    repro.marginal_95_lower, diag.marginal_95_lower, strict=True
                )
            ),
            *(
                abs(r - d)
                for r, d in zip(
                    repro.marginal_95_upper, diag.marginal_95_upper, strict=True
                )
            ),
            abs(repro.ess - diag.ess),
            float(abs(repro.distinct - diag.distinct)),
        ]
        max_diff = max(max_diff, *numeric)
        if repro.radial_95_covered != diag.radial_95_covered:
            flag_disagreements += 1
        flag_disagreements += sum(
            r != d
            for r, d in zip(
                repro.marginal_95_covered, diag.marginal_95_covered, strict=True
            )
        )
        if repro.covered_3sigma != diag.covered_3sigma:
            flag_disagreements += 1
    return max_diff, flag_disagreements


# --- D5 thread variables ---------------------------------------------------


@pytest.mark.parametrize("subcommand", ["record", "reproduce"])
@pytest.mark.parametrize("var", THREAD_VARS)
@pytest.mark.parametrize("value", [None, "2"], ids=["unset", "two"])
def test_thread_variables_are_required(
    subcommand, var, value, release_repo, tmp_path, monkeypatch, dispatch, capsys
):
    if subcommand == "reproduce":
        (release_repo / DIAGNOSTIC_PATH).write_bytes(encode(diagnostic_document()))
        _commit(release_repo, "diagnostic")
        output = _output(tmp_path)
        argv = ["reproduce", "--output", str(output)]
    else:
        output = None
        argv = ["record", "--revision", _head(release_repo)]

    if value is None:
        monkeypatch.delenv(var, raising=False)
    else:
        monkeypatch.setenv(var, value)

    _refused(argv)

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert var in err
    assert not dispatch.dispatched
    if subcommand == "record":
        assert not os.path.lexists(release_repo / DIAGNOSTIC_PATH)
    else:
        assert output is not None and not os.path.lexists(output)


# --- record preconditions --------------------------------------------------


@pytest.mark.parametrize("failure", ["dirty-tree", "wrong-revision", "existing-target"])
def test_record_preconditions_before_dispatch(failure, release_repo, dispatch, capsys):
    head = _head(release_repo)
    if failure == "dirty-tree":
        (release_repo / "stray.txt").write_text("untracked\n")
        revision = head
    elif failure == "wrong-revision":
        revision = "f" * 40
        assert revision != head
    else:
        (release_repo / DIAGNOSTIC_PATH).write_bytes(b"existing diagnostic\n")
        head = _commit(release_repo, "existing target")
        revision = head

    _refused(["record", "--revision", revision])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched
    if failure == "dirty-tree":
        assert "stray.txt" in err
        assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]
    elif failure == "wrong-revision":
        assert "HEAD" in err
        assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]
    else:
        assert DIAGNOSTIC_NAME in err
        assert (release_repo / DIAGNOSTIC_PATH).read_bytes() == b"existing diagnostic\n"


def test_record_refuses_an_untracked_file_hidden_by_status_config(
    release_repo, dispatch, capsys
):
    _git(release_repo, "config", "status.showUntrackedFiles", "no")
    (release_repo / "stray.txt").write_text("untracked\n")
    assert _git(release_repo, "status", "--porcelain") == ""

    _refused(["record", "--revision", _head(release_repo)])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert "stray.txt" in err
    assert not dispatch.dispatched


def test_record_refuses_a_dangling_symlink_target(release_repo, dispatch, capsys):
    link = release_repo / DIAGNOSTIC_PATH
    link.symlink_to("nowhere.json")
    _commit(release_repo, "dangling link")

    _refused(["record", "--revision", _head(release_repo)])

    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched
    assert link.is_symlink() and not link.exists()


@pytest.mark.parametrize(
    "revision",
    ["", "abc123", "A" * 40, "0" * 39, "0" * 41, "g" * 40],
)
def test_record_refuses_a_malformed_revision(release_repo, dispatch, revision):
    _refused_any(["record", "--revision", revision])

    assert not dispatch.dispatched


def test_record_refuses_uppercase_head(release_repo, dispatch):
    _refused_any(["record", "--revision", _head(release_repo).upper()])

    assert not dispatch.dispatched


@pytest.mark.parametrize("workers", ["0", "-1"])
def test_record_refuses_fewer_than_one_worker(release_repo, dispatch, workers):
    _refused_any(["record", "--revision", _head(release_repo), "--workers", workers])

    assert not dispatch.dispatched


# --- tracking isolation ----------------------------------------------------


@pytest.mark.parametrize(
    ("subcommand", "untracked_name"),
    [
        ("record", RELEASE_NAME),
        ("record", MANIFEST_NAME),
        ("reproduce", RELEASE_NAME),
        ("reproduce", MANIFEST_NAME),
        ("reproduce", DIAGNOSTIC_NAME),
    ],
)
def test_tracking_is_required(
    subcommand, untracked_name, diagnostic_repo, tmp_path, dispatch, capsys
):
    if subcommand == "record":
        _git(diagnostic_repo, "rm", "-q", DIAGNOSTIC_PATH.as_posix())
        _commit(diagnostic_repo, "remove diagnostic for record test")

    relative = f"assets/{untracked_name}"
    _git(diagnostic_repo, "rm", "--cached", "-q", relative)
    (diagnostic_repo / ".gitignore").write_text(f"{relative}\n")
    _commit(diagnostic_repo, f"untrack and ignore {untracked_name}")

    # Clean tree, file still on disk, only git tracking is absent.
    assert (
        _git(diagnostic_repo, "status", "--porcelain", "--untracked-files=normal") == ""
    )
    assert (diagnostic_repo / relative).is_file()
    assert relative not in _git(diagnostic_repo, "ls-files", "assets").splitlines()

    if subcommand == "record":
        argv = ["record", "--revision", _head(diagnostic_repo)]
    else:
        argv = ["reproduce", "--output", str(_output(tmp_path))]

    _refused(argv)

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert untracked_name in err
    assert not dispatch.dispatched


# --- record post-worker rechecks and mean-diff refusal ---------------------


@pytest.mark.parametrize("mutation", ["creates-target", "dirties-tree", "moves-head"])
def test_record_rechecks_after_workers(mutation, release_repo, monkeypatch, capsys):
    head = _head(release_repo)
    valid_records = list(cast(list[dict], diagnostic_document()["cases"]))
    target = release_repo / DIAGNOSTIC_PATH

    def stub_run_jobs(jobs, workers):
        assert len(jobs) == 384
        if mutation == "creates-target":
            target.write_bytes(b"competitor\n")
        elif mutation == "dirties-tree":
            (release_repo / "stray.txt").write_text("created mid-run\n")
        else:
            _git(release_repo, "commit", "--allow-empty", "-q", "-m", "moved")
            assert (
                _git(release_repo, "status", "--porcelain", "--untracked-files=normal")
                == ""
            )
            assert not os.path.lexists(target)
            assert _head(release_repo) != head
        return valid_records

    monkeypatch.setattr(runner, "_run_jobs", stub_run_jobs)

    _refused(["record", "--revision", head])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    if mutation == "creates-target":
        assert DIAGNOSTIC_NAME in err
        assert target.read_bytes() == b"competitor\n"
        assert _assets(release_repo) == [
            MANIFEST_NAME,
            RELEASE_NAME,
            DIAGNOSTIC_NAME,
        ]
    elif mutation == "dirties-tree":
        assert "stray.txt" in err
        assert not os.path.lexists(target)
        assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]
    else:
        assert "HEAD" in err
        assert not os.path.lexists(target)
        assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


def test_record_refuses_a_nonzero_mean_difference(release_repo, monkeypatch, capsys):
    head = _head(release_repo)
    records = list(cast(list[dict], diagnostic_document()["cases"]))
    release_mean = RELEASE.cases[7].mean
    perturbed_mean = (
        math.nextafter(release_mean[0], math.inf),
        release_mean[1],
        release_mean[2],
        release_mean[3],
    )
    assert perturbed_mean[0] != release_mean[0]
    records[7] = case_record(7, mean=perturbed_mean)

    monkeypatch.setattr(runner, "_run_jobs", lambda jobs, workers: records)

    _refused(["record", "--revision", head])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert "max_mean_diff_vs_release" in err
    assert not os.path.lexists(release_repo / DIAGNOSTIC_PATH)
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


def test_record_publishes_nothing_when_a_worker_raises(
    release_repo, dispatch, monkeypatch
):
    dispatch.synchronous()

    def failing_work(job):
        if job["case_index"] == 5:
            raise RuntimeError("worker failed on case 5")
        return REAL_WORK(job)

    monkeypatch.setattr(runner, "_work", failing_work)

    with pytest.raises(RuntimeError, match="case 5"):
        runner.main(["record", "--revision", _head(release_repo)])

    assert not os.path.lexists(release_repo / DIAGNOSTIC_PATH)
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


@pytest.mark.parametrize("corrupt_name", [MANIFEST_NAME, RELEASE_NAME])
def test_record_refuses_corrupt_manifest_or_release(
    corrupt_name, release_repo, dispatch, capsys
):
    _corrupt_one_byte(release_repo / "assets" / corrupt_name)
    _commit(release_repo, f"corrupt {corrupt_name}")

    _refused(["record", "--revision", _head(release_repo)])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert corrupt_name in err
    assert not dispatch.dispatched


def test_record_validates_the_whole_result_before_publishing(
    release_repo, dispatch, capsys
):
    def flip_flag(records):
        bad = dict(records[40])
        bad["radial_95_covered"] = not bad["radial_95_covered"]
        records[40] = bad
        return records

    dispatch.synchronous().transform = flip_flag

    _refused(["record", "--revision", _head(release_repo)])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert "cases[40].radial_95_covered" in err
    assert not os.path.lexists(release_repo / DIAGNOSTIC_PATH)
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


# --- record happy path -----------------------------------------------------


def test_record_publishes_a_loadable_diagnostic(release_repo, dispatch):
    dispatch.synchronous()
    head = _head(release_repo)

    assert runner.main(["record", "--revision", head, "--workers", "3"]) == 0

    out = (release_repo / DIAGNOSTIC_PATH).read_bytes()
    assert encode(json.loads(out)) == out
    diagnostic = load_uncertainty_diagnostic(out, MANIFEST, RELEASE_BYTES)
    assert diagnostic.header["status"] == "diagnostic"
    assert diagnostic.header["generating_revision"] == head
    assert diagnostic.header["release_sha256"] == RELEASE_SHA256
    assert diagnostic.header["manifest_semantic_sha256"] == MANIFEST["semantic_sha256"]
    assert diagnostic.header["max_mean_diff_vs_release"] == 0.0
    assert len(diagnostic.cases) == 384
    assert dispatch.workers == 3
    assert len(dispatch.case_calls) == 384
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME, DIAGNOSTIC_NAME]


def test_record_jobs_pickle_and_reach_run_diagnostic_case_unchanged(
    release_repo, dispatch
):
    dispatch.synchronous()

    assert runner.main(["record", "--revision", _head(release_repo)]) == 0

    assert dispatch.jobs is not None and len(dispatch.jobs) == 384
    full_width = 0
    for call, case in zip(dispatch.case_calls, _MANIFEST_CASES, strict=True):
        assert type(call["observation_seed"]) is int
        assert type(call["inference_seed"]) is int
        assert call["observation_seed"] == case["observation_seed"]
        assert call["inference_seed"] == case["inference_seed"]
        full_width += int(cast(int, call["observation_seed"])) >= 2**64
        assert type(call["truth_position"]) is tuple
        assert call["truth_position"] == tuple(cast(Sequence[float], case["position"]))
        assert call["truth_mass"] == case["mass"]
        assert call["controls"] == dict(
            cast(Mapping[str, object], MANIFEST["controls"])
        )
    assert full_width > 300


def test_record_defaults_to_half_the_cpus(release_repo, dispatch, monkeypatch):
    dispatch.synchronous()
    monkeypatch.setattr(os, "cpu_count", lambda: 10)

    assert runner.main(["record", "--revision", _head(release_repo)]) == 0

    assert dispatch.workers == 5


@pytest.mark.parametrize("cpus", [None, 1])
def test_record_defaults_to_at_least_one_worker(
    release_repo, dispatch, monkeypatch, cpus
):
    dispatch.synchronous()
    monkeypatch.setattr(os, "cpu_count", lambda: cpus)

    assert runner.main(["record", "--revision", _head(release_repo)]) == 0

    assert dispatch.workers == 1


# --- publication -----------------------------------------------------------


def test_publication_never_replaces(tmp_path, monkeypatch):
    destination = tmp_path / "file.json"
    destination.write_bytes(b"old\n")

    with pytest.raises(FileExistsError):
        runner.publish_no_replace(destination, b"new\n")

    assert destination.read_bytes() == b"old\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.json"]

    # Dangling symlink at destination is also refused without replacing.
    link = tmp_path / "dangling.json"
    link.symlink_to("nowhere.json")
    with pytest.raises(FileExistsError):
        runner.publish_no_replace(link, b"new\n")
    assert link.is_symlink() and not link.exists()

    # Racing competitor appearing before os.link wins without corruption.
    race_target = tmp_path / "race.json"
    real_link = os.link
    staged: list[Path] = []

    def racing_link(source, target, *args, **kwargs):
        staged.append(Path(source))
        Path(target).write_bytes(b"competitor\n")
        return real_link(source, target, *args, **kwargs)

    monkeypatch.setattr(os, "link", racing_link)
    with pytest.raises(FileExistsError):
        runner.publish_no_replace(race_target, b"mine\n")

    assert race_target.read_bytes() == b"competitor\n"
    assert staged and staged[0].parent == tmp_path
    assert staged[0].name.startswith(".race.json.") and staged[0].suffix == ".tmp"
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "dangling.json",
        "file.json",
        "race.json",
    ]


def test_publish_no_replace_syncs_file_then_links_then_syncs_directory(
    tmp_path, monkeypatch
):
    destination = tmp_path / "file.json"
    real_fsync, real_link = os.fsync, os.link
    events = []

    def spy_fsync(descriptor):
        info = os.fstat(descriptor)
        events.append(("fsync", stat.S_ISDIR(info.st_mode), info.st_dev, info.st_ino))
        return real_fsync(descriptor)

    def spy_link(source, target, *args, **kwargs):
        events.append(("link",))
        return real_link(source, target, *args, **kwargs)

    monkeypatch.setattr(os, "fsync", spy_fsync)
    monkeypatch.setattr(os, "link", spy_link)

    runner.publish_no_replace(destination, b"bytes\n")

    published, directory = destination.stat(), tmp_path.stat()
    assert events == [
        ("fsync", False, published.st_dev, published.st_ino),
        ("link",),
        ("fsync", True, directory.st_dev, directory.st_ino),
    ]


# --- reproduce preconditions -----------------------------------------------


def _is_case_insensitive(directory: Path) -> bool:
    probe = directory / "case-probe"
    probe.touch()
    try:
        return (directory / "CASE-PROBE").exists()
    finally:
        probe.unlink()


def test_reproduce_refuses_output_inside_assets(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    _refused(["reproduce", "--output", "assets/x.json"])
    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched
    assert _assets(diagnostic_repo) == [MANIFEST_NAME, RELEASE_NAME, DIAGNOSTIC_NAME]

    link = tmp_path / "into-assets"
    link.symlink_to(diagnostic_repo / "assets")
    _refused(["reproduce", "--output", str(link / "x.json")])
    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched

    if _is_case_insensitive(tmp_path):
        _refused(["reproduce", "--output", "ASSETS/x.json"])
        assert capsys.readouterr().err.startswith(ERROR_PREFIX)
        assert not dispatch.dispatched

    existing = _output(tmp_path, "existing.json")
    existing.write_bytes(b"keep me\n")
    _refused(["reproduce", "--output", str(existing)])
    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched
    assert existing.read_bytes() == b"keep me\n"

    dangling = _output(tmp_path, "dangling.json")
    dangling.symlink_to(tmp_path / "out" / "nowhere.json")
    _refused(["reproduce", "--output", str(dangling)])
    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched


def test_reproduce_refuses_a_missing_parent_directory(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    _refused(["reproduce", "--output", str(tmp_path / "absent" / "x.json")])

    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched
    assert not (tmp_path / "absent").exists()


def test_reproduce_refuses_a_dirty_tree_naming_the_path(
    diagnostic_repo, tmp_path, dispatch, monkeypatch, capsys
):
    # Writing a reproduction inside the worktree (outside assets/) succeeds,
    # then blocks the next clean-tree check and names the untracked path.
    inside_worktree = diagnostic_repo / "repro-in-tree.json"
    dispatch.synchronous()
    assert runner.main(["reproduce", "--output", str(inside_worktree)]) == 0
    assert inside_worktree.is_file()
    capsys.readouterr()

    # Re-arm refusal so the second call must fail before dispatch.
    dispatched_again = False

    def refuse_second(jobs, workers):
        nonlocal dispatched_again
        dispatched_again = True
        pytest.fail("second reproduce dispatched on a dirty tree")

    monkeypatch.setattr(runner, "_run_jobs", refuse_second)

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert "repro-in-tree.json" in err
    assert not dispatched_again


@pytest.mark.parametrize("corrupt_name", [MANIFEST_NAME, RELEASE_NAME])
def test_reproduce_refuses_corrupt_manifest_or_release(
    corrupt_name, diagnostic_repo, tmp_path, dispatch, capsys
):
    _corrupt_one_byte(diagnostic_repo / "assets" / corrupt_name)
    _commit(diagnostic_repo, f"corrupt {corrupt_name}")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert corrupt_name in err
    assert not dispatch.dispatched


def test_reproduce_refuses_fewer_than_one_worker(diagnostic_repo, tmp_path, dispatch):
    _refused_any(["reproduce", "--output", str(_output(tmp_path)), "--workers", "0"])

    assert not dispatch.dispatched


def test_reproduce_reports_an_output_that_appears_mid_run(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    output = _output(tmp_path)

    def appear(records):
        output.write_bytes(b"competitor\n")
        return records

    dispatch.synchronous().transform = appear

    _refused(["reproduce", "--output", str(output)])

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith(ERROR_PREFIX)
    assert output.read_bytes() == b"competitor\n"


def test_reproduce_refuses_a_corrupt_or_reproduction_diagnostic(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    (diagnostic_repo / DIAGNOSTIC_PATH).write_bytes(
        encode(diagnostic_document(status="reproduction"))
    )
    _commit(diagnostic_repo, "reproduction status at diagnostic path")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    err = capsys.readouterr().err
    assert err.startswith(ERROR_PREFIX)
    assert "diagnostic" in err
    assert not dispatch.dispatched

    _corrupt_one_byte(diagnostic_repo / DIAGNOSTIC_PATH)
    _commit(diagnostic_repo, "corrupt diagnostic")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched


@pytest.mark.parametrize(
    "cases",
    [
        "",
        "echolocation-population-v1-release-s09-c000",
        f"{DIAGNOSTIC_IDS[0]},{DIAGNOSTIC_IDS[1]},{DIAGNOSTIC_IDS[0]}",
        f"{DIAGNOSTIC_IDS[0]},",
    ],
    ids=["empty", "unknown", "duplicate", "trailing-empty"],
)
def test_reproduce_refuses_unknown_or_duplicate_cases(
    diagnostic_repo, tmp_path, dispatch, capsys, cases
):
    _refused(["reproduce", "--output", str(_output(tmp_path)), "--cases", cases])

    assert capsys.readouterr().err.startswith(ERROR_PREFIX)
    assert not dispatch.dispatched


# --- reproduce happy path and diffs ----------------------------------------


def test_reproduce_defaults_to_the_six_diagnostic_cases(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    dispatch.synchronous()
    output = _output(tmp_path)
    head = _head(diagnostic_repo)
    assert head != REVISION

    assert runner.main(["reproduce", "--output", str(output)]) == 0

    assert dispatch.jobs is not None
    assert [job["case_id"] for job in dispatch.jobs] == DIAGNOSTIC_IDS
    raw = output.read_bytes()
    assert encode(json.loads(raw)) == raw
    reproduction = load_uncertainty_diagnostic(raw, MANIFEST, RELEASE_BYTES)
    assert reproduction.header["status"] == "reproduction"
    assert reproduction.header["generating_revision"] == head
    assert [case.case_id for case in reproduction.cases] == DIAGNOSTIC_IDS
    captured = capsys.readouterr()
    assert str(output) not in captured.out
    assert "wrote" not in captured.out
    lines = captured.out.splitlines()
    assert lines[0] == f"HEAD: {head}"
    assert lines[1] == f"diagnostic generating_revision: {REVISION}"
    assert (
        lines[2]
        == "diagnostic sha256: "
        + hashlib.sha256((diagnostic_repo / DIAGNOSTIC_PATH).read_bytes()).hexdigest()
    )
    assert (
        lines[-1]
        == "summary: max |numeric diff| = 0.0; flag disagreements = 0; cases = 6"
    )


def test_reproduce_runs_targeted_cases_in_case_order(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    dispatch.synchronous()
    output = _output(tmp_path)
    # Give s03-c005 (197), s00-c027 (27), s01-c000 (64) out of order.
    given = [_id(197), _id(27), _id(64)]

    assert (
        runner.main(["reproduce", "--output", str(output), "--cases", ",".join(given)])
        == 0
    )

    assert dispatch.jobs is not None
    assert [job["case_index"] for job in dispatch.jobs] == [27, 64, 197]
    reproduction = load_uncertainty_diagnostic(
        output.read_bytes(), MANIFEST, RELEASE_BYTES
    )
    assert [case.case_index for case in reproduction.cases] == [27, 64, 197]
    lines = capsys.readouterr().out.splitlines()
    case_lines = lines[3:-1]
    assert [line.split(":", 1)[0] for line in case_lines] == [
        _id(27),
        _id(64),
        _id(197),
    ]
    assert (
        lines[-1]
        == "summary: max |numeric diff| = 0.0; flag disagreements = 0; cases = 3"
    )


def test_reproduce_prints_diffs_and_exits_zero(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    dispatch.synchronous()
    output = _output(tmp_path)
    head = _head(diagnostic_repo)
    assert head != REVISION

    diag_bytes = (diagnostic_repo / DIAGNOSTIC_PATH).read_bytes()
    diag_sha256 = hashlib.sha256(diag_bytes).hexdigest()
    diagnostic = load_uncertainty_diagnostic(diag_bytes, MANIFEST, RELEASE_BYTES)
    diag0 = diagnostic.cases[0]
    assert diag0.radial_95_covered is True
    assert diag0.marginal_95_covered == (True, True, True, True)
    assert diag0.covered_3sigma is True

    mean_delta = (2.5, -0.25, 0.5, 0.002)
    perturbed_mean = tuple(m + d for m, d in zip(diag0.mean, mean_delta, strict=True))
    perturbed_std = (0.45, 0.55, 0.65, 0.015)
    dispatch.case_overrides[0] = {
        "mean": perturbed_mean,
        "std": perturbed_std,
        "radial_covered": False,
        "marginal_covered": (False, True, False, True),
        "ess": 4487.5,
        "distinct": 3995,
    }

    assert runner.main(["reproduce", "--output", str(output)]) == 0

    reproduction = load_uncertainty_diagnostic(
        output.read_bytes(), MANIFEST, RELEASE_BYTES
    )
    assert reproduction.header["status"] == "reproduction"
    assert reproduction.header["generating_revision"] == head
    assert float(cast(float, reproduction.header["max_mean_diff_vs_release"])) > 0.0

    repro0 = reproduction.cases[0]
    assert repro0.covered_3sigma is False

    expected_max_diff, expected_disagreements = _expected_diff_summary(
        diagnostic.cases, reproduction.cases
    )
    assert expected_max_diff > 0.0
    assert expected_disagreements == 4

    out = capsys.readouterr().out
    lines = out.splitlines()
    assert lines[0] == f"HEAD: {head}"
    assert lines[1] == f"diagnostic generating_revision: {REVISION}"
    assert lines[2] == f"diagnostic sha256: {diag_sha256}"
    assert len(lines) == 3 + len(DIAGNOSTIC_IDS) + 1

    row0 = lines[3]
    assert row0.startswith(f"{DIAGNOSTIC_IDS[0]}: ")
    mean_diffs = [r - d for r, d in zip(repro0.mean, diag0.mean, strict=True)]
    std_diffs = [r - d for r, d in zip(repro0.std, diag0.std, strict=True)]
    radial_diffs = [
        repro0.radial_95_lower - diag0.radial_95_lower,
        repro0.radial_95_upper - diag0.radial_95_upper,
    ]
    marg_lo_diffs = [
        r - d
        for r, d in zip(repro0.marginal_95_lower, diag0.marginal_95_lower, strict=True)
    ]
    marg_hi_diffs = [
        r - d
        for r, d in zip(repro0.marginal_95_upper, diag0.marginal_95_upper, strict=True)
    ]
    assert f"mean diff {mean_diffs!r}" in row0
    assert f"std diff {std_diffs!r}" in row0
    assert f"radial_95 bounds diff {radial_diffs!r}" in row0
    assert f"marginal_95_lower diff {marg_lo_diffs!r}" in row0
    assert f"marginal_95_upper diff {marg_hi_diffs!r}" in row0
    assert "radial_95_covered True->False" in row0
    assert (
        "marginal_95_covered [True, True, True, True]->[False, True, False, True]"
        in row0
    )
    assert "covered_3sigma True->False" in row0
    assert f"ess diff {repro0.ess - diag0.ess!r}" in row0
    assert f"distinct diff {repro0.distinct - diag0.distinct}" in row0
    assert lines[-1] == (
        f"summary: max |numeric diff| = {expected_max_diff!r}; "
        f"flag disagreements = {expected_disagreements}; "
        f"cases = {len(DIAGNOSTIC_IDS)}"
    )


def test_reproduce_summary_counts_distinct_as_float_numeric_diff(
    diagnostic_repo, tmp_path, dispatch, capsys
):
    dispatch.synchronous()
    dispatch.case_overrides[0] = {"distinct": 3999}

    assert (
        runner.main(
            [
                "reproduce",
                "--output",
                str(_output(tmp_path)),
                "--cases",
                DIAGNOSTIC_IDS[0],
            ]
        )
        == 0
    )

    lines = capsys.readouterr().out.splitlines()
    assert (
        lines[-1]
        == "summary: max |numeric diff| = 1.0; flag disagreements = 0; cases = 1"
    )


# --- environment and spawn pool --------------------------------------------


def test_environment_passes_d4(release_repo, dispatch):
    env = runner._environment()
    assert env == {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
    }
    patterns = uncertainty_diagnostic._ENVIRONMENT_PATTERNS
    assert set(env) == set(patterns)
    for key, pattern in patterns.items():
        assert pattern.fullmatch(env[key]) is not None, (key, env[key])

    dispatch.synchronous()
    assert runner.main(["record", "--revision", _head(release_repo)]) == 0
    diagnostic = load_uncertainty_diagnostic(
        (release_repo / DIAGNOSTIC_PATH).read_bytes(), MANIFEST, RELEASE_BYTES
    )
    assert diagnostic.header["environment"] == env


def test_run_jobs_maps_the_worker_over_a_spawn_pool(monkeypatch, capsys):
    events = []

    class FakePool:
        def __init__(self, workers):
            self.workers = workers

        def __enter__(self):
            events.append(("enter", self.workers))
            return self

        def __exit__(self, *exc_info):
            events.append(("exit",))
            return False

        def map(self, function, jobs):
            events.append(("map", function, list(jobs), capsys.readouterr().err))
            return [{"done": job["n"] * 10} for job in jobs]

    class FakeContext:
        def Pool(self, workers):  # noqa: N802 - the multiprocessing spelling
            return FakePool(workers)

    methods = []

    def get_context(method):
        methods.append(method)
        return FakeContext()

    monkeypatch.setattr(multiprocessing, "get_context", get_context)
    jobs = [{"n": 3}, {"n": 1}, {"n": 2}]

    results = REAL_RUN_JOBS(jobs, 4)

    assert results == [{"done": 30}, {"done": 10}, {"done": 20}]
    assert methods == ["spawn"]
    assert events[0] == ("enter", 4)
    kind, function, mapped, err_before_map = events[1]
    assert kind == "map" and function is runner._work and mapped == jobs
    assert events[2:] == [("exit",)]
    assert "3 cases" in err_before_map and "4 workers" in err_before_map
    finish = capsys.readouterr()
    assert finish.out == ""
    assert "finished" in finish.err and " s" in finish.err
    assert "finished" not in err_before_map


def test_importing_the_runner_loads_no_matplotlib():
    code = (
        "import importlib.util, sys; "
        f"spec = importlib.util.spec_from_file_location('r', {str(_SCRIPT)!r}); "
        "mod = importlib.util.module_from_spec(spec); "
        "spec.loader.exec_module(mod); "
        "assert 'matplotlib' not in sys.modules"
    )
    done = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
