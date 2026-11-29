"""The population runner, exercised so that no test can reach real inference.

Every CLI test calls the imported ``main(argv)`` in-process on a temporary git
repository, never the real one and never as a subprocess. Two autouse fixtures
keep inference out of reach:

- ``_no_process_starts`` makes ``BaseProcess.start`` raise, so any pool or
  process fails the test before it could run a case;
- ``dispatch`` replaces ``_run_jobs`` with a function that fails the test if
  called, and the scenario with one that fails if called. A positive test opts
  in to the synchronous dispatcher, which maps the real ``_work`` over the jobs
  the CLI built, with the scenario stubbed to return fixture means.
"""

import importlib.util
import json
import multiprocessing
import multiprocessing.process
import os
import pickle
import platform
import stat
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import scipy
from _population_fixtures import (
    MANIFEST,
    REVISION,
    encode,
    release_document,
)

import clocks._population_study as population_study
from clocks._population_study import load_population_study, load_reproduction
from clocks._reliability import (
    RELEASE_SEMANTIC_SHA256,
    _semantic_sha256,
    encode_manifest,
    generate_release_manifest,
    load_manifest,
    require_frozen_release,
    validate_manifest,
)
from clocks._scenarios import (
    ECHO_R_HEAD,
    _validate_echolocation_truth,
    build_head_lattice,
)

ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = ROOT / "scripts" / "run_echolocation_population.py"
_SPEC = importlib.util.spec_from_file_location("run_echolocation_population", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
runner = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(runner)

REAL_RUN_JOBS = runner._run_jobs
REAL_WORK = runner._work
MANIFEST_NAME = "echolocation_population_manifest.json"
RELEASE_NAME = "echolocation_population_study.json"
MANIFEST_BYTES = encode_manifest(MANIFEST).encode("utf-8")
CONTROL_KEYS = {
    "n_observations",
    "noise_std",
    "n_particles",
    "ess_target",
    "rejuvenation_steps",
    "proposal_scale",
}
# Written out, not read from DIAGNOSTIC_CASE_IDS, so the test pins the ids.
DIAGNOSTIC_IDS = [
    "echolocation-population-v1-release-s00-c000",
    "echolocation-population-v1-release-s01-c000",
    "echolocation-population-v1-release-s02-c000",
    "echolocation-population-v1-release-s03-c000",
    "echolocation-population-v1-release-s04-c000",
    "echolocation-population-v1-release-s05-c000",
]
_BY_SEEDS = {
    (case["observation_seed"], case["inference_seed"]): case
    for case in MANIFEST["cases"]
}
_HEAD = build_head_lattice()


# --- isolation -------------------------------------------------------------


@pytest.fixture
def allow_real_processes():
    """Requested by name, by one slow test only, to stand the guard below aside."""


@pytest.fixture(autouse=True)
def _no_process_starts(request, monkeypatch):
    if "allow_real_processes" in request.fixturenames:
        # The one spawn smoke test: it runs real processes on purpose, on
        # truths and seeds that are not in the manifest.
        return

    def refuse(self):
        raise AssertionError(f"a test tried to start a process: {self!r}")

    monkeypatch.setattr(multiprocessing.process.BaseProcess, "start", refuse)


class Dispatch:
    """The test's view of dispatch: refusing by default, synchronous on request."""

    def __init__(self, monkeypatch):
        self._monkeypatch = monkeypatch
        self.jobs: list[dict] | None = None
        self.workers: int | None = None
        self.scenario_calls: list[dict] = []
        self.records: list[dict] = []
        release = release_document()
        self.means = {c["case_index"]: list(c["mean"]) for c in release["cases"]}
        self.flag_overrides: dict[int, bool] = {}
        self.transform = lambda records: records
        monkeypatch.setattr(runner, "_run_jobs", self._refuse_dispatch)
        monkeypatch.setattr(
            population_study, "run_echolocation_case", self._refuse_scenario
        )

    def synchronous(self) -> "Dispatch":
        self._monkeypatch.setattr(runner, "_run_jobs", self._dispatch)
        self._monkeypatch.setattr(
            population_study, "run_echolocation_case", self._scenario
        )
        return self

    @property
    def dispatched(self) -> bool:
        return self.jobs is not None

    def _refuse_dispatch(self, jobs, workers):
        self.jobs = list(jobs)
        pytest.fail(f"a refusal dispatched {len(jobs)} jobs")

    @staticmethod
    def _refuse_scenario(**kwargs):
        pytest.fail("the scenario ran in a test that did not stub it")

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

    def _scenario(self, **kwargs):
        self.scenario_calls.append(kwargs)
        case = _BY_SEEDS[(kwargs["observation_seed"], kwargs["inference_seed"])]
        index = case["case_index"]
        mean = self.means[index]
        _, _, scorer_passed = population_study.score(
            mean, case["position"], case["mass"], MANIFEST["acceptance"]
        )
        # The real result carries the validator's recomputed range, which
        # differs from the manifest's for many cases.
        _, _, validator_range = _validate_echolocation_truth(
            kwargs["truth_position"], kwargs["truth_mass"], _HEAD
        )
        return SimpleNamespace(
            mean=np.array(mean, dtype=np.float64),
            passed=self.flag_overrides.get(index, scorer_passed),
            range_r=validator_range,
        )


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


@pytest.fixture
def repo(tmp_path, monkeypatch) -> Path:
    """A temporary repository with an empty ``assets/``, the current directory."""
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.name", "Population Test")
    _git(root, "config", "user.email", "population-test@example.invalid")
    (root / "README").write_text("fixture repository\n")
    _commit(root, "initial")
    (root / "assets").mkdir()
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def manifest_repo(repo) -> Path:
    """The repository with the manifest committed."""
    (repo / "assets" / MANIFEST_NAME).write_bytes(MANIFEST_BYTES)
    _commit(repo, "manifest")
    return repo


@pytest.fixture
def release_repo(manifest_repo) -> Path:
    """The repository with the manifest and a fixture release committed."""
    (manifest_repo / "assets" / RELEASE_NAME).write_bytes(encode(release_document()))
    _commit(manifest_repo, "release")
    return manifest_repo


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD")


def _refused(argv: list[str]) -> None:
    """Run ``main`` and require a nonzero exit, by return or by SystemExit."""
    try:
        code = runner.main(argv)
    except SystemExit as exit_:
        code = exit_.code
    assert code not in (0, None), f"{argv} was not refused"


def _corrupt_one_byte(path: Path) -> None:
    data = bytearray(path.read_bytes())
    position = data.index(b'"mass"')
    data[position + 1] = ord("M")
    path.write_bytes(bytes(data))


def _assets(repo: Path) -> list[str]:
    return sorted(p.name for p in (repo / "assets").iterdir())


def _id(case_index: int) -> str:
    return MANIFEST["cases"][case_index]["case_id"]


# --- freeze ----------------------------------------------------------------


def test_freeze_writes_exactly_the_encoded_release_manifest(repo, dispatch):
    assert runner.main(["freeze"]) == 0

    expected = encode_manifest(generate_release_manifest()).encode("utf-8")
    assert (repo / "assets" / MANIFEST_NAME).read_bytes() == expected
    assert _assets(repo) == [MANIFEST_NAME]
    assert not dispatch.dispatched


def test_freeze_refuses_a_dirty_tree(repo):
    (repo / "stray.txt").write_text("untracked\n")

    _refused(["freeze"])

    assert _assets(repo) == []


def test_freeze_refuses_an_existing_manifest(manifest_repo):
    _refused(["freeze"])

    assert (manifest_repo / "assets" / MANIFEST_NAME).read_bytes() == MANIFEST_BYTES
    assert _assets(manifest_repo) == [MANIFEST_NAME]


def test_freeze_refuses_a_dangling_symlink_at_the_manifest(repo):
    link = repo / "assets" / MANIFEST_NAME
    link.symlink_to("nowhere.json")
    _commit(repo, "dangling link")

    _refused(["freeze"])

    assert link.is_symlink() and not link.exists()
    assert _assets(repo) == [MANIFEST_NAME]


def _valid_but_not_the_release() -> dict:
    """A manifest that validates but is not the frozen population."""
    other = json.loads(encode_manifest(MANIFEST))
    other["cases"][3]["mass"] *= 1 + 1e-12
    other["semantic_sha256"] = _semantic_sha256(other)
    validate_manifest(other)
    return other


def test_freeze_refuses_a_valid_manifest_that_is_not_the_release(
    repo, monkeypatch, capsys
):
    other = _valid_but_not_the_release()
    with pytest.raises(ValueError, match="reserved for the frozen population"):
        require_frozen_release(other)
    monkeypatch.setattr(runner, "generate_release_manifest", lambda: other)

    _refused(["freeze"])

    assert "is not the release" in capsys.readouterr().err
    assert _assets(repo) == []


def test_freeze_keeps_a_manifest_that_appears_after_its_checks(
    repo, monkeypatch, capsys
):
    destination = repo / "assets" / MANIFEST_NAME

    def generate_then_compete():
        manifest = generate_release_manifest()
        destination.write_bytes(b"competitor\n")
        return manifest

    monkeypatch.setattr(runner, "generate_release_manifest", generate_then_compete)

    _refused(["freeze"])

    err = capsys.readouterr().err
    assert f"{MANIFEST_NAME} appeared after the preconditions were checked" in err
    assert "during the run" not in err
    assert destination.read_bytes() == b"competitor\n"
    assert _assets(repo) == [MANIFEST_NAME]


# --- the worker, through the release CLI's own jobs ------------------------


def _release(repo: Path, *extra: str) -> int:
    return runner.main(["release", "--revision", _head(repo), *extra])


def test_release_jobs_pickle_and_reach_the_scenario_unchanged(manifest_repo, dispatch):
    dispatch.synchronous()

    assert _release(manifest_repo) == 0

    assert len(dispatch.jobs) == len(MANIFEST["cases"]) == 384
    assert len(dispatch.scenario_calls) == 384
    full_width = 0
    for call, case in zip(dispatch.scenario_calls, MANIFEST["cases"], strict=True):
        assert type(call["observation_seed"]) is int
        assert type(call["inference_seed"]) is int
        assert call["observation_seed"] == case["observation_seed"]
        assert call["inference_seed"] == case["inference_seed"]
        full_width += call["observation_seed"] >= 2**64
        assert type(call["truth_position"]) is tuple
        assert call["truth_position"] == tuple(case["position"])
        assert call["truth_mass"] == case["mass"]
        controls = {k: v for k, v in call.items() if k in CONTROL_KEYS}
        assert controls == dict(MANIFEST["controls"])
        assert set(call) == CONTROL_KEYS | {
            "truth_position",
            "truth_mass",
            "observation_seed",
            "inference_seed",
        }
    assert full_width > 300


def test_release_records_copy_the_manifest_never_the_validator(manifest_repo, dispatch):
    differs = [
        case["case_index"]
        for case in MANIFEST["cases"]
        if _validate_echolocation_truth(case["position"], case["mass"], _HEAD)[2]
        != case["range_r"]
    ]
    assert differs, "the fixture needs a case whose recomputed range differs"
    dispatch.synchronous()

    assert _release(manifest_repo) == 0

    for record, case in zip(dispatch.records, MANIFEST["cases"], strict=True):
        for key in ("case_id", "case_index", "stratum_index", "range_r", "mass"):
            assert record[key] == case[key], (key, case["case_index"])
            assert type(record[key]) is type(case[key])


# --- release ---------------------------------------------------------------


def test_release_writes_a_file_the_loader_accepts(manifest_repo, dispatch):
    dispatch.synchronous()
    head = _head(manifest_repo)

    assert runner.main(["release", "--revision", head, "--workers", "3"]) == 0

    data = (manifest_repo / "assets" / RELEASE_NAME).read_bytes()
    study = load_population_study(data, MANIFEST)
    assert study.header["status"] == "release"
    assert study.header["generating_revision"] == head
    # Each value against its source, so a hostname (platform.node()) or a
    # path in any field would fail here before reaching a public file.
    assert study.header["environment"] == {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
    }
    assert [c.mean for c in study.cases] == [
        tuple(dispatch.means[i]) for i in range(384)
    ]
    assert dispatch.workers == 3
    assert _assets(manifest_repo) == [MANIFEST_NAME, RELEASE_NAME]


def test_release_defaults_to_half_the_cpus(manifest_repo, dispatch, monkeypatch):
    dispatch.synchronous()
    monkeypatch.setattr(os, "cpu_count", lambda: 10)

    assert _release(manifest_repo) == 0

    assert dispatch.workers == 5


@pytest.mark.parametrize("cpus", [None, 1])
def test_release_defaults_to_at_least_one_worker(
    manifest_repo, dispatch, monkeypatch, cpus
):
    dispatch.synchronous()
    monkeypatch.setattr(os, "cpu_count", lambda: cpus)

    assert _release(manifest_repo) == 0

    assert dispatch.workers == 1


def test_release_refuses_a_dirty_tree(manifest_repo, dispatch):
    (manifest_repo / "stray.txt").write_text("untracked\n")

    _refused(["release", "--revision", _head(manifest_repo)])

    assert not dispatch.dispatched
    assert _assets(manifest_repo) == [MANIFEST_NAME]


def test_release_refuses_an_untracked_file_hidden_by_status_config(
    manifest_repo, dispatch
):
    _git(manifest_repo, "config", "status.showUntrackedFiles", "no")
    (manifest_repo / "stray.txt").write_text("untracked\n")
    assert _git(manifest_repo, "status", "--porcelain") == ""

    _refused(["release", "--revision", _head(manifest_repo)])

    assert not dispatch.dispatched


def test_release_refuses_a_revision_other_than_head(manifest_repo, dispatch):
    other = "f" * 40
    assert other != _head(manifest_repo)

    _refused(["release", "--revision", other])

    assert not dispatch.dispatched


@pytest.mark.parametrize(
    "revision",
    ["", "abc123", "A" * 40, "0" * 39, "0" * 41, "g" * 40, " " + "0" * 39],
)
def test_release_refuses_a_malformed_revision(manifest_repo, dispatch, revision):
    _refused(["release", "--revision", revision])

    assert not dispatch.dispatched


def test_release_refuses_an_uppercase_spelling_of_head(manifest_repo, dispatch):
    _refused(["release", "--revision", _head(manifest_repo).upper()])

    assert not dispatch.dispatched


def test_release_refuses_an_existing_release(manifest_repo, dispatch):
    release = manifest_repo / "assets" / RELEASE_NAME
    release.write_bytes(b"old release\n")
    _commit(manifest_repo, "an existing release")

    _refused(["release", "--revision", _head(manifest_repo)])

    assert not dispatch.dispatched
    assert release.read_bytes() == b"old release\n"


def test_release_refuses_a_dangling_symlink_destination(manifest_repo, dispatch):
    link = manifest_repo / "assets" / RELEASE_NAME
    link.symlink_to("nowhere.json")
    _commit(manifest_repo, "dangling link")

    _refused(["release", "--revision", _head(manifest_repo)])

    assert not dispatch.dispatched
    assert link.is_symlink() and not link.exists()


def test_release_refuses_an_untracked_manifest(repo, dispatch):
    (repo / ".gitignore").write_text(f"assets/{MANIFEST_NAME}\n")
    _commit(repo, "ignore the manifest")
    (repo / "assets" / MANIFEST_NAME).write_bytes(MANIFEST_BYTES)
    assert _git(repo, "status", "--porcelain") == ""
    assert load_manifest(repo / "assets" / MANIFEST_NAME) == MANIFEST

    _refused(["release", "--revision", _head(repo)])

    assert not dispatch.dispatched


def test_release_refuses_a_manifest_that_fails_to_load(manifest_repo, dispatch):
    _corrupt_one_byte(manifest_repo / "assets" / MANIFEST_NAME)
    _commit(manifest_repo, "corrupt manifest")

    _refused(["release", "--revision", _head(manifest_repo)])

    assert not dispatch.dispatched


@pytest.mark.parametrize("workers", ["0", "-1"])
def test_release_refuses_fewer_than_one_worker(manifest_repo, dispatch, workers):
    _refused(["release", "--revision", _head(manifest_repo), "--workers", workers])

    assert not dispatch.dispatched


def test_release_publishes_nothing_when_a_worker_raises(
    manifest_repo, dispatch, monkeypatch
):
    dispatch.synchronous()

    def failing_work(job):
        if job["case_index"] == 5:
            raise RuntimeError("worker failed on case 5")
        return REAL_WORK(job)

    monkeypatch.setattr(runner, "_work", failing_work)

    with pytest.raises(RuntimeError, match="case 5"):
        _release(manifest_repo)

    assert _assets(manifest_repo) == [MANIFEST_NAME]
    assert not os.path.lexists(manifest_repo / "assets" / RELEASE_NAME)


def test_release_stops_on_a_scenario_and_scorer_disagreement(
    manifest_repo, dispatch, capsys
):
    dispatch.synchronous()
    scorer_passed = release_document()["cases"][17]["passed"]
    dispatch.flag_overrides[17] = not scorer_passed

    _refused(["release", "--revision", _head(manifest_repo)])

    assert dispatch.records[17]["scenario_passed"] != dispatch.records[17]["passed"]
    assert _id(17) in capsys.readouterr().err
    assert _assets(manifest_repo) == [MANIFEST_NAME]


def test_release_validates_the_whole_result_before_publishing(
    manifest_repo, dispatch, capsys
):
    def wrong_mass_error(records):
        records[40] = dict(records[40], mass_error=records[40]["mass_error"] + 1e-6)
        assert records[40]["passed"] == records[40]["scenario_passed"]
        return records

    dispatch.synchronous().transform = wrong_mass_error

    _refused(["release", "--revision", _head(manifest_repo)])

    assert "cases[40].mass_error" in capsys.readouterr().err
    assert _assets(manifest_repo) == [MANIFEST_NAME]


def test_release_reports_a_destination_that_appears_mid_run(manifest_repo, dispatch):
    destination = manifest_repo / "assets" / RELEASE_NAME

    def appear(records):
        destination.write_bytes(b"competitor\n")
        return records

    dispatch.synchronous().transform = appear

    _refused(["release", "--revision", _head(manifest_repo)])

    assert destination.read_bytes() == b"competitor\n"
    assert _assets(manifest_repo) == [MANIFEST_NAME, RELEASE_NAME]


# --- reproduce -------------------------------------------------------------


def _output(tmp_path: Path) -> Path:
    directory = tmp_path / "out"
    directory.mkdir(exist_ok=True)
    return directory / "reproduction.json"


def test_reproduce_runs_the_six_diagnostic_cases_by_default(
    release_repo, dispatch, tmp_path, capsys
):
    dispatch.synchronous()
    output = _output(tmp_path)
    head = _head(release_repo)
    assert head != REVISION

    assert runner.main(["reproduce", "--output", str(output)]) == 0

    reproduction = load_reproduction(output.read_bytes(), MANIFEST)
    assert reproduction.header["status"] == "reproduction"
    assert reproduction.header["generating_revision"] == head
    assert [c.case_id for c in reproduction.cases] == DIAGNOSTIC_IDS
    out = capsys.readouterr().out
    rows = [line for line in out.splitlines() if line.startswith("echolocation-")]
    assert [row.split(":")[0] for row in rows] == DIAGNOSTIC_IDS
    assert out.count(head) == 1
    assert out.count(REVISION) == 1
    assert f"reproduction revision (HEAD): {head}\n" in out
    assert f"release generating_revision: {REVISION}\n" in out
    assert "diagnostic cases missing: none\n" in out
    assert "extra cases: none\n" in out
    assert "the run is complete" in out
    assert "incomplete" not in out


def test_reproduce_runs_given_cases_in_case_index_order(
    release_repo, dispatch, tmp_path
):
    dispatch.synchronous()
    output = _output(tmp_path)
    given = [_id(130), _id(5), _id(64)]

    assert (
        runner.main(["reproduce", "--output", str(output), "--cases", ",".join(given)])
        == 0
    )

    assert [job["case_index"] for job in dispatch.jobs] == [5, 64, 130]
    reproduction = load_reproduction(output.read_bytes(), MANIFEST)
    assert [c.case_index for c in reproduction.cases] == [5, 64, 130]


def test_reproduce_reports_missing_and_extra_ids(
    release_repo, dispatch, tmp_path, capsys
):
    dispatch.synchronous()
    given = [DIAGNOSTIC_IDS[1], _id(3), DIAGNOSTIC_IDS[4]]

    assert (
        runner.main(
            [
                "reproduce",
                "--output",
                str(_output(tmp_path)),
                "--cases",
                ",".join(given),
            ]
        )
        == 0
    )

    out = capsys.readouterr().out
    missing = [DIAGNOSTIC_IDS[i] for i in (0, 2, 3, 5)]
    assert f"diagnostic cases missing: {', '.join(missing)}\n" in out
    assert f"extra cases: {_id(3)}\n" in out
    assert "the run is incomplete" in out


def test_reproduce_prints_each_side_in_its_own_column(
    release_repo, dispatch, tmp_path, capsys
):
    dispatch.synchronous()
    release = release_document()
    first = release["cases"][0]
    assert first["passed"] and release["cases"][64]["passed"]
    # Case 0's reproduced mean fails, and the scenario agrees: both columns
    # differ between the sides.
    failing = list(first["mean"])
    failing[0] += 1.75
    dispatch.means[0] = failing
    position_error, mass_error, passed = population_study.score(
        failing, MANIFEST["cases"][0]["position"], first["mass"], MANIFEST["acceptance"]
    )
    assert passed is False
    # Case 64 reproduces exactly, but its scenario flag says it failed.
    dispatch.flag_overrides[64] = False

    assert runner.main(["reproduce", "--output", str(_output(tmp_path))]) == 0

    rows = {
        line.split(":")[0]: line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("echolocation-")
    }
    mean_difference = [a - b for a, b in zip(failing, first["mean"], strict=True)]
    assert rows[DIAGNOSTIC_IDS[0]] == (
        f"{DIAGNOSTIC_IDS[0]}: mean difference {mean_difference!r}, "
        f"position_error difference {position_error - first['position_error']!r}, "
        f"mass_error difference {mass_error - first['mass_error']!r}, "
        "passed release True reproduction False, "
        "scenario_passed release True reproduction False"
    )
    assert rows[DIAGNOSTIC_IDS[1]] == (
        f"{DIAGNOSTIC_IDS[1]}: mean difference [0.0, 0.0, 0.0, 0.0], "
        "position_error difference 0.0, mass_error difference 0.0, "
        "passed release True reproduction True, "
        "scenario_passed release True reproduction False "
        "(the reproduction's scenario flag disagrees with the scorer)"
    )


def test_reproduce_records_and_reports_a_scenario_disagreement(
    release_repo, dispatch, tmp_path, capsys
):
    dispatch.synchronous()
    index = 128
    assert _id(index) == DIAGNOSTIC_IDS[2]
    dispatch.flag_overrides[index] = not release_document()["cases"][index]["passed"]
    output = _output(tmp_path)

    assert runner.main(["reproduce", "--output", str(output)]) == 0

    reproduction = load_reproduction(output.read_bytes(), MANIFEST)
    case = next(c for c in reproduction.cases if c.case_index == index)
    assert case.scenario_passed != case.passed
    row = next(
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith(DIAGNOSTIC_IDS[2])
    )
    assert "disagrees with the scorer" in row


def test_reproduce_progress_goes_to_stderr_only(
    release_repo, dispatch, tmp_path, capsys
):
    dispatch.synchronous()
    output = _output(tmp_path)

    assert runner.main(["reproduce", "--output", str(output)]) == 0

    captured = capsys.readouterr()
    assert str(output) not in captured.out
    assert "wrote" not in captured.out


def test_reproduce_refuses_without_a_committed_release(
    manifest_repo, dispatch, tmp_path
):
    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_a_dirty_tree(release_repo, dispatch, tmp_path):
    (release_repo / "stray.txt").write_text("untracked\n")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_an_untracked_manifest(repo, dispatch, tmp_path):
    (repo / ".gitignore").write_text(f"assets/{MANIFEST_NAME}\n")
    (repo / "assets" / MANIFEST_NAME).write_bytes(MANIFEST_BYTES)
    (repo / "assets" / RELEASE_NAME).write_bytes(encode(release_document()))
    _commit(repo, "a release, with the manifest ignored")
    assert _git(repo, "ls-files", "assets") == f"assets/{RELEASE_NAME}"
    assert _git(repo, "status", "--porcelain") == ""

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_an_untracked_release(manifest_repo, dispatch, tmp_path):
    (manifest_repo / ".gitignore").write_text(f"assets/{RELEASE_NAME}\n")
    _commit(manifest_repo, "ignore the release")
    (manifest_repo / "assets" / RELEASE_NAME).write_bytes(encode(release_document()))
    assert _git(manifest_repo, "status", "--porcelain") == ""

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_a_corrupt_committed_manifest(
    release_repo, dispatch, tmp_path
):
    _corrupt_one_byte(release_repo / "assets" / MANIFEST_NAME)
    _commit(release_repo, "corrupt manifest")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_a_corrupt_committed_release(
    release_repo, dispatch, tmp_path
):
    _corrupt_one_byte(release_repo / "assets" / RELEASE_NAME)
    _commit(release_repo, "corrupt release")

    _refused(["reproduce", "--output", str(_output(tmp_path))])

    assert not dispatch.dispatched


def test_reproduce_refuses_an_existing_output(release_repo, dispatch, tmp_path):
    output = _output(tmp_path)
    output.write_bytes(b"keep me\n")

    _refused(["reproduce", "--output", str(output)])

    assert not dispatch.dispatched
    assert output.read_bytes() == b"keep me\n"


def test_reproduce_refuses_a_dangling_symlink_output(release_repo, dispatch, tmp_path):
    output = _output(tmp_path)
    output.symlink_to(tmp_path / "out" / "nowhere.json")
    assert _git(release_repo, "status", "--porcelain") == ""

    _refused(["reproduce", "--output", str(output)])

    assert not dispatch.dispatched
    assert not os.path.lexists(tmp_path / "out" / "nowhere.json")


def test_reproduce_refuses_a_missing_parent_directory(release_repo, dispatch, tmp_path):
    _refused(["reproduce", "--output", str(tmp_path / "absent" / "x.json")])

    assert not dispatch.dispatched
    assert not (tmp_path / "absent").exists()


def test_reproduce_refuses_an_output_inside_assets(release_repo, dispatch):
    _refused(["reproduce", "--output", "assets/x.json"])

    assert not dispatch.dispatched
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


def test_reproduce_refuses_a_link_into_assets(release_repo, dispatch, tmp_path):
    link = tmp_path / "into-assets"
    link.symlink_to(release_repo / "assets")

    _refused(["reproduce", "--output", str(link / "x.json")])

    assert not dispatch.dispatched
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


def _is_case_insensitive(directory: Path) -> bool:
    probe = directory / "case-probe"
    probe.touch()
    try:
        return (directory / "CASE-PROBE").exists()
    finally:
        probe.unlink()


def test_reproduce_refuses_another_spelling_of_assets(release_repo, dispatch, tmp_path):
    if not _is_case_insensitive(tmp_path):
        pytest.skip("the file system is case-sensitive")

    _refused(["reproduce", "--output", "ASSETS/x.json"])

    assert not dispatch.dispatched
    assert _assets(release_repo) == [MANIFEST_NAME, RELEASE_NAME]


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
def test_reproduce_refuses_bad_case_lists(release_repo, dispatch, tmp_path, cases):
    _refused(["reproduce", "--output", str(_output(tmp_path)), "--cases", cases])

    assert not dispatch.dispatched


def test_reproduce_refuses_fewer_than_one_worker(release_repo, dispatch, tmp_path):
    _refused(["reproduce", "--output", str(_output(tmp_path)), "--workers", "0"])

    assert not dispatch.dispatched


# --- publish_no_replace ----------------------------------------------------


def test_publish_no_replace_never_replaces(tmp_path):
    destination = tmp_path / "file.json"
    destination.write_bytes(b"old\n")

    with pytest.raises(FileExistsError):
        runner.publish_no_replace(destination, b"new\n")

    assert destination.read_bytes() == b"old\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.json"]


