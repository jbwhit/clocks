# Echolocation Population Reliability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run the frozen 384-case echolocation population once, after a review gate, and publish each range band's success rate with a Wilson interval on the Reproducibility page, linked from page 8.

**Architecture:**
- **The analysis module.** `src/clocks/_population_study.py`, new and private, holds:
  - the portable scorer;
  - `run_case`;
  - the result and reproduction readers;
  - the Wilson interval and summaries;
  - the sentence functions and the figure.
- **The runner.** `scripts/run_echolocation_population.py` has three subcommands: `freeze`, `release` and `reproduce`.
- **Stage 1** (Tasks 1–4) ends at a reviewed "generating revision" holding the code and the committed manifest. The coordinator then runs the release.
- **Stage 2** (Task 5) wires the page once the release file is committed.

**Tech Stack:** Python (uv), NumPy, SciPy (`scipy.stats.norm`), `decimal`, Matplotlib through `clocks._style`, Quarto 1.11.9, pytest.

Status: revised after Codex xhigh plan review rounds 1–4 (NOT YET at ad72332, a6d15af, d9cb1ca and e42c5d2) and rounds 5–6 with Gemini (both NOT YET at 4b2858d and 84e6077, no Blocking or Critical); trail on pull request #32.

**Spec:** `docs/plans/2026-11-29-population-reliability-design.md`, approved by Codex and Gemini at 89a7ff8. Its two round-8 Minors are folded in here:
- the `assets/` exclusion compares filesystem identity (Task 4);
- `clocks._style` is imported at runtime only where it is called (Task 3).

## Global Constraints

- **Frozen inputs.** The population, seeds, controls and acceptance come only from the committed manifest (`assets/echolocation_population_manifest.json`), read with `clocks._reliability.load_manifest()`.
  - The acceptance keys are `position_error_max` (1.0), `mass_error_max` (0.04) and `threshold_policy` (`"inclusive"`).
  - The control keys are `n_observations` (80), `noise_std` (0.001), `n_particles` (6000), `ess_target` (0.9), `rejuvenation_steps` (1) and `proposal_scale` (1.5).
- **No release case runs before the gate.** This applies in any test, smoke run or script, beyond the timing probe the spec discloses. Tests use hand-written truths and seeds that are not in the manifest, or patch the worker.
- **The scorer is the study's only classification:**
  - residuals from IEEE subtraction, converted with `Decimal.from_float(float(r))`;
  - squares from `context.multiply`, accumulated as `context.add(context.add(sx, sy), sz)`, then `context.sqrt`;
  - the context is `Context(prec=40, rounding=ROUND_HALF_EVEN, Emin=MIN_EMIN, Emax=MAX_EMAX, capitals=1, clamp=0, flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])`;
  - `float()` once at the end;
  - `passed` is `position_error <= acceptance["position_error_max"] and mass_error <= acceptance["mass_error_max"]`, after checking `acceptance["threshold_policy"] == "inclusive"`. The manifest gives 1.0 and 0.04.
- **No-replace publication:** a temporary file in the destination directory, fsynced; then `os.link` to the destination, then unlink the temporary file, then fsync the directory. An existing destination is never replaced.
- **The result schema is spec v1 exactly.**
  - The top-level fields are `schema_version` (1), `study` (`"echolocation_population"`), `study_version` (1), `status` (`"release"` or `"reproduction"`), `manifest_semantic_sha256`, `generating_revision`, `controls`, `acceptance`, `environment` and `cases`.
  - The environment keys are exactly `python`, `numpy`, `scipy`, `os`, `os_release` and `machine`.
  - Each case has exactly `case_id`, `case_index`, `stratum_index`, `range_r`, `mass`, `mean`, `position_error`, `mass_error`, `passed` and `scenario_passed`. Range and mass are copied from the manifest.
- **The six diagnostic cases** are `echolocation-population-v1-release-s0N-c000` for N = 0 to 5.
- **The public API is frozen at 0.2.0:** `clocks.__all__` and `clocks.viz.__all__` are unchanged.
- **No Matplotlib or `clocks._style` import runs at module level** in `_population_study.py`.
- **Gate before each commit:** `uv run ruff format --check .`, `uv run ruff check .`, `git diff --check` and `uv run pytest -q`; plus `-m slow` when slow tests change. Never verify and commit in one call; rerun the suite after any later change.
- **Public repository:** no local paths, hostnames or user names in committed files.

## Review Focus

1. **A worker raises partway through a run.** Nothing is published: no file exists at the destination, and no temporary file is left (Task 4).
2. **Two `freeze` or `release` invocations race, or the destination appears mid-run.** The second publication fails with an error and the first file is intact (Task 4).
3. **`reproduce --output ASSETS/x.json` on a case-insensitive file system.** It is refused as inside `assets/`, by `samefile` on the resolved ancestors (Task 4).
4. **A caller with a hostile decimal context** (`FloatOperation` trapped, a different precision or rounding in `DefaultContext` and in the thread context). `score` gives the same bits and leaves the caller's flags untouched (Task 1).
5. **A `spawn` worker importing `clocks._population_study`.** `matplotlib` is not in `sys.modules` afterwards, checked in a fresh interpreter (Task 3).

---

## Stage 1: the generating revision

### Task 1: The scorer, the interval and `run_case`

