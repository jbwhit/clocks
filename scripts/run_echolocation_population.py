"""Freeze, run and reproduce the echolocation population-reliability study.

Three subcommands, each checking every precondition before any worker starts:

- ``freeze`` writes ``assets/echolocation_population_manifest.json`` from
  ``generate_release_manifest()``, on a clean tree, if nothing is there. It runs
  no case.
- ``release --revision <SHA>`` runs all 384 cases at HEAD (which must be
  ``<SHA>``) on a clean tree, from the tracked committed manifest, and writes
  ``assets/echolocation_population_study.json`` only if every case completes,
  every scenario flag agrees with the scorer, and the whole result validates.
- ``reproduce --output <path> [--cases <id,...>]`` reruns the six diagnostic
  cases (or the given ones, in ``case_index`` order) against the tracked
  committed release, writes a ``status: "reproduction"`` file outside
  ``assets/``, prints the comparison and exits 0 whatever the differences.

"Clean tree" means ``git status --porcelain`` prints nothing. Every file is
published by no-replace publication: a temporary file beside the destination,
fsynced, hard-linked into place (which fails if anything is there), unlinked,
then the directory fsynced. Progress goes to stderr; ``reproduce``'s stdout
holds only the comparison.

    uv run --locked scripts/run_echolocation_population.py freeze
    uv run --locked scripts/run_echolocation_population.py release --revision <SHA>
    uv run --locked scripts/run_echolocation_population.py reproduce --output <path>
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy
import scipy

from clocks._population_study import (
    DIAGNOSTIC_CASE_IDS,
    CaseComparison,
    PopulationStudy,
    compare_reproduction,
    load_population_study,
    load_reproduction,
    read_population_study,
    run_case,
)
from clocks._reliability import (
    encode_manifest,
    generate_release_manifest,
    load_manifest,
    require_frozen_release,
)

MANIFEST_PATH = Path("assets") / "echolocation_population_manifest.json"
RELEASE_PATH = Path("assets") / "echolocation_population_study.json"
_REVISION = re.compile(r"[0-9a-f]{40}")


class Refusal(Exception):
    """A precondition failed, or a run produced nothing publishable."""


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        return args.command(args)
    except Refusal as refusal:
        print(f"run_echolocation_population: error: {refusal}", file=sys.stderr)
        return 1


def publish_no_replace(path: Path, data: bytes) -> None:
    """Create ``path`` holding ``data``, or raise; never replace anything there.

    ``os.link`` fails with ``FileExistsError`` when any entry (a dangling
    symlink included) is at ``path``, so a destination that appears during a
    run, or a racing invocation, keeps its bytes.
    """
    destination = Path(path)
    staging: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            staging = Path(temporary.name)
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.link(staging, destination)
    finally:
        if staging is not None:
            staging.unlink(missing_ok=True)
    _fsync_directory(destination.parent)


# --- subcommands -----------------------------------------------------------


def _freeze(args: argparse.Namespace) -> int:
    root = _repository_root()
    _require_clean_tree(root)
    destination = root / MANIFEST_PATH
    if os.path.lexists(destination):
        raise Refusal(f"{MANIFEST_PATH} already exists; freeze never replaces it")
    if not destination.parent.is_dir():
        raise Refusal(f"{MANIFEST_PATH.parent} is not a directory")
    manifest = generate_release_manifest()
    try:
        require_frozen_release(manifest)
    except ValueError as error:
        raise Refusal(f"the generated manifest is not the release: {error}") from error
    _publish(destination, encode_manifest(manifest).encode("utf-8"), MANIFEST_PATH)
    _progress(f"wrote {MANIFEST_PATH}")
    return 0


def _release(args: argparse.Namespace) -> int:
    root = _repository_root()
    _require_clean_tree(root)
    head = _head(root)
    if head != args.revision:
        raise Refusal(f"HEAD is {head}, not the given revision {args.revision}")
    manifest = _committed_manifest(root)
    destination = root / RELEASE_PATH
    if os.path.lexists(destination):
        raise Refusal(f"{RELEASE_PATH} already exists; release never replaces it")
    jobs = [_job(case, manifest) for case in manifest["cases"]]  # type: ignore[attr-defined]

    records = _run_jobs(jobs, args.workers)

    disagreements = [
        r["case_id"] for r in records if r["passed"] != r["scenario_passed"]
    ]
    if disagreements:
        raise Refusal(
            "the scenario's flag disagrees with the scorer for "
            f"{', '.join(disagreements)}; nothing was written"
        )
    data = _encode(_document(manifest, "release", head, records))
    try:
        load_population_study(data, manifest)
    except ValueError as error:
        raise Refusal(
            f"the result does not validate: {error}; nothing was written"
        ) from error
    _publish(destination, data, RELEASE_PATH)
    _progress(f"wrote {RELEASE_PATH}")
    return 0


def _reproduce(args: argparse.Namespace) -> int:
    requested = _requested_ids(args.cases)
    root = _repository_root()
    _require_clean_tree(root)
    manifest = _committed_manifest(root)
    release = _committed_release(root, manifest)
    cases = _selected_cases(manifest, requested)
    output = _free_output(args.output, root)
    head = _head(root)
    jobs = [_job(case, manifest) for case in cases]

    records = _run_jobs(jobs, args.workers)

    data = _encode(_document(manifest, "reproduction", head, records))
    try:
        reproduction = load_reproduction(data, manifest)
    except ValueError as error:
        raise Refusal(f"the reproduction does not validate: {error}") from error
    _publish(output, data, Path(args.output))
    _progress(f"wrote {output}")
    ran = [record["case_id"] for record in records]
    print(
        _comparison_text(
            head, release, compare_reproduction(reproduction, release), ran
        )
    )
    return 0


# --- the pool and the worker -----------------------------------------------


def _run_jobs(jobs: list[dict], workers: int) -> list[dict]:
    """Map ``_work`` over ``jobs`` in a spawn pool; results in job order."""
    _progress(f"starting {len(jobs)} cases on {workers} workers")
    started = time.monotonic()
    with multiprocessing.get_context("spawn").Pool(workers) as pool:
        results = pool.map(_work, jobs)
    _progress(f"finished {len(jobs)} cases in {time.monotonic() - started:.1f} s")
    return results


def _work(job: dict) -> dict:
    """Run and score one case; the identity, range and mass are the manifest's."""
    outcome = run_case(
        job["position"],
        job["mass"],
        job["observation_seed"],
        job["inference_seed"],
        job["controls"],
        job["acceptance"],
    )
    return {
        "case_id": job["case_id"],
        "case_index": job["case_index"],
        "stratum_index": job["stratum_index"],
        "range_r": job["range_r"],
        "mass": job["mass"],
        "mean": list(outcome.mean),
        "position_error": outcome.position_error,
        "mass_error": outcome.mass_error,
        "passed": outcome.passed,
        "scenario_passed": outcome.scenario_passed,
    }


