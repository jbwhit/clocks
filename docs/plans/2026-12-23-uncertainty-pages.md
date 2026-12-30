# Honesty on uncertainty and impostors (pages 5 and 8): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revision 2 (2026-12-23), written from the approved design (revision 4 with round-4 minor fixes; its review record is on PR #40).

Revision 2 fixes every finding of Codex's plan round 1 on `b50ce52` (NOT SOUND: 1 Critical, 9 Important, 3 Minor; the review trail is on PR #40).

**Goal:** Make pages 8 and 5 tell the uncertainty and impostor truths the design specifies. Every run-dependent number comes from a tested function. A new post-release diagnostic asset is recorded, verified, reproduced and pinned.

**Architecture:** Phase A (Tasks 1-10, implementer) adds library code, the runner and the comparison tooling; pages keep calling today's functions, and only patterns a changed sentence forces are updated. Phase B (O1-O7, orchestrator) rebases, fixes the generating revision, records, compares, commits the asset alone and reproduces it, with reviewer stops. Phase C (Tasks 11-14, then O8) pins, wires pages 5 and 8 and Reproducibility, then renders, reviews and merges.

**Tech Stack:** Python 3.12 through `uv`, numpy, scipy (`optimize.least_squares`, `stats.spearmanr`/`pearsonr`), matplotlib, pytest, Quarto 1.11.9 (the CI-pinned version).

**Spec:** `docs/plans/2026-12-23-uncertainty-pages-design.md` ("the design"). Read it in full. "Design quote X" means the design's blockquote X, with its lines joined by single spaces. The design wins wherever this plan and the design differ, except for decisions D1-D12.

## Global Constraints

- **Frozen files.** Never modify these four files (call them FROZEN4):
  - `assets/echolocation_population_manifest.json`
  - `assets/echolocation_population_study.json`
  - `scripts/run_echolocation_population.py`
  - `src/clocks/_population_study.py`

  You may import from them, including their private strict-JSON helpers (`_decode`, `_fields`, `_strict_int`, `_strict_bool`, `_strict_float`, `_expect_same`).
- **Story pages compute their numbers.** Every run-dependent number on a story page comes from a tested sentence function. Fixed literals on pages 5 and 8 each get a `PROSE_NUMBERS` row (`tests/test_site_figure_style.py`), and every binding returns a `str`.
  - `PROSE_NUMBERS` counts the distinct caption/alt entries once (`_cell_prose` deduplicates the light and dark copies). Never double a count for the two themes.
- **Banned text.** No `PROVENANCE_VOCABULARY` phrase (`tests/test_generated_assets.py:205`) on a story page; the phrase banned by `test_only_historical_records_still_say_exactly_once` nowhere in current-facing `.md`/`.qmd`.
- **Sentence typography.** Computed sentences use the typographic apostrophe (’). Signed percentages use `+` or U+2212 `−`, and zero prints as `0%` with no sign. Signed ranges use the word "to".
- **No public API changes.** `clocks/__init__.py` and `clocks.viz.__all__` stay unchanged.
- **Public repo.** Commit no absolute local paths, usernames, hostnames or emails.
- **Python runs only through `uv`.** Never run bare `python` or `pip`.
- **The gate.** Every task ends with the full gate. Run each command in its own tool call and read its output before committing:
  1. `uv run --frozen ruff format --check .`
  2. `uv run --frozen ruff check .`
  3. `uv run --frozen pytest -q > <scratch>/pytest.log 2>&1; echo "gate exit $?" >> <scratch>/pytest.log`
  4. `git diff --exit-code 0c9cc79 -- <FROZEN4>`

  Run the pytest command in the foreground with `timeout: 600000`. It takes about 5.5 minutes, and the default run deselects `slow`. If it needs longer, wait in a bounded foreground loop: `until ! pgrep -f '[p]ytest -q' >/dev/null; do sleep 10; done; tail -20 <scratch>/pytest.log`, and call it again. Never end your turn on a background job. The bracket in the pattern is load-bearing: the harness runs each Bash call as `zsh -c "<command>"`, so an unbracketed `pgrep -f 'pytest -q'` matches the loop's own shell and never exits.

  The run is green only when the log ends with `gate exit 0` and pytest's summary shows a positive `N passed` with no `failed` or `error` count. Deselected tests and the elapsed time may follow in the summary.
- **Each task's own steps** are: write the named tests, see them fail for the stated reason, implement, run the task's focused command, run the gate, commit. The tasks below list only what is specific to them.
- **Commits.** `cd` into the worktree first; never `git stash`. Use a quoted heredoc (`git commit -F - <<'MSG'`) ending with a `Co-Authored-By:` trailer naming the authoring model. Commit only the task's files; paste only pytest summary lines, never paths.
- **Rebasing.** O1 is the final rebase. After O1, bring in `main` only by merging, so that `<GEN_SHA>`, `<ASSET_SHA>` and `<PIN_SHA>` stay reachable.
- **After `<GEN_SHA>` (O2),** the inference path is frozen: `cloud_diagnostics`, `run_diagnostic_case` and the loaders, the runner script, and everything they import. O8 enforces this.
- **Keep PR #40 a draft** from O2's `--undo` until O8.

## Plan decisions (the design is silent)

- **D1: the rerun record.** The verifier's 384-case rerun script and its output go under `docs/audits/2026-12-23-uncertainty-rerun/`. That directory is excluded from ruff and is a historical prefix.
  - The script is kept verbatim except that its two absolute path constants `OUT` and `REPO` become `Path(sys.argv[2])` and `Path(sys.argv[3])`, with the usage `uv run docs/audits/2026-12-23-uncertainty-rerun/rerun.py population <out-dir> <repo>` in its docstring. The output is kept byte for byte, with SHA-256 `a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc`.
  - Its independence is partial. The verifier ran the filter and assembled the diagnostics before this implementation existed, normalising the weights before `_weighted_quantile`. It shares the library's filter and `_weighted_quantile`, so it cannot validate that algorithm; Task 7's analytic fixture does that.
  - A tested `scripts/compare_uncertainty_rerun.py` performs design step 3.
- **D2: the final rebase onto PR #41.** O1 rebases onto `main` after PR #41 merges and is the last rebase. If #41 is still open when Task 10 is done, stop and wait.
- **D3: the fixture.** `tests/data/reproducibility-render.html` is regenerated once, in Task 14.
- **D4: environment strings.** Each `environment` value must fullmatch its own pattern:
  - `python`, `numpy`, `scipy`: `\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?`
  - `os`: one of `Darwin|Linux|Windows`
  - `os_release`: `\d+(?:\.\d+){0,2}(?:-\d+)?(?:-(?:generic|azure|aws|gcp|lowlatency))?`
  - `machine`: one of `arm64|x86_64|aarch64|AMD64`

  The recording Mac writes `3.14.0`, `2.4.2`, `1.17.1`, `Darwin`, `27.2.0` and `arm64`.
- **D5: thread variables.** `record` and `reproduce` refuse to start unless `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` are all exactly `"1"`.
- **D6: `reproduce` output.** `reproduce` exits 0 once its output is published, whatever the diffs. O7 judges the diffs.
  - The first stdout lines are `HEAD: <sha>`, `diagnostic generating_revision: <sha>` and `diagnostic sha256: <hex>`.
  - The last line is `summary: max |numeric diff| = <float!r>; flag disagreements = <int>; cases = <int>`.
- **D7: duplicated helpers.** The new runner copies, with the same semantics, the frozen population runner's git, tracking, no-replace publication and worker helpers (`_git` through `_workers`).
- **D8: extra guards.**
  - `coverage_mass_split_sentence` refuses a non-`"log_uniform"` mass distribution, because it calls `sqrt(lo * hi)` the median.
  - `coverage_summary_sentence` refuses a band count other than six.
  - When the verdict's open clause is omitted, the sentence reads `…(62%; 95% Wilson interval 50% to 73%). The largest…`.
- **D9: band ranges.** The band ranges in `coverage_summary_sentence` pool the radial and mass rates. Rounded endpoints that are equal print once.
- **D10: page order and copy.**
  - Page 8 runs: the range figure, `range_spread_sentence`, the paired figure, `paired_spread_sentence`, its fixed note, then the coverage lead-in, figure, two sentences and explanation, then the mass-check paragraph. That paragraph keeps "Two facts bear on the mass check." and its closing sentence.
  - The new page-5 section is `## Could a point mass pass for this blob?`.
  - Tasks 12-14 fix the caption, alt and disclosure copy.
- **D11: the verdict sentence's imports.** `uncertainty_verdict_sentence` imports its `_echo_study` helpers inside the function body: `_echo_study` imports matplotlib at module level, and spawn workers must never load it.
- **D12: commits after the asset (a departure from design step 7).** The design's single "hash-pin & page-wiring commit" becomes Task 11 (`<PIN_SHA>`, the pins), followed by Tasks 12-14 (the wiring). All of them land before the final review.

## Review Focus

Five conditions the design implies but does not name, most likely first:

1. **A hyphen-minus in a signed sentence:** the `_DISTANCE` pattern refuses it (Task 1).
2. **A tie for a paired extreme:** `paired_spread_sentence` refuses it (Task 3).
3. **An angle of exactly 0 on the log axis:** `reach_figure` raises, naming the case (Task 1).
4. **A re-encoded asset:** the SHA-256 pin fails (Task 11), and the encoder round-trips (Task 9).
5. **A reproduction output inside the worktree but outside `assets/`:** the next clean-tree check names the untracked path (Task 9).

## File map