**Files:**
- Create: `src/clocks/_population_study.py`
- Test: `tests/test_population_study.py`

**Interfaces:**
- **Produces:**
  - `DIAGNOSTIC_CASE_IDS: tuple[str, ...]`, the six ids above.
  - `@dataclass(frozen=True) class CaseOutcome`: `mean: tuple[float, float, float, float]`, `position_error: float`, `mass_error: float`, `passed: bool`, `scenario_passed: bool`.
  - `score(mean: Sequence[float], truth_position: Sequence[float], truth_mass: float, acceptance: Mapping[str, object]) -> tuple[float, float, bool]`, giving `(position_error, mass_error, passed)` per the Global Constraints.
  - `wilson_interval(successes: int, n: int, confidence: float = 0.95) -> tuple[float, float]`. Here `z = -scipy.stats.norm.ppf((1 - confidence) / 2)`, `center = (k + z²/2)/(n + z²)` and `half = z*sqrt(k(n-k)/n + z²/4)/(n + z²)`, clipped to [0, 1]. It raises `ValueError` for:
    - `bool` or non-`int` `successes` or `n`;
    - `n <= 0`, or `k` outside [0, n];
    - `confidence` not a finite float in (0, 1).
  - `run_case(truth_position, truth_mass, observation_seed: int, inference_seed: int, controls: Mapping, acceptance: Mapping) -> CaseOutcome`:
    - it calls `clocks._scenarios.run_echolocation_case(truth_position=..., truth_mass=..., observation_seed=..., inference_seed=..., **controls)`;
    - it scores the result's `mean` with `score`;
    - its `scenario_passed` is the scenario result's `passed`.

