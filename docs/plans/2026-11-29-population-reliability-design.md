# Echolocation population reliability, in its simplest form (design)

Status: revised after Codex xhigh spec review rounds 1 (NOT YET at 398481e), 2 (NOT YET at 4a187eb), 3 (NOT YET at 5841e4e) and 4 (NOT YET at e5786fa); trail on pull request #32. Track: the audit's P1 (`docs/audits/2026-11-17/README.md`, "Proportionality").

## Intent

`src/clocks/_reliability.py` (1,255 lines, about 2,300 lines of tests) generates and validates a frozen, preregistered population of 384 echolocation cases. Nothing runs them, so the module is imported by nothing outside `tests/` (audit P1).

The original design, `docs/plans/2026-08-17-echolocation-population-reliability-design.md` ("the August design"), also planned checkpointing, a Fisher-information diagnostic, a bootstrap, a nine-item report and four figures.

The owner's decision (2026-11-18), restated at this track's start: finish the study in its simplest form, with a runner, one interval formula and one figure, and no more protocol code.

The decision of 2026-11-29 was the result goes on the Reproducibility page, with a link from page 8 ("Gravitational Echolocation"); the story's use of it is left to the story rewrite.

**Success.** The realized 384-case manifest is committed and reviewed. The 384 cases are then run once, from that manifest, with the frozen controls. The committed result is published as found:
- the Reproducibility page shows each range band's success rate, with a nominal 95% Wilson interval, in one figure and in computed prose;
- page 8 links to it.

No threshold, control, population or reported subset is chosen after seeing the results.

## What already exists (read, 2026-11-29)

- **The population.** `generate_release_manifest()` returns the frozen release: 384 cases, six equal-width strata on log-range from 2 to 8 head circumradii, 64 cases each.
  - Within each stratum, direction is uniform on the sphere, log-range is uniform, and log-mass is uniform on log(0.02) to log(0.08).
  - Each case has its own parameter, observation and inference seeds: full-width Python integers.
  - `require_frozen_release()` checks a manifest against the pinned `RELEASE_SEMANTIC_SHA256`, and `write_manifest()` / `load_manifest()` write and read canonical, validated manifest bytes.
  - No realized manifest is committed yet.
- **What the manifest records:**
  - **Controls:** 80 observations, noise 0.001, 6,000 particles, `ess_target` 0.9, one rejuvenation step, proposal scale 1.5.
  - **Acceptance:** `position_error <= 1.0` and `mass_error <= 0.04`, inclusive.
  - **Preregistered intervals:** a 95% Wilson interval per stratum, and a stratified bootstrap (10,000 resamples) for the overall estimate.