| File | Tasks |
|---|---|
| `src/clocks/_reach_figure.py`, `tests/test_reach_figure.py` | 1, 2 |
| `src/clocks/_echo_study.py`, `tests/test_echo_study.py` | 3, 4, 13 |
| `src/clocks/_blob_figures.py`, `tests/test_blob_figures.py` | 5, 6 |
| `src/clocks/_uncertainty_diagnostic.py`, `tests/test_uncertainty_diagnostic.py`, `tests/_uncertainty_fixtures.py` (new) | 7, 8, 11 |
| `scripts/run_echolocation_uncertainty_diagnostic.py`, `tests/test_run_echolocation_uncertainty_diagnostic.py` (new) | 9 |
| `scripts/compare_uncertainty_rerun.py`, `tests/test_compare_uncertainty_rerun.py`, `docs/audits/2026-12-23-uncertainty-rerun/` (new) | 10 |
| `assets/echolocation_population_uncertainty.json` (new) | O3-O5 |
| `scripts/check_site_figures.py`, `tests/test_site_figure_style.py` | 1-4, 6, 8, 11-14 |
| `tests/test_generated_assets.py` | 11-14 |
| `site/story/point-or-blob.qmd`, `tests/test_story_structure.py` | 12 |
| `site/story/gravitational-echolocation.qmd`, `scripts/check_site_links.py`, `tests/test_check_site_figures.py`, `.github/workflows/site-check.yml`, `tests/test_site_check_workflow.py` | 13 |
| `site/reproduce/reproducibility.qmd`, `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py`, `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html` | 14 |

---

## Phase A: code and tests (implementer)

### Task 1: Signed distance error, reach figure, saturation sentence

Spec: the design's "Section 1".

**Files:**
- `src/clocks/_reach_figure.py`, `tests/test_reach_figure.py`.
- `scripts/check_site_figures.py`: rewrite `_DISTANCE`; add `_SATURATION`, not yet in `EXPECTED_PROSE`.
- `tests/test_site_figure_style.py`.

**Interfaces:**
- `angle_and_distance_error(truth, estimate)`: the second array becomes **signed**, `(||est|| - ||true||) / ||true||`. So do `CaseErrors.distance_error` and `BandErrors.distance`.
- `reach_figure(study, colors) -> Figure`.
- `distance_sentence(study) -> str`.
- `saturation_sentence(study) -> str`.
- Private `_signed_percent(fraction: float) -> str`: round `100 * fraction` to an integer, then sign that integer. The caller appends `%`.

**Tests:**

- **Existing tests to update.**
  - `test_case_errors_by_hand` (around lines 85-95): remove `abs` from its independent `expected_distance` calculation and keep its `rtol=1e-12, atol=0`. Do not assert a rounded literal (case 0 is about −0.018455, for orientation only).
  - `test_reach_figure_draws_every_case_and_band`: the distance ylabel becomes `"signed distance error (fraction of true)"`.
  - Audit every figure fixture for zero angles, and fix the fixture, never the guard.
- **`test_distance_sentence`.** It equals design quote "Updated `distance_sentence`". The same test pins the unchanged `direction_sentence` whole: `"… brackets: 0.5° (0.4–0.9°); 0.9° (0.5–1.6°); 1.5° (0.9–2.5°); 2.3° (1.5–3.8°); 4.3° (2.5–6.7°); 6.7° (4.7–11.7°)."` Together they pin all six bands' IQRs (disposition #12).
- **`test_signed_percent`.** Parametrize over `0.0053→"+1"`, `-0.0172→"−2"`, `-0.004→"0"`, `0.004→"0"` and `0.4388→"+44"`.
- **`test_saturation_sentence`.** It equals design quote "New `saturation_sentence`".
- **`test_saturation_sentence_guards`.** Parametrize with one case per design guard. Each case violates that guard alone, and asserts a message fragment distinct to the guard. Edit release means, or build `_synthetic_population(radii: dict[int, list[tuple[float, float]]]) -> PopulationStudy` from `(true_r, est_r)` pairs per band. Include these cases:
  - **High correlation:** Band 5 `est_r = 1.28 * true_r`.
  - **Degenerate truth:** all Band 5 `true_r` equal.
  - **NaN:** a NaN correlation.
- **`test_saturation_sentence_takes_a_constant_far_estimate_as_uncorrelated`.** Every Band 5 mean position is the identical vector `(8.9481 * ECHO_R_HEAD, 0, 0)`, so `est_r` has exactly zero variance. The sentence is returned and names "8.95".
- **`test_reach_figure_refuses_a_zero_angle`.** Set one case's mean parallel to its truth. Expect `ValueError` naming that `case_id`.
- **`test_reach_figure_axes`.** The axis scales, limits and `zero-distance` line are exactly the design's Section 1 figure spec. Every point lies inside the limits, including −19.9%.
- **`test_distance_pattern_refuses_a_hyphen_minus`** (`tests/test_site_figure_style.py`). Replace the first `−` in the real sentence with `-`; the result must not `fullmatch`. Add `test_saturation_pattern_fits_the_sentence`.

**Implementation:** the design's Section 1. For the correlations use `scipy.stats.pearsonr` and `spearmanr`. A zero-variance `est_r_b5` counts as `0.0`; a zero-variance `true_r_b5` or a NaN raises. `r = norm / ECHO_R_HEAD`, and `r_far` is the unrounded `np.median` of Band 5's `est_r`.

**Focused command:** `uv run --frozen pytest -q tests/test_reach_figure.py tests/test_site_figure_style.py -k "distance or reach or saturation or page_8"`.

**Commit:** "Sign the distance error and add the far-band saturation sentence".

### Task 2: Verdict Wilson interval and the fair mass baseline

Spec: the design's "Section 4" and "Section 3, item 4".

**Files:**
- `src/clocks/_reach_figure.py`, `tests/test_reach_figure.py`.
- `scripts/check_site_figures.py` (`_REACH_VERDICT`, `_POPULATION_MASS`).
- `tests/test_site_figure_style.py`.

**Interfaces:**
- `BandErrors` gains `wilson_lower: float` and `wilson_upper: float` as its last fields, taken from `StratumSummary`.
- `reach_verdict_sentence(study) -> str`.
- `population_mass_sentence(study, manifest) -> str`. Import `ECHO_MASS_RANGE` at module level, so tests can monkeypatch `clocks._reach_figure.ECHO_MASS_RANGE`.
- Delete `_model_units` and `test_model_units_is_singular_only_for_one`; the new sentence no longer uses them.

**Tests:**
- **`test_band_errors_carry_the_wilson_interval`.** Band 2 gives `(0.395816, 0.633664)` (`abs=1e-6`).
- **`test_reach_verdict_sentence`.** It equals design quote "Updated `reach_verdict_sentence`".
- **`test_reach_verdict_omits_the_open_clause_when_the_interval_clears_half`.** Use counts `(64, 45, 0, 0, 0, 0)` built with `stratum_passes`. The text holds `"45 of 64 passed ("` and `"). The largest median direction error was "`, and does not hold `"leaving it open"`.
- **`test_verdict_needs_a_strict_majority`.** Keep its scenario. Its expected phrase becomes `"head circumradii: 64 of 64 passed ("`.
- **`test_population_mass_sentence`.** It equals the design quote in "4. Mass-check paragraph". Adapt `…_raises_when_false` and `…_counts_the_position_threshold_as_passing` to the new text.
- **`test_population_mass_sentence_refuses_a_prior_baseline_that_beats_the_filter`.** Monkeypatch `ECHO_MASS_RANGE = (0.02, 0.08)`; the prior then passes 384 ≥ 278. Expect `ValueError`.
- **Pattern tests** (`tests/test_site_figure_style.py`). These replace `test_population_mass_pattern_refuses_the_bare_tolerance` and `test_population_mass_pattern_takes_the_unit_s_number`.
  - `test_population_mass_pattern_refuses_a_malformed_prior_midpoint`: `(0.0775)` changed to `(0.077)`, `(0.08)` or `(0.07750)` must not `fullmatch`.
  - `test_population_mass_pattern_refuses_a_dropped_clause`: removing ", against 278 for the filter" or ", though the filter is never given those bounds" must not `fullmatch`.

**Implementation:**
- **Formats:** guess and bounds `:.2f`; prior midpoint `:.4f` (pattern `\d\.\d{4}`); percents `{100*x:.0f}%`.
- **Counts:** `filter_passed` counts `mass_error <= m`. `prior_passed` counts `|mid(ECHO_MASS_RANGE) - case.mass| <= m`.
- **Guards:** keep the existing ones and add `prior_passed < filter_passed`.

**Focused command:** `uv run --frozen pytest -q tests/test_reach_figure.py tests/test_site_figure_style.py -k "verdict or population_mass or page_8"`.

**Commit:** "State the verdict's Wilson interval and a fair prior mass baseline".

### Task 3: Range figure axes, median tests, spread sentences

Spec: the design's "Section 3, items 1-2 (sentences)", disposition #10, and the range-study facts.

**Files:**
- `src/clocks/_echo_study.py`, `tests/test_echo_study.py`.
- `scripts/check_site_figures.py`: add `_RANGE_SPREAD` and `_PAIRED_SPREAD`, not yet in `EXPECTED_PROSE`.
- `tests/test_site_figure_style.py`.

**Interfaces:**
- `error_spread_correlations(study: Mapping[str, Any], range_r: float | None = None) -> tuple[float, float]`: the Spearman correlations of position error with `pos_std` and of mass error with `mass_std`, over all runs or over one range.
- `range_spread_sentence(study) -> str`.
- `paired_spread_sentence(study) -> str`.
- `range_study_figure(study, colors)` is unchanged in signature. `lost_sentence` stays until Task 13.