- [ ] **Step 1: Write the failing tests** (controls and acceptance in every fixture come from `generate_release_manifest()`, since the committed manifest does not exist until Task 4):
  - **`test_score_classifies_inclusively_at_both_cutoffs`:**
    - truth `(0, 0, 0)` with mean `(1.0, 0, 0, m)` passes, and mean `(math.nextafter(1.0, 2), 0, 0, m)` fails on position;
    - with truth mass `0.0`, so the residual is exactly the mean's mass, a mean mass of `0.04` passes and `math.nextafter(0.04, 1.0)` fails on mass.
    - **Nonzero truths and signs,** with binary-exact values: truth `(0.5, -1.0, 2.0)`, mass `0.0625`, and mean `(0.5, -0.25, 3.0, 0.03125)` give residuals `(0.0, 0.75, 1.0)`. So `position_error == 1.25` exactly, `mass_error == 0.03125` exactly, and `passed` is false. Every truth coordinate is used, and the mass residual is negative, which catches a missing `abs()`.
    - **IEEE subtraction, not decimal** (a two-axis case, since in one axis IEEE subtraction is already correctly rounded): mean `(1.0, 2**-26, 0.0)`, truth `(-2**-54, 0.0, 0.0)`, truth mass `0.0`. IEEE subtraction gives the residuals `(1.0, 2**-26, 0.0)`, and the rule gives `position_error == 1.0` exactly, so `passed is True`. A decimal subtraction gives `0x1.0000000000001p+0` and fails. This was verified under the pinned context in round 6. Assert `position_error == 1.0` exactly.
  - **`test_score_pins_exact_bits`:**
    - **The triples:**
      - `(1.0, 2**-26, math.nextafter(2**-53, math.inf))`, Codex's round-5 triple;
      - `(0.6, 0.8, 0.0)`;
      - `(1.0, 2**-26, 2**-27)`, for which the rule gives `0x1.0000000000001p+0`, while the binary64 computation `math.sqrt(x*x + y*y + z*z)` gives `0x1.0000000000000p+0` (verified by Codex in plan round 3). That pins the decimal rule against a float shortcut.
      - **Ruling (deviation from the spec's fixtures):** the spec also asks for a triple whose `np.linalg.norm` differs across BLAS builds. That fixture is not required. It would test `np.linalg.norm`, which the scorer never calls, while the pinned decimal bits test the scorer's own contract directly. They run on the Mac locally and on Linux in CI, so either platform scoring differently fails.
    - **The pinned bits:** each position error's `float.hex()` equals a literal in the test. The test file says how each literal was derived: from this rule on the development Mac, checked by CI on Linux.
    - **The shortcut fails:** for `(1.0, 2**-26, 2**-27)`, the test also asserts that the binary64 shortcut's bits differ, so a scorer rewritten as the shortcut fails.
  - **`test_score_reads_its_cutoffs_from_acceptance`,** with the synthetic acceptance `{"position_error_max": 0.5, "mass_error_max": 0.01, "threshold_policy": "inclusive"}`, and with an acceptance whose `threshold_policy` is `"exclusive"`, which raises `ValueError`:
    - a position error of 0.7, with mass inside both limits, fails under it and passes under the real acceptance;
    - a mass error of 0.02, with position inside both limits, fails under it and passes under the real acceptance. So neither cutoff can be hardcoded.
  - **`test_score_ignores_the_callers_decimal_context`:**
    - set `decimal.DefaultContext` and the thread context to `prec=5`, `ROUND_CEILING`, with `FloatOperation` trapped (restored in a `finally`);
    - `score` returns the same bits as the clean run;
    - the thread context's flags are unchanged (compare `dict(getcontext().flags)` before and after).
  - **`test_wilson_interval_values`:**
    - `(32, 64)` at `confidence=0.5` gives bounds narrower than at 0.95, pinned to `abs=1e-6` from the formula, so a hardcoded `z` fails;
    - `(0, 64)` gives `(0.0, ≈0.056624)` and `(64, 64)` gives `(≈0.943376, 1.0)`, both to `abs=1e-6`;
    - `(32, 64)` gives `(≈0.381021, ≈0.618979)` to `abs=1e-6`;
    - at `(32, 64)`, `confidence=math.nextafter(1.0, 0.0)` returns bounds with `0 < lower < 0.5 < upper < 1`. The upper-tail form gives NaN, which clipping would turn into `[0, 1]`, so a mere finite-bounds check would not catch it;
    - parametrized `ValueError` cases: `(True, 64)`, `(1.0, 64)`, `(0, True)`, `(0, 64.0)`, `(0, 0)`, `(65, 64)`, `(-1, 64)`, `confidence=1.0`, `confidence=0.0`, `confidence=float("nan")`.
  - **`test_run_case_scores_a_non_release_truth`:**
    - `monkeypatch` replaces `clocks._population_study.run_echolocation_case` with a recorder. It returns an object with `mean=np.array([3.6, 0.0, 0.0, 0.08])`, giving a position error of 1.1 that fails and a nonzero mass error of 0.03, with `passed=True`, so the two flags disagree.
    - For truth `(2.5, 0.0, 0.0)`, mass 0.05, seeds `2**100 + 11` and `2**100 + 12` (full width), and `generate_release_manifest()`'s controls, the call forwards exactly those arguments, with the seeds unchanged and all six control keys. The expected `position_error` (1.1) and `mass_error` (0.03) are written out as literals, not computed with `score`.
    - All five `CaseOutcome` fields are asserted, against literals: `mean`, `position_error == 1.1`, `mass_error == 0.03`, `passed is False` (the scorer's) and `scenario_passed is True` (the scenario's). So copying the scenario's flag into `passed` fails.
  - **`@pytest.mark.slow test_run_case_runs_a_real_non_release_case`:** a hand-written truth (position `(0.0, 0.0, 3.0 * ECHO_R_HEAD)`, mass 0.05, seeds 7 and 8, not in the manifest) at the manifest's controls returns finite values, and `passed` equals `score(...)`'s.
- [ ] **Step 2: Run them to see them fail.** `uv run pytest -q tests/test_population_study.py` fails with `ModuleNotFoundError`.
- [ ] **Step 3: Implement** the interfaces above. The module header has `from __future__ import annotations`, and nothing else from Matplotlib.
- [ ] **Step 4: Run them to see them pass,** with `-m slow` included.
- [ ] **Step 5: Full gate, then commit:** "Add the population study's scorer, Wilson interval and case runner".

### Task 2: The readers, the comparison and the summaries

**Files:**
- Modify: `src/clocks/_population_study.py`
- Test: `tests/test_population_study.py`, with a helper `tests/_population_fixtures.py` that builds valid release and reproduction JSON bytes from `generate_release_manifest()` and hand-chosen means.

**Interfaces:**
- **Consumes:** `score` and `CaseOutcome` (Task 1); `clocks._reliability` (`generate_release_manifest`, `RELEASE_SEMANTIC_SHA256`, `RELIABILITY_RANGE_STRATUM_EDGES`).
- **Produces:**
  - `@dataclass(frozen=True) class CaseRecord`: the ten per-case fields. `PopulationStudy` and `Reproduction` each hold `header` (a mapping) and `cases: tuple[CaseRecord, ...]`.
  - `load_population_study(data: bytes, manifest: Mapping) -> PopulationStudy` and `read_population_study(path: Path, manifest: Mapping) -> PopulationStudy`.
  - `load_reproduction(data: bytes, manifest: Mapping) -> Reproduction`.
  - `@dataclass(frozen=True) class CaseComparison`: `case_id`, `mean_difference: tuple[float, ...]`, `position_error_difference`, `mass_error_difference`, `release_passed`, `reproduction_passed`, `release_scenario_passed`, `reproduction_scenario_passed`. `compare_reproduction(reproduction, release) -> tuple[CaseComparison, ...]` returns these in `case_index` order.
  - `@dataclass(frozen=True) class StratumSummary`: `lower`, `upper`, `n`, `successes`, `rate`, `wilson_lower`, `wilson_upper`. `stratum_summary(study) -> tuple[StratumSummary, ...]` returns six of them.
  - `overall_rate(study) -> float`, the mean of the six rates.
- **The rules** are the spec's ("The analysis module"):
  - decoding uses `object_pairs_hook` and a raising `parse_constant`;
  - unknown or missing fields are rejected at every level;
  - types are strict: `bool` is never a number, ints are ints, numbers are finite, and `-0.0` counts as zero;
  - the header is checked, and so is each case against the manifest, and `score` exactly;
  - `scenario_passed == passed` in a release, but not in a reproduction;
  - a reproduction is a non-empty, unique subset in `case_index` order.

  Every refusal raises `ValueError` naming the first problem.

- [ ] **Step 1: Write the failing tests.** One valid release fixture is mutated one field at a time. Each mutation raises `ValueError`, and `match` names the field:
  - a duplicate key; `NaN`; an unknown top-level field; a missing case field;
  - `status: "reproduction"`; a wrong `manifest_semantic_sha256`; a changed `controls.n_particles`; `controls.n_particles: true`;
  - an extra environment key; an empty environment value;
  - 383 cases; swapped case order; a wrong `case_id`; a `range_r` off by one ulp; a mass off by one ulp;
  - a non-finite mean, as `1e309`, which `json.loads` turns into infinity past `parse_constant`, with `match="mean"`;
  - a mean mass of `0.0`, `-0.0` or negative; a `mean` of five numbers;
  - `passed: 1` and `scenario_passed: 0`, integers in place of booleans;
  - header fields: `acceptance.position_error_max: 2.0`, `schema_version: 2`, `schema_version: 1.0`, a wrong `study`, `study_version: 2`. And, to isolate the type checks: `case_index: 0` replaced by `false`, `schema_version: 1` by `true` and `study_version: 1` by `true`, each with no other change;
  - a stored `position_error` off by one ulp from `score`, and separately a stored `mass_error` off by one ulp;
  - both `passed` and `scenario_passed` flipped together, so only the scorer check can catch it;
  - `scenario_passed` alone flipped;
  - `case_index: false` in place of 0, and `stratum_index: true`;
  - a malformed `generating_revision`.

  Then:
  - **`test_a_valid_release_loads`:** the valid fixture loads, through both `load_population_study` and `read_population_study`.
  - **`test_reproduction_reader`:**
    - a six-case fixture loads, including one with `scenario_passed != passed`;
    - it is refused as a release, and a release file is refused by `load_reproduction`;
    - an empty set, a duplicate, an out-of-order set and an unknown id are each refused.
  - **`test_compare_reproduction`:** a sparse, internally consistent fixture. On one case, the reproduction's mean changes one position component and the mass component by known nonzero amounts, and its stored errors are the scorer's values for that mean, so `position_error` and `mass_error` both differ by nonzero amounts. The comparison gives those differences with the sign `reproduction − release`, and every other difference is 0.0.
    - The four flags are chosen so that `reproduction_passed != release_passed` on one case, and `reproduction_scenario_passed != reproduction_passed` on another. Each flag must come from its own side and field, in `case_index` order.
  - **`test_stratum_summary_and_overall_rate`:**
    - per-stratum pass counts of `(64, 60, 40, 20, 5, 0)` give the edges from `RELIABILITY_RANGE_STRATUM_EDGES`, the rates, Wilson bounds equal to `wilson_interval(k, 64)`, and `overall_rate == mean(rates)`;
    - the same rates in a second fixture, with the passes on different case indices within each stratum, give the same summary.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run them to see them pass.**
- [ ] **Step 5: Full gate, then commit:** "Read, compare and summarize population results".

### Task 3: The sentence functions and the figure

**Files:**
- Modify: `src/clocks/_population_study.py`, `tests/test_site_figure_style.py` (add `"src/clocks/_population_study.py"` to `LIBRARY_DRAWING_MODULES`)
- Test: `tests/test_population_study.py`

**Interfaces:**
- **Consumes:** `PopulationStudy`, `stratum_summary` and `overall_rate` (Task 2).
- **Produces** `bands_sentence(study) -> str`, `overall_sentence(study) -> str` and `population_study_figure(study, colors) -> Figure`.

**Exact copy.** `p(x)` is `format(x, ".2f")` and `e(x)` is `format(x, ".2f")` for the range edges.
- **`bands_sentence`:** `"By range band, in head circumradii, the runs that passed were " + "; ".join(f"{e(s.lower)} to {e(s.upper)}: {s.successes}/{s.n} ({p(s.wilson_lower)} to {p(s.wilson_upper)})" for s in summary) + ", each with a nominal 95% pointwise Wilson interval."`
- **`overall_sentence`:** `f"Weighting the six bands equally, the stratified estimate of the success rate over the whole declared population is {p(overall_rate(study))}; the preregistered stratified-bootstrap interval for it is not computed."`

**The figure.**
- **Size and axes:**
  - `figsize=(7.5, 4.2)`;
  - x on a log scale, from 2 to 8, labelled `"range (head circumradii)"`, with ticks at the seven stratum edges, labelled with `e(x)`;
  - y limits `(-0.05, 1.05)`, with ticks at 0, 0.25, 0.5, 0.75 and 1, labelled `"success rate"`, so points at 0 and 1 are not clipped;
  - minor ticks off on the x axis (`ax.xaxis.set_minor_locator(NullLocator())`), so Matplotlib's automatic labels at 3 to 7 do not collide with the edge labels.
- **Each stratum:**
  - a `colors.belief` point at its geometric mid-range, `sqrt(lower * upper)`, with gid `f"rate-{i}"`;
  - a vertical `colors.belief` error bar from `wilson_lower` to `wilson_upper`, gid `f"interval-{i}"`;
  - a `colors.muted` text label `f"{successes}/{n}"` placed in axes coordinates near the top (`ax.get_xaxis_transform()`, y = 1.0, `va="bottom"`, `clip_on=False`), as `_echo_study.py` places its counts, so a 64/64 label stays visible; gid `f"count-{i}"`;
- **The stratum edges** are faint `colors.grid` vertical lines.
- **Imports:**
  - `matplotlib.pyplot` is imported inside the function;
  - `Figure` and `Palette` are imported under `TYPE_CHECKING` only;
  - `clocks._style` is imported at runtime only if the function calls one of its runtime names (the round-8 Minor).

- [ ] **Step 1: Write the failing tests:**
  - **`test_sentences_are_the_exact_copy`:** both fixtures' sentences are written out as literals in the test:
    - passes of `(64, 60, 40, 20, 5, 0)`, with an overall rate of `0.49`;
    - an all-pass case, with an overall rate of `1.00` and each band's interval printed as `0.94 to 1.00` (the `0.00` lower bound arises only in the mixed fixture's zero-pass band).
  - **`test_the_figure_draws_each_stratum`:**
    - for each `i`, by gid, the point's x is the geometric mid-range and its y the rate, the bar spans exactly the Wilson bounds, and the label reads `successes/n`;
    - the axes are `get_xscale() == "log"`, x limits `(2, 8)`, the major x tick locations equal to `RELIABILITY_RANGE_STRATUM_EDGES` and their labels `2.00 2.52 3.17 4.00 5.04 6.35 8.00`, no minor x ticks, y limits `(-0.05, 1.05)` with y ticks `0, 0.25, 0.5, 0.75, 1`, `tuple(fig.get_size_inches()) == (7.5, 4.2)`, and the axis labels `"range (head circumradii)"` and `"success rate"`;
    - the seven edge lines are present at the edges;
    - both themes are checked, along with the colour roles.
  - **`test_importing_the_module_does_not_start_matplotlib`:** `subprocess.run([sys.executable, "-c", "import sys, clocks._population_study; print('matplotlib' in sys.modules)"])` prints `False`.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement,** and register the module in `LIBRARY_DRAWING_MODULES`.
