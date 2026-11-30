# Echolocation population reliability, in its simplest form (design)

Status: revised after Codex xhigh spec review rounds 1–4 (NOT YET at 398481e, 4a187eb, 5841e4e and e5786fa) round 5 with Gemini (both NOT YET at 439094b; its ruling simplified reproduction, see "Reproduction"), round 6 (both NOT YET at 320d8a8, no Blocking or Critical), and round 7 (both NOT YET at 1133192, one shared Important). Trail on pull request #32. Track: the audit's P1 (`docs/audits/2026-11-17/README.md`, "Proportionality"). Approved by Codex and Gemini at 89a7ff8; implemented in PR #32, where the release was run at the reviewed generating revision 6511d6e (both reviewers: SOUND ENOUGH TO RUN THE RELEASE).

## Intent

`src/clocks/_reliability.py` (1,255 lines, about 2,300 lines of tests) generates and validates a frozen, preregistered population of 384 echolocation cases. Nothing runs them, so the module is imported by nothing outside `tests/` (audit P1).

The original design, `docs/plans/2026-08-17-echolocation-population-reliability-design.md` ("the August design"), also planned checkpointing, a Fisher-information diagnostic, a bootstrap, a nine-item report and four figures.

The owner's decision (2026-11-18), restated at this track's start: finish the study in its simplest form, with a runner, one interval formula and one figure, and no more protocol code.

The decision of 2026-11-29 was the result goes on the Reproducibility page, with a link from page 8 ("Gravitational Echolocation"); the story's use of it is left to the story rewrite.

**"No more protocol code" governs this design.** Where a review asked for machinery to defend against a deliberately falsified artifact, this design states the limit, and relies on the review gate and the pull-request record. It does not add the machinery.

**Success.** The realized 384-case manifest is committed and reviewed. The 384 cases are then run once, from that manifest, with the frozen controls, and the committed result is published as found:
- the Reproducibility page shows each range band's success rate with a nominal 95% pointwise Wilson interval, in one figure and in computed prose;
- page 8 links to it.

No threshold, control, population or reported subset is chosen after seeing the results.

## What already exists (read, 2026-11-29)

- **The population.** `generate_release_manifest()` returns the frozen release: 384 cases, six equal-width strata on log-range from 2 to 8 head circumradii, 64 cases each.
  - Direction is uniform on the sphere, log-range uniform within the stratum, and log-mass uniform on log(0.02) to log(0.08).
  - Each case has its own parameter, observation and inference seeds: full-width Python integers.
  - `require_frozen_release()` checks a manifest against the pinned `RELEASE_SEMANTIC_SHA256`. `encode_manifest()` and `load_manifest()` encode and read canonical, validated manifest bytes.
  - No realized manifest is committed yet.
- **What the manifest records:**
  - **controls:** 80 observations, noise 0.001, 6,000 particles, `ess_target` 0.9, one rejuvenation step, proposal scale 1.5;
  - **acceptance:** `position_error <= 1.0` and `mass_error <= 0.04`, inclusive;
  - **preregistered intervals:** a 95% Wilson interval per stratum, and a stratified bootstrap of 10,000 resamples for the overall estimate.
- **The case runner.** `clocks._scenarios._run_validated_echolocation_case(...)` runs one arbitrary truth with given seeds and controls on the 27-clock cubic head.
  - It returns an `EcholocationCaseResult` with the posterior `mean` (x, y, z, M), `position_error`, `mass_error` and `passed`.
  - Its `passed` comes from `np.linalg.norm` and the module constants `ECHO_PASS_POS_TOL` and `ECHO_PASS_MASS_TOL`, which equal the manifest's acceptance.
  - Simulation and inference build fresh PCG64 generators from the given seeds, so process scheduling does not change a case's random streams.
  - It does not run `_validate_echolocation_truth`; the manifest's cases were validated when it was generated.
- **One timing probe.** On 2026-11-29, during design and before the manifest was frozen or reviewed, release case `echolocation-population-v1-release-s00-c000` was run once on the development Mac (macOS arm64) to measure its cost: 3.5 s. Only its run time and result type were printed; its outcome (`passed`, the errors, the mean) was not looked at. 384 cases take about 22 minutes serially. No other release case has been run.

## Approaches