**Tests:**
- **Existing.** In `test_echo_study.py` (around lines 364-365), the ylabels become `"position error (model units)"` and `"mass error (model units)"`.
- **`test_summarize_takes_true_medians_of_all_four_keys`.** Four runs at one range with:
  - `position_error` `[1, 2, 10, 100]` → 6.0;
  - `mass_error` `[3, 4, 20, 200]` → 12.0;
  - `pos_std` `[5, 6, 30, 300]` → 18.0;
  - `mass_std` `[7, 8, 40, 400]` → 24.0.

  `median_low` would give 2/4/6/8 and the mean 28.25…, so this kills both.
- **`test_plotted_median_spread_is_statistics_median`.** In both panels of `range_study_figure` on the committed study, the `median-spread` line's ydata equals, per range, `statistics.median` of that range's `pos_std` (top) or `mass_std` (bottom), computed in the test from the raw results.
- **`test_committed_pos_std_is_the_quadrature_of_std`.** For all 72 runs, `math.isclose(pos_std, math.hypot(*std[:3]), rel_tol=1e-12, abs_tol=1e-15)`.
- **`test_error_spread_correlations_on_the_committed_study`.** Rounded to 3 decimals: overall `(0.887, 0.664)`; at 6.1 `(-0.965, -0.986)`; at 8.0 `(-0.545, -0.965)`.
- **`test_range_spread_sentence_on_the_committed_study`.** It equals the design quote for `range_spread_sentence`.
- **`test_range_spread_sentence_folds`.** A ratio of 1.4 raises; 1.6 gives "about 2-fold".
- **`test_range_spread_sentence_needs_rising_error`** and **`…_needs_positive_trend`.** Both raise when their condition fails.
- **`test_paired_spread_sentence_on_the_committed_study`.** It equals the design quote for `paired_spread_sentence`.
- **`test_paired_spread_sentence_refuses_the_408_409_swap`.** Swap `pos_std` between seeds 408 (1.5661) and 409 (1.3331) at 6.1. The 6.1 position Spearman stays negative (−0.951), but the largest-error run (409) no longer claims the smallest spread (408 does), so the extrema guard alone raises.
- **`test_paired_spread_sentence_needs_negative_far_correlations`.** Parametrize over 6.1 and 8.0, position and mass. Set that group's spread to `2 * error`; expect `ValueError`. Also add an overall-positive-correlation refusal.
- **`test_paired_spread_sentence_refuses_a_tied_extreme`.** Give two 6.1 runs the same maximum `position_error`.
- **`test_range_study_figure_axes`.** In both themes: x is log, with ticks at the six ranges and `NullLocator` minor ticks.
- **`test_range_spread_pattern_refuses_a_fractional_fold`** (the successor to `test_lost_pattern_refuses_a_fractional_fold`) and **`test_range_and_paired_patterns_fit_the_sentences`**.

**Implementation:**
- `ranges[-2:]` come from `summarize`.
- Formats: range `:g`, values `:.2f`, run count `len(results)`.
- The figure gains only the log x axis, its ticks and the ylabels.

**Focused command:** `uv run --frozen pytest -q tests/test_echo_study.py tests/test_site_figure_style.py -k "range or paired or lost or summarize"`.

**Commit:** "Pair each run's error with its spread in the range study sentences".

### Task 4: `paired_spread_figure`

Spec: the design's "Section 3, item 2 (figure)".

**Files:**
- `src/clocks/_echo_study.py`, `tests/test_echo_study.py`.
- `tests/test_site_figure_style.py`: `"clocks._echo_study"` in `PRIVATE_FIGURE_MODULES`; height 540; input `lambda: load_study(REPO / "assets/echolocation_range_study.json")`.

**Interfaces:**
- `paired_spread_figure(study: Mapping[str, Any], colors: Palette) -> Figure`, carrying the design's gids.
- Private `_zoom_bounds(values: Sequence[float]) -> tuple[float, float]`, the design's formula; raises `ValueError` on any value ≤ 0.

**Tests:**
- **`test_paired_spread_figure_pairs_each_run`.** Read every scatter's `get_offsets()`. Each gid group's multiset of `(spread, error)` pairs equals the committed study's runs:
  - `near-runs`: the four nearer ranges, top row only;
  - `far-near-runs`: 6.1, both rows;
  - `farthest-runs`: 8.0, both rows.
- **`test_independently_sorted_pairs_fail_the_pairing_check`.** Draw from a study whose 6.1 `pos_std` and `position_error` are each sorted independently. The same check must raise `AssertionError`.
- **`test_paired_spread_figure_axes`.** The scales, the bottom limits (`_zoom_bounds` of the 24 far points; mass lower limit `≈ 0.000581`, positive), `far-zoom-box`, `equality` lines and legend placement follow the design.
- **`test_zoom_bounds_refuses_non_positive`.**
- **`test_paired_spread_figure_style`.** In both themes, markers, colours and alphas follow the design, `off_palette == set()`, and every artist is drawn.

**Extra step:** write light and dark PNGs to scratch and inspect them. Every bottom-panel point must be distinct.

**Focused command:** `uv run --frozen pytest -q tests/test_echo_study.py tests/test_site_figure_style.py -k "paired or private"`.

**Commit:** "Draw each range-study run's error against its own spread".

### Task 5: Fit a point mass to the blob's rates

Spec: the design's "Could a point mass pass for this blob?", item 1, and the page-5 facts.

**Files:** `src/clocks/_blob_figures.py`, `tests/test_blob_figures.py`.

**Interfaces:**
- `@dataclass(frozen=True) class PointImpostor`, fields in the design's order:
  - `position`, `mass`, `truth_position`, `truth_mass`: `float`;
  - `x_range: tuple[float, float]`;
  - `clock_x`, `point_gaps`, `twin_gaps`: `NDArray[np.float64]`;
  - `point_joint_gap`, `twin_joint_gap`: `float`;
  - `n_observations: int`.
- `fit_point_impostor(replay: Replay) -> PointImpostor`.
- Private `_point_jacobian(params: NDArray, clock_x: NDArray, track_offset: float, noise_std: float) -> NDArray`, of shape `(n_clocks, 2)`, using the design's formula.
- `from scipy.optimize import least_squares` at module level, so O1 and the guard tests can wrap it.

**Tests:** the helper `_shifted(replay, dx)` returns `Replay(meta=replay.meta, arrays={**replay.arrays, "clock_positions": replay.arrays["clock_positions"] + dx})`.
- **`test_point_jacobian_matches_finite_differences`.** Compare with central differences (step `1e-7`) at `(1.4989, 0.051)` and `(2.0, 0.04)`, to `rtol=1e-6`.
- **`test_fit_point_impostor_on_the_archive`.**
  - `position 1.498918` and `mass 0.050992` (`abs=1e-6`).
  - `truth_mass 0.050133` (`abs=1e-6`) and `truth_position == 1.5`.
  - The joint gaps are `0.750282` and `0.818885` (`abs=1e-6`).
  - `point_gaps` and `twin_gaps` equal the design's signed gaps (`abs=1e-4`).
  - `x_range == (-8.0, 8.0)`, `clock_x == (-6, -3, 0, 3, 6)` and `n_observations == 60`.
- **`test_fitted_rates_match_an_independent_formula`.** `sqrt(1 - 2M/d)` with `d = hypot(c - x, h)` matches `clock_rates` to `rtol=1e-14`, and `|2Φ| <= 0.1` throughout.
- **`test_fit_is_stationary`.** `max |J^T r| < 1e-6` at the fit.
- **`test_fit_on_shifted_clocks_recomputes_the_truth`.** `_shifted(+0.5)` gives `1.828275`, `0.050604` and joint gap `0.927405`, not `1.998918`/`0.750282`.
- **`test_fit_refuses_an_inadmissible_start`.** `_shifted(+1.5)` raises `PhysicsDomainError(match="weak-field")`.
- **`test_fit_guards`.** Wrap `least_squares` to alter its result:
  - `success=False`;
  - `optimality=1e-4`;
  - `x` at `x_high`;
  - `M <= 0`;
  - a gradient above `1e-6`.

  Each raises its own `ValueError` message.

**Implementation:** the design's solver, from `(truth_position, truth_mass)`, with `xtol=ftol=gtol=1e-14`.

**Extra step:** put the archive and `+0.5` guard values (`max |J^T r|`, `optimality`) in the commit body; they are about `2.25e-9`/`1.46e-8` and `1.41e-8`/`1.39e-7`. O1 posts its before and after captures on PR #40.

**Focused command:** `uv run --frozen pytest -q tests/test_blob_figures.py`.

**Commit:** "Fit a point mass to the density demo's noise-free rates".

### Task 6: Point-comparison figure and sentences

Spec: the design's "New subsection", items 2 and 3.

**Files:**
- `src/clocks/_blob_figures.py`, `tests/test_blob_figures.py`.
- `tests/test_site_figure_style.py`: height 420; input `lambda: fit_point_impostor(load_replay(ARCHIVES / "demo_density.npz"))`.
- `scripts/check_site_figures.py`: add `_POINT_IMPOSTOR` and `_POINT_READINGS`, not yet in `EXPECTED_PROSE`.

**Interfaces:**
- `point_comparison_figure(impostor: PointImpostor, colors: Palette) -> Figure`.
- `point_impostor_sentence(impostor) -> str`.
- `point_repeated_readings_sentence(impostor) -> str`.