- **The case runner.** `clocks._scenarios._run_validated_echolocation_case(...)` runs one arbitrary truth with given seeds and controls on the 27-clock cubic head.
  - It returns an `EcholocationCaseResult` with the posterior `mean` (x, y, z, M), `position_error` (the Euclidean distance between the mean's position and the truth), `mass_error` (the absolute mass difference) and `passed`.
  - `passed` is computed from the module constants `ECHO_PASS_POS_TOL` and `ECHO_PASS_MASS_TOL`, which equal the manifest's acceptance.
  - Simulation and inference construct fresh PCG64 generators from the given seeds, so process scheduling does not change a case's random streams.
- **One timing probe.** On 2026-11-29, during design, release case `echolocation-population-v1-release-s00-c000` was run once on the development Mac (macOS arm64) to measure cost: 3.5 s. Only its run time and result type were printed; its outcome (`passed`, errors, mean) was not looked at. 384 cases take about 22 minutes serially. No other release case has been run.

## Approaches

- **A. A committed manifest, then a runner writing one committed result file, a small analysis module, and a figure drawn at site build (chosen).**
  - This follows the echolocation range study's pattern: `scripts/scan_echolocation_range.py` writes `assets/echolocation_range_study.json`, and the page draws its figure at build.
  - The 22-minute release run happens once, by hand, after the review gate below.
- **B. Run the study at site build time,** as page 7 does.
  - It is too slow for the 15-minute site jobs, and would re-roll a one-shot preregistered run on every build.
  - Rejected.
- **C. Build the August design in full** (checkpoint and resume, Fisher diagnostics, bootstrap, four figures).
  - The owner ruled this out.

## Design

### Stage 1: the frozen manifest, committed and reviewed before any release run

- **Write it.** `scripts/run_echolocation_population.py freeze` writes `encode_manifest(generate_release_manifest())` to `assets/echolocation_population_manifest.json`, after `require_frozen_release()`, through the same no-replace publication as the release file (below), so two invocations cannot race and an existing file is never replaced. Nothing in `freeze` runs a case.
- **Commit and review it.** The manifest is committed with the runner, the analysis module and their tests, before the release run. That pushed commit, the "generating revision", is reviewed: Codex, and Gemini on escalation.
- **The gate.** Only when the review returns SOUND ENOUGH TO IMPLEMENT on that SHA, with the verdict posted on the pull request, may any release case run.
  - **A process rule, not a code check.** The coordinator who runs `release` enforces the gate and records it on the pull request: the verdict's comment, then the run, then the release commit.
  - **What the code cannot see.** The runner checks only what it can verify mechanically (below). It cannot see a review verdict, and this design does not try to make it: that would be new protocol code, which the owner ruled out.
  - **The only command** that runs release cases before the release file is published is `release`; `reproduce` needs a published release commit (below).
- **After inference begins** (the August design's audit rule, kept):
  - **An operational interruption** is a crash, a killed process or power loss before the release file is written. Nothing is published, so the same command may be retried unchanged at the same SHA, and the retry is recorded on the pull request.
  - **A genuine implementation or specification defect** found after inference begins invalidates study version 1:
    - the reason is recorded on the pull request and on the Reproducibility page;
    - no version-1 evidence is replaced or rerun under the same identity;
    - a version 2 would be a new study, outside this track, so the coordinator stops and asks the owner.
- **Every later reader** loads the committed manifest with `load_manifest()`, never by regenerating it. A test checks that the committed file loads, equals `generate_release_manifest()`, and has the pinned digest.

### Stage 2: the runner, `scripts/run_echolocation_population.py`

- **Three subcommands:** `freeze` (above), `release` and `reproduce`.
- **`release`:**
  - **Preconditions.** It refuses unless all of these hold:
    - the working tree is clean;
    - HEAD equals a commit given on the command line (`--revision <40-hex SHA>`, the reviewed generating revision);
    - `assets/echolocation_population_study.json` does not exist.
  - **The run.** It reads the manifest with `load_manifest()` and runs all 384 cases. It writes nothing unless every case completes, and the whole result validates with `load_population_study()` before it is written.
  - **The write (no-replace publication).** The validated bytes are written to a temporary file in the destination directory and fsynced. Then they are linked into place with `os.link` (which fails if the destination exists), the temporary name is removed, and the directory is fsynced. An existing destination is never replaced.
- **`reproduce --release-commit <40-hex SHA> --output <path> [--cases <case_id,...>]`, a post-publication operation:**
  - **The baseline comes from git, not from a file path.** It is read as `git show <release-commit>:assets/echolocation_population_study.json`: the canonical committed artifact, never an arbitrary file, so a hand-made file with every mean set to its truth cannot stand in. The commit must exist locally; the CI workflow fetches it first.
  - **The release commit must be published:** reachable from a remote-tracking branch (`git branch -r --contains <release-commit>` is non-empty, after a fetch). An unpushed local commit, such as a child of the generating revision holding a fabricated file, is refused.
  - **The PR records the pushed release SHA,** and both the Mac and the Linux reproduction use exactly that SHA.
  - **The baseline must load** with `load_population_study`, and its `generating_revision` must be an ancestor of the release commit (`git merge-base --is-ancestor`). Without both, it refuses to run any case.
  - **It runs the reviewed code:** it requires a clean tree with HEAD equal to the baseline's `generating_revision`.
  - **Both checks happen before any worker starts,** and tests cover each refusal.
  - It runs the chosen cases (the default is the six of the diagnostic, below) from the committed manifest.
  - Its output path is resolved first (`Path.resolve()`), then refused if it lies inside the repository's `assets/`.
  - Its output is marked `"status": "reproduction"` and published with the same no-replace write.
- **Development and smoke runs use no release case.**
  - `run_case(truth_position, truth_mass, range_r, observation_seed, inference_seed, controls)` (in the analysis module, below) is tested on hand-written truths and seeds that are not in the manifest.
  - Neither the runner's tests nor any smoke run executes a release case.
- **Workers.**
  - They are module-level functions taking plain picklable arguments: the position as a tuple of floats, mass, range, the two seeds as Python ints, and the controls as a plain dict. Mapping proxies from the frozen manifest are not passed.
  - The pool uses the `spawn` start method, behind an `if __name__ == "__main__":` guard.
  - Results are collected in `case_index` order. Any worker exception stops the run and publishes nothing.
- **Inside a worker.** It converts the position to a float64 array, passes the seeds unchanged, and calls `_run_validated_echolocation_case` with the manifest's controls.
- **The study's scorer** (`score(mean, truth_position, truth_mass, acceptance)` in the analysis module) is used by the worker and by both readers, so all of them classify identically on every platform.
  - **Position error** is `clocks._reliability._exact_norm` of the three float64 residuals. Each residual is an IEEE subtraction, deterministic, and the norm is computed in decimal at 40 digits and rounded once to float. The module already uses it so that generation does not depend on host float arithmetic, so the same bits come out on every platform and every Python version.
  - **Not BLAS:** `np.linalg.norm` is not used. In Codex's round-3 synthetic probe, Accelerate and OpenBLAS returned `1.0000000000000002` and `1.0` for the same residuals, which classify oppositely.
  - **Not `math.hypot` either:** it is documented only to within one ulp.
  - **Mass error** is the absolute residual.
  - **`passed`** is the inclusive cutoffs applied to those two values.
  - **The stored record uses the scorer's errors and flag.** The worker also records the scenario's own flag (`np.linalg.norm` and the module constants) as `scenario_passed`.
    - **In `release`,** a disagreement between the two flags, possible only within an ulp of a cutoff, stops the run as a defect before anything is written (the August rule applies).
    - **In `reproduce`,** the disagreement is kept in the record and reported in the comparison, never aborted on, since reporting such differences is the diagnostic's job.

### Result file: `assets/echolocation_population_study.json` (schema 1)

- **Top level:**
  - `schema_version: 1`, `study: "echolocation_population_v1"`, and `status`, which is `"release"` here (`"reproduction"` elsewhere);
  - `manifest_sha256` (the manifest's semantic hash);
  - `generating_revision`, the 40-hex SHA;
  - `controls` and `acceptance`, copied from the manifest and checked equal to it on load;
  - `environment`, an allowlist of exactly `python`, `numpy`, `scipy`, `os` (`platform.system()`), `os_release` (`platform.release()`) and `machine` (`platform.machine()`), so there are no paths, hostnames or user names;
  - `cases`.
- **Per case, in `case_index` order:** `case_id`, `case_index`, `stratum_index`, `range_r`, `mass`, `mean` (four floats: x, y, z, M), `position_error`, `mass_error`, `passed` (the study's scorer) and `scenario_passed` (the scenario's own flag). No other diagnostics (non-goal).
- **Nothing derived.** No summary is stored. Every rate and interval is computed from `cases` when read.

### Analysis module: `src/clocks/_population_study.py` (new, private)

- **`load_population_study(path) -> PopulationStudy`** (release files only). It reads strict JSON: duplicate keys rejected, as `_reliability._decode_manifest_json` does, and unknown or missing fields rejected at every level. Then it checks:
  - the schema, study and `status` equal to `"release"`, so a reproduction file never loads as one;
  - that `manifest_sha256` equals the committed manifest's, that `controls` and `acceptance` equal it, and that the environment has exactly the allowlisted keys;
  - 384 cases with `case_index` 0–383 in order;
  - for each case, that `case_id`, `stratum_index`, `range_r` and `mass` equal the manifest's case exactly;
  - that `mean` holds four finite floats, with finite positive mass;
  - **The errors.** It recomputes both errors from `mean` and the manifest's truth with the study's scorer (`_exact_norm`, then the absolute mass residual), which gives the same bits on every platform. The stored `position_error` and `mass_error` must be finite, nonnegative and exactly equal to them; a float survives the JSON round trip exactly.
  - **`passed`.** It must equal `recomputed_position_error <= 1.0 and recomputed_mass_error <= 0.04`, inclusive, from the manifest's thresholds. So the classification at either cutoff comes from one computation, never from a tolerance. Boundary fixtures pin this: an error exactly at each cutoff passes, and the next float above it (`math.nextafter`) fails.
  - **`generating_revision`** is exactly 40 lowercase hexadecimal characters.
  - **`scenario_passed`** is a JSON boolean and, in a release file, equals `passed` in every case.

  Types are strict: JSON booleans for `passed`, integers for indices, and floats or integers for numbers, never strings. It raises `ValueError` naming the first problem.
- **`run_case(...)`** (see the runner) returns the per-case record.
- **`wilson_interval(successes: int, n: int, confidence: float = 0.95) -> tuple[float, float]`.** The score interval, the one interval formula:
  - `z = -Φ⁻¹((1 - confidence) / 2)`, the negated lower-tail quantile (`scipy.stats.norm.ppf`), which is 1.959963984540054 at 0.95 and stays finite for any confidence below 1, where the upper-tail form rounds to 1.0;
  - `center = (k + z²/2) / (n + z²)`, and `half = z * sqrt(k (n - k) / n + z²/4) / (n + z²)`;
  - the bounds are clipped to [0, 1], giving `[0, 0.056624]` at k = 0 and `[0.943376, 1]` at k = n for n = 64.

  It raises `ValueError` for `n <= 0`, `k` outside `[0, n]`, or `confidence` not a finite number in (0, 1). The intervals are nominal 95% pointwise intervals. Their coverage is approximate.
- **`stratum_summary(study) -> tuple[StratumSummary, ...]`:** per stratum, the lower and upper range edges (`RELIABILITY_RANGE_STRATUM_EDGES`), `n`, `successes`, the rate and the Wilson bounds.
- **`overall_rate(study) -> float`:** the equal-weighted mean of the six stratum rates. It estimates the success probability over the declared log-uniform population.
  - With equal allocation it equals total successes / 384 numerically, but the design is stratified, so it is presented as a stratified mean, not one binomial sample.
  - It has no interval; see the departures.
- **`population_study_figure(study, colors) -> Figure`.** A uniquely named `*_figure`, so its module joins `LIBRARY_DRAWING_MODULES`. It is kept private: `clocks.viz.__all__` and the 0.2.0 upgrade note stay frozen, and the page imports the module, as page 7 does.
  - The x axis is range in head circumradii, log scale, from 2 to 8, with the stratum edges marked.
  - Each stratum's rate is a point at its geometric mid-range, with its Wilson interval as a vertical bar, labelled `successes/n`.
  - The y axis is the success probability, from 0 to 1, at 750 × 420 in the house style.

### Cross-platform reproduction (a diagnostic, not a gate)

- **The release is one run on one platform, and the page says so.** Small numerical differences on another platform can change adaptive tempering or resampling, and with them a case's posterior. The criterion is fixed now, before any release run.
- **Gated, everywhere:**
  - the frozen inputs, exactly: the committed manifest loads, equals regeneration, and has its digest;
  - the release file's internal consistency, through `load_population_study`.
- **Diagnostic, not gated.**
  - **What runs.** `reproduce` reruns the first case of each stratum, six cases with ids `…-s0N-c000`.
  - **Its own reader.** `load_reproduction(path, baseline) -> Reproduction` validates a reproduction file on its own terms:
    - `status` is `"reproduction"`, and its manifest hash and `generating_revision` equal the baseline's;
    - each case matches the manifest by `case_id` and `case_index`, with no duplicates, in `case_index` order;
    - each record passes the same per-case checks as the release loader.
  - **The comparison.** `compare_reproduction(reproduction, baseline)` returns, per case, the differences in `mean`, `position_error`, `mass_error` and `passed`; a script prints them.
  - **On CI's Linux runner.** A reporting-only workflow, `population-reproduction.yml`, runs on `pull_request` with types `[opened, synchronize, reopened, ready_for_review]`, matching `replay-report.yml`, when `assets/echolocation_population_study.json` changes (a `paths:` filter). It has the same draft gating and concurrency key as the other workflows, a timeout, and `continue-on-error`. Its steps:
    1. Fetch the pull request's head with full history (`fetch-depth: 0`), and take the release commit as the head SHA.
    2. Extract the baseline with `git show <head>:assets/echolocation_population_study.json` to `$RUNNER_TEMP`, and read its `generating_revision`.
    3. Check out that generating revision exactly (not a merge checkout), and run `uv sync --locked`.
    4. Run `reproduce --release-commit <head> --output $RUNNER_TEMP/repro.json`.
    5. Print the comparison.
  - **Its results never fail it.** It fails only if a step cannot run. The comparison must list all six prescribed ids; a partial subset is reported as incomplete, not as a comparison.
  - **It runs before merge**, on the ready head that adds the release file, so the record is on the pull request.
  - **On the record.** The pull request records the comparison from the development Mac and from that workflow. The Reproducibility page describes the result as belonging to the recorded run.

### Reproducibility page

A new subsection, "Echolocation population study" (anchor `#sec-population-study`), after "Echolocation range study". It holds the following.
- **What was studied**, in fixed prose:
  - the 27-clock cubic head and the inference prior;
  - 384 cases, six log-range bands from 2 to 8 head circumradii with 64 cases each, random direction, log-uniform mass from 0.02 to 0.08;
  - the frozen controls;
  - the pass rule: position error at most 1.0 and mass error at most 0.04, the same rule as the range study.
- **How it differs from the range study:** a randomized population, not the fixed-direction, fixed-mass sweep. The estimate is conditional on the declared head, population, noise, observation count, prior and filter controls.
- **The departures from the August design**, stated plainly, with a link to it:
  - the overall estimate is reported without its preregistered stratified-bootstrap interval;
  - the preregistered secondary metrics, Fisher diagnostics, report table and three further figures are not produced: one figure and computed prose replace the six-row table;
  - there is no checkpoint or resume;
  - the result file stores the posterior mean and the two errors, not the full diagnostics;
  - the story's explanation of the result is deferred to the story rewrite;
  - one release case was run for timing before the release, with its outcome not inspected.

  The pass rule and the two errors are kept as preregistered.
- **The result:**
  - **The figure:** a code-folded cell, `renderings: [light, dark]`, `fig-cap` and `fig-alt` each as a two-entry list of identical strings, and static alt text.
  - **Computed prose:** one sentence listing all six bands with `successes/n` and the Wilson interval, rounded to two decimals; one sentence for the overall stratified mean, named as such, with the absence of its preregistered interval said beside it.
  - **Every number is an inline expression** from `stratum_summary` and `overall_rate`, as on page 7. No fixed sentence states a result.
- **How to reproduce,** in fixed prose:
  - the commands: check out the generating revision, then `uv run --locked scripts/run_echolocation_population.py reproduce --release-commit <release commit> --output <path> [--cases …]`;
  - the run time;
  - the cross-platform caveat.

### Page 8 ("Gravitational Echolocation")

One fixed sentence, beside the range-study result, linking to `../reproduce/reproducibility.qmd#sec-population-study`. It names the study as a population of random directions, masses and ranges, and states no result.

### Guards and checks

- **The site wiring:**
  - `EXPECTED_FIGURES`, `EXPECTED_ALT` and `EXPECTED_PROSE` gain the Reproducibility page (its figure, its alt, and its computed sentences in order);
  - `PLOT_PAGES` gains the page, and the private builder is registered in the call-site guard of `tests/test_site_figure_style.py` (which today derives builder names only from `clocks.viz.__all__`), so the style-block and pinned-program checks cover the new cell;
  - the Reproducibility page's CI overview ("most figures by running the model again from source, and … from committed data files") names the population figure among those drawn from committed data;
  - the figure contract's page and figure counts rise accordingly;
  - `scripts/check_site_links.py` gains a contract row for the page-8 link to `sec-population-study`;
  - `.github/workflows/site-check.yml`'s `paths:` filter gains `assets/echolocation_population_study.json` and `assets/echolocation_population_manifest.json`.
- **Source guards,** as page 7 has, for the new subsection:
  - the inline expressions are pinned;
  - no number literal appears in the result prose outside the stated configuration (384, 64, six, 2–8, 0.02–0.08, the controls and the pass rule);
  - "head circumradii" is used consistently.
- **Unit tests:**
  - `wilson_interval`: hand values, k = 0 and k = n at n = 64, and the error cases;
  - `load_population_study`: each rejection listed above, on hand-made files, plus acceptance of a valid one;
  - `stratum_summary` and `overall_rate` on fixtures;
  - the figure's plotted points and bars, read back from the artists;
  - the runner's preconditions, each refused before any worker starts:
    - `release`: a dirty tree, a wrong revision, an existing release file;
    - `reproduce`: a release commit whose file does not load as a release, an unpublished release commit (on no remote-tracking branch), a baseline whose `generating_revision` is not an ancestor of the release commit, HEAD other than that revision, and an output inside `assets/` after resolution;
  - the no-replace publication for `freeze`, `release` and `reproduce`;
  - **The scorer at both cutoffs:**
    - exactly at each cutoff passes, and `math.nextafter` above fails;
    - fixed residual triples have pinned expected bits from `_exact_norm`, including one whose `np.linalg.norm` differs by an ulp across BLAS builds;
    - CI runs these same fixtures on Linux, so both platforms are checked against identical expected values before the release;
  - `load_reproduction` and `compare_reproduction` on hand-made files, and the threshold-boundary fixtures for `passed`;
  - `run_case` on non-release truths.

## Goals, non-goals, anti-goals

- **Goals:**
  - the committed, reviewed manifest;
  - the runner with its gates;
  - the committed result;
  - the analysis module with the one interval formula;
  - the figure and computed prose on the Reproducibility page;
  - the link from page 8;
  - the recorded cross-platform comparison.
- **Non-goals:**
  - the stratified bootstrap;
  - the Fisher or local-identifiability diagnostics (`local_identifiability` stays as it is, unused);
  - secondary metrics;
  - checkpoint and resume;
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

- **Frozen inputs.** The runner reads the population only from the committed manifest, through `load_manifest()`.
- **The public API stays at 0.2.0.**
- **House figure style,** both themes, and the figure contract.
- **The site build** only reads the committed files.
- **Public repository:** no local paths, hostnames or user names in committed files.

## Left to the builder (the plan settles each)

- The pool size, and progress reporting.
- The figure's marker and colour roles within the palette.
- The exact prose, held to the structure above and the anti-goals.
- The workflow's exact YAML, within the steps above.