- **A. A committed manifest, then a runner writing one committed result file, a small analysis module, and a figure drawn at site build (chosen).**
  - This follows the range study's pattern (`scripts/scan_echolocation_range.py` writes `assets/echolocation_range_study.json`).
  - The release run happens once, by hand, after the review gate.
- **B. Run at site build time,** as page 7 does.
  - Rejected: it is too slow for the 15-minute site jobs, and it re-rolls a one-shot run on every build.
- **C. The August design in full.**
  - Ruled out by the owner.

## Design

### The two stages

**Stage 1, the generating revision, in this pull request.** Implementation and the committed manifest, with their tests:
- the runner, the analysis module (including the figure builder and the sentence functions), the scorer fixtures and `LIBRARY_DRAWING_MODULES`;
- `assets/echolocation_population_manifest.json`, written by `freeze`.

The pushed SHA that holds all of this is the "generating revision". The pull request is marked ready at that SHA, so CI runs the whole suite on Linux, the scorer fixtures included. Then it is reviewed:
- **The gate.** Codex returns an approving verdict on that exact SHA (the review prompt asks for `SOUND ENOUGH TO RUN THE RELEASE` or `NOT YET`), with Gemini if the escalation rule applies; CI is green on it; and the verdict is posted on the pull request.
- **A process rule, not a code check.** Only then may `release` run. The coordinator enforces this and records it on the pull request: the verdict, then the run, then the release commit. The runner cannot see a review verdict, and the design does not make it try.

**Stage 2, in the same pull request after the gate.**
1. Run `release` at the generating revision, and commit `assets/echolocation_population_study.json` (the "release commit").
2. Run `reproduce` on the six diagnostic cases, and post its comparison on the pull request.
3. Add the page wiring: the Reproducibility subsection, the page-8 link, and the site checks and guards that need the committed file.
4. A final review round follows, then CI and merge.

