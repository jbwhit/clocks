# Echolocation population reliability, in its simplest form (design)

Status: draft for review. Track: the audit's P1 (`docs/audits/2026-11-17/README.md`, "Proportionality").

## Intent

`src/clocks/_reliability.py` (1,255 lines, about 2,300 lines of tests) generates and validates a frozen, preregistered population of 384 echolocation cases. Nothing runs them, so the module is imported by nothing outside `tests/` (audit P1).

The original design, `docs/plans/2026-08-17-echolocation-population-reliability-design.md`, also planned checkpointing, a Fisher-information diagnostic, a bootstrap, nine report items and four figures.

The owner's decision (2026-11-18), restated at this track's start: finish the study in its simplest form, with a runner, one interval formula and one figure, and no more protocol code.

The decision of 2026-11-29 was the result goes on the Reproducibility page, with a link from page 8 ("Gravitational Echolocation"); the story's use of it is left to the story rewrite.

**Success.** The 384 preregistered cases are run once, with the frozen controls, and the committed result is published as found.
- The Reproducibility page shows each range band's success rate, with a 95% Wilson interval, in one figure and in computed prose.
- Page 8 links to it.
- No threshold, control or population is chosen after seeing the results.

## What already exists (read, 2026-11-29)

- **The population.** `generate_release_manifest()` returns the frozen release: 384 cases, six equal-width strata on log-range from 2 to 8 head circumradii, 64 cases each. Within each stratum:
  - direction is uniform on the sphere;
  - log-range is uniform;
  - log-mass is uniform on log(0.02) to log(0.08).

  Each case has its own parameter, observation and inference seeds. `require_frozen_release()` checks a manifest against the pinned `RELEASE_SEMANTIC_SHA256`.
- **What the manifest records:**
  - **controls:** 80 observations, noise 0.001, 6,000 particles, `ess_target` 0.9, one rejuvenation step, proposal scale 1.5;
  - **acceptance:** `position_error <= 1.0` and `mass_error <= 0.04`, inclusive;
  - **preregistered intervals:** a 95% Wilson interval per stratum, and a stratified bootstrap (10,000 resamples) for the overall estimate.
- **The case runner.** `clocks._scenarios._run_validated_echolocation_case(...)` runs one arbitrary truth with given seeds and controls, and returns an `EcholocationCaseResult` carrying `passed`, `position_error`, `mass_error` and further diagnostics. One manifest case took 3.5 s on the development Mac (macOS arm64), so 384 cases take about 22 minutes serially.

## Approaches

- **A. A runner script writing a committed result file, a small analysis module, and a figure drawn at site build (chosen).**
  - This follows the echolocation range study's pattern: `scripts/scan_echolocation_range.py` writes `assets/echolocation_range_study.json`, and the page draws its figure from that file at build.
  - The 22-minute run happens once, by hand, and its output is committed.
- **B. Run the study at site build time,** as page 7 does.
  - About 22 minutes (or about 6 on four processes) on every build. That is too slow for the 15-minute site jobs, and it would re-roll a one-shot preregistered run on every build.
  - Rejected.
- **C. Build the original design** (checkpoint and resume, Fisher diagnostics, bootstrap, four figures).
  - The owner ruled this out.

## Design

### Runner: `scripts/run_echolocation_population.py`