def _job(case: Mapping[str, object], manifest: Mapping[str, object]) -> dict:
    """Plain picklable arguments for one case: no mapping proxies."""
    return {
        "case_id": str(case["case_id"]),
        "case_index": int(case["case_index"]),  # type: ignore[call-overload]
        "stratum_index": int(case["stratum_index"]),  # type: ignore[call-overload]
        "range_r": float(case["range_r"]),  # type: ignore[arg-type]
        "mass": float(case["mass"]),  # type: ignore[arg-type]
        "position": tuple(float(v) for v in case["position"]),  # type: ignore[attr-defined]
        "observation_seed": int(case["observation_seed"]),  # type: ignore[call-overload]
        "inference_seed": int(case["inference_seed"]),  # type: ignore[call-overload]
        "controls": dict(manifest["controls"]),  # type: ignore[call-overload]
        "acceptance": dict(manifest["acceptance"]),  # type: ignore[call-overload]
    }


# --- preconditions ---------------------------------------------------------


def _git(root: Path | None, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, check=False
        )
    except OSError as error:
        raise Refusal(f"git could not be run: {error}") from error


def _repository_root() -> Path:
    """The repository holding the current directory (not this script)."""
    done = _git(None, "rev-parse", "--show-toplevel")
    if done.returncode != 0 or not done.stdout.strip():
        raise Refusal(f"not inside a git repository: {done.stderr.strip()}")
    return Path(done.stdout.strip())