**Tests:**
- **`test_point_impostor_sentence`.** It equals the design quote.
- **`test_point_impostor_sentence_omits_every_clock_when_not_true`.** On the `+0.5` fixture the sentence ends `"for the twin."`.
- **`test_point_impostor_sentence_refuses_a_farther_point`.** `dataclasses.replace(…, point_joint_gap=0.9)`.
- **`test_point_repeated_readings_sentence`.** It equals the design quote.
- **`test_point_repeated_readings_sentence_scales_with_sqrt_n`.** `replace(n_observations=240)` gives "√240", `11.6` and `12.7`.
- **`test_point_repeated_readings_sentence_refuses`.** Each of these raises:
  - the `+0.5` fixture (point < 1 ≤ twin);
  - `replace(point_joint_gap=1.2, twin_joint_gap=0.9)`;
  - a refit with meta `noise_std = 0.0005`;
  - `replace(n_observations=1)`.
- **`test_point_comparison_figure_artists`.** In both themes, every design gid is present with the design's positions (stems at `clock_x ∓ 0.22`, y equal to the gaps; bands `[-1, 1]` and `±1/sqrt(60)`), ticks, limits, colours and markers; `off_palette == set()`; everything is drawn.
- **`test_point_patterns_fit_the_sentences`.**

**Implementation formats:** position `:.2f`; masses `:.4f`; truth position `:g`; joint gaps `:.2f`; repeated-reading values `:.1f`.

**Extra step:** inspect light and dark PNGs.

**Focused command:** `uv run --frozen pytest -q tests/test_blob_figures.py tests/test_site_figure_style.py -k "point or private"`.

**Commit:** "Compare the blob with its best-fitting point mass".

### Task 7: Diagnostic core: case runner, strict loader, coverage summaries

Spec: the design's "The new diagnostic asset".

**Files:**
- `src/clocks/_uncertainty_diagnostic.py` (new).
- `tests/_uncertainty_fixtures.py` (new).
- `tests/test_uncertainty_diagnostic.py` (new).

**Interfaces:**
- **Consumes:**
  - from `clocks._scenarios`: `_nonnegative_seed`, `_validate_echolocation_truth(position, mass, build_head_lattice())`, `_simulate_echolocation_observations`, `build_echolocation_filter` and `_weighted_quantile`;
  - from `clocks._population_study`: `load_population_study`, `wilson_interval` and the strict helpers;
  - `RELIABILITY_RANGE_STRATUM_EDGES`.
- **Constants:** `COVERAGE_LEVEL = 0.95` and `DIAGNOSTIC_PATH = Path("assets") / "echolocation_population_uncertainty.json"`.
- **`cloud_diagnostics(particles, weights, mean, std, truth_position, truth_mass) -> dict[str, object]`.** It returns `mean, std, pos_std, mass_std, radial_95_lower, radial_95_upper, radial_95_covered, marginal_95_lower, marginal_95_upper, marginal_95_covered, covered_3sigma`. The weights go to `_weighted_quantile` unnormalized, and `pos_std = math.hypot(*std[:3])`.
- **`run_diagnostic_case(truth_position, truth_mass, observation_seed, inference_seed, controls: Mapping[str, object]) -> dict[str, object]`.** That is `cloud_diagnostics` plus `ess: float` and `distinct: int`.
- **Data types.**
  - `@dataclass(frozen=True) DiagnosticCase` holds every per-case schema field, with tuples for the lists.
  - `@dataclass(frozen=True) UncertaintyDiagnostic(header: Mapping[str, object], cases: tuple[DiagnosticCase, ...])`.
- **Loaders.** `load_uncertainty_diagnostic(data: bytes, manifest, release_bytes: bytes) -> UncertaintyDiagnostic` and `read_uncertainty_diagnostic(path: Path, manifest, release_path: Path) -> UncertaintyDiagnostic`. They take both statuses and raise `ValueError`.
- **`class BandCoverage(NamedTuple)`** has `lower, upper: float`, `n, radial_covered, mass_covered: int` and `radial_wilson, mass_wilson: tuple[float, float]`. Build it with `band_coverage(diagnostic) -> tuple[BandCoverage, ...]`.
- **`class MassSplit(NamedTuple)`** has `threshold: float` and `light_n, light_radial, light_mass, heavy_n, heavy_radial, heavy_mass: int`. Build it with `mass_split_coverage(diagnostic, manifest) -> MassSplit`; a case is light when `mass < sqrt(lo * hi)`.
- **`tests/_uncertainty_fixtures.py`:**
  - `diagnostic_document(status="diagnostic", cases=None, **overrides) -> dict` gives a schema-valid document. Means come from the release. `std` is synthetic. Bounds come from a per-case covered pattern, and the flags are computed from those bounds.
  - `synthetic_diagnostic(bands: Sequence[tuple[int, int, int]]) -> UncertaintyDiagnostic` builds `DiagnosticCase` objects directly from `(n, radial_covered, mass_covered)` per band, bypassing the loader, for unequal band sizes.
  - `encode(doc) -> bytes` is `json.dumps(indent=2, allow_nan=False) + "\n"`.

**Tests:**
- **`test_cloud_diagnostics_on_an_analytic_cloud`.** Particles `(x, y, z, M)`:

  ```
  P0 (1.0,  0.0, 0.0, 0.02)  w 0.01
  P1 (2.0,  1.0, 0.0, 0.04)  w 0.49
  P2 (3.0, -0.2, 0.0, 0.05)  w 0.49
  P3 (5.0,  0.0, 0.0, 0.09)  w 0.01
  ```

  Pass the weighted moments as `mean` and `std`:
  - `mean = (2.51, 0.392, 0.0, 0.0452)`;
  - `std = (0.574369219…, 0.596603721…, 0.0, 0.007138627…)`;
  - `pos_std = 0.82815216`.

  The expected values (measured with `_weighted_quantile`):
  - marginal lower `(2.0, -0.2, 0.0, 0.04)`, upper `(3.0, 1.0, 0.0, 0.05)`;
  - radial `[2.2360680, 3.0066593]`.

  The radial interval is neither the norm of the marginal corners (2.00998, 3.16228) nor the equal-weight result: equal weights give marginals `(1.0, -0.2, 0.0, 0.02)`/`(5.0, 1.0, 0.0, 0.09)` and radial `[1.0, 5.0]`.

  Three truths, expected `(radial, marginals, 3σ)`:

  | Truth | Expected | Equal-weight implementation gives |
  |---|---|---|
  | `(2.5, 0, 0, 0.045)` | `(True, [T,T,T,T], True)` | same |
  | `(1.5, 0, 0, 0.03)` | `(False, [F,T,T,F], True)`: a 3σ pass with a 95% miss | `(True, [T,T,T,T], True)`, so the test fails |
  | `(2.5, 0, 0.1, 0.045)` | `(True, [T,T,F,T], False)` | — |
  Assert every returned field against these numbers. Assert that `weights * 7` gives identical bounds and flags.
- **`test_cloud_diagnostics_coverage_is_inclusive`.** A truth equal to a bound counts as covered.
- **`test_run_diagnostic_case_validates_inputs`.** A negative seed, an interior truth and a non-positive mass each raise before `build_echolocation_filter` is called (monkeypatched to fail if called).
- **`test_importing_the_module_loads_no_matplotlib`.** A subprocess `[sys.executable, "-c", "import sys, clocks._uncertainty_diagnostic; assert 'matplotlib' not in sys.modules"]` exits 0.
- **`test_loader_accepts_the_fixture`.** Both statuses: a reproduction is a sorted three-case subset whose non-zero `max_mean_diff_vs_release` equals the recomputed value.
- **`test_loader_refuses`.** Each case is one edit of `diagnostic_document()`, with its message:
  - a duplicate key, `NaN`, an extra or missing top-level or case key;
  - `case_index` as `True`, `mean[0]` as `int`;
  - `schema_version` 2, a wrong `study`, status `"release"`, a wrong `generating_revision` length;
  - `controls` changed;
  - for `"diagnostic"`: `max_mean_diff_vs_release = 5e-324`, 383 cases, or out-of-order cases;
  - for `"reproduction"`: a mismatched `max_mean_diff_vs_release`, or an empty or unsorted subset;
  - `mean[3] <= 0`, a negative `std`;
  - `pos_std = hypot(*std[:3]) * (1 + 1e-9)`, outside the `isclose` tolerance;
  - `mass_std != std[3]`;
  - `radial_95_lower > upper`; any covered flag flipped (radial, each marginal, 3σ);
  - `ess` of `0` or `6000.1`; `distinct` of `0`, `6001` or `True`.
- **`test_loader_refuses_provenance`.** Parametrize each case over both statuses:
  - `manifest_semantic_sha256` set to the raw manifest digest `3ea0247f…11e2`;
  - `release_sha256` differing from `sha256(release_bytes)`, or in uppercase;
  - environment values `/usr/bin/python3`, `3.12.1+alice`, `user@host`, `6.10-workstation.local`, `6.8.0-1017-alice`, `my-mac.local` (as `machine`), `darwin`, and a seventh key.
- **`test_band_coverage_and_mass_split_on_a_fixture`.** Use chosen misses, with counts and Wilson values checked against `wilson_interval`. The threshold is `0.04`, and light plus heavy makes 384.
- **`@pytest.mark.slow test_a_release_case_reproduces_its_mean`.** `…-s00-c000` returns exactly the release mean. Skip, with a reason, unless on Darwin arm64 with D5's variables set.
- **`@pytest.mark.slow test_run_diagnostic_case_on_a_non_release_case`.** Truth `echo_mass_position(3.0)` and `ECHO_M_TRUE`, seeds 7 and 8, the manifest controls. The flags must agree with the bounds, `pos_std == hypot(std[:3])`, `0 < ess <= 6000` and `1 <= distinct <= 6000`.

