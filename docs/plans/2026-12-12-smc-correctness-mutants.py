"""Mutation acceptance for the SMC correctness PR: a one-off kept with the plan.

Run from a clean, detached worktree; it rewrites source files there and puts
them back. Exit 0: every mutant KILLED; 1: a mutant SURVIVED or gave NO RESULT;
2: refused to start or a baseline failed; 3: the tree could not be restored.
"""

import argparse
import os
import shutil
import signal
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple, NoReturn

ROOT = Path(__file__).resolve().parents[2]
DROPPED_ENV = ("PYTEST_ADDOPTS", "PYTHONPYCACHEPREFIX")
ENV = {k: v for k, v in os.environ.items() if k not in DROPPED_ENV}
ENV |= {"PYTHONDONTWRITEBYTECODE": "1", "CLOCKS_REQUIRE_NODE": "1"}

# fmt: off
INFERENCE = "src/clocks/inference.py"
LINKS = "scripts/check_site_links.py"
SHIFT = "        shift = max(value for value in values if math.isfinite(value))\n"
DISTINCT = '            "distinct": len(np.unique(particles[weights > 0], axis=0)),\n'
CONVERGED = '            "converged": bool(np.all(per_param_converged)) and stable,\n'
SHORTCUT = "    if ess_at(1.0) >= target_ess:\n        return 1.0\n"
CENTER = "    supported = log_likelihood[base_log_weights > -np.inf]\n"
SYSTEMATIC = (
    "    positions = (rng.uniform() + np.arange(n_draws)) / n_draws\n"
    "    positions = np.minimum(positions, _UNIT_INTERVAL_MAX)\n"
    '    indices = np.searchsorted(cumulative, positions, side="right")\n'
)
TRAILING = "test_trailing_zero_weight_is_never_selected_at_the_endpoint"
INTERIOR = "test_interior_and_trailing_zero_weights_are_never_selected"
FRACTIONS = "test_residual_draws_its_remainder_only_from_positive_fractions"
UPDATE = "test_update_never_resamples_a_zero_weight_particle"
SINGLE = "test_single_positive_weight_is_always_selected"
EQUAL = "test_model_posterior_returns_the_prior_for_equal_enormous_evidences"
DIFFERENCES = "test_model_posterior_depends_only_on_evidence_differences"
IMPOSSIBLE = "test_model_posterior_gives_an_impossible_model_exactly_zero"
DISTINCT_TEST = "test_distinct_counts_whole_rows_that_carry_weight"