def _require_clean_tree(root: Path) -> None:
    # Explicit, so a status.showUntrackedFiles=no setting cannot hide a file.
    done = _git(root, "status", "--porcelain", "--untracked-files=normal")
    if done.returncode != 0:
        raise Refusal(f"git status failed: {done.stderr.strip()}")
    if done.stdout:
        raise Refusal(
            "the tree is not clean (staged, unstaged or untracked files):\n"
            + done.stdout.rstrip()
        )


def _head(root: Path) -> str:
    done = _git(root, "rev-parse", "HEAD")
    head = done.stdout.strip()
    if done.returncode != 0 or not _REVISION.fullmatch(head):
        raise Refusal(f"HEAD could not be read: {done.stderr.strip()}")
    return head


def _require_tracked(root: Path, relative: Path) -> None:
    done = _git(root, "ls-files", "--error-unmatch", "--", relative.as_posix())
    if done.returncode != 0:
        raise Refusal(f"{relative} is not tracked by git")


def _committed_manifest(root: Path) -> Mapping[str, object]:
    _require_tracked(root, MANIFEST_PATH)
    try:
        return load_manifest(root / MANIFEST_PATH)
    except (OSError, ValueError) as error:
        raise Refusal(f"{MANIFEST_PATH} does not load: {error}") from error


def _committed_release(root: Path, manifest: Mapping[str, object]) -> PopulationStudy:
    _require_tracked(root, RELEASE_PATH)
    try:
        return read_population_study(root / RELEASE_PATH, manifest)
    except (OSError, ValueError) as error:
        raise Refusal(f"{RELEASE_PATH} does not load as a release: {error}") from error


def _requested_ids(cases: str | None) -> tuple[str, ...] | None:
    if cases is None:
        return None
    ids = tuple(cases.split(","))
    if any(not case_id for case_id in ids):
        raise Refusal(f"--cases must list case ids with none empty, got {cases!r}")
    duplicates = sorted({case_id for case_id in ids if ids.count(case_id) > 1})
    if duplicates:
        raise Refusal(f"--cases repeats {', '.join(duplicates)}")
    return ids


def _selected_cases(
    manifest: Mapping[str, object], requested: tuple[str, ...] | None
) -> list[Mapping[str, object]]:
    by_id = {case["case_id"]: case for case in manifest["cases"]}  # type: ignore[attr-defined]
    ids = DIAGNOSTIC_CASE_IDS if requested is None else requested
    unknown = [case_id for case_id in ids if case_id not in by_id]
    if unknown:
        raise Refusal(f"--cases names unknown case ids: {', '.join(unknown)}")
    return sorted((by_id[case_id] for case_id in ids), key=lambda c: c["case_index"])


def _free_output(given: str, root: Path) -> Path:
    """The resolved output path, refused if taken, parentless or inside assets/."""
    if os.path.lexists(given):
        raise Refusal(f"--output {given} already exists; reproduce never replaces it")
    resolved = Path(given).resolve()
    if os.path.lexists(resolved):
        raise Refusal(f"--output {given} resolves to {resolved}, which exists")
    if not resolved.parent.is_dir():
        raise Refusal(f"--output {given}: its directory {resolved.parent} is missing")
    assets = root / "assets"
    for ancestor in resolved.parents:
        # samefile, not path comparison: ASSETS/ is assets/ on a
        # case-insensitive file system.
        if ancestor.exists() and assets.exists() and ancestor.samefile(assets):
            raise Refusal(f"--output {given} lies inside the repository's assets/")
    return resolved


# --- result files and the comparison --------------------------------------