- [ ] **Step 4: Run them to see them pass,** including `tests/test_site_figure_style.py`.
- [ ] **Step 5: Full gate, then commit:** "Write the population sentences and draw its figure".

### Task 4: The runner and the committed manifest

**Files:**
- Create: `scripts/run_echolocation_population.py`, `assets/echolocation_population_manifest.json` (written by `freeze` in Step 6)
- Test: `tests/test_run_echolocation_population.py`

**Interfaces:**
- **Consumes:** Tasks 1–2 and `clocks._reliability` (`generate_release_manifest`, `encode_manifest`, `load_manifest`, `require_frozen_release`).
- **Produces:**
  - `main(argv: Sequence[str] | None = None) -> int`, with the three subcommands and preconditions exactly as the spec's "The runner" gives them.
    - **The repository root** is `git rev-parse --show-toplevel` run in the current directory, never `Path(__file__)`, so tests that `monkeypatch.chdir` into a temporary repository act on that repository.
    - **`--workers N`**, for `release` and `reproduce`, sets the pool size. It defaults to `max(1, (os.cpu_count() or 2) // 2)`, and values below 1 are refused before dispatch.
    - **Progress** goes to stderr: one line when the pool starts, giving the case count and workers, and one when it finishes, giving the elapsed time. Results come back from `pool.map` only when the whole run is done, so there are no per-case lines. `reproduce`'s stdout holds only the comparison.
    - **Arguments are checked before dispatch.** `--revision` is checked with `re.fullmatch(r"[0-9a-f]{40}", value)`. `freeze` and `release` check their destination with `os.path.lexists`. `release` and `reproduce` refuse a committed manifest or release file that fails to load.
  - `publish_no_replace(path: Path, data: bytes) -> None`, which stages in `NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False)`, as `_reliability.write_manifest` does. `freeze` passes it `encode_manifest(manifest).encode("utf-8")`, since `encode_manifest` returns `str`;
  - `_run_jobs(jobs: list[dict], workers: int) -> list[dict]`, the only place a pool is built: `with multiprocessing.get_context("spawn").Pool(workers) as pool: return pool.map(_work, jobs)`, in order. Tests replace it in-process, and one test checks it directly (below);
  - a module-level `_work(job: dict) -> dict`, the worker, which calls `run_case` and returns the stored record with the manifest's `case_id`, `case_index`, `stratum_index`, `range_r` and `mass`.