MUTANTS = (
    (1, "no centering", INFERENCE, CENTER, "    return 0.0\n" + CENTER,
     ("test_huge_constant_log_likelihood_preserves_nonuniform_weights",)),
    (2, "center on every particle", INFERENCE, CENTER,
     "    supported = log_likelihood\n",
     ("test_zero_weight_particle_does_not_erase_the_survivors_weights",)),
    (3, "old cumulative sum", INFERENCE,
     "    cumulative = np.minimum(np.cumsum(weights), 1.0)\n"
     "    last_positive = int(np.flatnonzero(weights)[-1])\n"
     "    cumulative[last_positive:] = 1.0\n",
     "    cumulative = np.cumsum(weights)\n    cumulative[-1] = 1.0\n",
     (TRAILING, INTERIOR, FRACTIONS, UPDATE)),
    (4, "repair one index", INFERENCE, "    cumulative[last_positive:] = 1.0\n",
     "    cumulative[last_positive] = 1.0\n    cumulative[-1] = 1.0\n",
     (INTERIOR,)),
    (5, "last positive by count", INFERENCE,
     "    last_positive = int(np.flatnonzero(weights)[-1])\n",
     "    last_positive = int(np.count_nonzero(weights)) - 1\n", (INTERIOR,)),
    (7, "compressed residual copies", INFERENCE,
     "    deterministic = np.repeat("
     "np.arange(len(weights_array), dtype=np.intp), counts)\n",
     "    positive = counts[counts > 0]\n"
     "    deterministic = np.repeat("
     "np.arange(len(positive), dtype=np.intp), positive)\n",
     (SINGLE,)),
    (8, "no evidence shift", INFERENCE, SHIFT, "        shift = 0.0\n",
     (EQUAL, DIFFERENCES, IMPOSSIBLE)),
    (9, "shift only equal evidences", INFERENCE, SHIFT,
     "        finite = [value for value in values if math.isfinite(value)]\n"
     "        shift = finite[0] if len(set(finite)) == 1 else 0.0\n",
     (DIFFERENCES,)),
    (10, "no shift beside -inf", INFERENCE, SHIFT,
     SHIFT + "        if -math.inf in values:\n            shift = 0.0\n",
     (IMPOSSIBLE,)),
    (11, "shift by the smallest", INFERENCE, SHIFT, SHIFT.replace("max", "min"),
     ("test_model_posterior_shifts_by_the_largest_evidence",)),
    (12, "normalize by exp and sum", INFERENCE,
     "        log_norm = float(logsumexp(log_joint))\n"
     "        posterior = {\n"
     "            k: float(math.exp(value - log_norm))\n"
     "            for k, value in zip(log_evidence, log_joint, strict=True)\n"
     "        }\n",
     "        raw = np.exp(log_joint)\n"
     "        posterior = {\n"
     "            k: float(value / raw.sum())\n"
     "            for k, value in zip(log_evidence, raw, strict=True)\n"
     "        }\n",
     ("test_model_posterior_normalizes_in_log_space_for_extreme_priors",)),
    (13, "validate through max", INFERENCE,
     "        unusable = any("
     "math.isnan(value) or value == math.inf for value in values)\n"
     "        if unusable or all(value == -math.inf for value in values):\n",
     "        if not math.isfinite(max(values)):\n",
     ("test_model_comparison_rejects_unusable_evidence[nan-second]",)),
    (14, "refuse one model", INFERENCE,
     "        values = list(log_evidence.values())\n",
     "        values = list(log_evidence.values())\n"
     "        if len(values) == 1:\n"
     '            raise ValueError(f"need two or more models; got {log_evidence}")\n',
     ("test_model_posterior_of_a_single_model",)),
    (15, "shift in NumPy", INFERENCE,
     "        log_joint = np.array(\n"
     "            [\n"
     "                (log_evidence[k] - shift) + math.log(self.model_prior[k])\n"
     "                for k in log_evidence\n"
     "            ]\n"
     "        )\n",
     "        log_joint = np.array(values) - shift + np.log(\n"
     "            [self.model_prior[k] for k in log_evidence]\n"
     "        )\n",
     ("test_model_posterior_tolerates_evidences_spanning_the_float_range",)),
    (16, "drop -inf evidence", INFERENCE,
     '        return {"log_evidence": log_evidence, "posterior": posterior}\n',
     "        kept = {k: v for k, v in log_evidence.items() if v > -math.inf}\n"
     '        return {"log_evidence": kept, "posterior": posterior}\n',
     (IMPOSSIBLE,)),
    (17, "no full-step shortcut", INFERENCE, SHORTCUT, "",
     ("test_next_beta_takes_the_full_step_when_it_meets_the_target",)),
    (18, "always the full step", INFERENCE, SHORTCUT, "    return 1.0\n",
     ("test_next_beta_meets_the_target_where_ess_is_not_monotonic",)),
    (19, "count positive weights", INFERENCE, DISTINCT,
     '            "distinct": int(np.count_nonzero(weights > 0)),\n',
     (DISTINCT_TEST,)),
    (20, "unique rows ignoring weight", INFERENCE, DISTINCT,
     '            "distinct": len(np.unique(particles, axis=0)),\n',
     (DISTINCT_TEST,)),
    (21, "first coordinate only", INFERENCE, DISTINCT,
     '            "distinct": len(np.unique(particles[weights > 0][:, 0])),\n',
     (DISTINCT_TEST,)),
    (22, "weights above 1e-15", INFERENCE, DISTINCT,
     DISTINCT.replace("weights > 0", "weights > 1e-15"), (DISTINCT_TEST,)),
    (23, "forward np.int64", INFERENCE,
     '            "distinct": estimate["distinct"],\n',
     '            "distinct": np.int64(estimate["distinct"]),\n',
     (DISTINCT_TEST,)),
    (24, "no stability term", INFERENCE, CONVERGED,
     '            "converged": bool(np.all(per_param_converged)),\n',
     ("test_converged_rejects_a_drifting_collapsed_cloud",)),
    (25, "stability alone", INFERENCE, CONVERGED,
     '            "converged": stable,\n',
     ("test_converged_rejects_a_stable_spread_cloud",)),
    (26, "flush subnormal weights", INFERENCE,
     "            weights, log_increment = "
     "_normalize_log_weights(candidate_log_weights)\n",
     "            weights, log_increment = "
     "_normalize_log_weights(candidate_log_weights)\n"
     "            weights[weights < 2.0**-1022] = 0.0\n",
     ("test_known_limitation_a_weight_rounded_to_zero_never_recovers",)),
    (27, "no whitespace folding", LINKS,
     '        text = " ".join(path.read_text(encoding="utf-8").casefold().split())\n',
     '        text = path.read_text(encoding="utf-8").casefold()\n',
     ("test_prose_contract_catches_line_wrapped_stale_claims",)),
    (28, "searchsorted left", INFERENCE, SYSTEMATIC,
     SYSTEMATIC.replace('side="right"', 'side="left"'),
     (SINGLE, "test_residual_fraction_draw_at_zero_skips_a_zero_fraction")),
)
# fmt: on

