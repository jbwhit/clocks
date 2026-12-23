# Honesty on uncertainty and impostors (pages 5 and 8): implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revision 1 (2026-12-23), written from the approved design (revision 4 with round-4 minor fixes; review record on PR #40).

**Goal:** Make pages 8 and 5 tell the uncertainty and impostor truths the design specifies. Every run-dependent number comes from a tested function. A new post-release diagnostic asset is recorded, verified, reproduced and pinned.

**Architecture:** The work runs in three phases.

- **Phase A (Tasks 1-10, implementer):** library code, the runner, the comparison tooling and their tests. The pages keep calling the functions they call today. Only the sentence patterns that a changed sentence forces are updated here.
- **Phase B (O1-O7, operator):** the orchestrator rebases onto `main` after PR #41, then fixes the generating revision. It records, compares, commits the asset alone and reproduces it. Reviewers must accept before anything is pinned.
- **Phase C (Tasks 11-14, implementer, then O8):** the pin commit, then the wiring of page 5, page 8 and Reproducibility. The rendered fixture is regenerated once, and the final render, review and merge close the work.

**Tech Stack:** Python 3.12 through `uv`, numpy, scipy (`optimize.least_squares`, `stats.spearmanr`/`pearsonr`), matplotlib, pytest, Quarto 1.11.9 (the CI-pinned version).

**Spec:** `docs/plans/2026-12-23-uncertainty-pages-design.md` ("the design"). Read it in full before any task; section names below cite it. Where this plan and the design differ, the design wins, except for the plan decisions listed below, which cover points where the design is silent.

## Global Constraints

- **Frozen files.** Never modify these four files:
  - `assets/echolocation_population_manifest.json`
  - `assets/echolocation_population_study.json`
  - `scripts/run_echolocation_population.py`
  - `src/clocks/_population_study.py`

  Every task's verification includes `git diff --exit-code 0c9cc79 -- <those four paths>`, which must print nothing and exit 0. You may import from them, including their private helpers (`_decode`, `_fields`, `_strict_int`, `_strict_bool`, `_strict_float`, `_expect_same`).
- **Story pages compute their numbers.** Every run-dependent number on a story page comes from a tested sentence function. Fixed literals on pages 5 and 8 each get a `PROSE_NUMBERS` row (`tests/test_site_figure_style.py`).
- **No provenance vocabulary on story pages.** None of the phrases in `PROVENANCE_VOCABULARY` (`tests/test_generated_assets.py:205`) may appear. Story pages and current-facing `.md`/`.qmd` files must not contain the phrase banned by `test_only_historical_records_still_say_exactly_once`.
- **Sentence typography.** Computed sentences use the typographic apostrophe (’). Signed percentages use `+` and U+2212 `−`, and zero prints as `0%` with no sign. Ranges in signed percentages use the word "to"; unsigned ones keep the en dash.
- **No public API changes.** `clocks/__init__.py` and `clocks.viz.__all__` stay unchanged, and the new figures are private-module builders. The repo is public: commit no absolute local paths, usernames, hostnames or emails.
- **Python runs only through `uv`** (`uv run --frozen …`); never bare `python`, never `pip`.
- **Gate.** Every task ends green on the full gate. Run each command in its own tool call and read its output before committing:
  1. `uv run --frozen ruff format --check .`
  2. `uv run --frozen ruff check .`
  3. `uv run --frozen pytest -q > <scratch>/pytest.log 2>&1; echo "gate exit $?" >> <scratch>/pytest.log`

  Run the pytest command in the foreground with `timeout: 600000`. It takes about 5.5 minutes, and the default run excludes `slow`. If it needs longer, wait in a bounded foreground loop: `until ! pgrep -f '[p]ytest -q' >/dev/null; do sleep 10; done; tail -20 <scratch>/pytest.log`, and call it again. Never end your turn on a background job. The bracket in the pattern is load-bearing: the harness runs each Bash call as `zsh -c "<command>"`, so an unbracketed `pgrep -f 'pytest -q'` matches the loop's own shell and never exits. The run counts as green only when the log holds both a pytest summary line ending in "passed" (with no failed or error count) and `gate exit 0`.
- **Commits.**
  - Begin every git step with `cd` into the worktree. Never run `git stash`.
  - Write the message with a quoted heredoc (`git commit -F - <<'MSG'`).
  - End the message with a `Co-Authored-By:` trailer that names the model that wrote the commit.
  - Commit only the task's files.
- **After the generating revision (O2),** do not change the inference path:
  - in `src/clocks/_uncertainty_diagnostic.py`: `cloud_diagnostics`, `run_diagnostic_case`, the loaders and their helpers;
  - `scripts/run_echolocation_uncertainty_diagnostic.py`.

  O8 checks this with `git diff <GEN_SHA>..HEAD`. Figure and sentence functions may still change.

## Plan decisions (the design is silent)

- **D1: the rerun.** The verifier's rerun script and its 384-case output are committed as an audit record under `docs/audits/2026-12-23-uncertainty-rerun/`.
  - The `docs/audits` tree is excluded from ruff and is a historical prefix.
  - The script is kept verbatim except that its two absolute path constants become command-line arguments.
  - The output is committed byte for byte. A test pins its SHA-256: `a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc`.
  - A tested `scripts/compare_uncertainty_rerun.py DIAGNOSTIC RERUN` performs step 3 (Task 10).
- **D2: rebase onto PR #41.** PR #41 rewrites `clock_rates_density_gaussian` and re-records `demo_density.npz`.
  - Rebase onto `main` once #41 has merged, at a task boundary and before O2 (operator step O1). If #41 is still open when Task 10 is done, stop and wait.
  - After O2, never rebase. Merge `main` in if it is needed.
  - O1 lists the page-5 values to recheck.