**Implementation:** the schema exactly, plus D4. The loader computes `release_sha256` from `release_bytes`, takes the means through `load_population_study`, and recomputes every flag from the manifest truth.

**Extra step:** run `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 uv run --frozen pytest -q -m slow tests/test_uncertainty_diagnostic.py`, and put its summary line in the commit body.

**Focused command:** `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py`.

**Commit:** "Add the uncertainty diagnostic's case runner and strict loader".

### Task 8: Coverage figure and the three coverage sentences

Spec: the design's "Section 3, item 3" and "Section 4 (`uncertainty_verdict_sentence`)".

**Files:**
- `src/clocks/_uncertainty_diagnostic.py`, `tests/test_uncertainty_diagnostic.py`.
- `tests/test_site_figure_style.py`: add the module to `LIBRARY_DRAWING_MODULES`. The private-figure entries wait for Task 11.
- `scripts/check_site_figures.py`: add `_COVERAGE_SUMMARY`, `_COVERAGE_SPLIT` and `_UNCERTAINTY_VERDICT`, not yet in `EXPECTED_PROSE`.

**Interfaces:**
- `coverage_figure(diagnostic, colors) -> Figure`, importing matplotlib inside the function.
- `coverage_summary_sentence(diagnostic) -> str`.
- `coverage_mass_split_sentence(diagnostic, manifest) -> str`.
- `uncertainty_verdict_sentence(study: Mapping[str, Any], diagnostic) -> str`, following D11.

**Tests:** these use `design_counts = synthetic_diagnostic([(64, 61, 61), (64, 61, 60), (64, 52, 49), (64, 53, 53), (64, 50, 50), (64, 64, 64)])`.
- **`test_coverage_summary_sentence_on_design_counts`.** It equals the design's sentence 1.
- **`test_coverage_summary_sentence_guards`.** Each of these raises:
  - Band 5 at 63/64 radial, or at 63/64 mass;
  - Band 1 at 57/64;
  - Band 3 at 58/64;
  - unequal sizes;
  - five bands.

  The design's `< min(Bands 0-1)` guard has no separate case: given Bands 0-1 ≥ 0.90 and Bands 2-4 < 0.90, no counterexample exists.
- **`test_coverage_mass_split_sentence`.** On `diagnostic_document()` with chosen misses, the expected counts are computed independently in the test, and the text has the design's sentence-2 form. Refusals: light rate ≥ heavy rate; an empty group; a non-log-uniform manifest (D8).
- **`test_uncertainty_verdict_sentence`.** On the committed range study and `design_counts`, it equals the design quote.
- **`test_uncertainty_verdict_sentence_guards`.** One case per guard:
  - the far `med_pos_std` not above the closest;
  - a non-positive trend;
  - each of the four far correlations made non-negative;
  - overall radial coverage ≥ 0.95, using `synthetic_diagnostic([(200, 200, 190), (200, 200, 190), (10, 8, 8), (10, 8, 8), (10, 8, 8), (200, 200, 190)])`, whose radial coverage is 0.990 and mass 0.943;
  - overall mass coverage ≥ 0.95, using the same with radial and mass swapped;
  - a Band 2-4 rate ≥ 0.90.

  With equal 64-case bands, Bands 2-4 below 0.90 force overall coverage below 0.95, so the two overall guards need these unequal bands.
- **`test_uncertainty_verdict_sentence_takes_unequal_bands`.** The positive control: `synthetic_diagnostic([(100, 93, 93), (100, 93, 93), (10, 8, 8), (10, 8, 8), (10, 8, 8), (100, 100, 100)])` gives both overall rates 310/330 = 0.939, and the sentence is returned.
- **`test_coverage_figure_artists`.** In both themes, the axes, ylabel `"cases inside 95% interval"`, `nominal-95` line, per-band markers (`mid / 1.04` radial, `mid * 1.04` mass, y = covered/n), Wilson bars and legend follow the design; `off_palette == set()`; everything is drawn.
- **`test_coverage_figure_keeps_matplotlib_lazy`.** Repeat the subprocess check.
- **`test_new_page_8_patterns_fit_the_sentences`.**

**Implementation:** every "95%" is formatted from `COVERAGE_LEVEL`. Rates are `{100*x:.0f}%` and the threshold is `:g`. Band phrases follow D9.

**Focused command:** `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py tests/test_site_figure_style.py -k "coverage or uncertainty or library"`.

**Commit:** "Draw and state the population's 95% coverage".

### Task 9: The `record`/`reproduce` runner

Spec: the design's recording order, steps 2 and 5, and "New files". Model the tests on `tests/test_run_echolocation_population.py`: in-process `main(argv)` on a temporary git repository, with process starts and dispatch blocked by autouse fixtures. See also its tracking-isolation tests, around lines 520-529 and 785-806.

**Files:** `scripts/run_echolocation_uncertainty_diagnostic.py` (new), `tests/test_run_echolocation_uncertainty_diagnostic.py` (new).

**Interfaces:**
- `main(argv: Sequence[str] | None = None) -> int` and `class Refusal(Exception)`.
- Module-level `_run_jobs(jobs: list[dict], workers: int) -> list[dict]` (a spawn pool) and `_work(job: dict) -> dict`.
- Subcommands: `record --revision <40hex> [--workers N]` and `reproduce --output PATH [--cases id,id] [--workers N]`.
- Refusals go to stderr, prefixed `run_echolocation_uncertainty_diagnostic: error:`, and exit 1.

**Tests:**
- **`test_thread_variables_are_required`.** Parametrize over both subcommands and each of the four variables, unset and `"2"`.
- **`test_record_preconditions_before_dispatch`.** A dirty tree, `--revision != HEAD`, an existing target: each is refused before `_run_jobs`.
- **`test_tracking_is_required`.** An ignored, untracked release (`git rm --cached` plus `.gitignore`), so the tree is clean; likewise the manifest; and for `reproduce`, the diagnostic. Each refusal names the file.
- **`test_record_rechecks_after_workers`.** Use three stubs for `_run_jobs`, each returning valid records:
  - one that creates the target;
  - one that dirties the tree;
  - one that runs `git commit --allow-empty -m moved`, which keeps the tree clean and the target absent.

  Each exits 1 with nothing published. The third's message names HEAD.
- **`test_record_refuses_a_nonzero_mean_difference`.** A stub returns `math.nextafter(release_mean[0], math.inf)` for one case. The test asserts the value differs from the release's first, then expects exit 1 with nothing published.
- **`test_record_publishes_a_loadable_diagnostic`.** The output loads with `status "diagnostic"` and `generating_revision == HEAD`, and `encode(json.loads(out)) == out`.
- **`test_publication_never_replaces`.**
- **`test_reproduce_refuses_output_inside_assets`** and an existing output path.
- **`test_reproduce_refuses_a_dirty_tree_naming_the_path`.**
- **`test_reproduce_refuses_unknown_or_duplicate_cases`**, **`test_reproduce_defaults_to_the_six_diagnostic_cases`** and **`test_reproduce_runs_targeted_cases_in_case_order`.**
- **`test_reproduce_prints_diffs_and_exits_zero`.**
  - The output starts with D6's three header lines, then shows per-case diffs on `mean`, `std`, the bounds, the flags, `ess` and `distinct`, and ends with D6's summary line.
  - It exits 0 with a non-zero diff, and the written output loads as `"reproduction"` with `generating_revision == HEAD`.
- **`test_environment_passes_d4`.**

**Focused command:** `uv run --frozen pytest -q tests/test_run_echolocation_uncertainty_diagnostic.py`.

**Commit:** "Add the uncertainty diagnostic's record and reproduce commands".

### Task 10: Rerun record and the step-3 comparison

Spec: the design's step 3; D1.

**Files:**
- `docs/audits/2026-12-23-uncertainty-rerun/rerun.py` and `rerun_population.json`. Before dispatch, the orchestrator places both source files, untracked, in that directory.
- `scripts/compare_uncertainty_rerun.py` (new), `tests/test_compare_uncertainty_rerun.py` (new).

**Interfaces:**
- `RERUN_SHA256 = "a90d4723…71fc"`, the full D1 value.
- `class RerunComparison(NamedTuple)`, with fields `n_cases: int, max_mean_diff: float, max_bound_diff: float, flag_disagreements: tuple[str, ...], missing: tuple[str, ...], extra: tuple[str, ...]`.
- `compare_rerun(diagnostic: UncertaintyDiagnostic, rerun: Sequence[Mapping[str, Any]]) -> RerunComparison`.
- `main(argv) -> int` takes positional `DIAGNOSTIC` and `RERUN` and `--revision <40hex>`.
  - It loads the diagnostic strictly against the committed manifest and release.
  - It prints both SHA-256s, the diagnostic's `status` and `generating_revision`, every comparison field and a verdict line.
  - It exits 0 only when every one of these holds:
    - the rerun digest equals `RERUN_SHA256`;
    - the status is `"diagnostic"`;
    - `generating_revision == --revision`;
    - `n_cases == 384` and `missing == extra == ()`;
    - `max_mean_diff == 0.0`;
    - `max_bound_diff <= 1e-12`;
    - there are no flag disagreements.
- **Field mapping**, matched by `case_id`. A disagreement is reported as `"<case_id>:<flag>"`, over six flags.

  | Diagnostic | Rerun |
  |---|---|
  | `mean` | `mean` |
  | `radial_95_lower`, `radial_95_upper` | `r_q[0]`, `r_q[4]` |
  | `marginal_95_lower`, `marginal_95_upper` | `marg95_lo`, `marg95_hi` |
  | `radial_95_covered` | `r_cov95` |
  | `marginal_95_covered[0..3]` | `marg95[0..3]` |
  | `covered_3sigma` | `covered_3sigma` |

