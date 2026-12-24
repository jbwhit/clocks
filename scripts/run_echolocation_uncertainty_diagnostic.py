"""Record and reproduce the echolocation population uncertainty diagnostic.

Two subcommands, each requiring single-threaded BLAS (``OMP_NUM_THREADS=1``,
``OPENBLAS_NUM_THREADS=1``, ``MKL_NUM_THREADS=1``, ``VECLIB_MAXIMUM_THREADS=1``)
and checking every precondition before any worker starts:

- ``record --revision <SHA> [--workers N]`` runs all 384 cases at HEAD (which
  must equal ``<SHA>``) on a clean tree from the tracked manifest and frozen
  population release, validates ``max_mean_diff_vs_release == 0.0`` and the
  full diagnostic schema, re-checks the clean tree, HEAD, tracked inputs and
  absent target right before publication, and publishes
  ``assets/echolocation_population_uncertainty.json`` with no-replace link
  semantics.
- ``reproduce --output <path> [--cases <id,...>] [--workers N]`` reruns the
  six diagnostic cases (or the given ones, in ``case_index`` order) on a clean
  tree against the tracked manifest, release and diagnostic, writes a
  ``status: "reproduction"`` file outside ``assets/``, prints the comparison
  and exits 0 whatever the differences.

"Clean tree" means ``git status --porcelain --untracked-files=normal`` prints
nothing. Progress goes to stderr; ``reproduce``'s stdout holds only the
comparison.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \\
      VECLIB_MAXIMUM_THREADS=1 \\
      uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py \\
      record --revision <SHA> --workers 5
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \\
      VECLIB_MAXIMUM_THREADS=1 \\
      uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py \\
      reproduce --output "<path>"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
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
from typing import cast

import numpy
import scipy

from clocks._population_study import (
    DIAGNOSTIC_CASE_IDS,
    PopulationStudy,
    load_population_study,
)
from clocks._reliability import load_manifest
from clocks._uncertainty_diagnostic import (
    DIAGNOSTIC_PATH,
    DiagnosticCase,
    UncertaintyDiagnostic,
    load_uncertainty_diagnostic,
    run_diagnostic_case,
)

MANIFEST_PATH = Path("assets") / "echolocation_population_manifest.json"
RELEASE_PATH = Path("assets") / "echolocation_population_study.json"
THREAD_ENV_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)
_SCHEMA_VERSION = 1
_DIAGNOSTIC_STUDY = "echolocation_population_uncertainty_diagnostic"
_STUDY_VERSION = 1
_REVISION = re.compile(r"[0-9a-f]{40}", re.ASCII)


class Refusal(Exception):
    """A precondition failed, or a run produced nothing publishable."""


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        return args.command(args)
    except Refusal as refusal:
        print(
            f"run_echolocation_uncertainty_diagnostic: error: {refusal}",
            file=sys.stderr,
        )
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


def _record(args: argparse.Namespace) -> int:
    _require_single_threaded_blas()
    root = _repository_root()
    head = _check_record_state(root, args.revision, after_workers=False)
    manifest = _committed_manifest(root)
    release_bytes, release = _committed_release(root, manifest)
    release_sha256 = hashlib.sha256(release_bytes).hexdigest()
    manifest_cases = cast(Sequence[Mapping[str, object]], manifest["cases"])
    jobs = [_job(case, manifest) for case in manifest_cases]

    records = _run_jobs(jobs, args.workers)

    max_mean_diff = _max_mean_diff_vs_release(records, release)
    if max_mean_diff != 0.0:
        raise Refusal(
            f"max_mean_diff_vs_release is {max_mean_diff!r} (must be 0.0); "
            "nothing was written"
        )
    document = _document(
        manifest,
        status="diagnostic",
        revision=head,
        release_sha256=release_sha256,
        max_mean_diff=max_mean_diff,
        records=records,
    )
    try:
        data = _encode(document)
        load_uncertainty_diagnostic(data, manifest, release_bytes)
    except ValueError as error:
        raise Refusal(
            f"the diagnostic does not validate: {error}; nothing was written"
        ) from error

    _check_record_state(root, args.revision, after_workers=True)
    destination = root / DIAGNOSTIC_PATH
    _publish(destination, data, DIAGNOSTIC_PATH)
    _progress(f"wrote {DIAGNOSTIC_PATH}")
    return 0


def _reproduce(args: argparse.Namespace) -> int:
    _require_single_threaded_blas()
    requested = _requested_ids(args.cases)
    root = _repository_root()
    _require_clean_tree(root)
    manifest = _committed_manifest(root)
    release_bytes, release = _committed_release(root, manifest)
    diagnostic_bytes, diagnostic = _committed_diagnostic(root, manifest, release_bytes)
    cases = _selected_cases(manifest, requested)
    output = _free_output(args.output, root)
    head = _head(root)
    release_sha256 = hashlib.sha256(release_bytes).hexdigest()
    diagnostic_sha256 = hashlib.sha256(diagnostic_bytes).hexdigest()
    jobs = [_job(case, manifest) for case in cases]

    records = _run_jobs(jobs, args.workers)

    max_mean_diff = _max_mean_diff_vs_release(records, release)
    document = _document(
        manifest,
        status="reproduction",
        revision=head,
        release_sha256=release_sha256,
        max_mean_diff=max_mean_diff,
        records=records,
    )
    try:
        data = _encode(document)
        reproduction = load_uncertainty_diagnostic(data, manifest, release_bytes)
    except ValueError as error:
        raise Refusal(f"the reproduction does not validate: {error}") from error
    _publish(output, data, Path(args.output))
    _progress(f"wrote {output}")
    print(_comparison_text(head, diagnostic, diagnostic_sha256, reproduction))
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
    """Run one diagnostic case; identity, range and mass come from the manifest."""
    outcome = run_diagnostic_case(
        job["position"],
        job["mass"],
        job["observation_seed"],
        job["inference_seed"],
        job["controls"],
    )
    return {
        "case_id": job["case_id"],
        "case_index": job["case_index"],
        "stratum_index": job["stratum_index"],
        "range_r": job["range_r"],
        "mass": job["mass"],
        "mean": outcome["mean"],
        "std": outcome["std"],
        "pos_std": outcome["pos_std"],
        "mass_std": outcome["mass_std"],
        "radial_95_lower": outcome["radial_95_lower"],
        "radial_95_upper": outcome["radial_95_upper"],
        "radial_95_covered": outcome["radial_95_covered"],
        "marginal_95_lower": outcome["marginal_95_lower"],
        "marginal_95_upper": outcome["marginal_95_upper"],
        "marginal_95_covered": outcome["marginal_95_covered"],
        "covered_3sigma": outcome["covered_3sigma"],
        "ess": outcome["ess"],
        "distinct": outcome["distinct"],
    }


def _job(case: Mapping[str, object], manifest: Mapping[str, object]) -> dict:
    """Plain picklable arguments for one case: no mapping proxies."""
    return {
        "case_id": str(case["case_id"]),
        "case_index": int(cast(int, case["case_index"])),
        "stratum_index": int(cast(int, case["stratum_index"])),
        "range_r": float(cast(float, case["range_r"])),
        "mass": float(cast(float, case["mass"])),
        "position": tuple(float(v) for v in cast(Sequence[float], case["position"])),
        "observation_seed": int(cast(int, case["observation_seed"])),
        "inference_seed": int(cast(int, case["inference_seed"])),
        "controls": dict(cast(Mapping[str, object], manifest["controls"])),
    }


# --- preconditions ---------------------------------------------------------


def _require_single_threaded_blas() -> None:
    bad = [
        f"{name}={os.environ[name]!r}" if name in os.environ else f"{name} is unset"
        for name in THREAD_ENV_VARS
        if os.environ.get(name) != "1"
    ]
    if bad:
        raise Refusal(
            "single-threaded BLAS is required (each must be '1'): " + ", ".join(bad)
        )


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


def _check_record_state(root: Path, revision: str, *, after_workers: bool) -> str:
    destination = root / DIAGNOSTIC_PATH
    if os.path.lexists(destination):
        if after_workers:
            raise Refusal(
                f"{DIAGNOSTIC_PATH} appeared after the preconditions were checked "
                "and was left untouched; nothing was written"
            )
        raise Refusal(f"{DIAGNOSTIC_PATH} already exists; record never replaces it")
    _require_clean_tree(root)
    head = _head(root)
    if head != revision:
        raise Refusal(f"HEAD is {head}, not the given revision {revision}")
    _require_tracked(root, MANIFEST_PATH)
    _require_tracked(root, RELEASE_PATH)
    return head


def _committed_manifest(root: Path) -> Mapping[str, object]:
    _require_tracked(root, MANIFEST_PATH)
    try:
        return load_manifest(root / MANIFEST_PATH)
    except (OSError, ValueError) as error:
        raise Refusal(f"{MANIFEST_PATH} does not load: {error}") from error


def _committed_release(
    root: Path, manifest: Mapping[str, object]
) -> tuple[bytes, PopulationStudy]:
    _require_tracked(root, RELEASE_PATH)
    try:
        data = (root / RELEASE_PATH).read_bytes()
        study = load_population_study(data, manifest)
    except (OSError, ValueError) as error:
        raise Refusal(f"{RELEASE_PATH} does not load as a release: {error}") from error
    return data, study


def _committed_diagnostic(
    root: Path,
    manifest: Mapping[str, object],
    release_bytes: bytes,
) -> tuple[bytes, UncertaintyDiagnostic]:
    _require_tracked(root, DIAGNOSTIC_PATH)
    try:
        data = (root / DIAGNOSTIC_PATH).read_bytes()
        diagnostic = load_uncertainty_diagnostic(data, manifest, release_bytes)
    except (OSError, ValueError) as error:
        raise Refusal(
            f"{DIAGNOSTIC_PATH} does not load as a diagnostic: {error}"
        ) from error
    if diagnostic.header["status"] != "diagnostic":
        raise Refusal(
            f"{DIAGNOSTIC_PATH} must have status 'diagnostic', "
            f"got {diagnostic.header['status']!r}"
        )
    return data, diagnostic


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
    manifest_cases = cast(Sequence[Mapping[str, object]], manifest["cases"])
    by_id = {str(case["case_id"]): case for case in manifest_cases}
    ids = DIAGNOSTIC_CASE_IDS if requested is None else requested
    unknown = [case_id for case_id in ids if case_id not in by_id]
    if unknown:
        raise Refusal(f"--cases names unknown case ids: {', '.join(unknown)}")
    return sorted(
        (by_id[case_id] for case_id in ids),
        key=lambda case: int(cast(int, case["case_index"])),
    )


def _free_output(given: str, root: Path) -> Path:
    """The resolved output path, refused if taken, parentless or inside assets/."""
    if os.path.lexists(given):
        raise Refusal(f"--output {given} already exists; reproduce never replaces it")
    resolved = Path(given).resolve()
    if os.path.lexists(resolved):
        raise Refusal(f"--output {given} resolves to {resolved}, which exists")
    assets = root / "assets"
    for ancestor in resolved.parents:
        # samefile, not path comparison: ASSETS/ is assets/ on a
        # case-insensitive file system.
        if ancestor.exists() and assets.exists() and ancestor.samefile(assets):
            raise Refusal(f"--output {given} lies inside the repository's assets/")
    if not resolved.parent.is_dir():
        raise Refusal(f"--output {given}: its directory {resolved.parent} is missing")
    return resolved


# --- result files and the comparison --------------------------------------


def _environment() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "os": platform.system(),
        "os_release": platform.release(),
        "machine": platform.machine(),
    }


def _max_mean_diff_vs_release(
    records: Sequence[Mapping[str, object]],
    release: PopulationStudy,
) -> float:
    diffs: list[float] = []
    for record in records:
        if not isinstance(record, Mapping):
            raise Refusal(f"worker produced a non-mapping record: {record!r}")
        case_index = record.get("case_index")
        mean = record.get("mean")
        if (
            type(case_index) is not int
            or not 0 <= case_index < len(release.cases)
            or not isinstance(mean, Sequence)
            or isinstance(mean, (str, bytes))
            or len(mean) != 4
        ):
            raise Refusal(
                f"worker produced a malformed record for case_index={case_index!r}"
            )
        for value, expected in zip(mean, release.cases[case_index].mean, strict=True):
            if type(value) is not float or not math.isfinite(value):
                raise Refusal(
                    f"worker produced a non-finite or non-float mean {mean!r}"
                )
            diffs.append(abs(value - expected))
    if not diffs:
        raise Refusal("no case records were produced")
    return max(diffs)


def _document(
    manifest: Mapping[str, object],
    *,
    status: str,
    revision: str,
    release_sha256: str,
    max_mean_diff: float,
    records: list[dict],
) -> dict[str, object]:
    return {
        "schema_version": _SCHEMA_VERSION,
        "study": _DIAGNOSTIC_STUDY,
        "study_version": _STUDY_VERSION,
        "status": status,
        "manifest_semantic_sha256": manifest["semantic_sha256"],
        "release_sha256": release_sha256,
        "generating_revision": revision,
        "controls": dict(cast(Mapping[str, object], manifest["controls"])),
        "max_mean_diff_vs_release": max_mean_diff,
        "environment": _environment(),
        "cases": records,
    }


def _encode(document: Mapping[str, object]) -> bytes:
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
    diagnostic: UncertaintyDiagnostic,
    diagnostic_sha256: str,
    reproduction: UncertaintyDiagnostic,
) -> str:
    diag_by_id = {case.case_id: case for case in diagnostic.cases}
    lines = [
        f"HEAD: {head}",
        f"diagnostic generating_revision: {diagnostic.header['generating_revision']}",
        f"diagnostic sha256: {diagnostic_sha256}",
    ]
    max_numeric_diff = 0.0
    total_flag_disagreements = 0
    for repro in reproduction.cases:
        diag = diag_by_id[repro.case_id]
        row, case_max_diff, case_disagreements = _comparison_row(diag, repro)
        lines.append(row)
        if case_max_diff > max_numeric_diff:
            max_numeric_diff = case_max_diff
        total_flag_disagreements += case_disagreements
    lines.append(
        f"summary: max |numeric diff| = {max_numeric_diff!r}; "
        f"flag disagreements = {total_flag_disagreements}; "
        f"cases = {len(reproduction.cases)}"
    )
    return "\n".join(lines)


def _comparison_row(
    diag: DiagnosticCase, repro: DiagnosticCase
) -> tuple[str, float, int]:
    mean_diffs = [r - d for r, d in zip(repro.mean, diag.mean, strict=True)]
    std_diffs = [r - d for r, d in zip(repro.std, diag.std, strict=True)]
    pos_std_diff = repro.pos_std - diag.pos_std
    mass_std_diff = repro.mass_std - diag.mass_std
    radial_diffs = [
        repro.radial_95_lower - diag.radial_95_lower,
        repro.radial_95_upper - diag.radial_95_upper,
    ]
    marginal_lower_diffs = [
        r - d
        for r, d in zip(repro.marginal_95_lower, diag.marginal_95_lower, strict=True)
    ]
    marginal_upper_diffs = [
        r - d
        for r, d in zip(repro.marginal_95_upper, diag.marginal_95_upper, strict=True)
    ]
    ess_diff = repro.ess - diag.ess
    distinct_diff = repro.distinct - diag.distinct

    numeric_abs = [
        *(abs(v) for v in mean_diffs),
        *(abs(v) for v in std_diffs),
        abs(pos_std_diff),
        abs(mass_std_diff),
        *(abs(v) for v in radial_diffs),
        *(abs(v) for v in marginal_lower_diffs),
        *(abs(v) for v in marginal_upper_diffs),
        abs(ess_diff),
        float(abs(distinct_diff)),
    ]
    max_abs = max(numeric_abs)

    flag_disagreements = (
        int(repro.radial_95_covered != diag.radial_95_covered)
        + sum(
            int(r != d)
            for r, d in zip(
                repro.marginal_95_covered, diag.marginal_95_covered, strict=True
            )
        )
        + int(repro.covered_3sigma != diag.covered_3sigma)
    )

    row = (
        f"{repro.case_id}: "
        f"mean diff {mean_diffs!r}, "
        f"std diff {std_diffs!r}, "
        f"pos_std diff {pos_std_diff!r}, "
        f"mass_std diff {mass_std_diff!r}, "
        f"radial_95 bounds diff {radial_diffs!r}, "
        f"marginal_95_lower diff {marginal_lower_diffs!r}, "
        f"marginal_95_upper diff {marginal_upper_diffs!r}, "
        f"flags radial_95_covered {diag.radial_95_covered}->{repro.radial_95_covered} "
        f"marginal_95_covered "
        f"{list(diag.marginal_95_covered)}->{list(repro.marginal_95_covered)} "
        f"covered_3sigma {diag.covered_3sigma}->{repro.covered_3sigma} "
        f"(disagreements: {flag_disagreements}), "
        f"ess diff {ess_diff!r}, "
        f"distinct diff {distinct_diff}"
    )
    return row, max_abs, flag_disagreements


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
    record = commands.add_parser("record", help="run all 384 diagnostic cases")
    record.add_argument("--revision", type=_revision, required=True)
    reproduce = commands.add_parser("reproduce", help="rerun cases and compare")
    reproduce.add_argument("--output", required=True)
    reproduce.add_argument("--cases", help="comma-separated case ids")
    for sub in (record, reproduce):
        sub.add_argument(
            "--workers",
            type=_workers,
            default=max(1, (os.cpu_count() or 2) // 2),
            help="pool size (default: half the CPUs, at least 1)",
        )
    record.set_defaults(command=_record)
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