def test_publish_no_replace_loses_a_race_without_damage(tmp_path, monkeypatch):
    destination = tmp_path / "file.json"
    real_link = os.link
    staged = []

    def racing_link(source, target, *args, **kwargs):
        staged.append(Path(source))
        Path(target).write_bytes(b"competitor\n")
        return real_link(source, target, *args, **kwargs)

    monkeypatch.setattr(os, "link", racing_link)

    with pytest.raises(FileExistsError):
        runner.publish_no_replace(destination, b"mine\n")

    assert destination.read_bytes() == b"competitor\n"
    assert staged and staged[0].parent == tmp_path
    assert staged[0].name.startswith(".file.json.") and staged[0].suffix == ".tmp"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.json"]


def test_publish_no_replace_syncs_the_file_then_the_directory(tmp_path, monkeypatch):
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

    # The staged file shares the destination's inode once linked.
    published, directory = destination.stat(), tmp_path.stat()
    assert events == [
        ("fsync", False, published.st_dev, published.st_ino),
        ("link",),
        ("fsync", True, directory.st_dev, directory.st_ino),
    ]


def test_publish_no_replace_writes_the_bytes(tmp_path):
    destination = tmp_path / "file.json"

    runner.publish_no_replace(destination, b"bytes\n")

    assert destination.read_bytes() == b"bytes\n"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["file.json"]