**Steps and tests:**
- **Copy the record.** Copy the JSON byte for byte and the script verbatim except for D1's two arguments, adding a header docstring that states D1's independence wording, the baseline `0c9cc79` and the output digest.
  - Check `rg -n '/Users/|/private/|/home/' docs/audits/2026-12-23-uncertainty-rerun` finds nothing.
  - Check `rg -n '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'` on the same directory finds nothing. The script's four `@` matrix products are not emails.
- **`test_committed_rerun_is_the_verifiers`.** The digest equals `RERUN_SHA256`, and its 384 unique ids equal the manifest's.
- **`test_compare_rerun_agrees_with_a_matching_rerun`.** Build the rerun from `diagnostic_document()`.
- **`test_compare_rerun_reports`.** Parametrize:
  - mean `math.nextafter(v, math.inf)`: assert the value changed, then expect `max_mean_diff > 0`;
  - each of the six flags flipped once;
  - a missing case and an extra case.
- **`test_compare_rerun_bound_tolerance`.** Give case 0 `radial_95_lower = 0.0` (still schema-valid). Rerun `r_q[0] = 1e-12` passes, with `max_bound_diff == 1e-12` exactly; `math.nextafter(1e-12, math.inf)` fails.
- **`test_compare_main_exit_status`.** Isolated from the committed rerun: write a synthetic rerun built from `diagnostic_document()` to `tmp_path`, and monkeypatch `RERUN_SHA256` to its digest; pass the fixture's `generating_revision` as `--revision`. The matching baseline exits 0. Then, one at a time, each of these exits 1: a mean `nextafter`; a bound off by `nextafter(1e-12, inf)` at the zero endpoint; each flag flipped; a missing case; an extra case. The `1e-12` bound difference exits 0. Serialize each variant to its own file and monkeypatch `RERUN_SHA256` to that file's digest before calling `main`; reusing the baseline digest would stop every variant at the digest check and never reach the numerical decision.
- **`test_compare_main_checks_identity`.** A wrong `--revision`, a reproduction-status file and an altered rerun byte (against the real `RERUN_SHA256`) each exit 1. `test_committed_rerun_is_the_verifiers` stays the only test of the real committed digest.

**Focused command:** `uv run --frozen pytest -q tests/test_compare_uncertainty_rerun.py`. `ruff check .` must not lint `docs/audits`.

**Commit:** "Record the verifier's 384-case rerun and the comparison against it".

---

## Phase B: operator steps (orchestrator only, on the development Mac)

Prefix every recording and reproduction command with `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1`. Every SHA quoted is the full 40 characters.

### O1: The final rebase onto `main` after PR #41

1. **Capture the fits before the rebase.** Wrap `clocks._blob_figures.least_squares` to keep each result. For the archive and the `+0.5` fixture, write these to `<scratch>/fits-before.json`, as `repr` floats:
   - `position`, `mass`, `point_gaps`, `twin_gaps` and both joint gaps;
   - `max |J^T r|` and `optimality`.
2. **Rebase.** Wait until `gh pr view 41 --json state` reads `MERGED`. Then run `git fetch origin && git rebase origin/main`, resolve any conflicts, and run `git push --force-with-lease`. No revision has been recorded yet. This is the last rebase.
3. **Capture again** to `<scratch>/fits-after.json`, and diff the two files; post both on PR #40. The expected shift is about `1e-12`.
   - All Task 5 and 6 tests pass unchanged, including the four sentences' exact text and the `+1.5` `match="weak-field"`.
   - **STOP and investigate** if `x` or `M` moves by more than `1e-9`, if the exception changes, or if either guard margin falls below 50×. The 50× margin is an investigation threshold, not a design requirement.
4. **Check the rest.** Run the gate and Task 7's slow tests. Inspect light and dark PNGs of `reach_figure`, `range_study_figure`, `paired_spread_figure` and `point_comparison_figure`.

### O2: The generating revision `<GEN_SHA>`

1. Push the branch. `<GEN_SHA>` is the full HEAD SHA.
2. Run `gh pr ready 40`. Then wait for the **`ready_for_review`-event, non-skipped** jobs of `ci.yml` and `site-check.yml` on `<GEN_SHA>` to conclude `success`. Check with `gh run list --commit <GEN_SHA> --json workflowName,event,conclusion,databaseId`, then `gh run view <id> --json jobs`.
3. Run `gh pr ready 40 --undo`.
4. Run a two-family review of `<GEN_SHA>` (Codex xhigh) covering the runner, the loader, the comparison script and the Task 7 analytic fixture. Post it on PR #40.
5. **HARD STOP** until the review approves recording.

### O3: Record (design step 2)

1. With the tree clean and `HEAD == <GEN_SHA>`, run `uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py record --revision <GEN_SHA> --workers 5`. It takes about 4-5 minutes; it may run in the background.
2. O4 starts only after this command has **exited 0** and the file exists.
3. Record `D = shasum -a 256 assets/echolocation_population_uncertainty.json`.

### O4: Independent comparison (design step 3)

1. Run `uv run --frozen python scripts/compare_uncertainty_rerun.py assets/echolocation_population_uncertainty.json docs/audits/2026-12-23-uncertainty-rerun/rerun_population.json --revision <GEN_SHA>`.
2. It must exit 0, and its printed diagnostic digest must equal `D`.
3. **STOP on any failure:** do not commit the asset.
4. Otherwise post the full output on PR #40.

### O5: Asset-only commit `<ASSET_SHA>` (design step 4)

1. Run the gate with the asset still untracked.
2. Run `git add assets/echolocation_population_uncertainty.json` and commit with the message "Record the population uncertainty diagnostic".
3. Check that `git show --stat HEAD` lists only that file, and that `git show HEAD:assets/echolocation_population_uncertainty.json | shasum -a 256` equals `D`.
4. Push.

### O6: Two reproductions (design step 5)

With the tree clean and `HEAD == <ASSET_SHA>`, run both into a `mktemp -d` directory outside the worktree:

```sh
uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp>/reproduce-default.json"
uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp>/reproduce-misses.json" --cases echolocation-population-v1-release-s00-c027,echolocation-population-v1-release-s03-c005
```

Post both stdouts on PR #40.

### O7: Reviewer acceptance (design step 6)

**HARD STOP.** Two families check the design's step-6 blocking list, and also the identities:
- `D` is the same in O3, O4, O5 and both O6 outputs' `diagnostic sha256` lines;
- the diagnostic's `generating_revision` is `<GEN_SHA>`;
- both O6 outputs show `HEAD: <ASSET_SHA>`;
- both O6 summaries read `max |numeric diff| = 0.0; flag disagreements = 0`, with `cases = 6` and `cases = 2`.

On any failure, nothing is pinned. Record the failure on the PR and return to the design's owner. On acceptance, dispatch Task 11 with the literal values of `D` and `<GEN_SHA>`.

---

## Phase C: pin and wire (implementer), then O8

### Task 11: The pin commit `<PIN_SHA>`

Spec: the design's step 7 (pins) and "Default CI verifies…".

**Files:**
- `tests/test_generated_assets.py`, `tests/test_uncertainty_diagnostic.py`.
- `tests/test_site_figure_style.py`: `"clocks._uncertainty_diagnostic"` in `PRIVATE_FIGURE_MODULES`; `coverage_figure` height 420; an input that reads the committed diagnostic.

**Interfaces:**
- `POPULATION_RELEASE_HASH = "3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b"`.
- `POPULATION_UNCERTAINTY_HASH = "<D from O7>"`. Check it against `shasum -a 256` of the file before writing it.
- `UNCERTAINTY_GENERATING_REVISION = "<GEN_SHA from O7>"`.
- A module-scoped fixture, `committed_diagnostic()`.

**Tests:**
- **`test_population_release_is_the_pinned_file`** and **`test_uncertainty_diagnostic_is_the_pinned_file`.**
- **`test_committed_diagnostic_matches_the_release`.**
  - `status "diagnostic"`, 384 cases, `max_mean_diff_vs_release == 0.0`;
  - `release_sha256 == POPULATION_RELEASE_HASH`;
  - `manifest_semantic_sha256 == manifest["semantic_sha256"]`;
  - `generating_revision == UNCERTAINTY_GENERATING_REVISION`. Compare strings: CI's checkout is shallow, so there is no ancestry test.
- **`test_committed_band_coverage`.** Radial `(61, 61, 52, 53, 50, 64)`; mass `(61, 60, 49, 53, 50, 64)`; 3σ `(63, 64, 60, 62, 62, 64)`, totalling 375; overall 341 and 337.
- **`test_committed_mass_split`.** Threshold `0.04`; light `182/149/146`; heavy `202/192/191`.
- **`test_committed_spot_check_cases`.** These follow the design's "Diagnostic spot-check cases" bullet.
- **`test_committed_coverage_sentences`.** Exact equality with the design quotes for `coverage_summary_sentence` and `coverage_mass_split_sentence`, and for `uncertainty_verdict_sentence` on the committed range study.

**Focused command:** `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py tests/test_generated_assets.py tests/test_site_figure_style.py -k "pinned or committed or private"`.

**Commit:** "Pin the population release and its uncertainty diagnostic".

### Task 12: Wire page 5

Spec: the design's "Reader-facing changes: Page 5".