- **D3: the fixture.** `tests/data/reproducibility-render.html` is regenerated once, in Task 14, from a Quarto 1.11.9 render.
- **D4: environment strings.** Each `environment` value must match its own pattern:
  - `python`, `numpy`, `scipy`: `\d+\.\d+(?:\.\d+)?[A-Za-z0-9.+-]*`
  - `os`: one of `Darwin`, `Linux`, `Windows`
  - `os_release`: `\d[0-9A-Za-z._+-]{0,63}`
  - `machine`: one of `arm64`, `x86_64`, `aarch64`, `AMD64`

  The patterns refuse paths (`/`, `\`), emails (`@`), spaces and hostnames such as `my-mac.local`.
- **D5: thread variables.** `record` and `reproduce` refuse to start unless `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` are all exactly `"1"`.
- **D6: `reproduce` exit status.** `reproduce` exits 0 once its output is published, whatever the diffs. Judging the diffs is the step-6 reviewer's job. Its last stdout line reads `summary: max |numeric diff| = <float!r>; flag disagreements = <int>`.
- **D7: duplicated helpers.** The new runner copies the git, output and publication helpers of the frozen population runner (`_git`, `_require_clean_tree`, `_head`, `_require_tracked`, `_free_output`, `publish_no_replace`, `_fsync_directory`, `_revision`, `_workers`). It does not import them, because a script cannot be imported cleanly and the frozen file cannot change.
- **D8: the split and verdict sentences.**
  - `coverage_mass_split_sentence` refuses a manifest whose mass distribution is not `"log_uniform"`: the sentence calls `sqrt(lo * hi)` the median.
  - `coverage_summary_sentence` refuses fewer or more than six bands, since its wording names "two closest", "middle three" and "farthest".
  - `reach_verdict_sentence` without the open-question clause ends `…(62%; 95% Wilson interval 50% to 73%).`, so the parenthesis closes the clause.
- **D9: ranges in the summary.** Within `coverage_summary_sentence`, a band range pools the radial and mass rates of those bands. Rounded min and max that are equal print once ("95%").
- **D10: page order and copy.**
  - On page 8, the paired figure follows `range_spread_sentence`, then `paired_spread_sentence`, then its fixed note. The coverage lead-in follows. The mass-check paragraph keeps its opening "Two facts bear on the mass check." and its closing sentence.
  - On page 5, the new section is `## Could a point mass pass for this blob?`.
  - Captions and alt texts are fixed in Tasks 12-14.
- **D11: the verdict sentence's imports.** `uncertainty_verdict_sentence` imports its `_echo_study` helpers inside the function body, because `_echo_study` imports matplotlib at module level and spawn workers must never load it.
- **D12: commits after the asset.** The design's single "hash-pin & page-wiring commit" becomes Task 11, the pin commit (`<PIN_SHA>`), followed by Tasks 12-14. All of them land before the final review.

## Review Focus

These are the five conditions the design implies but no design test names, most likely first. Each one's test is in the task given.

1. **A hyphen-minus in a signed sentence.** A sentence printing `-2%` instead of `−2%` would render, so the pattern must refuse it. Test: `test_distance_pattern_refuses_a_hyphen_minus` (Task 1).
2. **A tie in the paired extremes.** Two runs at the second-farthest range could tie for the largest error. The sentence must refuse rather than pick one. Test: `test_paired_spread_sentence_refuses_a_tied_extreme` (Task 3).
3. **A non-positive angle on the log axis.** An estimate parallel to the truth gives an angle of exactly 0. `reach_figure` must raise, naming the case. Test: `test_reach_figure_refuses_a_zero_angle` (Task 1).
4. **A re-encoded asset.** A formatter or editor could rewrite the JSON: trailing whitespace, a different indent. The parse still succeeds, so the SHA-256 pin must fail. Test: `test_uncertainty_diagnostic_is_the_pinned_file` (Task 11), plus the encoder round trip in Task 9.
5. **A reproduction output inside the worktree but outside `assets/`.** The CLI accepts it, but the second clean-tree check then refuses. The refusal must name the untracked path. Test: `test_reproduce_refuses_a_dirty_tree_naming_the_path` (Task 9). O6 uses a temporary directory outside the worktree.

---

## File map

| File | Responsibility | Tasks |
|---|---|---|
| `src/clocks/_reach_figure.py` | signed errors, reach figure, page-8 population sentences | 1, 2 |
| `src/clocks/_echo_study.py` | range figure, spread sentences, correlation helpers, paired figure; `lost_sentence` retired | 3, 4, 13 |
| `src/clocks/_blob_figures.py` | point-mass fit, figure, sentences | 5, 6 |
| `src/clocks/_uncertainty_diagnostic.py` (new) | runner core, strict loader, coverage summaries, figure, sentences | 7, 8 |
| `scripts/run_echolocation_uncertainty_diagnostic.py` (new) | `record` / `reproduce` CLI | 9 |
| `scripts/compare_uncertainty_rerun.py` (new) | step-3 independent comparison | 10 |
| `docs/audits/2026-12-23-uncertainty-rerun/{rerun.py,rerun_population.json}` (new) | the verifier's rerun, as a record | 10 |
| `assets/echolocation_population_uncertainty.json` (new) | the diagnostic | O3-O5 |
| `tests/test_reach_figure.py`, `tests/test_echo_study.py`, `tests/test_blob_figures.py` | unit tests | 1-6 |
| `tests/test_uncertainty_diagnostic.py`, `tests/_uncertainty_fixtures.py` (new) | unit tests and the synthetic diagnostic | 7, 8, 11 |
| `tests/test_run_echolocation_uncertainty_diagnostic.py`, `tests/test_compare_uncertainty_rerun.py` (new) | CLI tests | 9, 10 |
| `scripts/check_site_figures.py`, `tests/test_site_figure_style.py` | prose patterns (1-3, 6, 8); figure registration (4, 6, 8, 11); page pins and the subsection boundary (12-14) | 1-4, 6, 8, 11-14 |
| `tests/test_generated_assets.py` | hash pins (11); deploy counts (12, 13); Reproducibility text (14) | 11-14 |
| `site/story/point-or-blob.qmd` | page 5 | 12 |
| `site/story/gravitational-echolocation.qmd`, `scripts/check_site_links.py`, `.github/workflows/site-check.yml`, `tests/test_site_check_workflow.py` | page 8 | 13 |
| `site/reproduce/reproducibility.qmd`, `tests/test_check_site_figures.py`, `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py`, `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html` | disclosure and claims | 14 |

---

## Phase A: code and tests (implementer)

### Task 1: Signed distance error, reach figure, and the saturation sentence

Spec: the design's "Section 1: How far does the sense reach?" and the "Measured facts" Bands 4-5 bullets.

**Files:**
- Modify `src/clocks/_reach_figure.py`, `scripts/check_site_figures.py` (`_DISTANCE`; a new `_SATURATION`, not yet in `EXPECTED_PROSE`) and `tests/test_reach_figure.py`.
- Modify the pattern tests in `tests/test_site_figure_style.py`.

**Interfaces:**
- Consumes `stratum_summary`, `PopulationStudy` and `ECHO_R_HEAD`. Their signatures are unchanged.
- Produces:
  - `angle_and_distance_error(truth, estimate) -> tuple[NDArray, NDArray]`. The second array is now **signed**: `(||est|| - ||true||) / ||true||`.
  - `CaseErrors` and `BandErrors.distance`, now signed.
  - `reach_figure(study, colors) -> Figure`.
  - `distance_sentence(study) -> str`.
  - `saturation_sentence(study) -> str`.
  - Private `_signed_percent(fraction: float) -> str`, which rounds `100 * fraction` to an integer first and signs that integer: `0.0053 -> "+1"`, `-0.0121 -> "−1"`, `-0.004 -> "0"`. The caller appends `%`.

**Steps:**

- [ ] **Step 1: Write the failing tests** in `tests/test_reach_figure.py`.
  - `test_distance_error_is_signed`: truth `[[1,0,0]]`, estimate `[[0.5,0,0]]` gives distance `-0.5`; estimate `[[2,0,0]]` gives `+1.0`.
  - `test_distance_sentence`: replace the existing test. Assert equality on the release:

    ```python
    assert distance_sentence(release) == (
        "Median signed distance error, as a share of the true distance (positive "
        "means too far), nearest band first, with the middle half in brackets: "
        "+1% (−1 to +3%); +2% (−2 to +6%); +16% (+3 to +50%); +23% (+11 to +64%); "
        "+44% (+27 to +64%); +28% (+16 to +39%)."
    )
    ```

  - `test_direction_sentence_pins_every_band`: equality with the unchanged function's text: `"… brackets: 0.5° (0.4–0.9°); 0.9° (0.5–1.6°); 1.5° (0.9–2.5°); 2.3° (1.5–3.8°); 4.3° (2.5–6.7°); 6.7° (4.7–11.7°)."` Together with the previous test, this pins all six bands' IQRs (design disposition #12).
  - `test_signed_percent` (parametrized): `0.0053 -> "+1"`, `-0.0172 -> "−2"`, `-0.004 -> "0"`, `0.004 -> "0"`, `0.4388 -> "+44"`.
  - `test_saturation_sentence`: equality with the design text: "A smaller percentage error in the farthest band need not mean better range sensing. In the two farthest bands, the filter placed the mass too far out in 126 of 128 cases. Its median estimates were 8.12 and 8.95 head circumradii. Guessing a fixed 8.95 head circumradii for every case in both bands would still cut the median error from +57% to +26%. The median true distance in the farthest band is closer to that guess."
  - `test_saturation_sentence_guards` (parametrized, one case per guard in the design list): each case edits the release's means, or builds a synthetic study with a helper `_synthetic_population(radii: dict[int, list[tuple[float, float]]]) -> PopulationStudy` giving `(true_r, est_r)` per band. Each case violates exactly the targeted guard. Assert `pytest.raises(ValueError, match=<that guard's distinct message fragment>)`. Include:
    - `high_far_correlation`: Band 5 `est_r = 1.28 * true_r` exactly, so both correlations are 1.0.
    - `degenerate_far_truth`: every Band 5 `true_r` equal.
    - `nan_far_correlation`.
  - `test_saturation_sentence_takes_a_constant_far_estimate_as_uncorrelated`: every Band 5 estimate set to radius 8.9481 along its own true direction. The sentence is returned, not raised, and still names "8.95".
  - `test_reach_figure_refuses_a_zero_angle`: one case's mean is set parallel to its truth, so `ValueError` names that `case_id` (Review Focus 3).
  - `test_reach_figure_axes`:
    - the top axis is `yscale == "log"` with ylim `(lo / 1.4, hi * 1.4)` of the plotted angles;
    - the bottom is linear, with one `Line2D` with `gid="zero-distance"` at y = 0 in `colors.threshold`, dashed;
    - the ylabel is `"signed distance error (fraction of true)"`;
    - the ylim is `(lo - 0.06 * span, hi + 0.08 * span)` with `lo = min(0, min)`, `hi = max(0, max)` and `span = (hi - lo) or 1.0`;
    - every scatter point lies inside the limits (the negative minimum −19.9% included).
  - Audit the existing figure fixtures for zero angles (the design's "Zero-angle fixtures" risk). Fix any fixture that now trips the guard; never weaken the guard.
- [ ] **Step 2:** Run `uv run --frozen pytest -q tests/test_reach_figure.py`. Expect failures (signed values, missing `saturation_sentence`).
- [ ] **Step 3: Implement.** Follow the design's Section 1 for limits, labels and guards. For the correlations use `scipy.stats.pearsonr` and `spearmanr`:
  - zero-variance `est_r_b5` counts as `0.0`;
  - zero-variance `true_r_b5` or any NaN raises.

  `r` is `norm / ECHO_R_HEAD`. `r_far` is the unrounded `np.median` of Band 5 `est_r`.
- [ ] **Step 4: Update the `_DISTANCE` pattern** in `scripts/check_site_figures.py` to the new sentence:
  - one clause is `[+−]?\d+% \([+−]?\d+ to [+−]?\d+%\)`;
  - a bare `0` takes no sign;
  - there are six clauses.

  In `tests/test_site_figure_style.py`, add `test_distance_pattern_refuses_a_hyphen_minus`: replacing the first `−` with `-` in the real sentence must not `fullmatch` (Review Focus 1). Add `_SATURATION` and `test_saturation_pattern_fits_the_sentence`. `test_page_8_patterns_fit_the_sentences` must pass unchanged.
- [ ] **Step 5: Verify.**
  - Run `uv run --frozen pytest -q tests/test_reach_figure.py tests/test_site_figure_style.py -k "distance or reach or page_8"`. Expect it to pass.
  - Run the full gate and the frozen-file diff.
- [ ] **Step 6: Commit** with the message "Sign the distance error and add the far-band saturation sentence".

### Task 2: Wilson interval in the verdict, and the fair mass baseline

Spec: the design's "Section 4: Verdict" and "Section 3, item 4 (mass-check paragraph)".

**Files:**
- Modify `src/clocks/_reach_figure.py`, `tests/test_reach_figure.py` and `scripts/check_site_figures.py` (`_REACH_VERDICT`, `_POPULATION_MASS`).
- Modify `tests/test_site_figure_style.py`. Replace `test_population_mass_pattern_refuses_the_bare_tolerance` (around line 4994) and `test_population_mass_pattern_takes_the_unit_s_number` (around line 5080).

**Interfaces:**
- Produces:
  - `BandErrors` gains `wilson_lower: float, wilson_upper: float` as its last fields, copied from `StratumSummary`.
  - `reach_verdict_sentence(study) -> str`.
  - `population_mass_sentence(study, manifest) -> str`. It imports `ECHO_MASS_RANGE` from `clocks._scenarios` at module level, so tests can monkeypatch `clocks._reach_figure.ECHO_MASS_RANGE`.

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_band_errors_carry_the_wilson_interval`: Band 2 gives `(0.39582, 0.63366)` to `abs=1e-5`.
  - `test_reach_verdict_sentence`: replace the existing test. Assert equality: "In this sample, the farthest band where most cases passed was 3.17 to 4.00 head circumradii: 33 of 64 passed (52%; 95% Wilson interval 40% to 63%), leaving it open whether the true rate beats half. The largest median direction error was 6.7°."
  - `test_reach_verdict_omits_the_open_clause_when_the_interval_clears_half`: a synthetic study whose farthest majority band has 45 of 64. The sentence contains `"; 95% Wilson interval "` and ends `"). The largest median direction error was …°."`, and `"leaving it open"` is not in it.
  - `test_verdict_needs_a_strict_majority`: keep it.
  - `test_population_mass_sentence`: replace it. Assert equality: "Guessing 0.05 — halfway between the study’s mass bounds of 0.02 and 0.08 — passes every case on mass, though the filter is never given those bounds. Guessing the middle of the filter’s own prior (0.0775) passes 212 of 384 cases, against 278 for the filter. Even so, every case that passed on position also passed on mass."
  - `test_population_mass_sentence_refuses_a_prior_baseline_that_beats_the_filter`: monkeypatch `clocks._reach_figure.ECHO_MASS_RANGE` to `(0.02, 0.08)`, so the prior midpoint passes 384 ≥ 278. Expect a `ValueError`.
  - Keep the two existing guard tests (`…_raises_when_false`, `…_counts_the_position_threshold_as_passing`) and adapt their expected text.
  - In `tests/test_site_figure_style.py`, add `test_population_mass_pattern_refuses_a_malformed_prior_midpoint` (`(0.0775)` changed to `(0.077)` and to `(0.08)`) and `test_population_mass_pattern_refuses_a_dropped_clause` (parametrized over removing ", against 278 for the filter" and removing ", though the filter is never given those bounds"). Both are `fullmatch is None`.
- [ ] **Step 2:** Run `uv run --frozen pytest -q tests/test_reach_figure.py`. Expect it to fail.
- [ ] **Step 3: Implement.**
  - Formats: guess and bounds `:.2f`, prior midpoint `:g`, rates and Wilson bounds `{100*x:.0f}%`.
  - `filter_passed` counts `mass_error <= m`. `prior_passed` counts `|mid(ECHO_MASS_RANGE) - case.mass| <= m`.
  - Keep the existing midpoint and position-pass guards. Add `prior_passed < filter_passed`.
- [ ] **Step 4:** Rewrite `_REACH_VERDICT` (the open clause optional) and `_POPULATION_MASS` (prior midpoint `\d+\.\d{2,4}`, counts `\d+`).
- [ ] **Step 5: Verify.** Run `uv run --frozen pytest -q tests/test_reach_figure.py tests/test_site_figure_style.py -k "verdict or population_mass or page_8"`, then the full gate.
- [ ] **Step 6: Commit** with the message "State the verdict's Wilson interval and a fair prior mass baseline".

### Task 3: Range-study figure axes, median tests, and the spread sentences

Spec: the design's "Section 3, items 1-2 (sentences)", disposition #10, and the "Page 8: range study" measured facts.

**Files:**
- Modify `src/clocks/_echo_study.py` and `tests/test_echo_study.py`.
- Modify `scripts/check_site_figures.py`: add `_RANGE_SPREAD` and `_PAIRED_SPREAD` patterns. Do not add them to `EXPECTED_PROSE` yet; Task 13 does that.
- Modify `tests/test_site_figure_style.py` (pattern tests).

**Interfaces:**
- Produces:
  - `error_spread_correlations(study: Mapping[str, Any], range_r: float | None = None) -> tuple[float, float]`. It returns the Spearman correlations `(position_error vs pos_std, mass_error vs mass_std)` over all runs, or over one range.
  - `range_spread_sentence(study) -> str`.
  - `paired_spread_sentence(study) -> str`.
- `range_study_figure(study, colors)` keeps its signature. `lost_sentence` stays until Task 13.

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_summarize_takes_true_medians_of_all_four_keys`: four runs at one range with:
    - `position_error` `[1, 2, 10, 100]`, giving `med_position_error == 6.0`;
    - `mass_error` `[3, 4, 20, 200]`, giving `12.0`;
    - `pos_std` `[5, 6, 30, 300]`, giving `18.0`;
    - `mass_std` `[7, 8, 40, 400]`, giving `24.0`.

    This kills `median_low` (2/4/6/8) and `mean`.
  - `test_committed_median_spread_is_statistics_median`: for each range of the committed study, `summarize(...)["med_pos_std"] == statistics.median(r["pos_std"] for r in runs at that range)`.
  - `test_committed_pos_std_is_the_quadrature_of_std`: for all 72 runs, `math.isclose(r["pos_std"], math.hypot(*r["std"][:3]), rel_tol=1e-12, abs_tol=1e-15)`.
  - `test_error_spread_correlations_on_the_committed_study`, rounded to 3 decimals:
    - overall `(0.887, 0.664)`;
    - at 6.1 `(-0.965, -0.986)`;
    - at 8.0 `(-0.545, -0.965)`.
  - `test_range_spread_sentence_on_the_committed_study`: equality with "From the closest range to the farthest, the filter’s median claimed position spread grows about 67-fold alongside rising median position error."
  - `test_range_spread_sentence_folds` (parametrized): a literal study whose farthest/closest `med_pos_std` ratio is 1.4 raises; 1.6 gives "about 2-fold".
  - `test_range_spread_sentence_needs_rising_error`: the farthest `med_position_error` ≤ the closest raises.
  - `test_range_spread_sentence_needs_positive_trend`: endpoints rise but the medians' Spearman with range is ≤ 0. Expect a raise.
  - `test_paired_spread_sentence_on_the_committed_study`: equality with the design text ("Pairing each run’s error with its own claimed spread reverses the story inside the two farthest ranges. Overall across all 72 runs, larger errors go with wider spreads, yet inside both far ranges larger errors tend to come with smaller spreads. At 6.1 circumradii, the run with the largest position error (2.66 model units) claimed the smallest spread (1.33), while the run with the smallest error (0.29) claimed the largest spread (2.41).").
  - `test_paired_spread_sentence_refuses_a_swapped_extreme`: swap `pos_std` between seeds 405 and 409 at 6.1. Expect `ValueError`.
  - `test_paired_spread_sentence_needs_negative_far_correlations` (parametrized over 6.1 and 8.0, position and mass): set that group's spread to `2 * error`. Expect `ValueError`.
  - `test_paired_spread_sentence_needs_positive_overall_correlation`: expect `ValueError`.
  - `test_paired_spread_sentence_refuses_a_tied_extreme`: give two 6.1 runs the same maximum `position_error`. Expect `ValueError` (Review Focus 2).
  - `test_range_study_figure_axes`, for both themes:
    - x scale `"log"`, ticks equal to the six ranges, minor locator `NullLocator`;
    - ylabels `"position error (model units)"` and `"mass error (model units)"`.
  - In `tests/test_site_figure_style.py`, add `test_range_spread_pattern_refuses_a_fractional_fold`, modelled on `test_lost_pattern_refuses_a_fractional_fold` ("about 66.5-fold" must not match). Also add `test_range_and_paired_patterns_fit_the_sentences`.
- [ ] **Step 2:** Run `uv run --frozen pytest -q tests/test_echo_study.py`. Expect it to fail.
- [ ] **Step 3: Implement.**
  - Use `scipy.stats.spearmanr`.
  - `ranges[-2]` and `ranges[-1]` come from `summarize`.
  - Formats: range `:g`, numbers `:.2f`, run count `len(results)`.
  - `range_study_figure`: add log x, ticks and the ylabels, and nothing else.
- [ ] **Step 4: Verify.** Run `uv run --frozen pytest -q tests/test_echo_study.py tests/test_site_figure_style.py -k "range or paired or lost"`, then the full gate.
- [ ] **Step 5: Commit** with the message "Pair each run's error with its spread in the range study sentences".

### Task 4: `paired_spread_figure`

Spec: the design's "Section 3, item 2 (figure)".

**Files:**
- Modify `src/clocks/_echo_study.py` and `tests/test_echo_study.py`.
- Modify `tests/test_site_figure_style.py`:
  - add `"clocks._echo_study"` to `PRIVATE_FIGURE_MODULES`;
  - set `PRIVATE_FIGURE_HEIGHTS["paired_spread_figure"] = 540`;
  - set `PRIVATE_FIGURE_INPUTS["paired_spread_figure"] = lambda: load_study(REPO / "assets/echolocation_range_study.json")`.

**Interfaces:**
- Produces `paired_spread_figure(study: Mapping[str, Any], colors: Palette) -> Figure`, `7.5 × 5.4` in.
  - The axes carry gids `paired-position-all`, `paired-mass-all`, `paired-position-far` and `paired-mass-far`.
  - The scatter gids are `near-runs`, `far-near-runs` and `farthest-runs`. The line gid is `equality`; the rectangle gid is `far-zoom-box`.
  - Private `_zoom_bounds(values: Sequence[float]) -> tuple[float, float]` returns `(max(0.5 * lo, lo - 0.05 * span), hi + 0.05 * span)` and raises `ValueError` on any value ≤ 0.

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_paired_spread_figure_pairs_each_run`: for each scatter artist in all four axes, read `get_offsets()`. For each gid group, assert the multiset of `(spread, error)` pairs equals the committed study's `(pos_std, position_error)` (or mass) for exactly that group's runs:
    - `near-runs`: the four nearer ranges, top row only;
    - `far-near-runs`: 6.1, both rows;
    - `farthest-runs`: 8.0, both rows.
  - `test_independently_sorted_pairs_fail_the_pairing_check`: apply the same check function to a figure drawn from a study whose 6.1 `pos_std` and `position_error` lists are each sorted independently. The check must raise `AssertionError`.
  - `test_paired_spread_figure_axes`:
    - the top axes are log-log;
    - the bottom axes are linear, with limits equal to `_zoom_bounds` of the 24 far points;
    - the mass-error lower limit is `≈ 0.000581` and strictly positive;
    - the top-row `far-zoom-box` corners equal the bottom limits;
    - each axis has one `equality` line;
    - the legend sits in the top-left axes.
  - `test_zoom_bounds_refuses_non_positive`: `_zoom_bounds([0.0, 1.0])` raises `ValueError`.
  - `test_paired_spread_figure_style` (both themes):
    - the markers are `"o"`/`"s"`/`"D"`;
    - the colours are `belief`/`belief_alt`/`truth`, with `alpha` 0.45/0.9/0.9;
    - `off_palette(fig, colors) == set()`;
    - every scatter passes `assert_shown(..., "scatter")`.
- [ ] **Step 2:** Run the new tests and expect them to fail.
- [ ] **Step 3: Implement** per the design. Strictly-positive checks run before any log axis is set.
- [ ] **Step 4: Visual check.** Write light and dark PNGs to the scratch directory with `save_png` and look at both. Every point in each bottom panel must be distinct.
- [ ] **Step 5: Verify.** Run `uv run --frozen pytest -q tests/test_echo_study.py tests/test_site_figure_style.py -k "paired or private or heights"`, then the full gate.
- [ ] **Step 6: Commit** with the message "Draw each range-study run's error against its own spread".

### Task 5: Fit a point mass to the blob's rates

Spec: the design's "New subsection: Could a point mass pass for this blob?", item 1 (solver), and the page-5 measured facts.

**Files:** Modify `src/clocks/_blob_figures.py` and `tests/test_blob_figures.py`.

**Interfaces:**
- Consumes the existing `_profile_rates(replay)`, `clock_array_of`, `clocks.physics.clock_rates`, `MassConfig` and `PhysicsDomainError`.
- Produces:
  - `@dataclass(frozen=True) class PointImpostor`, with the fields in the design's order: `position, mass, truth_position, truth_mass: float`, `x_range: tuple[float, float]`, `clock_x, point_gaps, twin_gaps: NDArray[np.float64]`, `point_joint_gap, twin_joint_gap: float`, `n_observations: int`.
  - `fit_point_impostor(replay: Replay) -> PointImpostor`.
  - Private `_point_jacobian(params: NDArray, clock_x: NDArray, track_offset: float, noise_std: float) -> NDArray` of shape `(n_clocks, 2)`, using the design's analytic formula.

**Steps:**

- [ ] **Step 1: Write the tests.** The helper `_shifted(replay, dx) -> Replay` returns `Replay(meta=replay.meta, arrays={**replay.arrays, "clock_positions": replay.arrays["clock_positions"] + dx})`.
  - `test_point_jacobian_matches_finite_differences`: compare with central differences (step `1e-7`) of the residual at `(1.4989, 0.051)` and `(2.0, 0.04)`, to `rtol=1e-6`.
  - `test_fit_point_impostor_on_the_archive`:
    - `position ≈ 1.498918` and `mass ≈ 0.050992` (`abs=1e-6`);
    - `truth_mass ≈ 0.050133` (`abs=1e-6`) and `truth_position == 1.5`;
    - `point_joint_gap ≈ 0.7503` and `twin_joint_gap ≈ 0.8189` (`abs=1e-4`);
    - `point_gaps ≈ (+0.0943, +0.4870, −0.2012, −0.1954, +0.4881)` and `twin_gaps ≈ (+0.1536, +0.5170, −0.2411, −0.2215, +0.5221)` (`abs=1e-4`);
    - `x_range == (-8.0, 8.0)`, `clock_x == (-6, -3, 0, 3, 6)` and `n_observations == 60`.
  - `test_fitted_rates_match_an_independent_formula`: `sqrt(1 - 2M/d)` with `d = hypot(c - x, h)` equals `clock_rates` at the fit, to `rtol=1e-14`. The fitted `|2Φ|` stays `<= 0.1`.
  - `test_fit_is_stationary`: recompute `J^T r` at the fit; `max |J^T r| < 1e-6`.
  - `test_fit_on_shifted_clocks_recomputes_the_truth`: `_shifted(+0.5)` gives `position ≈ 1.828275`, `mass ≈ 0.050604` (`abs=1e-6`) and `point_joint_gap ≈ 0.927405` (`abs=1e-5`), not `1.998918` or `0.750282`.
  - `test_fit_refuses_an_inadmissible_start`: `_shifted(+1.5)` raises `PhysicsDomainError` with `match="weak-field"`.
  - `test_fit_guards` (parametrized monkeypatches of `scipy.optimize.least_squares`'s return): `success=False`; `optimality=1e-4`; `x` at the bound `x_high`; `M <= 0`; a large `J^T r`. Each raises `ValueError` with a distinct message.
- [ ] **Step 2:** Run the tests and expect them to fail.
- [ ] **Step 3: Implement** per the design:
  - start at `(truth_position, truth_mass)`;
  - call `least_squares(…, jac=jac, bounds=([x_low, 0.0], [x_high, np.inf]), xtol=1e-14, ftol=1e-14, gtol=1e-14)`;
  - run the loud guards.
- [ ] **Step 4: Verify.** Run `uv run --frozen pytest -q tests/test_blob_figures.py`, then the full gate. Print the archive and `+0.5` guard values (`||J^T r||_inf`, `optimality`) in the commit body. They are about `2.25e-9`/`1.46e-8` and `1.41e-8`/`1.39e-7`.
- [ ] **Step 5: Commit** with the message "Fit a point mass to the density demo's noise-free rates".

### Task 6: Point-comparison figure and sentences

Spec: the design's "New subsection", items 2 and 3.

**Files:**
- Modify `src/clocks/_blob_figures.py` and `tests/test_blob_figures.py`.
- Modify `tests/test_site_figure_style.py`:
  - set `PRIVATE_FIGURE_HEIGHTS["point_comparison_figure"] = 420`;
  - set `PRIVATE_FIGURE_INPUTS["point_comparison_figure"] = lambda: fit_point_impostor(load_replay(ARCHIVES / "demo_density.npz"))`.
- Modify `scripts/check_site_figures.py`: add `_POINT_IMPOSTOR` and `_POINT_READINGS` patterns, not yet in `EXPECTED_PROSE`.

**Interfaces:**
- Consumes `PointImpostor` from Task 5.
- Produces `point_comparison_figure(impostor: PointImpostor, colors: Palette) -> Figure` (`7.5 × 4.2` in), `point_impostor_sentence(impostor) -> str` and `point_repeated_readings_sentence(impostor) -> str`.

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_point_impostor_sentence`: equality with "An actual point mass comes even closer than the Gaussian twin. Fitted to the blob’s noise-free predicted rates at these 5 clocks, it lands at x = 1.50 with mass 0.0510 (versus the blob’s total mass of 0.0501 at x = 1.5). Its joint gap is 0.75 noise units against 0.82 for the twin — closer at every clock."
  - `test_point_impostor_sentence_omits_every_clock_when_not_true`: on the `+0.5` fixture, the sentence ends `"for the twin."`.
  - `test_point_impostor_sentence_refuses_a_farther_point`: `dataclasses.replace(..., point_joint_gap=0.9)` raises.
  - `test_point_repeated_readings_sentence`: equality with "Across all 5 clocks, both gaps are smaller than one reading’s noise scale. Averaging 60 readings reduces that scale by √60, putting the fitted point 5.8 and the twin 6.3 average-reading noise units from the truth."
  - `test_point_repeated_readings_sentence_scales_with_sqrt_n`: `replace(n_observations=240)` gives `11.6` and `12.7` and "√240".
  - `test_point_repeated_readings_sentence_refuses` (parametrized):
    - the `+0.5` fixture (`point < 1 <= twin`);
    - `replace(point_joint_gap=1.2, twin_joint_gap=0.9)` (`point >= 1 > twin`);
    - a 10× smaller `noise_std` (`Replay` with meta `noise_std = 0.0005`, then refit);
    - `replace(n_observations=1)`.

    Each raises `ValueError`.
  - `test_point_comparison_figure_artists` (both themes):
    - one artist each with gid `truth-zero`, `truth-centre`, `one-reading-band` (y extent `[-1, 1]`) and `mean-reading-band` (`±1/sqrt(60)`);
    - `twin-stems`/`twin-gaps` at `clock_x - 0.22` and `point-stems`/`point-gaps` at `clock_x + 0.22`, with y values equal to the gaps;
    - x ticks equal `clock_x` and xlim equals `x_range`;
    - the ylim is symmetric, `max(1.15, 1.15 * max|gaps|)`;
    - the colours and markers follow the design;
    - `off_palette == set()`;
    - every artist is drawn (`assert_drawn`/`assert_marks_drawn`/`assert_shown`).
  - `test_point_patterns_fit_the_sentences` in `tests/test_site_figure_style.py`.
- [ ] **Step 2:** Run the tests and expect them to fail.
- [ ] **Step 3: Implement** per the design.
  - Formats: position `:.2f`, masses `:.4f`, truth position `:g`, joint gaps `:.2f`, repeated-readings gaps `:.1f`, clocks `len(clock_x)`.
  - The clause is `" — closer at every clock"`.
- [ ] **Step 4: Visual check.** Write light and dark PNGs to scratch and look at them.
- [ ] **Step 5: Verify.** Run `uv run --frozen pytest -q tests/test_blob_figures.py tests/test_site_figure_style.py -k "point or private"`, then the full gate.
- [ ] **Step 6: Commit** with the message "Compare the blob with its best-fitting point mass".

### Task 7: Diagnostic core: per-case runner, strict loader, coverage summaries

Spec: the design's "The new diagnostic asset", covering the freeze boundary, case runner and schema.

**Files:**
- Create `src/clocks/_uncertainty_diagnostic.py`, `tests/_uncertainty_fixtures.py` and `tests/test_uncertainty_diagnostic.py`.

**Interfaces:**
- Consumes:
  - from `clocks._scenarios`: `_nonnegative_seed`, `_validate_echolocation_truth`, `build_head_lattice`, `_simulate_echolocation_observations`, `build_echolocation_filter` and `_weighted_quantile`;
  - from `clocks._population_study`: `load_population_study`, `wilson_interval` and the private strict-JSON helpers;
  - `RELIABILITY_RANGE_STRATUM_EDGES`.
- Produces:
  - `COVERAGE_LEVEL = 0.95` and `DIAGNOSTIC_PATH = Path("assets") / "echolocation_population_uncertainty.json"`.
  - `cloud_diagnostics(particles: NDArray, weights: NDArray, mean: NDArray, std: NDArray, truth_position: Sequence[float], truth_mass: float) -> dict[str, object]`. It returns the per-case measured keys of the schema: `mean, std, pos_std, mass_std, radial_95_lower, radial_95_upper, radial_95_covered, marginal_95_lower, marginal_95_upper, marginal_95_covered, covered_3sigma`. It passes `weights` to `_weighted_quantile` unnormalized and computes `pos_std` with `math.hypot`.
  - `run_diagnostic_case(truth_position: Sequence[float], truth_mass: float, observation_seed: int, inference_seed: int, controls: Mapping[str, object]) -> dict[str, object]`. This is `cloud_diagnostics` plus `ess: float` and `distinct: int` from `pf.estimate()`.
  - `@dataclass(frozen=True) class DiagnosticCase`, holding every per-case schema field with tuples for the lists, and `@dataclass(frozen=True) class UncertaintyDiagnostic(header: Mapping[str, object], cases: tuple[DiagnosticCase, ...])`.
  - `load_uncertainty_diagnostic(data: bytes, manifest: Mapping[str, object], release_bytes: bytes) -> UncertaintyDiagnostic` and `read_uncertainty_diagnostic(path: Path, manifest: Mapping[str, object], release_path: Path) -> UncertaintyDiagnostic`. Both raise `ValueError` and accept both statuses.
  - `class BandCoverage(NamedTuple)` with `lower, upper: float`, `n, radial_covered, mass_covered: int`, `radial_wilson, mass_wilson: tuple[float, float]`, and `band_coverage(diagnostic) -> tuple[BandCoverage, ...]`.
  - `class MassSplit(NamedTuple)` with `threshold: float`, `light_n, light_radial, light_mass, heavy_n, heavy_radial, heavy_mass: int`, and `mass_split_coverage(diagnostic, manifest) -> MassSplit` (light means `mass < sqrt(lo * hi)`).
  - Test helper `tests/_uncertainty_fixtures.py: diagnostic_document(status="diagnostic", cases=None, **overrides) -> dict`. It builds a schema-valid document from the real manifest and release: means from the release; synthetic `std`; bounds built around or away from the truth by a per-case `covered` pattern; flags computed from those bounds. It also provides `encode(doc) -> bytes` (`json.dumps(indent=2, allow_nan=False) + "\n"`).

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_cloud_diagnostics_on_an_analytic_cloud`. Use four particles with weights `[0.5, 0.3, 0.15, 0.05]`, chosen so that:
    - the weighted and unweighted 2.5%/97.5% quantiles differ;
    - the radial interval differs from any coordinate interval;
    - the truth falls inside one marginal and outside another;
    - the truth passes 3 s.d. but misses the radial 95% interval.

    Assert every returned value against hand-computed numbers in the test's docstring. Assert that `weights * 7` gives identical bounds (no normalisation dependence).
  - `test_cloud_diagnostics_coverage_is_inclusive`: a truth equal to a bound counts as covered.
  - `test_run_diagnostic_case_validates_inputs` (parametrized): a negative seed, an interior truth, a non-positive mass. Each raises `ValueError` before any filter is built (monkeypatch `build_echolocation_filter` to fail if called).
  - `test_importing_the_module_loads_no_matplotlib`: a subprocess `[sys.executable, "-c", "import sys, clocks._uncertainty_diagnostic; assert 'matplotlib' not in sys.modules"]` exits 0.
  - `test_loader_accepts_the_fixture` for both statuses (reproduction: a sorted subset of 3 cases, with a non-zero `max_mean_diff_vs_release` that equals the recomputed value).
  - `test_loader_refuses` (parametrized; each case is one edit of `diagnostic_document()` and its message):
    - a duplicate key; `NaN`; an extra or a missing top-level key; an extra case key;
    - `case_index` as `bool`; `mean[0]` as `int`;
    - `schema_version` 2; a wrong `study`; status `"release"`;
    - `manifest_semantic_sha256` set to the raw manifest file digest `3ea0247f…11e2`;
    - `release_sha256` not equal to `sha256(release_bytes)`; `release_sha256` in uppercase;
    - `generating_revision` short;
    - `controls` changed;
    - `max_mean_diff_vs_release` of `1e-300` for `"diagnostic"`; a mismatch with the recomputed value for `"reproduction"`;
    - environment `python="/usr/bin/python3"`, `os_release="host@name"`, `machine="my-mac.local"`, `os="darwin"`, a seventh environment key (for both statuses);
    - 383 cases for `"diagnostic"`; out-of-order cases; an empty or unsorted reproduction;
    - `mean[3] <= 0`; a negative `std`;
    - `pos_std` off by `1e-9`; `mass_std != std[3]`;
    - `radial_95_lower > upper`; `radial_95_covered` flipped; a `marginal_95_covered` entry flipped; `covered_3sigma` flipped;
    - `ess` of `0` or `6000.1`; `distinct` of `0`, `6001` or `True`.
  - `test_band_coverage_and_mass_split_on_a_fixture`: a fixture with chosen misses gives the expected counts and the `wilson_interval` values. The threshold is `0.04`, and light plus heavy cases make 384.
  - `@pytest.mark.slow test_a_release_case_reproduces_its_mean`: `run_diagnostic_case` on `…-s00-c000` returns a `mean` exactly equal to the release's (macOS arm64 with the four thread variables set to 1; skipped elsewhere with a reason).
  - `@pytest.mark.slow test_run_diagnostic_case_on_a_non_release_case`:
    - truth `echo_mass_position(3.0)` and `ECHO_M_TRUE`, seeds 7 and 8, manifest controls;
    - the flags agree with the bounds, `pos_std == math.hypot(*std[:3])`, `0 < ess <= 6000` and `1 <= distinct <= 6000`.
- [ ] **Step 2:** Run `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py` and expect it to fail.
- [ ] **Step 3: Implement.**
  - Follow the schema bullets exactly, including D4.
  - The loader computes `release_sha256` from `release_bytes` and the release means through `load_population_study`.
  - It recomputes every flag with the truth from the manifest case.
- [ ] **Step 4: Verify.**
  - Run `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py`, then the full gate.
  - Run the slow tests once and paste their output into the commit body: `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 uv run --frozen pytest -q -m slow tests/test_uncertainty_diagnostic.py`.
- [ ] **Step 5: Commit** with the message "Add the uncertainty diagnostic's case runner and strict loader".

### Task 8: Coverage figure and the three coverage sentences

Spec: the design's "Section 3, item 3" and "Section 4", for `uncertainty_verdict_sentence`.

**Files:**
- Modify `src/clocks/_uncertainty_diagnostic.py` and `tests/test_uncertainty_diagnostic.py`.
- Modify `tests/test_site_figure_style.py`: add `"src/clocks/_uncertainty_diagnostic.py"` to `LIBRARY_DRAWING_MODULES`. Its `PRIVATE_FIGURE_MODULES`, height and input entries wait for Task 11, which has real data.
- Modify `scripts/check_site_figures.py`: add `_COVERAGE_SUMMARY`, `_COVERAGE_SPLIT` and `_UNCERTAINTY_VERDICT`, not yet in `EXPECTED_PROSE`.

**Interfaces:**
- Consumes the Task 7 types, plus Task 3's `error_spread_correlations` and `summarize`, imported inside the function (D11).
- Produces:
  - `coverage_figure(diagnostic: UncertaintyDiagnostic, colors: Palette) -> Figure`, `7.5 × 4.2` in, importing matplotlib inside the function;
  - `coverage_summary_sentence(diagnostic) -> str`;
  - `coverage_mass_split_sentence(diagnostic, manifest) -> str`;
  - `uncertainty_verdict_sentence(study: Mapping[str, Any], diagnostic) -> str`.

**Steps:**

- [ ] **Step 1: Write the tests.** They use a synthetic diagnostic. A helper `design_counts_diagnostic()` builds one whose per-band radial counts are `(61, 61, 52, 53, 50, 64)` and mass counts are `(61, 60, 49, 53, 50, 64)`. It does so by choosing which cases of each band miss.
  - `test_coverage_summary_sentence_on_design_counts`: equality with "Across all 384 population cases, the 95% interval covered the true distance in 341 cases (89%) and the true mass in 337 (88%). Coverage stayed near 95% in the two closest bands (94% to 95%), dipped to 77% to 83% in the middle three bands, and hit 100% (all 64 cases) in the farthest band."
  - `test_coverage_summary_sentence_guards` (parametrized):
    - Band 5 at 63/64 radial;
    - Band 5 at 63/64 mass;
    - Band 1 at 57/64 (below 0.90);
    - Band 3 at 58/64 (≥ 0.90);
    - unequal band sizes;
    - five bands.

    Each raises `ValueError`. The design's `< min(Bands 0-1)` guard has no separate case: with Bands 0-1 at or above 0.90, it is implied by `< 0.90`.
  - `test_coverage_mass_split_sentence`: compute the expected counts independently in the test from the fixture's flags and the manifest masses. Assert the text has the form "Splitting at 0.04, the median of the study’s mass distribution, shows where the misses fall: the 95% distance interval covered the true distance in {h} of {H} heavier-mass cases ({h/H:.0%}), against {l} of {L} lighter-mass cases ({l/L:.0%})." Refusal cases: `radial_rate_light >= radial_rate_heavy`; an empty group; a non-log-uniform manifest (D8).
  - `test_uncertainty_verdict_sentence`, on the committed range study plus `design_counts_diagnostic()`: equality with "The uncertainty checks add a caution: median position spread widens with range, yet inside both far ranges larger errors tend to come with smaller spreads. Across the population, the 95% intervals covered 89% of distances and 88% of masses." There is one refusal case per guard (the far `med_pos_std` not above the closest; a non-positive trend; a non-negative far correlation for each of the four; overall radial coverage `>= 0.95`; a Band 2-4 rate `>= 0.90`).
  - `test_coverage_figure_artists` (both themes):
    - x is log, from 2.00 to 8.00, with stratum ticks and `NullLocator`;
    - ylim is `(0.0, 1.05)`;
    - the ylabel is `"cases inside 95% interval"`;
    - `nominal-95` is at y 0.95, dashed, in `colors.threshold`;
    - for each `i`, `radial-rate-{i}` sits at `x = mid / 1.04` and `mass-rate-{i}` at `mid * 1.04` with `mid = sqrt(lo * hi)`, at y = covered/n;
    - `radial-interval-{i}` and `mass-interval-{i}` span the Wilson bounds;
    - the legend is at `loc="lower left"`;
    - `off_palette == set()`;
    - everything is drawn.
  - `test_coverage_figure_keeps_matplotlib_lazy`: the module still imports without matplotlib (rerun the subprocess check).
  - `test_new_page_8_patterns_fit_the_sentences` (`tests/test_site_figure_style.py`): the three coverage patterns against the synthetic-fixture sentences.
- [ ] **Step 2:** Run the tests and expect them to fail.
- [ ] **Step 3: Implement.**
  - Every "95%" in these sentences is formatted from `COVERAGE_LEVEL`.
  - Formats: rates `{100*x:.0f}%`, the threshold `:g`.
  - The band phrases follow D9.
- [ ] **Step 4: Verify.** Run `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py tests/test_site_figure_style.py -k "coverage or uncertainty or saturation or library"`, then the full gate.
- [ ] **Step 5: Commit** with the message "Draw and state the population's 95% coverage".

### Task 9: `record` / `reproduce` runner

Spec: the design's "Recording, verification, reproduction, and pinning order", steps 2 and 5, and the runner bullet under "New files". Model the tests on `tests/test_run_echolocation_population.py`: in-process `main(argv)` on a temporary git repository, with process starts and dispatch blocked by autouse fixtures.

**Files:** Create `scripts/run_echolocation_uncertainty_diagnostic.py` and `tests/test_run_echolocation_uncertainty_diagnostic.py`.

**Interfaces:**
- Consumes Task 7 (`run_diagnostic_case`, the loaders, `DIAGNOSTIC_PATH`), `DIAGNOSTIC_CASE_IDS`, `load_manifest` and `read_population_study`.
- Produces:
  - `main(argv: Sequence[str] | None = None) -> int` and `class Refusal(Exception)`;
  - module-level `_run_jobs(jobs: list[dict], workers: int) -> list[dict]` (a spawn pool) and `_work(job: dict) -> dict`, both monkeypatchable;
  - `record --revision <40hex> [--workers N]` and `reproduce --output PATH [--cases id,id] [--workers N]`;
  - stderr messages prefixed `run_echolocation_uncertainty_diagnostic: error:`, exit 1 on refusal.

**Steps:**

- [ ] **Step 1: Write the tests.** Each one calls `main` and asserts its exit status and messages.
  - `test_record_refuses_without_single_thread_blas` (D5): each of the four variables, unset or `"2"`.
  - `test_record_checks_tree_head_and_target_before_and_after_workers`: a dirty tree; `--revision != HEAD`; an untracked manifest; an existing target. Each is refused before dispatch. A stub `_run_jobs` that creates the target, or dirties the tree, causes refusal at publication, and the target is left untouched.
  - `test_record_refuses_a_nonzero_mean_difference`: a stub returning a mean off by `1e-16` writes nothing.
  - `test_record_publishes_a_loadable_diagnostic`:
    - the output passes `load_uncertainty_diagnostic`, with `generating_revision == HEAD` and `status == "diagnostic"`;
    - it is `indent=2` with a trailing newline;
    - `encode(json.loads(out)) == out` (Review Focus 4).
  - `test_publication_never_replaces` (`os.link` semantics, as in the population runner's tests).
  - `test_reproduce_refuses_an_untracked_diagnostic`.
  - `test_reproduce_refuses_output_inside_assets`, and an existing output path.
  - `test_reproduce_refuses_a_dirty_tree_naming_the_path`: an untracked file elsewhere in the worktree; the stderr names it (Review Focus 5).
  - `test_reproduce_refuses_unknown_or_duplicate_cases`.
  - `test_reproduce_defaults_to_the_six_diagnostic_cases` and `test_reproduce_runs_targeted_cases_in_case_order`.
  - `test_reproduce_prints_diffs_and_exits_zero`:
    - stdout names HEAD and the diagnostic's `generating_revision`;
    - for each case it prints diffs on `mean`, `std`, the radial and marginal bounds, the flags, `ess` and `distinct`;
    - the last line follows D6;
    - the exit is 0 even with a non-zero diff;
    - the output loads with status `"reproduction"`.
  - `test_environment_has_no_paths_or_names`: the written `environment` passes D4.
- [ ] **Step 2:** Run the tests and expect them to fail.
- [ ] **Step 3: Implement.** Copy the D7 helpers and keep the population runner's structure.
- [ ] **Step 4: Verify.** Run `uv run --frozen pytest -q tests/test_run_echolocation_uncertainty_diagnostic.py`, then the full gate.
- [ ] **Step 5: Commit** with the message "Add the uncertainty diagnostic's record and reproduce commands".

### Task 10: The independent rerun record and the step-3 comparison

Spec: the design's "Recording, verification, reproduction, and pinning order", step 3; D1.

**Files:**
- Create `docs/audits/2026-12-23-uncertainty-rerun/rerun.py` and `docs/audits/2026-12-23-uncertainty-rerun/rerun_population.json`. Before dispatch, the orchestrator places both source files, untracked, in that directory.
- Create `scripts/compare_uncertainty_rerun.py` and `tests/test_compare_uncertainty_rerun.py`.

**Interfaces:**
- Consumes `read_uncertainty_diagnostic` (Task 7).
- Produces:
  - `class RerunComparison(NamedTuple)` with fields `n_cases: int, max_mean_diff: float, max_bound_diff: float, flag_disagreements: tuple[str, ...], missing: tuple[str, ...], extra: tuple[str, ...]`;
  - `compare_rerun(diagnostic: UncertaintyDiagnostic, rerun: Sequence[Mapping[str, Any]]) -> RerunComparison`;
  - `main(argv) -> int`, which takes positional `DIAGNOSTIC` and `RERUN` paths. It loads the diagnostic strictly against the committed manifest and release, and prints the SHA-256 of both inputs, every field of the comparison, and a verdict line. It exits 0 only when all of these hold:
    - `n_cases == 384`;
    - `missing == extra == ()`;
    - `max_mean_diff == 0.0`;
    - `max_bound_diff <= 1e-12`;
    - `flag_disagreements == ()`.
- Field mapping, by `case_id`:

  | Diagnostic field | Rerun field |
  |---|---|
  | `mean` | `mean` |
  | `radial_95_lower`, `radial_95_upper` | `r_q[0]`, `r_q[4]` |
  | `marginal_95_lower`, `marginal_95_upper` | `marg95_lo`, `marg95_hi` |
  | `radial_95_covered` | `r_cov95` |
  | `marginal_95_covered[0..3]` | `marg95[0..3]` |
  | `covered_3sigma` | `covered_3sigma` |

  That is six flags per case. A disagreement is reported as `"<case_id>:<flag name>"`.

**Steps:**

- [ ] **Step 1: Copy the record.** Copy the rerun JSON byte for byte. Copy the script verbatim except:
  - `OUT` and `REPO` become `Path(sys.argv[2])` and `Path(sys.argv[3])`, with the usage `uv run docs/audits/2026-12-23-uncertainty-rerun/rerun.py population <out-dir> <repo>`;
  - a header docstring records that it is the post-review verifier's rerun at `0c9cc79`, the output's SHA-256, and that it normalises weights before `_weighted_quantile` on purpose, so that it is independent of the new runner.

  Grep both files for `/Users`, `/private`, `/home` and `@`; there must be no match.
- [ ] **Step 2: Write the tests.**
  - `test_committed_rerun_is_the_verifiers`: the SHA-256 equals `a90d4723f2a66b9be849105a16d90f265dc363c9529ffcc1d8a67803c99d71fc`; it has 384 unique case ids, the same set as the manifest's.
  - `test_compare_rerun_agrees_with_a_matching_rerun`: build a rerun list from `diagnostic_document()`.
  - `test_compare_rerun_reports` (parametrized): a mean off by `5e-324`; a bound off by `2e-12` (and `1e-12` passes); each of the six flags flipped once; a missing case; an extra case. Assert the exact field reported. `main` exits 1 in every failing case and 0 for the match.
- [ ] **Step 3:** Run the tests and expect them to fail; implement; run them again and expect them to pass.
- [ ] **Step 4: Verify.** Run the full gate. `uv run --frozen ruff check .` must not lint `docs/audits`.
- [ ] **Step 5: Commit** with the message "Record the verifier's 384-case rerun and the comparison against it".

---

## Phase B: operator steps (orchestrator only, on the development Mac)

No implementer runs these. Every recording or reproduction command is prefixed `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1`.

### O1: Rebase onto `main` after PR #41, and recheck page 5

1. Wait until PR #41 has merged (`gh pr view 41 --json state` reads `MERGED`). Then run `git fetch origin && git rebase origin/main`, resolve any conflicts, and run `git push --force-with-lease`. No revision has been recorded yet, so nothing that must stay reachable is lost.
2. Run the full gate, then the slow tests of Task 7.
3. **Recheck the page-5 values against the new `clock_rates_density_gaussian`.** Print `fit_point_impostor(load_replay("assets/replays/demo_density.npz"))` and the `+0.5` fit, with each guard's `||J^T r||_inf` and `optimality`. The expected shift is about `1e-12`.
   - All Task 5 and 6 tests must pass unchanged: the `x`/`M` values at `1e-6`, the gaps at `1e-4`, the `+0.5` values, the `+1.5` `match="weak-field"`, and the four page-5 sentences' exact text.
   - Both guard margins must still exceed 50×.
   - Any change above `1e-9` in `x` or `M`, or a different exception on the `+1.5` fixture, is a **STOP**: investigate before going on.
4. Visually inspect the light and dark PNGs of `reach_figure`, `range_study_figure`, `paired_spread_figure` and `point_comparison_figure`, written to the scratch directory.
5. Run `git diff --exit-code 0c9cc79 -- <four frozen files>`.

### O2: Generating revision `<GEN_SHA>`

1. Push the branch. `<GEN_SHA>` is the full 40-character HEAD.
2. Run `gh pr ready 40`. Wait for the `ci.yml` and `site-check.yml` runs on `<GEN_SHA>` to conclude `success`, cross-checking with `gh run list --commit <GEN_SHA>`. Then run `gh pr ready 40 --undo`.
3. Run a two-family review of `<GEN_SHA>` (Codex xhigh), covering the runner, loader, comparison and analytic fixture. Post it on PR #40.
4. **HARD STOP:** no recording until the review approves recording on `<GEN_SHA>`.

### O3: Record (design step 2)

With the tree clean and `HEAD == <GEN_SHA>`, run `uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py record --revision <GEN_SHA> --workers 5`. It takes about 4-5 minutes, so launch it with `run_in_background`. The output is an untracked `assets/echolocation_population_uncertainty.json`.

### O4: Independent comparison (design step 3)

1. Run `uv run --frozen python scripts/compare_uncertainty_rerun.py assets/echolocation_population_uncertainty.json docs/audits/2026-12-23-uncertainty-rerun/rerun_population.json`.
2. **STOP** if it exits non-zero. Do not commit the asset; investigate instead.
3. Otherwise post its full output on PR #40, citing `<GEN_SHA>`.

### O5: Asset-only commit `<ASSET_SHA>` (design step 4)

1. Run `git add assets/echolocation_population_uncertainty.json` and commit with the message "Record the population uncertainty diagnostic". Nothing else goes in this commit.
2. Check with `git show --stat HEAD`, then push.

### O6: Two reproductions (design step 5)

With the tree clean and `HEAD == <ASSET_SHA>`, run both commands with the output in `"$(mktemp -d)"`, outside the worktree:

```sh
uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp>/reproduce-default.json"
uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp>/reproduce-misses.json" --cases echolocation-population-v1-release-s00-c027,echolocation-population-v1-release-s03-c005
```

Post both stdouts on PR #40.

### O7: Reviewer acceptance (design step 6)

**HARD STOP.** The reviewers check the O4 summary and both O6 outputs against the design's step-6 blocking list. Do not start Task 11 until two families accept. If any check fails, the asset is not pinned. Record the failure on the PR and return to the design's owner.

---

## Phase C: pin and wire (implementer), then the final operator step

### Task 11: Pin commit `<PIN_SHA>`

Spec: the design's step 7 (pins) and the "Default CI verifies…" paragraph.

**Files:** Modify `tests/test_generated_assets.py`, `tests/test_uncertainty_diagnostic.py` and `tests/test_site_figure_style.py` (`"clocks._uncertainty_diagnostic"` in `PRIVATE_FIGURE_MODULES`; the `coverage_figure` height 420 and an input that reads the committed diagnostic).

**Interfaces:**
- Consumes the committed asset and everything from Tasks 7-8.
- Produces:
  - `POPULATION_RELEASE_HASH = "3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b"`;
  - `POPULATION_UNCERTAINTY_HASH = "<sha256 of the committed asset>"`, read with `shasum -a 256` at `<ASSET_SHA>`;
  - a module-scoped fixture `committed_diagnostic()` in `tests/test_uncertainty_diagnostic.py`.

**Steps:**

- [ ] **Step 1: Write the tests.**
  - `test_population_release_is_the_pinned_file`.
  - `test_uncertainty_diagnostic_is_the_pinned_file` (Review Focus 4).
  - `test_committed_diagnostic_matches_the_release`, which checks:
    - `status == "diagnostic"`, 384 cases, and `max_mean_diff_vs_release == 0.0`;
    - `release_sha256 == POPULATION_RELEASE_HASH`;
    - `manifest_semantic_sha256 == manifest["semantic_sha256"]`;
    - `generating_revision` is 40 lowercase hex characters. Do not check that it is an ancestor of HEAD: CI checks out a shallow clone.
  - `test_committed_band_coverage`:
    - radial `(61, 61, 52, 53, 50, 64)` and mass `(61, 60, 49, 53, 50, 64)`;
    - 3 s.d. `(63, 64, 60, 62, 62, 64)`, totalling 375;
    - overall 341 and 337.
  - `test_committed_mass_split`: threshold `0.04`; light `n=182`, radial 149, mass 146; heavy `n=202`, radial 192, mass 191.
  - `test_committed_spot_check_cases`:
    - `s00-c027` misses radial, all four marginals and 3 s.d.;
    - `s03-c005` misses radial and all four marginals but passes 3 s.d.;
    - all six `s0N-c000` cases cover both radial and mass.
  - `test_committed_coverage_sentences`: exact equality with the design texts for `coverage_summary_sentence` and `coverage_mass_split_sentence` (192 of 202 (95%), 149 of 182 (82%)), and for `uncertainty_verdict_sentence` on the committed range study.
- [ ] **Step 2: Verify.** Run `uv run --frozen pytest -q tests/test_uncertainty_diagnostic.py tests/test_generated_assets.py tests/test_site_figure_style.py -k "pinned or committed or private"`, then the full gate.
- [ ] **Step 3: Commit** with the message "Pin the population release and its uncertainty diagnostic". This commit is `<PIN_SHA>`.

### Task 12: Wire page 5

Spec: the design's "Reader-facing changes: Page 5" and the checklist rows for page 5.

**Files:**
- `site/story/point-or-blob.qmd`.
- In `tests/test_site_figure_style.py`: `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `PAGE_SENTENCES` and `PROSE_NUMBERS` (the `0.02` row), plus new pinned-cell programs.
- In `scripts/check_site_figures.py`:
  - `EXPECTED_FIGURES`: page 5 becomes `(540, 420, 540, 420, 420)`, with the new 420 after the twin figure;
  - `EXPECTED_ALT`;
  - `EXPECTED_PROSE`: `(_TWIN_GAP, _POINT_IMPOSTOR, _POINT_READINGS, _RIDGE)`.
- `tests/test_check_site_figures.py`.
- In `tests/test_generated_assets.py`, set `DEPLOY_SOURCE_COUNTS["story/point-or-blob.html"] = (1, 1, 2, 1)` and the totals to `(4, 5, 3, 8)`.
- `tests/test_story_structure.py`, if it pins page-5 headings.

**Steps:**

- [ ] **Step 1: Edit the page text.**
  - **Opening:** use the design's exact replacement sentence.
  - **Spreading caption** (both entries): "A point mass vs Gaussian profiles of equal total mass (0.02) at two widths. Spreading the mass flattens and broadens the dip in tick rates." Add the `PROSE_NUMBERS` row binding `0.02` to the cell's `total_mass`.
- [ ] **Step 2: Add the section.** After the paragraph ending "…could pass for either.", add `## Could a point mass pass for this blob?` with, in order:
  1. a code-fold setup cell: `from clocks._blob_figures import fit_point_impostor, point_comparison_figure, point_impostor_sentence, point_repeated_readings_sentence`, then `point_impostor = fit_point_impostor(replay)`;
  2. the plot cell (`for theme in THEMES: with style(theme) as colors: fig = point_comparison_figure(point_impostor, colors); show(fig)`);
  3. `` `{python} point_impostor_sentence(point_impostor)` ``;
  4. `` `{python} point_repeated_readings_sentence(point_impostor)` ``;
  5. the design's fixed context note.

  The figure text, used for both entries of each option:
  - `fig-cap`: "Rate minus the true profile's rate at each clock, in units of one reading's noise standard deviation, for the Gaussian twin (open diamonds, dashed stems) and the fitted point mass (filled circles, solid stems). The two stems at each clock are drawn slightly to either side of it so they do not overlap. The wide band spans one reading's noise either side of zero; the narrow band spans the noise of the average of all the demo's readings. The triangle on the axis marks the blob's centre."
  - `fig-alt`: "Stem plot along the track with a tick at each clock. At each clock two stems rise or fall from a dashed zero line: a dashed stem ending in an open diamond for the twin, set just left of the clock, and a solid stem ending in a filled circle for the fitted point mass, set just right. A wide shaded band spans one reading's noise either side of zero and a narrow one the noise of the averaged readings. A triangle marks the blob's centre."
- [ ] **Step 3: Update the manifests and pins** listed under Files.
- [ ] **Step 4: Verify.** Run `uv run --frozen pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_story_structure.py`, then the full gate. Also check that `rg -n "certif|one-shot|replay file|committed replay" site/story/point-or-blob.qmd` finds nothing.
- [ ] **Step 5: Commit** with the message "Show the point-mass impostor on Point or Blob?".

### Task 13: Wire page 8

Spec: the design's "Reader-facing changes: Page 8", Sections 1-4, and the checklist rows for `check_site_figures.py`, `check_site_links.py` and `test_site_figure_style.py`.

**Files:**
- `site/story/gravitational-echolocation.qmd`.
- `src/clocks/_echo_study.py`: delete `lost_sentence` and its tests.
- `scripts/check_site_figures.py`:
  - `EXPECTED_FIGURES`: page 8 becomes `(540, 420, clip, 540, 540, 420)`;
  - `EXPECTED_ALT`;
  - `EXPECTED_PROSE`, in page order: `_BAND_PASSES, _DIRECTION, _DISTANCE, _SATURATION, _RANGE_SPREAD, _PAIRED_SPREAD, _COVERAGE_SUMMARY, _COVERAGE_SPLIT, _RANGE_MASS, _POPULATION_MASS, _REACH_VERDICT, _UNCERTAINTY_VERDICT`, then the coda's five;
  - delete `_LOST`.
- `scripts/check_site_links.py`:
  - `CONTRACT`: a link from page 8 to `reproduce/reproducibility.html#sec-population-uncertainty`;
  - `FORBIDDEN_CURRENT_CLAIMS`: add `"sets each run's errors " + "against the spread"` and `"noise of one " + "observation"`, written in pieces.
- `tests/test_site_figure_style.py`:
  - `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `PAGE_SENTENCES`/`_page_8_sentences`;
  - `test_page_8_patterns_fit_the_sentences`;
  - the `_PAGE_8_SETUP`/`_PAGE_8_SIGNAL` pins;
  - the `PROSE_NUMBERS` rows;
  - `test_page_8_bound_numbers_are_body_prose` split into a body test (`_body_paragraphs`) and a caption/alt test (`_option_entries`);
  - the page-8 section tests named in the design's checklist.
- `tests/test_generated_assets.py`: set `DEPLOY_SOURCE_COUNTS["story/gravitational-echolocation.html"] = (4, 0, 0, 1)` and the totals to `(6, 5, 3, 8)`.
- `.github/workflows/site-check.yml`: add `"assets/echolocation_population_uncertainty.json"` to `on.pull_request.paths`, and update `tests/test_site_check_workflow.py` to match.

**Steps:**

- [ ] **Step 1: Update the setup cell.** It also imports:
  - `saturation_sentence` (from `clocks._reach_figure`);
  - `range_spread_sentence`, `paired_spread_sentence` and `paired_spread_figure` (from `clocks._echo_study`), with `lost_sentence` dropped;
  - `read_uncertainty_diagnostic`, `coverage_figure`, `coverage_summary_sentence`, `coverage_mass_split_sentence` and `uncertainty_verdict_sentence` (from `clocks._uncertainty_diagnostic`).

  It binds `diagnostic = read_uncertainty_diagnostic(Path("../../assets/echolocation_population_uncertainty.json"), manifest, Path("../../assets/echolocation_population_study.json"))`. `study` stays bound by the unchanged range-study cell (`BUILDER_CELL_PROGRAMS["range_study_figure"]`), and every later cell and expression reuses it.
- [ ] **Step 2: Section 1.**
  - Add `` `{python} saturation_sentence(population)` `` after the distance sentence, then the design's fixed conditional note.
  - Reach figure `fig-cap`: "Direction and distance errors for every case of the echolocation population study, against range in head circumradii on a logarithmic axis. Top: the angle between the estimated and true directions, in degrees, on a logarithmic axis. Bottom: the signed error in the estimated distance, as a fraction of the true distance; positive means too far, and the dashed line marks zero. Each small dot is one case; vertical lines divide the range bands, and in each band a larger dot marks the median and a bar spans the middle half of the cases."
  - Reach figure `fig-alt`: "Two stacked scatter plots sharing a logarithmic range axis in head circumradii, divided into six bands by vertical lines. The top panel plots each case of the population study by its direction error in degrees on a logarithmic axis, the bottom panel by its signed distance error as a fraction of the true distance, with a dashed line at zero. In each band a larger dot marks the median error and a vertical bar spans the middle half of the cases."
- [ ] **Step 3: Section 2 (the signal cell).**
  - The labels are `f"differential signal (M = {ECHO_M_TRUE:.3f})"` and `"one contrast’s noise s.d."`. Import `ECHO_M_TRUE`.
  - `fig-cap`: "The differential signal an exterior mass of 0.080 leaves on the head along the range study's off-axis direction, against range: the largest absolute component of the noise-free rates in the 26 orthonormal contrasts. The dashed line is one contrast's noise standard deviation, 0.001, a scale reference for one reading, and the shaded region lies below it. It is not a limit: averaging repeated observations can bring the noise below it."
  - `fig-alt`: "Line chart on a logarithmic vertical axis of the largest absolute component, in the 26 orthonormal contrasts, of the noise-free rates an exterior mass of 0.080 gives the head, against range in circumradii. The curve, labeled differential signal with its mass, falls as the range grows. A dashed horizontal line, labeled with one contrast's noise standard deviation, marks 0.001, and the region below it is shaded."
  - Add `PROSE_NUMBERS` rows binding each `0.080` to `f"{ECHO_M_TRUE:.3f}"`, each `26` to `len(build_head_lattice().positions) - 1`, and each `0.001` to `f"{ECHO_NOISE_STD:g}"`. There is one row per occurrence, across both entries.
- [ ] **Step 3a: Section 3, range figure.** Replace the lead-in's final sentence with the design's sentence. Keep the other sentences pinned by `test_page_8_range_study_paragraph_is_the_studys`.
  - Range figure `fig-cap`: "Resolution against range, twelve runs at each of six ranges, on a logarithmic range axis in circumradii. Top: position error; bottom: mass error, both in model units. Dots are individual runs and circles their median; squares are the filter's claimed spread, the median posterior standard deviation (for position, the three coordinates' standard deviations combined in quadrature); dashed lines are the pass limits. The counts along the top are the runs within both limits."
  - Range figure `fig-alt`: "Two stacked panels sharing a logarithmic range axis in circumradii, position error above and mass error below, each in model units on a logarithmic scale. Dots are individual runs. At each range a circle marks the median error and a square the median posterior standard deviation, each series joined by a line. A dashed line in each panel marks the pass limit, and counts along the top give the runs within both limits."
  - `test_the_range_caption_counts_the_studys_runs_and_ranges` must still pass.
  - After the figure, add `` `{python} range_spread_sentence(study)` ``.
- [ ] **Step 3b: Section 3, paired figure.** Add the paired plot cell (`paired_spread_figure(study, colors)`), then `` `{python} paired_spread_sentence(study)` ``, then the design's fixed note.
  - Paired figure `fig-cap`: "Each run's error against its own claimed spread, the posterior standard deviation, in model units. Left: position; right: mass. Top: every run of the range study on logarithmic axes, with nearer ranges as circles, the second-farthest range as squares and the farthest as diamonds; the dashed line marks error equal to spread, and the dotted box marks the region the lower panels enlarge. Bottom: on linear axes, only the squares and diamonds, the runs at the two farthest ranges; the nearer-range circles that fall inside the box are left out."
  - Paired figure `fig-alt`: "Four scatter panels in two rows, position on the left and mass on the right, each plotting a run's error against its claimed spread. The top panels show every run on logarithmic axes: circles for nearer ranges, squares for the second-farthest range and diamonds for the farthest, a dashed line where error equals spread, and a dotted box around the farthest runs. The bottom panels enlarge that box on linear axes and repeat only the squares and diamonds."
- [ ] **Step 3c: Section 3, coverage figure.** Add the design's coverage lead-in, then the coverage plot cell, then `` `{python} coverage_summary_sentence(diagnostic)` ``, `` `{python} coverage_mass_split_sentence(diagnostic, manifest)` `` and the design's fixed explanation. The mass-check paragraph follows (D10).
  - Coverage figure `fig-cap`: "Share of the population study's cases in each range band whose central 95% interval from the final cloud covered the true value: circles for distance, diamonds for mass, set slightly left and right of each band's centre so they do not overlap. Each vertical bar is a pointwise 95% Wilson interval for that share, the sampling uncertainty of the band's rate, not the filter's own error bar. The dashed line marks the nominal 95%."
  - Coverage figure `fig-alt`: "Dot plot across six range bands on a logarithmic axis in head circumradii, with the vertical axis giving the share of cases inside the 95% interval. In each band a circle gives the share covering the true distance and a diamond the share covering the true mass, each with a vertical Wilson interval bar, set slightly apart. A dashed horizontal line marks the nominal 95%."
  - Add `PROSE_NUMBERS` rows binding the four body `95%` occurrences and each caption/alt `95%` occurrence to `f"{COVERAGE_LEVEL:.0%}"`.
- [ ] **Step 4: Verdict.** Add `` `{python} uncertainty_verdict_sentence(study, diagnostic)` `` after `reach_verdict_sentence`.
- [ ] **Step 5: Update the manifests and tests** listed under Files.
- [ ] **Step 6: Verify.** Run `uv run --frozen pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_echo_study.py tests/test_site_check_workflow.py tests/test_site_prose_contract.py`, then the full gate. Also check that `rg -n "lost_sentence|noise of one observation|one fixed direction" site src scripts` finds nothing.
- [ ] **Step 7: Commit** with the message "Show signed far-range error, paired spreads and 95% coverage on page 8".

### Task 14: Reproducibility disclosure, claims, and the rendered fixture

Spec: the design's "Disclosure on `site/reproduce/reproducibility.qmd`".

**Files:**
- `site/reproduce/reproducibility.qmd`.
- `scripts/check_site_figures.py`: `_DEPLOY_ITEM`, `_REPLAY_FIGURES` and `EXPECTED_CLAIMS`.
- `tests/test_generated_assets.py`: `_deploy_item()`, `REPLAY_DATA_ENDING` and the new number tests.
- `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py` and `tests/_rendered_claims.py`.
- `tests/data/reproducibility-render.html`.

**Steps:**

- [ ] **Step 1: Deploy bullet.** The text after "redrawn at deploy time:" becomes: "the six animations and the density, range-study, paired-spread, population-study, direction-and-distance and population-coverage figures from committed data files; the figures on One Clock Is Not Enough and The Search, the ridge figure on Point or Blob? and the label-switching figure on Two Hidden Masses from the committed replay archives; the figure on Where to Put the Clocks and the twin-profile and point-comparison figures on Point or Blob? from a committed replay archive and the library; and the rest by running the model again from source." Mirror it in `_deploy_item()` and `_DEPLOY_ITEM`.
- [ ] **Step 2: Replay data.** In the "Replay data" paragraph, between "…`src/clocks/_blob_figures.py`);" and "the ridge figure there…", insert: "the point-comparison figure there fits one point mass to the same true rates by least squares with an analytic Jacobian (`fit_point_impostor` in the same file), with no inference run: it lands at x = 1.4989 with M = 0.05099, against the blob's total mass of 0.05013, and its largest one-clock gap is 0.488 noise standard deviations at x = 6, against 0.522 for the fixed Gaussian;". Mirror it in `_REPLAY_FIGURES` and `REPLAY_DATA_ENDING`.
  - The word "twin" still appears 4 times on the page, 3 of them in the paragraph.
  - Add `Claim("point-comparison", "sec-figures", "p", 2, inside=1)`.
  - Add `test_replay_data_point_numbers_are_the_fits`, which recomputes each literal from `fit_point_impostor`. The formats are `.4f`, `.5f`, `.5f`, `.3f` and `:g`.
- [ ] **Step 3: Range study.** After "…promoted after inspection into a new gate.", append: "The paired-spread figure on the echolocation page draws the same records, each run's error against its own posterior standard deviation. The Spearman rank correlation between error and spread is +0.887 for position and +0.664 for mass across all 72 runs, −0.965 and −0.986 at 6.1 circumradii, and −0.545 and −0.965 at 8.0. For reference, a centred Gaussian error that matched its claimed spread would have a median error-to-standard-deviation ratio of 0.6745 in one dimension, and of 0.8881 for three independent coordinates of equal variance measured against their combined standard deviation." Add `test_range_study_correlations_are_the_records`, which recomputes each literal with `error_spread_correlations`, `scipy.stats.norm.ppf(0.75)` and `math.sqrt(scipy.stats.chi2.ppf(0.5, 3) / 3)`.
- [ ] **Step 4: New section.** After the `#sec-population-study` subsection, at the end of its last paragraph and before `## Locked Python dependencies`, add `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}` with four blocks:
  1. **The pinned passage, `_UNCERTAINTY_DIAGNOSTIC`:** "The four-file population release above is unchanged, and it stored no spreads, intervals or clouds. The coverage figure and sentences on Gravitational Echolocation come from a separate post-release diagnostic, `assets/echolocation_population_uncertainty.json`, which reran the same 384 cases of the same manifest and recorded, for each case, the final cloud's standard deviations, its central 95% intervals for distance and for each coordinate and the mass, whether each interval covered the truth, and its effective sample size and number of distinct particles. On the recording machine its posterior means matched the release's exactly; that is a consistency check, not proof that the original clouds were identical. CI checks the file's SHA-256, its match to the release's means, its interval bounds and its coverage flags, without rerunning inference on Linux, where cross-platform drift is unmeasured."
  2. "In the farthest band the estimated distance tracks the true one only weakly: across its 64 cases, the correlation between estimated and true distance is +0.289 (Pearson) and +0.249 (Spearman)." Add `test_far_band_correlations_are_the_releases`.
  3. "From a clean checkout with the diagnostic committed, run the command below, replacing `<path>` with a new output path outside the repository; add `--cases` with comma-separated case ids to rerun others." Then a `sh` block identical in form to the population one, naming `scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<path>"`. Add a test that its flags exist in the script's argparse.
  4. "[Pull request #40](https://github.com/jbwhit/clocks/pull/40) records the recording run, the independent comparison and the reproductions."

  `EXPECTED_CLAIMS` adds `Claim(_UNCERTAINTY_DIAGNOSTIC, "sec-population-uncertainty", "p")` and `Claim("post-release diagnostic", "sec-population-uncertainty", "p", <count measured on the clean render>)`. Leave `#sec-population-study` and `POPULATION_DEPARTURES` untouched. Mirror the new heading and claims in `tests/_rendered_claims.py`. In `tests/test_site_figure_style.py`, move the population subsection's end boundary to `"\n### Echolocation population uncertainty diagnostic"` in four places: `_population_subsection`, the mutation insertion sites of `test_population_prose_digit_guard` (around line 3691) and `test_a_repeated_population_passage_is_reported` (around line 3768), and `_assert_population_order` (around lines 3544 and 3580).
- [ ] **Step 5: Regenerate `tests/data/reproducibility-render.html`.** This requires Quarto 1.11.9, the CI-pinned version. Check `quarto --version` first; if it is not `1.11.9`, stop and hand this step to the orchestrator.
  1. Run `cd site && uv run --frozen quarto render reproduce/reproducibility.qmd`.
  2. Cut the fixture from `site/_output/reproduce/reproducibility.html` by the rule in `tests/_rendered_claims.py`'s docstring:
     - keep whole, unchanged lines only;
     - keep the head's default styles and stylesheet links;
     - keep the table of contents, which now has the new entry;
     - keep `<main>`, without the sections and cells that hold no claim;
     - include the new section's claim paragraphs.
  3. If the compiled stylesheet hashes changed, update `COMPILED`.
  4. Do not commit `site/_output`.
- [ ] **Step 6: Verify.** Run `uv run --frozen pytest -q tests/test_check_site_claims.py tests/test_check_site_copies.py tests/test_check_site_figures.py tests/test_generated_assets.py tests/test_site_figure_style.py`, then the full gate.
- [ ] **Step 7: Commit** with the message "Disclose the uncertainty diagnostic and the point comparison on Reproducibility".

### O8: Final render, review and merge (orchestrator)

1. Put Quarto 1.11.9, the CI-pinned version, first on `PATH`. Run `cd site && uv run --frozen quarto render`, then `uv run --frozen python scripts/check_site_links.py`, `uv run --frozen python scripts/check_site_figures.py` and `uv run --frozen python scripts/check_site_story.py`. All must pass.
2. Inspect the light and dark renders of pages 5 and 8 at full and mobile widths. Look closely at the 2 × 2 paired figure (design Open Question 1 recommendation), the coverage figure and the point comparison.
3. Run `git diff --exit-code 0c9cc79 -- <four frozen files>` and `git diff <GEN_SHA>..HEAD -- scripts/run_echolocation_uncertainty_diagnostic.py`. The second must be empty. Also check `git diff <GEN_SHA>..HEAD -- src/clocks/_uncertainty_diagnostic.py`, which may touch only figure and sentence functions.
4. Push and run `gh pr ready 40`. Wait for `ci.yml` and `site-check.yml` to conclude `success` on the full head SHA.
5. Run the final two-family review of the whole PR and post the trail.
6. **HARD STOP** until the review returns "READY TO MERGE". Then run `gh pr merge 40 --merge`; never squash or rebase, so that `<GEN_SHA>`, `<ASSET_SHA>` and `<PIN_SHA>` stay reachable. Confirm CI on the merge commit.

---

## Self-review

- **Coverage.** Every design checklist row maps to a task:
  - `_reach_figure`: Tasks 1-2.
  - `_echo_study`: Tasks 3, 4 and 13.
  - `_uncertainty_diagnostic`: Tasks 7-8.
  - The runner: Task 9. The asset: O3-O5. `site-check.yml`: Task 13.
  - The pages: Tasks 12-14.
  - `check_site_figures` and `check_site_links`: Tasks 1-3, 6, 8, 13 and 14.
  - The new tests: Tasks 7-11.
  - `test_reach_figure`: Tasks 1-2. `test_echo_study`: Tasks 3-4. `test_blob_figures`: Tasks 5-6.
  - `test_generated_assets`: Tasks 11-14. `test_site_figure_style`: Tasks 1-4, 6, 8 and 11-13.
  - The site workflow and claim tests and the render fixture: Tasks 13-14.
  - Recording steps 1-7: O2-O7, Task 11 and O8.
  - Minor dispositions: #4 is Task 2; #6 is Task 13; #7 is Tasks 3, 4 and 13; #8 is Task 2; #9 is Task 1; #10 is Task 3; #12 is Tasks 1 and 11.
- **Names.** These names are used identically everywhere:
  - `PointImpostor`, `fit_point_impostor`, `error_spread_correlations`;
  - `UncertaintyDiagnostic`, `DiagnosticCase`, `load_uncertainty_diagnostic(data, manifest, release_bytes)`, `read_uncertainty_diagnostic(path, manifest, release_path)`;
  - `band_coverage`, `mass_split_coverage`, `COVERAGE_LEVEL`, `DIAGNOSTIC_PATH`;
  - `compare_rerun`, `RerunComparison`.