- **More rules:**
  - `release` stops before writing if any record's `passed != scenario_passed`;
  - workers run in `multiprocessing.get_context("spawn").Pool`;
  - `reproduce` prints the comparison rows and any missing or extra diagnostic ids, and exits 0;
  - the `assets/` exclusion resolves the output path and refuses it if any existing ancestor `samefile`s the repository's `assets/` (the round-8 Minor);
  - every precondition is checked before the pool starts.

- [ ] **Step 1: Write the failing tests.**

  **How every runner test is isolated.** No test may be able to reach real inference:
  - every CLI test calls the imported `main(argv)` in-process, never the script as a subprocess, on a temporary git repository (`git init`, a copy of the manifest, and a fixture release where needed), never the real one. The successful `freeze` test starts from an empty `assets/` and skips the manifest copy;
  - an autouse fixture makes process startup fail closed: it patches `multiprocessing.process.BaseProcess.start` to raise, so any pool or process, `_run_jobs`'s or another, fails the test before it can run inference;
  - an autouse fixture in the test file replaces both `_run_jobs` and `clocks._population_study.run_echolocation_case` in-process:
    - in refusal tests, `_run_jobs` is replaced with a function that fails the test if it is ever called, so a refusal that built a pool fails;
    - in positive tests, `_run_jobs` is replaced with a synchronous dispatcher that receives the jobs the CLI actually built. For each job it asserts that `pickle.dumps(job)` succeeds, then maps the real `_work`, with `run_echolocation_case` stubbed to return fixture results, and asserts that `pickle.dumps(record)` succeeds for each returned record. The real job building and worker wiring are tested without a pool or inference.
    - **`_run_jobs` itself** is tested once, by calling the real `_run_jobs` (not the dispatcher stub) with `multiprocessing.get_context` monkeypatched to a spy whose `Pool` is a fake context manager. The autouse process-start guard stays active. The test checks that it asks for `"spawn"`, builds the pool with the given worker count, calls `map(_work, jobs)` (not `imap_unordered` or `starmap`), returns the results in order, exits the context manager, and writes the start and finish lines to stderr. No process starts.
    - **Temporary repositories** set `user.name` and `user.email` locally (`git config`), so commits work on CI.

  The tests:
  - **`freeze`:** it refuses on a dirty tree and on an existing file, including a dangling symlink. Otherwise it writes bytes equal to `encode_manifest(generate_release_manifest()).encode("utf-8")`, and afterwards `assets/` holds exactly that one file: no staging file of any name.
  - **The real worker, checked through the release CLI's own submitted jobs** (by the synchronous dispatcher above):
    - every submitted job pickles, so it holds no mapping proxies;
    - the stubbed scenario receives the case's two full-width seeds unchanged and all six controls;
    - the records' `range_r` and `mass` equal the manifest's, as do their `case_id`, `case_index` and `stratum_index`. The fixture includes a case whose validator-recomputed range differs from the manifest's (found by the test from the manifest), so copying the validator's range fails.
  - **`release`:**
    - it refuses on a dirty tree, on a `--revision` other than HEAD or a malformed one, and on an existing release file.
    - It also refuses on a manifest that is valid on disk but not tracked by git. The temporary repository's `.gitignore` lists it, so the clean-tree check passes and the load succeeds, isolating the tracking check.
    - It refuses on a committed manifest that fails to load (one byte changed), on a dangling-symlink release destination, and on `--workers 0`.
    - Each refusal happens before any job is dispatched.
    - Through the synchronous dispatcher and the real `_work`, with the scenario stubbed to return fixture means, it writes a file that `load_population_study` accepts.
    - With `_work` raising on case 5, nothing exists at the destination, and no `.tmp` file is left in `assets/`.
    - A record with `scenario_passed != passed` stops it before writing.
    - A complete set of records in which one `mass_error` is wrong but its flags match is refused before writing, by the loader call before publication, and nothing is written.
  - **`reproduce`:**
    - it refuses with no committed release, a dirty tree, `--output` existing (including a dangling symlink), a missing parent directory, `--output assets/x.json`, `--output ASSETS/x.json` (skipped where the file system is case-sensitive), an empty `--cases`, an unknown id, or a duplicate id. Zero dispatches in each case.
    - `--cases` given out of order runs and writes the cases in `case_index` order.
    - A default run writes a `status: "reproduction"` file and prints the six rows for exactly the six ids, written out as literals in the test (`echolocation-population-v1-release-s00-c000` … `-s05-c000`), not read from `DIAGNOSTIC_CASE_IDS`. The fixture release's `generating_revision` differs from the temporary repository's HEAD, and the output must show each value once in its own labelled place.
    - The `reproduce` refusal for an untracked release uses the same `.gitignore` arrangement to isolate the tracking check.
    - A case whose stubbed scenario flag disagrees with the scorer is written and reported, and the command exits 0.
    - A `--cases` run of two diagnostic ids plus one non-diagnostic id prints the four missing ids, the extra id, and that the run is incomplete.
  - **`publish_no_replace`:**
    - with an existing destination, it raises and the old bytes are intact;
    - a race, in which `os.link` is wrapped so that a competing file appears at the destination just before the real link runs, raises; the competing file's bytes survive, and the staging file is removed.
  - **`test_the_committed_manifest_is_the_release`:** `load_manifest(ROOT / "assets" / "echolocation_population_manifest.json")`, with `ROOT = Path(__file__).resolve().parents[1]` as the other tests define it, equals `generate_release_manifest()` and has `semantic_sha256 == RELEASE_SEMANTIC_SHA256`.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement the runner.**