# --- _run_jobs -------------------------------------------------------------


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


@pytest.mark.slow
def test_run_jobs_runs_a_real_spawn_pool_on_non_release_truths(
    allow_real_processes, monkeypatch
):
    """The real ``_run_jobs``: a spawn pool, the real ``_work`` and real inference.

    The truth is a hand-written one with seeds that no manifest case uses, so
    no release case runs. The children find ``_work`` because the module is
    registered under its name and ``scripts/`` is on the ``sys.path`` that
    spawn hands them. Not covered: the CLI's own route, where ``_work`` is
    ``__main__._work`` and each child re-imports the script as
    ``__mp_main__``; that route was measured separately in the Task 4 review.
    """
    committed = load_manifest(ROOT / "assets" / MANIFEST_NAME)
    used = {(c["observation_seed"], c["inference_seed"]) for c in committed["cases"]}
    seed_pairs = [(7, 8), (9, 10)]
    assert used.isdisjoint(seed_pairs)
    position = (0.0, 0.0, 3.0 * ECHO_R_HEAD)
    jobs = [
        runner._job(
            {
                "case_id": f"spawn-smoke-{n}",
                "case_index": n,
                "stratum_index": 0,
                "range_r": 3.0,
                "mass": 0.05,
                "position": position,
                "observation_seed": observation_seed,
                "inference_seed": inference_seed,
            },
            committed,
        )
        for n, (observation_seed, inference_seed) in enumerate(seed_pairs)
    ]
    monkeypatch.setitem(sys.modules, runner.__name__, runner)
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))

    results = REAL_RUN_JOBS(jobs, 2)

    assert [r["case_id"] for r in results] == ["spawn-smoke-0", "spawn-smoke-1"]
    for result, job in zip(results, jobs, strict=True):
        assert list(result) == [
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
        ]
        for key in ("case_id", "case_index", "stratum_index", "range_r", "mass"):
            assert result[key] == job[key]
        assert len(result["mean"]) == 4
        assert all(np.isfinite(result["mean"]))
        assert np.isfinite(result["position_error"])
        assert np.isfinite(result["mass_error"])
        assert type(result["scenario_passed"]) is bool
        assert (result["position_error"], result["mass_error"], result["passed"]) == (
            population_study.score(
                result["mean"], position, 0.05, committed["acceptance"]
            )
        )


# --- the committed manifest ------------------------------------------------


def test_the_committed_manifest_is_the_release():
    manifest = load_manifest(ROOT / "assets" / MANIFEST_NAME)

    assert manifest == generate_release_manifest()
    assert manifest["semantic_sha256"] == RELEASE_SEMANTIC_SHA256