**Files:**
- `site/story/point-or-blob.qmd`.
- `tests/test_site_figure_style.py`: `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `PAGE_SENTENCES`, `PROSE_NUMBERS`, the new cell pins.
- `scripts/check_site_figures.py`:
  - `EXPECTED_FIGURES`, page 5: `(540, 420, 540, 420, 420)`, with the new figure after the twin;
  - `EXPECTED_ALT`;
  - `EXPECTED_PROSE`: `(_TWIN_GAP, _POINT_IMPOSTOR, _POINT_READINGS, _RIDGE)`.
- `tests/test_generated_assets.py`: page-5 `DEPLOY_SOURCE_COUNTS` becomes `(1, 1, 2, 1)` and the totals `(4, 5, 3, 8)`.
- `tests/test_story_structure.py`, if it pins headings.

**Steps:**
1. **Opening:** use the design's replacement sentence.
2. **Spreading caption** (its single distinct entry): "A point mass vs Gaussian profiles of equal total mass (0.02) at two widths. Spreading the mass flattens and broadens the dip in tick rates." Add a `PROSE_NUMBERS` row `ProseNumber("A point mass vs Gaussian profiles", "0.02", BoundBy("test_spreading_caption_mass_is_the_cells"))`, and add that test: it reads `total_mass = <literal>` from the pinned `_PAGE_5_SPREADING` program and asserts that `f"({value:g})"` appears in the cell's caption.
3. **The new section,** after "…could pass for either.":
   1. a code-fold setup cell that imports the Task 5-6 names and binds `point_impostor = fit_point_impostor(replay)`;
   2. the plot cell;
   3. `` `{python} point_impostor_sentence(point_impostor)` ``;
   4. `` `{python} point_repeated_readings_sentence(point_impostor)` ``;
   5. the design's fixed note.

   The figure text, for both themes:
   - **`fig-cap`:** "Rate minus the true profile's rate at each clock, in units of one reading's noise standard deviation, for the Gaussian twin (open diamonds, dashed stems) and the fitted point mass (filled circles, solid stems). The two stems at each clock are drawn slightly to either side of it so they do not overlap. The wide band spans one reading's noise either side of zero; the narrow band spans the noise of the average of all the demo's readings. The triangle on the axis marks the blob's centre."
   - **`fig-alt`:** "Stem plot along the track with a tick at each clock. At each clock two stems rise or fall from a dashed zero line: a dashed stem ending in an open diamond for the twin, set just left of the clock, and a solid stem ending in a filled circle for the fitted point mass, set just right. A wide shaded band spans one reading's noise either side of zero and a narrow one the noise of the averaged readings. A triangle marks the blob's centre."

**Focused command:** `uv run --frozen pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_story_structure.py`.

**Commit:** "Show the point-mass impostor on Point or Blob?".

### Task 13: Wire page 8

Spec: the design's "Reader-facing changes: Page 8".

**Files:**
- `site/story/gravitational-echolocation.qmd`.
- `src/clocks/_echo_study.py`: delete `lost_sentence` and its tests.
- `scripts/check_site_figures.py`:
  - `EXPECTED_FIGURES`, page 8: `(540, 420, clip, 540, 540, 420)`;
  - `EXPECTED_ALT`;
  - `EXPECTED_PROSE`: `_BAND_PASSES, _DIRECTION, _DISTANCE, _SATURATION, _RANGE_SPREAD, _PAIRED_SPREAD, _COVERAGE_SUMMARY, _COVERAGE_SPLIT, _RANGE_MASS, _POPULATION_MASS, _REACH_VERDICT, _UNCERTAINTY_VERDICT`, then the coda's five;
  - delete `_LOST`.
- `tests/test_check_site_figures.py`, around lines 1826-1832 and 1863-1865: `lost_sentence` becomes `range_spread_sentence`, and `_LOST` becomes `_RANGE_SPREAD`.
- `scripts/check_site_links.py`:
  - `CONTRACT`: a page-8 link to `reproduce/reproducibility.html#sec-population-uncertainty`. The target arrives in Task 14; the PR stays a draft.
  - `FORBIDDEN_CURRENT_CLAIMS`: add `"sets each run's errors " + "against the spread"` and `"noise of one " + "observation"`.