- [ ] **Step 4: Run them to see them pass,** except `test_the_committed_manifest_is_the_release`.
- [ ] **Step 5: Full gate,** with that test marked `xfail(strict=True)` until Step 6, and commit: "Add the population runner".
- [ ] **Step 6: Freeze the manifest.** Run `uv run --locked scripts/run_echolocation_population.py freeze` on a clean tree, remove the `xfail`, run the full gate, and commit: "Freeze the population manifest". Push. The pushed head is the generating revision.

### The gate (the coordinator, not a task)

1. Mark the pull request ready at the generating revision, and wait for `CI` to conclude `success` on its full SHA. Linux then runs the scorer fixtures.
2. Have Codex review that SHA, asking for `SOUND ENOUGH TO RUN THE RELEASE` or `NOT YET`, with Gemini if the escalation rule applies. Fix and re-review until it approves. A fix makes a new generating revision, and the gate restarts there.
3. Post the verdict on the pull request. Only then go to Stage 2.

## Stage 2: the release and the page

### The release run (the coordinator)

1. **Run.** On a clean tree at the generating revision, set `GENERATING_SHA=<the reviewed 40-hex SHA>`.
   - **Pin and record the numerical runtime first.** Export `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` and `VECLIB_MAXIMUM_THREADS=1`. One thread per worker process makes BLAS results independent of thread scheduling: Codex found Accelerate and OpenBLAS disagree, and thread settings can matter too. Then post on the pull request, before launch, these selected fields only, with no hostname or paths:
     - the output of `uv run --locked python -c "import json, platform, sys, numpy, scipy; c = numpy.show_config(mode='dicts')['Build Dependencies']; keep = ('name', 'found', 'version', 'detection method'); print(json.dumps({'python': sys.version, 'numpy': numpy.__version__, 'scipy': scipy.__version__, 'machine': platform.machine(), 'system': platform.system(), 'release': platform.release(), 'macos': platform.mac_ver()[0], 'blas': {k: c['blas'].get(k) for k in keep}, 'lapack': {k: c['lapack'].get(k) for k in keep}}, sort_keys=True))"`, together with `sw_vers -buildVersion` on macOS.
       - Only those allowlisted fields are published, and no directory keys.
       - System Accelerate ships with macOS, so its build identity is the macOS version and build number. NumPy reports Accelerate's `version` as `unknown`. For any other BLAS backend, macOS included, the BLAS `version` must be a real version.
       - If the backend or its build identity (the macOS build, or a BLAS version) cannot be established, stop and ask the owner before launch;
     - those four variables;
     - the `uv.lock` hash, with `git rev-parse HEAD:uv.lock`.
   - **Check for stray processes.** Confirm that `pgrep -fl '[r]un_echolocation_population|[m]ultiprocessing'` prints nothing, so that afterwards any match can only belong to this run.
   - **Launch.** With the same exports, start `caffeinate -i uv run --locked scripts/run_echolocation_population.py release --revision "$GENERATING_SHA"` as a background job, taking about 22 minutes, or less with the pool.
   - Monitor it to exit, and post the command, its exit status and its duration on the pull request.
     - **A stall.** A lost worker makes `Pool.map` wait forever, and the lost chunk can hide an ordinary exception from another chunk, so a hang is no evidence of an operational cause. If the run has not exited after 90 minutes, do not stop or diagnose it: leave its processes as they are and ask the owner.
   - It writes `assets/echolocation_population_study.json`.