ACCEPTANCE_FILES = (
    "tests/test_inference.py",
    "tests/test_smc_rigorous.py",
    "tests/test_particle_diagnostics.py",
    "tests/test_site_prose_contract.py",
    "tests/test_smc_api.py",
    "tests/test_api.py",
    "tests/test_weight_normalization.py",
    "tests/test_weight_filter.py",
    "tests/test_replays.py",
    "tests/test_replay.py",
    "tests/test_model_study.py",
    "tests/test_acceptance_echolocation_3d.py",
    "tests/test_acceptance_multi_mass_2d.py",
)


class Mutant(NamedTuple):
    number: int
    name: str
    path: str
    old: str
    new: str
    must_redden: tuple[str, ...]


class Run(NamedTuple):
    exit_code: int
    cases: int
    errors: int
    failed: list[str]


def stop(code: int, message: str) -> NoReturn:
    print(message, flush=True)
    sys.exit(code)


def capture(*command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=ROOT, env=ENV, capture_output=True, text=True)


def guard(sha: str, code: int) -> None:
    head = capture("git", "rev-parse", "HEAD").stdout.strip()
    if head != sha:
        stop(code, f"guard: HEAD is {head}, not {sha}")
    if capture("git", "symbolic-ref", "-q", "HEAD").returncode != 1:
        stop(code, "guard: HEAD is not detached")
    status = capture("git", "status", "--porcelain", "--untracked-files=all")
    if status.returncode != 0 or status.stdout:
        stop(code, f"guard: tree is not clean:\n{status.stdout}{status.stderr}")


def guard_imports() -> None:
    probe = capture(
        "uv", "run", "--frozen", "python", "-c",
        "import clocks.inference as i, clocks._weight_normalization as n;"
        "print(i.__file__); print(n.__file__)",
    )  # fmt: skip
    paths = [Path(line).resolve() for line in probe.stdout.splitlines()]
    package = ROOT / "src/clocks"
    wanted = [package / "inference.py", package / "_weight_normalization.py"]
    if probe.returncode != 0 or paths != wanted:
        stop(2, f"import guard: {paths}, not {wanted}\n{probe.stderr}")


def run_tests(out: Path, label: str, whole_suite: bool) -> Run | str:
    """Return what the junit file says, or why there is no result."""
    junit = out / f"{label}.xml"
    junit.unlink(missing_ok=True)
    command = ["uv", "run", "--frozen", "pytest", "-q", "-p", "no:cacheprovider"]
    command += ["-rf", f"--junitxml={junit}"]
    command += ["-m", "slow or not slow"] if whole_suite else ACCEPTANCE_FILES
    with (out / f"{label}.log").open("w") as log:
        # Its own process group, so a timeout also kills pytest, not only uv.
        process = subprocess.Popen(
            command, cwd=ROOT, env=ENV, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True,
        )  # fmt: skip
        try:
            exit_code = process.wait(timeout=7200 if whole_suite else 900)
        except subprocess.TimeoutExpired:
            return "timed out"
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    if not junit.exists():
        return f"no junit file (exit {exit_code})"
    try:
        tree = ET.parse(junit).getroot()
    except ET.ParseError as error:
        return f"junit unreadable: {error}"
    cases = list(tree.iter("testcase"))
    errors = sum(int(s.get("errors", "0")) for s in tree.iter("testsuite"))
    errors += len(list(tree.iter("error")))
    failed = [c.get("name", "") for c in cases if c.find("failure") is not None]
    return Run(exit_code, len(cases), errors, failed)