The pull request is merged with a merge commit, never a squash or a rebase, so both SHAs stay reachable from `main` (the repository's standing rule).

**After inference begins** (the August design's audit rule, kept):
- **An operational interruption** is a crash, a killed process or power loss before the release file is written. Nothing is published, so the run is retried unchanged at the generating revision, and the retry is recorded on the pull request. A file lost to a power cut after its link but before its directory was synced counts as not written. A retry is a reproduction, not a redraw, only under the plan's runbook conditions: the same SHA, the same machine, an identical recorded numerical runtime and thread settings, and no outcome looked at. Otherwise the coordinator stops and asks the owner.
- **A genuine implementation or specification defect** found after inference begins invalidates study version 1:
  - the reason is recorded on the pull request and on the Reproducibility page;
  - no version-1 evidence is replaced or rerun under the same identity;
  - a version 2 is a new study, outside this track, so the coordinator stops and asks the owner.

### The runner: `scripts/run_echolocation_population.py`

There are three subcommands. Each checks its preconditions before any worker starts.

- **"Clean tree"** means that `git status --porcelain` prints nothing (no staged, unstaged or untracked files).
- **"No-replace publication"** has four steps:
  1. write the bytes to a temporary file in the destination directory, and fsync it;
  2. link it into place with `os.link`, which fails if the destination exists;
  3. remove the temporary name;
  4. fsync the directory.

  It never replaces an existing file, and two invocations cannot race.
- **Revision arguments** must match `^[0-9a-f]{40}$`.

The subcommands:

- **`freeze`**
  - **Preconditions:** a clean tree, and that `assets/echolocation_population_manifest.json` does not exist.
  - **What it does:** publishes `encode_manifest(generate_release_manifest())` there, after `require_frozen_release()`.
  - **It runs no case.**
- **`release --revision <SHA>`**
  - **Preconditions:**
    - a clean tree, with HEAD equal to the given revision;
    - the manifest tracked by git and loading with `load_manifest()`;
    - `assets/echolocation_population_study.json` absent.
  - **The run:** all 384 cases.
  - **The write:** nothing is written unless every case completes and the whole result validates with `load_population_study()`. Then it is published with no-replace publication.
- **`reproduce --output <path> [--cases <case_id,...>]`**
  - **Preconditions:**
    - a clean tree;
    - the committed manifest tracked by git and loading with `load_manifest()`;
    - `assets/echolocation_population_study.json` tracked by git and loading as a release against that manifest;
    - the `--output` path, as given, absent by `os.path.lexists`, so a dangling symlink counts as present; then its resolved path absent too, with an existing parent directory.

    So it cannot run before a release file is committed. HEAD may be any revision; the comparison reports HEAD and the release's `generating_revision`.
  - **The cases:**
    - by default, the six diagnostic cases (below);
    - `--cases` takes known case ids, with no duplicates, run in `case_index` order; an empty or unknown list is refused.
  - **The output path:** after the `lexists` check on the path as given, it is resolved (`Path.resolve()`) and refused if it lies inside the repository's resolved `assets/` directory. Publication links to the resolved path.
  - **Its output:** a file with `"status": "reproduction"`, published with no-replace publication. It then prints the comparison (below) and exits 0, whatever the differences. Nonzero means only that it could not run.
- **Workers.**
  - They are module-level functions with plain picklable arguments: the position as a tuple of floats, mass, range, the two seeds as Python ints, and the controls and acceptance as plain dicts. No mapping proxies are passed.
  - The pool uses `spawn`, behind an `if __name__ == "__main__":` guard.
  - Results are collected in `case_index` order. Any worker exception stops the run and publishes nothing.
- **Development and smoke runs use no release case.** `run_case` (below) is tested on hand-written truths and seeds not in the manifest. No test or smoke run executes a release case.

### The scorer

`score(mean, truth_position, truth_mass, acceptance) -> (position_error, mass_error, passed)`, in the analysis module, is the study's only classification. The worker and both readers use it.

- **The residuals** are float64 subtractions. IEEE subtraction is correctly rounded, so they are the same on every platform.
- **`position_error`** is the Euclidean norm of the three residuals, computed in decimal under an explicit, fixed context:
  - the context is fully explicit, so nothing comes from the mutable `decimal.DefaultContext` or the caller's thread context:
    - it follows `_weight_normalization._isolated_context`'s pattern: `Context(prec=40, rounding=ROUND_HALF_EVEN, Emin=MIN_EMIN, Emax=MAX_EMAX, capitals=1, clamp=0, flags=[], traps=[InvalidOperation, DivisionByZero, Overflow])`;
    - every operation is a method of that context (`context.multiply`, `context.add`, `context.sqrt`), never an operator under `localcontext`;
    - `Inexact` and `FloatOperation` are not trapped;
    - a test checks that the result is unchanged when `DefaultContext` and the thread's context are altered first;
  - each residual is converted exactly with `Decimal.from_float(float(residual))`, as `_weight_normalization` does, which reads no context. `Decimal(float)` is not used: it consults the caller's thread context, raising if that traps `FloatOperation` and setting its flag otherwise;
  - each converted residual is squared with `context.multiply`; the squares are accumulated left to right in x, y, z order (`context.add(context.add(sx, sy), sz)`), since fixed-precision addition is not associative; and the sum's square root is taken with `context.sqrt`, all at 40 digits;
  - the fixture enables the `FloatOperation` trap in the caller's thread context and checks that the caller's flags are unchanged after scoring;
  - the result is rounded once to float with `float()`.

  This fixed computation is the study's definition of the position error. It is deterministic on every platform and Python version, since `decimal` is the same software everywhere. It is not claimed to be the correctly rounded binary64 norm.
- **Not used:** `np.linalg.norm`, because BLAS builds differ (in Codex's round-3 probe, Accelerate and OpenBLAS returned `1.0000000000000002` and `1.0` for the same residuals), and `math.hypot`, which is documented only to within an ulp.
- **`mass_error`** is the absolute mass residual. **`passed`** is `position_error <= 1.0 and mass_error <= 0.04`, from the acceptance dict.
- **The scenario's own flag** is stored as `scenario_passed`.
  - In `release`, a disagreement with the scorer stops the run as a defect, before anything is written; the August rule applies. It is possible only within an ulp of a cutoff.
  - In `reproduce`, a disagreement is recorded and reported, never aborted on.
- **Fixtures** pin exact expected bits and are run in CI on Linux and locally on the Mac:
  - an error exactly at each cutoff passes, and `math.nextafter` above it fails;
  - Codex's round-5 triple `(1.0, 2**-26, math.nextafter(2**-53, math.inf))` has its expected result under this context;
  - a triple whose `np.linalg.norm` differs by an ulp across BLAS builds.

### `run_case`

`run_case(truth_position, truth_mass, observation_seed, inference_seed, controls, acceptance) -> CaseOutcome`, in the analysis module:
- it calls the existing validated entry point `clocks._scenarios.run_echolocation_case`, with the manifest's controls. That function validates both seeds (`_nonnegative_seed`) and the truth's geometry (`_validate_echolocation_truth`), and computes the range itself;
- it scores the result with `score`;
- it returns a `CaseOutcome`: `mean`, `position_error`, `mass_error`, `passed` and `scenario_passed`.

**The worker forms the stored record** from the outcome plus the manifest's `case_id`, `case_index`, `stratum_index`, `range_r` and `mass`, copied from the manifest, never from the validator. The validator recomputes the range in binary64, and Codex found that it differs from the manifest's value for 139 of the 384 cases.

### Result file: `assets/echolocation_population_study.json` (schema 1)

- **Top level:**
  - `schema_version: 1`, `study: "echolocation_population"` and `study_version: 1` (matching the manifest's fields), and `status: "release"`;
  - `manifest_semantic_sha256`, the loaded manifest's `semantic_sha256` (equal to `RELEASE_SEMANTIC_SHA256`, not the hash of the file's bytes), `generating_revision` (40 lowercase hex characters), `controls` and `acceptance` (copied from the manifest);
  - `environment`, with exactly `python`, `numpy`, `scipy`, `os`, `os_release` and `machine` (from `platform`), each a non-empty string, so it holds no paths, hostnames or user names;
  - `cases`.
- **Per case, in `case_index` order:** `case_id`, `case_index`, `stratum_index`, `range_r`, `mass`, `mean` (four floats: x, y, z, M), `position_error`, `mass_error`, `passed` and `scenario_passed`.
- **Nothing derived** is stored: every rate and interval is computed when read.
- **A reproduction file** has the same schema, with `status: "reproduction"`, its own `generating_revision` (the HEAD it ran at), and the subset of cases it ran.

### The analysis module: `src/clocks/_population_study.py` (new, private)

- **`load_population_study(data: bytes, manifest) -> PopulationStudy`**, release files only, with a path wrapper `read_population_study(path, manifest)`. The manifest is passed in, loaded from the committed file by the caller (the runner, the tests and the page cell). The library reads no `assets/` path itself.
  - **Strict JSON:** duplicate keys are rejected with an `object_pairs_hook` (as `_reliability._decode_manifest_json` does), and so are `NaN` and `Infinity` with a `parse_constant` that raises. Any unknown or missing field is rejected at every level.
  - **Strict types:** JSON booleans for the flags; integers, never booleans, for indices and counts; finite numbers, never booleans or strings, for the values. `-0.0` is accepted as zero only where zero is allowed.
  - **The header:** `schema_version`, `study`, `study_version` and `status == "release"`. `manifest_semantic_sha256` equals the manifest's `semantic_sha256`. `controls` and `acceptance` equal the manifest's, compared with the same strict number rules. The environment keys are exactly the allowlist.
  - **The cases:** 384 of them, with `case_index` 0–383 in order. For each:
    - `case_id`, `stratum_index`, `range_r` and `mass` equal the manifest's case exactly;
    - `mean` holds four finite floats, with positive mass;
    - `position_error`, `mass_error` and `passed` equal `score(mean, manifest truth, acceptance)` exactly;
    - `scenario_passed` is a boolean equal to `passed`.

  It raises `ValueError` naming the first problem.
- **`load_reproduction(data: bytes, manifest) -> Reproduction`.** It applies the same strict JSON, type, header (with `status == "reproduction"`) and per-case checks, with two differences:
  - the cases are a non-empty subset, matched to the manifest by `case_id` and `case_index`, unique, in `case_index` order;
  - `scenario_passed` may differ from `passed`.
- **`compare_reproduction(reproduction, release) -> tuple[CaseComparison, ...]`.** One row per reproduced case, in `case_index` order: the differences in `mean`, `position_error` and `mass_error`, and both `passed` and `scenario_passed` from each side.
  - Completeness belongs to the `reproduce` command, not this function. It prints any of the six diagnostic ids missing from the run, and any extra ids run, and labels a run without all six as incomplete.
- **`wilson_interval(successes: int, n: int, confidence: float = 0.95) -> tuple[float, float]`,** the score interval and the one interval formula:
  - `z = -Φ⁻¹((1 - confidence) / 2)` (`scipy.stats.norm.ppf`), which is 1.959963984540054 at 0.95;
  - `center = (k + z²/2) / (n + z²)` and `half = z * sqrt(k (n - k) / n + z²/4) / (n + z²)`;
  - the bounds are clipped to [0, 1], giving `[0, 0.056624]` at k = 0 and `[0.943376, 1]` at k = n, for n = 64.

  It raises `ValueError` for non-integer or boolean `successes` or `n`, for `n <= 0`, for `k` outside `[0, n]`, and for `confidence` not a finite number in (0, 1). The intervals are nominal 95% pointwise intervals, with approximate coverage.
- **`stratum_summary(study)`** gives, per stratum, the range edges (`RELIABILITY_RANGE_STRATUM_EDGES`), `n`, `successes`, the rate and the Wilson bounds.
- **`overall_rate(study)`** is the equal-weighted mean of the six stratum rates: the stratified estimate for the declared log-uniform population.
  - With equal allocation it equals total successes / 384 numerically. It is still presented as a stratified mean, not one binomial sample.
  - It has no interval.
- **Sentence functions** write every run-dependent sentence of the page from `stratum_summary` and `overall_rate`, as page 7's do, and are tested on fixtures. Their exact copy is fixed by the plan, and contains no backticks.
- **`population_study_figure(study, colors) -> Figure`,** private and uniquely named:
  - its module joins `LIBRARY_DRAWING_MODULES` at Stage 1;
  - no Matplotlib or `clocks._style` import runs at module level: `pyplot`, `clocks._style` and the rest are imported inside the function, and `Figure` and `Palette` are imported for annotations only (`from __future__ import annotations` with `TYPE_CHECKING`). So the `spawn` workers that import this module do not start Matplotlib, and a test checks that importing the module leaves `matplotlib` out of `sys.modules` in a fresh interpreter;
  - the x axis is range in head circumradii, on a log scale from 2 to 8, with the stratum edges marked;
  - each stratum's rate is a point at its geometric mid-range, with its Wilson interval as a vertical bar, labelled `successes/n`;
  - the y axis runs from 0 to 1, at 750 × 420 in the house style.

### Reproduction

- **The six diagnostic cases** are the first case of each stratum, `echolocation-population-v1-release-s0N-c000` for N = 0 to 5.
- **After the release commit,** the coordinator runs `reproduce` on them on the development Mac, and posts the comparison on the pull request.
- **Gated in CI on every platform:**
  - the committed manifest loads, equals `generate_release_manifest()`, and has its digest;
  - the committed release file loads with `load_population_study`. This is a CI test at Stage 2. Because its scoring is the fixed decimal computation, a Linux runner that scored differently would fail it.
- **Stated limit.** Rerunning the inference itself on Linux and comparing posteriors is not done. Small arithmetic differences can change which particles are resampled or accepted, and so change a posterior materially, not only in the low bits. The magnitude of that drift is unmeasured. The CI load test establishes only that the scorer agrees on the stored means. The Reproducibility page says the result belongs to the recorded run, on the recorded platform.
- **Stated limit.** A release file deliberately fabricated and committed would load, since its errors are recomputed from its own stored means. Against that, the defence is the review gate and the pull-request record (verdict, run, release commit), not code.

### Reproducibility page

A new subsection, `### Echolocation population study {#sec-population-study}`, after the range study's closing "Taken together" paragraph. It holds the following.
- **What was studied**, in fixed prose:
  - the 27-clock cubic head and the inference prior;
  - 384 cases, six log-range bands from 2 to 8 head circumradii with 64 each, random direction, and log-uniform mass from 0.02 to 0.08;
  - the frozen controls, and the pass rule, the same as the range study's.
- **How it differs from the range study,** and its conditions: it is a randomized population, not the fixed-direction, fixed-mass sweep. It estimates a population success rate conditional on the declared head, population, noise, observation count, prior and filter controls. The existing sentences that say the range study "does not estimate population reliability" stay true and stay.
- **The departures from the August design,** with a link to it:
  - the overall estimate has no stratified-bootstrap interval;
  - no secondary metrics, Fisher diagnostics, report table or further figures: one figure and computed prose replace the six-row table;
  - no checkpoint or resume, and no figure-rendering subcommand;
  - the result stores only the mean, the errors and the flags;
  - the artifact paths differ: `assets/echolocation_population_{manifest,study}.json`, in place of `docs/reliability/echolocation_population_v1_{manifest,results}.json`;
  - the position error is scored by the fixed decimal computation above;
  - the story's explanation is deferred to the story rewrite;
  - the one timing probe, named, which ran before the freeze, with its outcome not looked at.

  The pass rule and the two errors are kept as preregistered.
- **The result:**
  - the figure: a code-folded cell, `renderings: [light, dark]`, `fig-cap` and `fig-alt` each as a two-entry list of identical strings, and static alt text, following page 7's private-builder pattern, with the plot-cell body pinned exactly;
  - computed prose from the sentence functions: the six bands' `successes/n` and Wilson intervals, and the overall stratified mean, with the absence of its preregistered interval said beside it.
- **How to reproduce,** in fixed prose: `uv run --locked scripts/run_echolocation_population.py reproduce --output <path>`, the run time, and the stated limits above.

### Page 8 ("Gravitational Echolocation")

One fixed sentence beside the range-study result, linking to `../reproduce/reproducibility.qmd#sec-population-study`. It names the study as a population of random directions, masses and ranges, and states no result.

It respects page 8's existing provenance guards (`PROVENANCE_VOCABULARY` in `tests/test_generated_assets.py` forbids "population reliability" on story pages).

### Guards and checks (Stage 2)

- **Figure manifests.** `EXPECTED_FIGURES`, `EXPECTED_ALT` and `EXPECTED_PROSE` gain the Reproducibility page; `PLOT_PAGES` gains it; the pinned page and figure counts rise.
- **Links.** `scripts/check_site_links.py` gains a row for the page-8 link.
- **Site-check triggers.** `.github/workflows/site-check.yml`'s `paths:` gains both new asset files.
- **The CI overview.** The Reproducibility page's overview names the population figure among those drawn from committed data, and its existing test is updated.
- **Source guards,** as page 7 has, for the new subsection: the inline expressions are pinned, as are a single unaliased `study` object and the plot-cell body. No number literal appears in the result prose outside the stated configuration, and "head circumradii" is used throughout.
- **Existing test contracts** are updated where the new page touches them, not loosened:
  - at Stage 1, `LIBRARY_DRAWING_MODULES`;
  - at Stage 2:
    - the page counts in `tests/test_site_figure_style.py` (`len(PLOT_PAGES) == 9` and `len(FIGURE_PAGES) == 10`, and `test_plot_pages_are_exactly_the_known_nine`), and the figure contract's printed count;
    - `test_deploy_sentence_says_how_each_figure_is_redrawn` (`tests/test_generated_assets.py`);
    - `test_site_check_runs_when_the_figure_data_change` (`tests/test_site_check_workflow.py`).

  The new prose obeys, rather than changes, the guards that already cover `reproducibility.qmd`: the `exactly once` protocol-wording tests, and `PROVENANCE_VOCABULARY` on page 8. No workflow is added, so the workflow count is unchanged. The plan confirms each against the code.

## Goals, non-goals, anti-goals

- **Goals:**
  - the committed, reviewed manifest;
  - the runner;
  - the committed result;
  - the analysis module, with its one interval formula and the portable scorer;
  - the figure and computed prose on the Reproducibility page;
  - the link from page 8;
  - the posted six-case Mac comparison.
- **Non-goals:**
  - the stratified bootstrap;
  - Fisher or local-identifiability diagnostics (`local_identifiability` stays as it is, unused);
  - secondary metrics;
  - checkpoint and resume;
  - a cross-platform rerun of the inference, or a CI workflow for one;
  - code that defends against a deliberately falsified committed artifact;
  - deleting or slimming `_reliability.py`;
  - changing any control, the population or the pass rule;
  - story changes beyond the one link.
- **Anti-goals:**
  - running any release case before the gate, beyond the disclosed timing probe;
  - choosing a threshold, control, stratum or subset to report after seeing results;
  - rerunning the release because of its outcome;
  - describing the 384 cases as one homogeneous binomial sample;
  - a fixed prose sentence that states a result;
  - generalizing beyond the declared head, population, noise, observation count, prior and controls.

## Constraints

- **Frozen inputs,** read only from the committed manifest.
- **The public API stays at 0.2.0.**
- **House figure style,** both themes, and the figure contract.
- **The site build** only reads committed files.
- **Merge commits only.**
- **Public repository:** no local paths, hostnames or user names in committed files.

## Left to the builder (the plan settles each)

- The pool size, and progress reporting.
- The figure's marker and colour roles.
- The exact prose and sentence copy, held to the structure above.
- The list of existing test contracts touched, and how each is updated.