2. **If it did not exit 0, work through these in order,** from its error output and the process record:
   - **Confirm the run has stopped.** Before looking for a destination or removing anything, confirm that the `pgrep` command from step 1 prints nothing. If anything remains, stop and ask the owner.
   - **Refused before inference** (exit 1, a `run_echolocation_population: error:` line, and no `starting 384 cases` line on stderr): no case ran. If the refusal names a checkout condition (a dirty tree, HEAD, an existing destination), correct it without changing any tracked file and rerun the same command. For any other refusal, stop and ask the owner.
   - **A destination exists, whatever the exit status** (a storage error in the directory fsync, for example, exits non-zero after the link is in place): validate it with `read_population_study`, with no inference run and without printing or looking at its outcomes, and check that its `generating_revision` equals `$GENERATING_SHA`. If both hold, it is the release: record the exit status and its error on the pull request, remove any leftover staging file and go to step 3. If either fails, stop and ask the owner.
   - **No destination, with affirmative evidence of an operational cause outside the run:** the machine crashed, lost power or restarted during the run, shown by `last reboot` or the system log, and recorded on the pull request. Only then remove any leftover `.echolocation_population_study.json.*.tmp` staging file, which would block the clean-tree check, and rerun the same command at the same SHA on the same machine. Record the retry on the pull request.
     - **Why this is allowed even when publication's durability is unknown** (a power loss after `os.link` but before the directory fsync can leave no entry): the run is deterministic, given the same SHA, machine, seeds, controls, interpreter, locked dependencies, BLAS build and thread settings. So before a retry, rerun step 1's runtime record, unchanged and with the same exports. If it differs in any line, or cannot be produced, stop and ask the owner, since the retry would no longer be a reproduction.
     - **What makes it unsafe:** a retry would be unsafe only if a lost file's outcome had been looked at. So the coordinator looks at no release outcome (rates, flags, errors) before step 3, beyond the loader's pass or fail, and records that on the pull request.
   - **Anything else** (an exception from the code, a scorer and scenario disagreement, a validation failure, a lost worker, a hang, or an exit with no established cause): treat it as a possible defect. Stop and ask the owner, whether or not a destination file exists. If it is a defect, the spec's rule applies: version 1 is invalidated and nothing is reused.
3. **Commit the release.** Commit that file alone ("Publish the population study release"), push, and post the release commit's SHA on the pull request.
4. **Reproduce.** On a clean tree at the release commit, with step 1's four thread exports set, run `OUT_DIR="$(mktemp -d)" && uv run --locked scripts/run_echolocation_population.py reproduce --output "$OUT_DIR/population-reproduction.json"`, so the runner starts only if the fresh directory was made. Post its printed comparison on the pull request.

### Task 5: The page, the link, the site checks and the release test