def baseline(args: argparse.Namespace, label: str, reference: int | None) -> int:
    run = run_tests(args.out, label, args.whole_suite)
    guard(args.sha, 3)
    if isinstance(run, str):
        stop(2, f"{label} failed: {run}")
    if run.exit_code != 0 or run.errors or run.failed:
        stop(2, f"{label} failed: {run}")
    if reference is not None and run.cases != reference:
        stop(2, f"{label} failed: {run.cases} testcases, expected {reference}")
    print(f"{label} passed: {run.cases} testcases", flush=True)
    return run.cases


def judge(run: Run | str, reference: int, must_redden: tuple[str, ...]) -> str:
    if isinstance(run, str):
        return f"NO RESULT ({run})"
    if run.cases != reference:
        return f"NO RESULT ({run.cases} testcases, expected {reference})"
    if run.errors:
        return f"NO RESULT ({run.errors} errors)"
    if run.exit_code != (1 if run.failed else 0):
        return f"NO RESULT (exit {run.exit_code}, {len(run.failed)} failures)"
    reddened = all(
        any(name == want or name.startswith(f"{want}[") for name in run.failed)
        for want in must_redden
    )
    return "KILLED" if run.exit_code == 1 and reddened else "SURVIVED"


def run_mutant(args: argparse.Namespace, mutant: Mutant, reference: int) -> tuple:
    number, name, path, old, new, must_redden = mutant
    for cache in list(ROOT.rglob("__pycache__")):
        if ".venv" not in cache.relative_to(ROOT).parts:
            shutil.rmtree(cache)
    target = ROOT / path
    original = target.read_bytes()
    text = original.decode("utf-8")
    if text.count(old) != 1:
        stop(2, f"mutant {number}: {text.count(old)} matches in {path}, need 1")
    try:
        source = text.replace(old, new)
        target.write_bytes(source.encode("utf-8"))
        try:
            compile(source, path, "exec")
        except SyntaxError as error:
            run: Run | str = f"does not compile: {error}"
        else:
            run = run_tests(args.out, f"mutant-{number}", args.whole_suite)
    finally:
        try:
            target.write_bytes(original)
            restored = target.read_bytes() == original
        except OSError as error:
            stop(3, f"mutant {number}: {path} was not restored: {error}")
        if not restored:
            stop(3, f"mutant {number}: {path} was not restored")
        guard(args.sha, 3)
    verdict = judge(run, reference, must_redden)
    failed = [] if isinstance(run, str) else run.failed
    print(f"mutant {number} ({name}): {verdict}, {len(failed)} failed", flush=True)
    return number, name, verdict, failed


def write_report(args: argparse.Namespace, reference: int, rows: list) -> None:
    mode = "whole-suite" if args.whole_suite else "acceptance"
    killed = sum(verdict == "KILLED" for _, _, verdict, _ in rows)
    lines = [
        f"Mutation {mode} run at `{args.sha}`: {killed} of {len(rows)} KILLED.",
        f"Both baselines passed with {reference} testcases.",
        "",
        "| # | Mutant | Verdict | Failed | Failed tests |",
        "|---|---|---|---|---|",
    ]
    for number, name, verdict, failed in rows:
        names = ", ".join(failed).replace("|", "\\|")
        lines.append(f"| {number} | {name} | {verdict} | {len(failed)} | {names} |")
    report = args.out / f"mutants-{args.sha[:12]}-{mode}.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--whole-suite", action="store_true")
    args = parser.parse_args()
    mutants = [Mutant(*row) for row in MUTANTS]
    unnamed = [m.number for m in mutants if not m.must_redden]
    if unnamed:
        stop(2, f"mutants with an empty must_redden: {unnamed}")
    if not args.out.is_absolute():
        stop(2, f"--out must be absolute: {args.out}")
    args.out.mkdir(parents=True, exist_ok=True)
    guard(args.sha, 2)
    guard_imports()
    reference = baseline(args, "baseline-opening", None)
    rows = [run_mutant(args, mutant, reference) for mutant in mutants]
    baseline(args, "baseline-closing", reference)
    write_report(args, reference, rows)
    sys.exit(0 if all(row[2] == "KILLED" for row in rows) else 1)


if __name__ == "__main__":
    main()