- `tests/test_site_figure_style.py`:
  - `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `_page_8_sentences`, the setup and signal pins;
  - `test_page_8_patterns_fit_the_sentences`;
  - `PROSE_NUMBERS`;
  - `test_page_8_bound_numbers_are_body_prose`, split into body (`_body_paragraphs`) and caption/alt (`_option_entries`) tests;
  - the page-8 section tests in the design's checklist.
- `tests/test_generated_assets.py`: page-8 `DEPLOY_SOURCE_COUNTS` becomes `(4, 0, 0, 1)` and the totals `(6, 5, 3, 8)`.
- `.github/workflows/site-check.yml`: add `"assets/echolocation_population_uncertainty.json"` to `on.pull_request.paths`. Update `tests/test_site_check_workflow.py` to match.

**Steps:**
1. **Setup cell.** It also imports:
   - `saturation_sentence`;
   - `range_spread_sentence`, `paired_spread_sentence` and `paired_spread_figure`, dropping `lost_sentence`;
   - `read_uncertainty_diagnostic`, `coverage_figure`, `coverage_summary_sentence`, `coverage_mass_split_sentence` and `uncertainty_verdict_sentence`.

   It binds `diagnostic = read_uncertainty_diagnostic(Path("../../assets/echolocation_population_uncertainty.json"), manifest, Path("../../assets/echolocation_population_study.json"))`. `study` stays bound by the unchanged range cell.
2. **Section 1.**
   - Add `` `{python} saturation_sentence(population)` `` after the distance sentence, then the design's fixed note.
   - Reach caption, in both themes: after "Top: the angle between the estimated and true directions, in degrees", add ", on a logarithmic axis". Replace the "Bottom:" sentence with "Bottom: the signed error in the estimated distance, as a fraction of the true distance; positive means too far, and the dashed line marks zero."
   - Reach alt: after "direction error in degrees", add " on a logarithmic axis". Replace "by its distance error as a fraction of the true distance" with "by its signed distance error as a fraction of the true distance, with a dashed line at zero".
3. **Section 2 (the signal cell).**
   - The labels are `f"differential signal (M = {ECHO_M_TRUE:.3f})"` and `"one contrast’s noise s.d."`. Add `ECHO_M_TRUE` to the cell's `clocks._scenarios` import, and to the same import in the pinned `_PAGE_8_SIGNAL` program.
   - **`fig-cap`:** "The differential signal an exterior mass of 0.080 leaves on the head along the range study's off-axis direction, against range: the largest absolute component of the noise-free rates in the 26 orthonormal contrasts. The dashed line is one contrast's noise standard deviation, 0.001, a scale reference for one reading, and the shaded region lies below it. It is not a limit: averaging repeated observations can bring the noise below it."
   - **`fig-alt`:** "Line chart on a logarithmic vertical axis of the largest absolute component, in the 26 orthonormal contrasts, of the noise-free rates an exterior mass of 0.080 gives the head along the range study's off-axis direction, against range in circumradii. The curve, labeled differential signal with its mass, falls as the range grows. A dashed horizontal line, labeled with one contrast's noise standard deviation, marks 0.001, and the region below it is shaded."
   - Add six `PROSE_NUMBERS` rows, one per distinct-entry occurrence (`0.080`, `26`, `0.001` in each of the caption and the alt), bound to:
     - `lambda: f"{ECHO_M_TRUE:.3f}"`;
     - `lambda: str(len(build_head_lattice().positions) - 1)`;
     - `lambda: f"{ECHO_NOISE_STD:g}"`.
4. **Section 3.**
   - Replace the lead-in's final sentence with the design's sentence.
   - Range caption, in both themes: after "six ranges," add " on a logarithmic range axis in circumradii". Replace "bottom: mass error." with "bottom: mass error, both in model units.". Delete the final sentence, which begins "Errors are set against".
   - Range alt: "Two stacked panels sharing a logarithmic range axis in circumradii, … each in model units on a logarithmic scale." Make no other change.
   - After the range figure: `` `{python} range_spread_sentence(study)` ``.
   - Then the paired plot cell, `` `{python} paired_spread_sentence(study)` `` and the design's fixed note.
   - Paired **`fig-cap`:** "Each run's error against its own claimed spread, the posterior standard deviation, in model units. Left: position; right: mass. Top: every run of the range study on logarithmic axes, with nearer ranges as circles, the second-farthest range as squares and the farthest as diamonds; the dashed line marks error equal to spread, and the dotted box marks the region the lower panels enlarge. Bottom: on linear axes, only the squares and diamonds, the runs at the two farthest ranges; the nearer-range circles that fall inside the box are left out."
   - Paired **`fig-alt`:** "Four scatter panels in two rows, position on the left and mass on the right, each plotting a run's error against its claimed spread. The top panels show every run on logarithmic axes: circles for nearer ranges, squares for the second-farthest range and diamonds for the farthest, a dashed line where error equals spread, and a dotted box around the farthest runs. The bottom panels enlarge that box on linear axes and repeat only the squares and diamonds."
   - Then the design's coverage lead-in, the coverage plot cell, `` `{python} coverage_summary_sentence(diagnostic)` ``, `` `{python} coverage_mass_split_sentence(diagnostic, manifest)` `` and the design's fixed explanation.
   - Coverage **`fig-cap`:** "Share of the population study's cases in each range band whose central 95% interval from the final cloud covered the true value: circles for distance, diamonds for mass, set slightly left and right of each band's centre so they do not overlap. Each vertical bar is a pointwise 95% Wilson interval for that share, the sampling uncertainty of the band's rate, not the filter's own error bar. The dashed line marks the nominal 95%."
   - Coverage **`fig-alt`:** "Dot plot across six range bands on a logarithmic axis in head circumradii, with the vertical axis giving the share of cases inside the 95% interval. In each band a circle gives the share covering the true distance and a diamond the share covering the true mass, each with a vertical Wilson interval bar, set slightly apart. A dashed horizontal line marks the nominal 95%."
   - Add nine `PROSE_NUMBERS` rows for `95%`, each bound to `lambda: f"{COVERAGE_LEVEL:.0%}"`: four in the body (two in the lead-in, two in the explanation) and five in the distinct caption and alt entries (three in the caption, two in the alt).
5. **Verdict.** Add `` `{python} uncertainty_verdict_sentence(study, diagnostic)` `` after `reach_verdict_sentence`.

**Focused command:** `uv run --frozen pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_echo_study.py tests/test_site_check_workflow.py tests/test_site_prose_contract.py`. Also check that `rg -n "lost_sentence|noise of one observation|one fixed direction" site src scripts` finds nothing.

**Commit:** "Show signed far-range error, paired spreads and 95% coverage on page 8".

### Task 14: Reproducibility disclosure, claims, rendered fixture

Spec: the design's "Disclosure on `site/reproduce/reproducibility.qmd`".

**Files:**
- `site/reproduce/reproducibility.qmd`.
- `scripts/check_site_figures.py`: `_DEPLOY_ITEM`, `_REPLAY_FIGURES`, `EXPECTED_CLAIMS`.
- `tests/test_generated_assets.py`.
- `tests/test_check_site_claims.py`: the claim count assertion goes from 11 to 14, and the source-passage dictionary (around lines 99-119) gains `_UNCERTAINTY_DIAGNOSTIC` and the updated passages.
- `tests/test_check_site_copies.py`, `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html`.
- `tests/test_site_figure_style.py`.

**Steps:**

1. **Deploy bullet.** After "redrawn at deploy time:", the text becomes: "the six animations and the density, range-study, paired-spread, population-study, direction-and-distance and population-coverage figures from committed data files; the figures on One Clock Is Not Enough and The Search, the ridge figure on Point or Blob? and the label-switching figure on Two Hidden Masses from the committed replay archives; the figure on Where to Put the Clocks and the twin-profile and point-comparison figures on Point or Blob? from a committed replay archive and the library; and the rest by running the model again from source." Mirror it in `_deploy_item()` and `_DEPLOY_ITEM`.
2. **Replay data.** Between "…`src/clocks/_blob_figures.py`);" and "the ridge figure there…", insert: "the point-comparison figure there fits one point mass to the same true rates by least squares with an analytic Jacobian (`fit_point_impostor` in the same file), with no inference run: it lands at x = 1.4989 with M = 0.05099, against the blob's total mass of 0.05013, and its largest one-clock gap is 0.488 noise standard deviations at x = 6, against 0.522 for the fixed Gaussian;".
   - Mirror it in `_REPLAY_FIGURES` and `REPLAY_DATA_ENDING`. "twin" stays at 4 occurrences, 3 of them inside the paragraph.
   - Add `Claim("point-comparison", "sec-figures", "p", 2, inside=1)`.
   - Add `test_replay_data_point_numbers_are_the_fits`, recomputing each literal from `fit_point_impostor`. The formats are: position `.4f`, mass `.5f`, truth mass `.5f`, max `|point_gaps|` `.3f` at clock `:g`, and max `|twin_gaps|` `.3f`.
3. **Range study.** After "…promoted after inspection into a new gate.", append: "The paired-spread figure on the echolocation page draws the same records, each run's error against its own posterior standard deviation. The Spearman rank correlation between error and spread is +0.887 for position and +0.664 for mass across all 72 runs, −0.965 and −0.986 at 6.1 circumradii, and −0.545 and −0.965 at 8.0. For reference, a centred Gaussian error that matched its claimed spread would have a median error-to-standard-deviation ratio of 0.6745 in one dimension, and of 0.8881 for three independent coordinates of equal variance measured against their combined standard deviation." Add `test_range_study_correlations_are_the_records`, using `error_spread_correlations`, `norm.ppf(0.75)` and `sqrt(chi2.ppf(0.5, 3) / 3)`.
4. **New section.** At the end of `#sec-population-study`, before `## Locked Python dependencies`, add `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}` with four blocks:
   1. **`_UNCERTAINTY_DIAGNOSTIC`, pinned whole:** "The four-file population release above is unchanged, and it stored no spreads, intervals or clouds. The coverage figure and sentences on Gravitational Echolocation come from a separate post-release diagnostic, `assets/echolocation_population_uncertainty.json`, which reran the same 384 cases of the same manifest and recorded, for each case, the final cloud's standard deviations, its central 95% intervals for distance and for each coordinate and the mass, whether each interval covered the truth, and its effective sample size and number of distinct particles. On the recording machine its posterior means matched the release's exactly; that is a consistency check, not proof that the original clouds were identical. CI checks the file's SHA-256, its match to the release's means, its interval bounds and its coverage flags, without rerunning inference on Linux, where cross-platform drift is unmeasured."
   2. "In the farthest band, the correlations between estimated and true distance across its 64 cases are weak: +0.289 (Pearson) and +0.249 (Spearman)." Add `test_far_band_correlations_are_the_releases`. *(Note, 2026-12-30: the page's sentence now opens "From the release's posterior means, in the farthest band the correlations between estimated and true distance …"; the quote above is the plan's original text.)*
   3. "From a clean checkout with the diagnostic committed, run the command below, replacing `<path>` with a new output path outside the repository; add `--cases` with comma-separated case ids to rerun others." Then a `sh` block in the population block's form, with `scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<path>"`. Add a test that `--output` and `--cases` exist in the script's parser.
   4. "[Pull request #40](https://github.com/jbwhit/clocks/pull/40) records the recording run, the independent comparison and the reproductions."

   `EXPECTED_CLAIMS` adds `Claim(_UNCERTAINTY_DIAGNOSTIC, "sec-population-uncertainty", "p")` and `Claim("post-release diagnostic", "sec-population-uncertainty", "p", <count on the clean render>)`. Leave `#sec-population-study` and `POPULATION_DEPARTURES` untouched.

   In `tests/test_site_figure_style.py`, move the population subsection's end boundary to `"\n### Echolocation population uncertainty diagnostic"` at all five literal sites:
   - `_population_subsection`;
   - `_assert_population_order` (around lines 3544 and 3580);
   - the fenced-example test (around line 3543);
   - the mutation sites of `test_population_prose_digit_guard` (around line 3691) and `test_a_repeated_population_passage_is_reported` (around line 3768).
5. **Regenerate `tests/data/reproducibility-render.html`.** This needs Quarto 1.11.9, the CI-pinned version. If `quarto --version` is not `1.11.9`, stop and hand this step to the orchestrator.
   - Run `cd site && uv run --frozen quarto render reproduce/reproducibility.qmd`.
   - Cut the fixture from `site/_output/reproduce/reproducibility.html` by the rule in `tests/_rendered_claims.py`'s docstring: whole unchanged lines; the head styles and links; the TOC, with its new entry; and `<main>` minus the claimless sections and cells, keeping the new section's claim paragraphs.
   - Update `COMPILED` if the hashes changed. Mirror the new claims in `tests/_rendered_claims.py`.
   - Never commit `site/_output`.

**Focused command:** `uv run --frozen pytest -q tests/test_check_site_claims.py tests/test_check_site_copies.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_site_figure_style.py`.

**Commit:** "Disclose the uncertainty diagnostic and the point comparison on Reproducibility".

### O8: Final render, budget, review and merge (orchestrator)

1. **Render and check.** With Quarto 1.11.9, the CI-pinned version, first on `PATH`, run `cd site && uv run --frozen quarto render`, then the three `scripts/check_site_*.py` checks. All must pass.
2. **Inspect.** Look at pages 5 and 8 in light and dark, at full and mobile widths: the 2 × 2 paired figure (design Open Question 1), the coverage figure and the point comparison.
3. **Build budget.** Time in a scratch script, with `time.perf_counter`, the incremental build-time work:
   - `fit_point_impostor` and two `point_comparison_figure` renders;
   - two `paired_spread_figure` renders and the paired sentence;
   - `read_uncertainty_diagnostic`, two `coverage_figure` renders and the three coverage sentences;
   - `saturation_sentence`.

   Each render includes `savefig` to PNG. The total must be under 2.0 s, the design's budget. Post the timings on the PR.
4. **Frozen paths.**
   - `git diff --exit-code 0c9cc79 -- <FROZEN4>` must exit 0.
   - `git diff --name-only <GEN_SHA>..HEAD -- src/clocks uv.lock pyproject.toml` may list only `_reach_figure.py`, `_echo_study.py`, `_blob_figures.py` and `_uncertainty_diagnostic.py`, and that last one may change only figure and sentence functions.
   - `git diff <GEN_SHA>..HEAD -- scripts/run_echolocation_uncertainty_diagnostic.py` must be empty.
   - Any other path changed by a merge from `main` (`_scenarios.py`, inference internals, `uv.lock`) is a **STOP**: the reviewers decide whether O3-O7 must be redone.
5. **CI.** Push, run `gh pr ready 40`, and wait for the non-skipped `ready_for_review` jobs of `ci.yml` and `site-check.yml` to conclude `success` on the full head SHA.
6. **Merge.** Run the final two-family review and post the trail. **HARD STOP** until it returns "READY TO MERGE". Then run `gh pr merge 40 --merge` and confirm CI on the merge commit.