**Files:**
- **Modify:**
  - `site/reproduce/reproducibility.qmd`, `site/story/gravitational-echolocation.qmd`;
  - `scripts/check_site_figures.py` (`EXPECTED_FIGURES`, `EXPECTED_ALT` and `EXPECTED_PROSE` for `reproduce/reproducibility.html`);
  - `scripts/check_site_links.py` (a row: page 8 to `reproduce/reproducibility.html`, `sec-population-study`);
  - `.github/workflows/site-check.yml` (`paths:` gains both asset files);
  - `tests/test_site_figure_style.py`, `tests/test_generated_assets.py`, `tests/test_site_check_workflow.py`.
- **Test:** `tests/test_population_study.py` (the committed-release test).

**Interfaces:**
- **Consumes:** Tasks 1–4 and the committed release file.
- **The page's cells** follow page 7's pattern:
  - a code-folded setup cell binds `manifest = load_manifest(Path("../../assets/echolocation_population_manifest.json"))` and `study = read_population_study(Path("../../assets/echolocation_population_study.json"), manifest)`;
  - the plot cell's body is exactly `for theme in THEMES:` / `with style(theme) as colors:` / `fig = population_study_figure(study, colors)` / `show(fig)`;
  - the inline expressions are `` `{python} bands_sentence(study)` `` and `` `{python} overall_sentence(study)` ``.
- **The subsection's content and placement** are the spec's ("Reproducibility page"), with the exact heading `### Echolocation population study {#sec-population-study}`, after the "Taken together" paragraph. Its link to the August design is a full GitHub URL, as the page's other design links are. Its fixed prose obeys:
  - the `exactly once` protocol-wording tests;
  - the existing sentence "It does not estimate population reliability", which stays.
- **The page-8 sentence** is one fixed sentence linking to `../reproduce/reproducibility.qmd#sec-population-study`. It does not contain "population reliability" (`PROVENANCE_VOCABULARY`). Page 8's existing `#sec-figures` link stays, since the link contract pins it.

- [ ] **Step 1: Write the failing tests and guards:**
  - **`test_the_committed_release_loads`:** `read_population_study(ROOT / "assets" / "echolocation_population_study.json", load_manifest(...))`, with the same `ROOT`, succeeds with 384 cases. This runs on Linux in CI.
    - It passes at once, since publication precedes this task.
    - Its red check is a copy of the committed file with one `mass_error` changed, written to `tmp_path`, which must be refused.
  - **Page guards,** modelled on page 7's `test_page_7_*` tests:
    - the imports bind each name to itself;
    - `manifest` and `study` are each assigned once, in the setup cell, with exactly the expressions above;
    - the setup cell comes before the plot cell and both inline expressions;
    - the plot cell's `#|` options are pinned exactly: `code-fold: true`, `renderings: [light, dark]`, and `fig-cap` and `fig-alt` as two-entry lists. The page-specific guard pins these because the shared option guard discovers builders only through `BUILDER_NAMES`, and `clocks.viz` stays frozen;
    - the plot-cell body is exactly the four lines;
    - the two inline expressions appear in order and nowhere else;
    - **numbers in the fixed prose:**
      - the passages that state the configuration, the departures, the timing probe and the reproduction command are pinned whole, as exact text;
      - once those pinned passages are removed, the subsection's remaining fixed prose contains no digit at all;
      - a table of strings shows the check catching `It recovered 42 cases.` and `0.64`;
    - "head circumradii" is used, never "head radii".
  - **`test_population_alt_manifest_is_the_pages_fig_alt`.**
  - **`test_population_prose_manifest_matches_the_sentences`:** `EXPECTED_PROSE["reproduce/reproducibility.html"]` has two patterns, each `fullmatch`ing the matching sentence on the Task 3 fixtures. Each pattern rejects malformed probabilities (`1.87`, `0.5`, `0.123`), as page 7's tests do for each of its patterns. The bands pattern also rejects a sentence with one band dropped or one added, since it requires exactly six bands.
  - **The updated contracts:**
    - `len(PLOT_PAGES) == 10` and `len(FIGURE_PAGES) == 11`, with the known-pages test listing the new page;
    - `test_deploy_sentence_says_how_each_figure_is_redrawn` includes the population figure;
    - `test_site_check_runs_when_the_figure_data_change` covers both assets.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Write the subsection, the page-8 sentence and the site wiring.** Update the CI overview sentence to name the population figure among those drawn from committed data.
- [ ] **Step 4: Run the suite to see it pass.** Then render with the pinned Quarto.
  - Point `QUARTO` at a 1.11.9 binary (the one in the session's scratch area, or the GitHub release tarball unpacked outside the repository), and check `"$QUARTO" --version` prints `1.11.9`.
  - From `site/`, run `uv run --frozen "$QUARTO" render`. From the repository root, `uv run --frozen python scripts/check_site_links.py` and `uv run --frozen python scripts/check_site_figures.py`. Expect `Figure contract OK: 11 pages, 20 figures checked.`
- [ ] **Step 5: Full gate, then commit:** "Show the population study on the Reproducibility page". Push.

### After Task 5 (the coordinator)

The final whole-branch review, then Codex rounds on the pull request (with Gemini if the escalation rule applies). CI and Site check must be green on the head, then merge with a merge commit.