- **Inputs, all from the manifest.** It builds the manifest with `generate_release_manifest()` and calls `require_frozen_release()` on it. Population, seeds, controls and acceptance come only from the manifest; there are no overrides.
- **The run.** Each case goes through `_run_validated_echolocation_case`, with the case's position, mass, range, observation seed and inference seed, and the manifest's controls. Cases run in a process pool; results are collected in `case_index` order.
- **The output.** One JSON file, `assets/echolocation_population_study.json`, written atomically (`clocks._reliability.write_manifest`'s pattern: temporary file, fsync, rename). No checkpoint or resume: a failed run is rerun from the start.
- **A development mode** (`--cases N`) runs the first N cases per stratum into a path outside `assets/`. It exists for tests and smoke runs. It never writes the release file, and it marks its output as not a release.

### Result file (schema 1)

- **Top level:**
  - `schema_version: 1` and `study: "echolocation_population_v1"`;
  - `manifest_sha256` (the release's semantic hash);
  - the manifest's `controls` and `acceptance`, copied for readability, and checked equal to the manifest's on load;
  - `environment`: Python, NumPy and SciPy versions, platform, machine;
  - `cases`.
- **Per case, in `case_index` order:** `case_id`, `case_index`, `stratum_index`, `range_r`, `mass`, `passed`, `position_error` and `mass_error`. No other diagnostics (non-goal).
- **Nothing derived.** No summary is stored. Every rate and interval is computed from `cases` when read, so the file cannot hold a summary that disagrees with its own cases.

### Analysis module: `src/clocks/_population_study.py` (new, private)

- **`load_population_study(path) -> PopulationStudy`.** It validates:
  - the schema, study, the manifest hash against `RELEASE_SEMANTIC_SHA256`, and controls and acceptance against the manifest;
  - 384 cases with `case_index` 0–383 in order, each `case_id` and `stratum_index` equal to the manifest's case;
  - `passed` equal to the acceptance rule applied to its errors, inclusive.

  It raises `ValueError` naming the first mismatch.
- **`wilson_interval(successes: int, n: int, confidence: float = 0.95) -> tuple[float, float]`.** The score interval, the one interval formula:
  - `z` is the standard normal quantile at `1 - (1 - confidence) / 2` (1.959963984540054 at 0.95);
  - `center = (k + z²/2) / (n + z²)`;
  - `half = z * sqrt(k (n - k) / n + z²/4) / (n + z²)`.

  It is exact at `k = 0` and `k = n` (bounds clipped to [0, 1]). It raises `ValueError` for `n <= 0`, or `k` outside `[0, n]`.
- **`stratum_summary(study) -> tuple[StratumSummary, ...]`:** per stratum, the lower and upper range edges (`RELIABILITY_RANGE_STRATUM_EDGES`), `n`, `successes`, the rate and the Wilson bounds.
- **`overall_rate(study) -> float`:** the equal-weighted mean of the six stratum rates, the estimate of the log-uniform population's success probability. It has no interval (see the preregistration departure below).
- **`population_study_figure(study, colors) -> Figure`.** A uniquely named `*_figure`, so its module joins `LIBRARY_DRAWING_MODULES`. It is kept private: `clocks.viz.__all__` and the 0.2.0 upgrade note stay frozen, and the page imports the module, as page 7 does.
  - The x axis is range in head circumradii, on a log scale from 2 to 8, with the stratum edges marked.
  - Each stratum's rate is a point at its geometric mid-range, with its Wilson interval as a vertical bar, labelled with `successes/n`.
  - The y axis is the success probability, from 0 to 1.
  - The house style is used (`clocks._style`), at 750 × 420.

### Reproducibility page

A new subsection, "Echolocation population study", after "Echolocation range study", holds:
- **The population and the rule,** in fixed prose:
  - 384 cases, six log-range bands from 2 to 8 head-radii with 64 cases each, random direction and log-uniform mass from 0.02 to 0.08;
  - the frozen controls, and the pass rule.
- **The departures from the 2026-08-17 preregistration,** stated plainly:
  - the overall estimate is reported without its preregistered stratified-bootstrap interval;
  - the preregistered secondary metrics, Fisher diagnostics and further figures are not produced.
- **The result:**
  - the figure (code-folded cell, `renderings: [light, dark]`, the same `fig-cap` and `fig-alt` for both, the alt text static);
  - computed prose: one sentence per band, or one sentence listing all six, with `successes/n` and the Wilson interval rounded to two decimals; and one sentence for the overall equal-weighted rate. Every number is an inline expression from `stratum_summary` and `overall_rate`, as on page 7. No fixed sentence states a result.
- **How to reproduce,** in fixed prose: the command (`uv run scripts/run_echolocation_population.py`), the run time, and that floating-point differences across platforms can change individual cases (see Reproducibility below).

### Page 8 ("Gravitational Echolocation")

One fixed sentence, beside the range-study result, linking to the new subsection. It names what the study is, a population of random directions, masses and ranges, and states no result. The story's use of the result waits for the story rewrite.

### Guards and checks

- **The site checks** list the Reproducibility page and its figure:
  - `EXPECTED_FIGURES` in `scripts/check_site_figures.py`, with its alt text in `EXPECTED_ALT`;
  - `PLOT_PAGES` in `tests/test_site_figure_style.py`.
  
  The figure count in the contract line rises by one.
- **Source guards,** as page 7 has, for the new subsection: the inline expressions are pinned, and there is no number literal in the new result prose outside the stated configuration (384, 64, six, 2–8, 0.02–0.08, the controls).
- **Unit tests:**
  - `wilson_interval` against hand values, the bounds `k = 0` and `k = n`, and error cases;
  - `load_population_study`'s rejections (wrong hash, controls, case order, case identity, a `passed` flag inconsistent with its errors);
  - `stratum_summary` and `overall_rate` on fixtures;
  - the figure's plotted points and bars read back from the artists.
- **Run tests:** a slow test runs the runner in development mode on one case per stratum and checks the output's shape, its consistency with the manifest, and that `load_population_study` accepts it once its mode is set aside.

### Reproducibility across platforms

The committed result comes from one run on the development Mac. SMC on another platform can differ in the low bits and, near the pass limits, in a case's `passed` flag. The page says the result belongs to that run. Two checks hold the file to the code:
- a slow test reruns a few committed cases (the first of each stratum) and compares `position_error` and `mass_error` with a relative tolerance that the plan measures (the replay track's lesson: compare computed values at a tolerance, never bit for bit);
- `load_population_study` checks the file's internal consistency.

Whether CI's Linux runner reproduces the chosen cases within that tolerance is measured on the pull request's first ready run, and the tolerance is set from it.

## Goals, non-goals, anti-goals

- **Goals:**
  - the runner;
  - the committed result;
  - the analysis module with the one interval formula;
  - the figure and computed prose on the Reproducibility page;
  - the link from page 8.
- **Non-goals:**
  - the stratified bootstrap;
  - the Fisher or local-identifiability diagnostics (`local_identifiability` stays as it is, unused);
  - secondary metrics;
  - checkpoint and resume;
  - deleting or slimming `_reliability.py`;
  - changing any control, the population or the pass rule;
  - story changes beyond the one link.
- **Anti-goals:**
  - choosing a threshold, a control or a stratum to report after seeing the results;
  - rerunning the release with different seeds or controls because of its outcome;
  - describing the 384 cases as one homogeneous binomial sample (the overall rate is a stratified mean);
  - a fixed prose sentence that states a result;
  - generalizing beyond the declared head, population, noise, observation count and controls.

## Constraints

- **Frozen inputs.** The release population and controls are fixed: the runner reads them only from `generate_release_manifest()`, and `require_frozen_release()` must pass.
- **The public API stays at 0.2.0.**
- **House figure style,** both themes, and the figure contract.
- **The site build stays within its time limits.** The page only reads the committed file, so it adds only the figure.
- **Public repository:** no local paths in committed files, the result file's `environment` field included (versions and platform only, no paths or user names).

## Left to the builder (the plan settles each)

- The pool size, and how the runner reports progress.
- The figure's marker and colour roles within the palette.
- The exact prose, held to the structure above and the anti-goals.
- The reproduction tolerance and which cases the slow test reruns, measured.