def _document(
    manifest: Mapping[str, object], status: str, revision: str, records: list[dict]
) -> dict:
    return {
        "schema_version": manifest["schema_version"],
        "study": manifest["study"],
        "study_version": manifest["study_version"],
        "status": status,
        "manifest_semantic_sha256": manifest["semantic_sha256"],
        "generating_revision": revision,
        "controls": dict(manifest["controls"]),  # type: ignore[call-overload]
        "acceptance": dict(manifest["acceptance"]),  # type: ignore[call-overload]
        "environment": {
            "python": platform.python_version(),
            "numpy": numpy.__version__,
            "scipy": scipy.__version__,
            "os": platform.system(),
            "os_release": platform.release(),
            "machine": platform.machine(),
        },
        "cases": records,
    }


def _encode(document: dict) -> bytes:
    return (json.dumps(document, indent=2, allow_nan=False) + "\n").encode("utf-8")


def _publish(destination: Path, data: bytes, shown: Path) -> None:
    try:
        publish_no_replace(destination, data)
    except FileExistsError as error:
        raise Refusal(
            f"{shown} appeared after the preconditions were checked and was "
            "left untouched; nothing was written"
        ) from error


def _comparison_text(
    head: str,
    release: PopulationStudy,
    rows: tuple[CaseComparison, ...],
    ran: list[str],
) -> str:
    missing = [case_id for case_id in DIAGNOSTIC_CASE_IDS if case_id not in ran]
    extra = [case_id for case_id in ran if case_id not in DIAGNOSTIC_CASE_IDS]
    lines = [
        f"reproduction revision (HEAD): {head}",
        f"release generating_revision: {release.header['generating_revision']}",
        *(_row(row) for row in rows),
        f"diagnostic cases missing: {', '.join(missing) or 'none'}",
        f"extra cases: {', '.join(extra) or 'none'}",
        (
            f"the run is incomplete: {len(missing)} of the six diagnostic cases "
            "did not run"
            if missing
            else "the run is complete: all six diagnostic cases ran"
        ),
    ]
    return "\n".join(lines)


def _row(row: CaseComparison) -> str:
    text = (
        f"{row.case_id}: mean difference {list(row.mean_difference)!r}, "
        f"position_error difference {row.position_error_difference!r}, "
        f"mass_error difference {row.mass_error_difference!r}, "
        f"passed release {row.release_passed} reproduction "
        f"{row.reproduction_passed}, scenario_passed release "
        f"{row.release_scenario_passed} reproduction "
        f"{row.reproduction_scenario_passed}"
    )
    if row.reproduction_scenario_passed != row.reproduction_passed:
        text += " (the reproduction's scenario flag disagrees with the scorer)"
    return text


# --- arguments and helpers -------------------------------------------------


def _revision(value: str) -> str:
    if not _REVISION.fullmatch(value):
        raise argparse.ArgumentTypeError(
            f"must be 40 lowercase hex characters, got {value!r}"
        )
    return value


def _workers(value: str) -> int:
    try:
        workers = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            f"must be an integer, got {value!r}"
        ) from error
    if workers < 1:
        raise argparse.ArgumentTypeError(f"must be at least 1, got {workers}")
    return workers


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="name", required=True)
    commands.add_parser("freeze", help="write the release manifest").set_defaults(
        command=_freeze
    )
    release = commands.add_parser("release", help="run all 384 cases")
    release.add_argument("--revision", type=_revision, required=True)
    reproduce = commands.add_parser("reproduce", help="rerun cases and compare")
    reproduce.add_argument("--output", required=True)
    reproduce.add_argument("--cases", help="comma-separated case ids")
    for sub in (release, reproduce):
        sub.add_argument(
            "--workers",
            type=_workers,
            default=max(1, (os.cpu_count() or 2) // 2),
            help="pool size (default: half the CPUs, at least 1)",
        )
    release.set_defaults(command=_release)
    reproduce.set_defaults(command=_reproduce)
    return parser.parse_args(argv)


def _progress(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def _fsync_directory(directory: Path) -> None:
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    raise SystemExit(main())
