# Page 7 verdict and figure marker overlaps: implementation plan (PR A)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Page 7's two-mass verdict says that most runs rank two masses first, without claiming the exact ranking.
- Six rendered figures stop hiding markers.

**Architecture:**
- **Page 7:** a third verdict form in `clocks._model_study.verdict_sentence`. It flows through the rendered-prose pattern and the page-7 fixtures.
- **Figures:** six local edits to figure code, five in builders under `src/clocks/` and one in a method-page cell. Each fix gets an artist-level test.
- **Data:** no data, asset or study changes.

**Tech stack:** Python 3.12 through uv, Matplotlib, pytest, ruff, Quarto 1.11.9 (local render only).

**Spec:** `docs/plans/2026-12-29-site-follow-ups-design.md`, approved rev 4. §1 is page 7 and §2 is the markers. §3 and §4 belong to later PRs and are not part of this plan.

## Global Constraints

- **Toolchain:** uv only (`uv run …`), never bare `python` or `pip`.
- **Local gate before every commit**, as separate tool calls from the commit itself:
  1. `uv run ruff format --check .`
  2. `uv run ruff check .`
  3. `CLOCKS_REQUIRE_NODE=1 uv run pytest -q`
- **Commits:** quoted heredoc (`<<'MSG'`). Trailer: `Co-Authored-By: <the model that wrote it> <noreply@anthropic.com>`. Do not push; the controller pushes.
- **Public repo:** no absolute local paths, names or e-mails in committed files.
- **Scope:** no change to any figure's data, colours, height, caption meaning, or layout beyond the stated fix. The palette hexes in `src/clocks/_style.py` do not change.
- **Exact copy:** the three new strings below are used verbatim. No other copy on any page changes.

**Copy 1: majority verdict, one other count** (`{w}` and `{o}` are `COUNT_WORDS` values):
> Most runs at each budget ranked {w} first, but {o} also led in at least one run; these finite-particle estimates do not establish the exact ranking or the size of the gap.

**Copy 2: majority verdict, two other counts:**
> Most runs at each budget ranked {w} first, but {a} and {b} each also led in at least one run; these finite-particle estimates do not establish the exact ranking or the size of the gap.

**Copy 3: range-study clause.** It goes at the end of both `fig-cap` entries, after "The counts along the top are the runs within both limits.":
> At each range the square is drawn slightly left and the circle slightly right, for readability; both are medians at that same range.

The same clause goes at the end of both `fig-alt` entries, and of the matching `EXPECTED_ALT` entry.

**The verdict rule, in order:**
1. **Unanimous:** exactly one count led in any run at either budget.
2. **Majority:** one count has `2 * led > len(seeds)` at the main budget **and** at the tenfold budget, each checked separately.
3. **Split:** everything else.

Under the majority form, the other counts are those that led in any run at either budget, excluding the winner, in `MODEL_KS` order.

## Review Focus

1. **An exact half is not a majority.** Main at 15/30 for one count is the split form, whatever tenfold says. This is tested in Task 1.
2. **A winner at only one budget is the split form,** whichever budget it is. Tested in Task 1.
3. **Different winners at the two budgets are the split form,** even when each budget has a strict majority (`(6,3,1)` / `(0,2,5)`). Tested in Task 1.
4. **The dark theme.** Every fix must hold in both themes. Each builder test draws both `THEMES`, with the colours taken from the palette in force, not hard-coded.
5. **A fix must not move centred artists.** On the range study, the run dots, ticks, pass counts and direct-label anchors stay at the band centre. Tested in Task 2.

---

### Task 1: Page 7's majority verdict

**Files:**
- Modify:
  - `src/clocks/_model_study.py` (`verdict_sentence`, at about lines 256-267)
  - `site/story/how-many-masses.qmd` (delete line 138, "These runs leave the exact posterior ranking of two masses against three open.", and the blank line after it)
  - `scripts/check_site_figures.py` (`_VERDICT`, at about lines 502-506)
  - `tests/_page_7_sentences.py`
- Test:
  - `tests/test_model_study.py` (`test_verdict_sentence_follows_the_leads`, at about lines 140-166)
  - `tests/test_check_site_figures.py` (about lines 1535-1550 and 1595-1620)
  - `tests/test_site_figure_style.py` (`CLOSING_SENTENCE`, about lines 2998-3000; `test_page_7_new_prose_makes_no_exact_claim`, about lines 3126-3137; `SENTENCE_LISTS` and its two tests, about lines 3389-3422)

**Interfaces:**
- Produces: `verdict_sentence(study: CaseStudy) -> str`. Same signature; it gains the majority form.
- Produces, in `tests/_page_7_sentences.py`, these fixture constructors. Each takes no arguments and returns a `CaseStudy`, built with the existing `_study(name, main_rows, tenfold_rows)` helper, with 30 main rows and 4 tenfold rows:

| Constructor | Tallies (main / tenfold) | Verdict form | Rows |
|---|---|---|---|
| `unanimous_one` | unchanged | unanimous | unchanged |
| `unanimous_two` | unchanged | unanimous | unchanged |
| `majority_one` (renamed from `split_one`) | `(29,1,0)` / `(4,0,0)` | majority, one other | unchanged |
| `majority_two_others_one` (renamed from `three_way_one`) | `(28,1,1)` / `(4,0,0)` | majority, two others | unchanged |
| `split_two` (rebuilt) | `(0,20,10)` / `(0,2,2)` | split, two leaders | main `[[0.0, 0.64, 0.36]]*20 + [[0.0, 0.3, 0.7]]*10`; tenfold `[[0.0, 0.6, 0.4]]*2 + [[0.0, 0.34, 0.66]]*2`. Keeps the 0.64 median that `tests/test_check_site_figures.py:1699-1704` reads. |
| `majority_two` (new) | `(0,28,2)` / `(0,3,1)` | majority, one other, as on the page | main `[[0.0, 0.64, 0.36]]*28 + [[0.0, 0.3, 0.7]]*2`; tenfold `[[0.0, 0.6, 0.4]]*3 + [[0.0, 0.34, 0.66]]` |
| `three_way_split_one` (new) | `(14,9,7)` / `(3,1,0)` | split, three leaders; plurality but no majority at main | main `[[0.8, 0.15, 0.05]]*14 + [[0.3, 0.6, 0.1]]*9 + [[0.2, 0.3, 0.5]]*7`; tenfold `[[0.85, 0.13, 0.02]]*3 + [[0.3, 0.6, 0.1]]` |

Each docstring says, in one line, what leads and which verdict form it produces.

- [ ] **Step 1: Write the failing verdict tests.** In `tests/test_model_study.py`, replace the parametrisation of `test_verdict_sentence_follows_the_leads` with these cases, each as `(main_counts, tenfold_counts, expected)`:

```python
MAJ = ("; these finite-particle estimates do not establish the exact ranking "
       "or the size of the gap.")
CASES = [
    ((30, 0, 0), (4, 0, 0), "Every run, at both budgets, ranked one mass first."),
    ((0, 30, 0), (0, 4, 0), "Every run, at both budgets, ranked two masses first."),
    ((0, 0, 30), (0, 0, 4), "Every run, at both budgets, ranked three masses first."),
    # majority, one other: the page's own case, and a single dissenting run
    ((0, 28, 2), (0, 3, 1), "Most runs at each budget ranked two masses first, "
     "but three masses also led in at least one run" + MAJ),
    ((0, 30, 0), (0, 3, 1), "Most runs at each budget ranked two masses first, "
     "but three masses also led in at least one run" + MAJ),
    ((29, 1, 0), (4, 0, 0), "Most runs at each budget ranked one mass first, "
     "but two masses also led in at least one run" + MAJ),
    # majority, two others ("each")
    ((28, 1, 1), (4, 0, 0), "Most runs at each budget ranked one mass first, "
     "but two masses and three masses each also led in at least one run" + MAJ),
    # split: exact half at main only; exact half at tenfold only
    ((15, 15, 0), (4, 0, 0), SPLIT_ONE_TWO),
    ((29, 1, 0), (2, 2, 0), SPLIT_ONE_TWO),
    # split: majority at tenfold only; majority at main only
    ((10, 10, 10), (3, 1, 0), SPLIT_ALL),
    ((20, 5, 5), (1, 1, 2), SPLIT_ALL),
    # split: a strict majority at each budget, for different counts
    ((6, 3, 1), (0, 2, 5), SPLIT_ALL),
]
```

Here:
- `SPLIT_ONE_TWO = "The runs disagree on which count ranks first: one mass and two masses each led in at least one run."`
- `SPLIT_ALL = "The runs disagree on which count ranks first: one mass, two masses and three masses each led in at least one run."`

The `(6,3,1)` / `(0,2,5)` case keeps its existing 10- and 7-run budgets. Build every case through the existing `_study(_led_rows(main), _led_rows(tenfold))` helper, which takes any run counts.

- [ ] **Step 2: Run it and confirm the majority cases fail.**
  - Run: `uv run pytest -q tests/test_model_study.py -k verdict`
  - Expected: the five majority cases FAIL with the old "The runs disagree…" text; the unanimous and split cases PASS.

- [ ] **Step 3: Implement the majority form** in `verdict_sentence`.
  - Use `study.main.led`, `study.tenfold.led` and `len(...seeds)`, following the rule in Global Constraints.
  - The strings are Copy 1 and Copy 2.
  - The unanimous and split strings are unchanged.
  - Update the docstring to name the three forms.

- [ ] **Step 4: Run the verdict tests until they all pass.** Command: `uv run pytest -q tests/test_model_study.py`

- [ ] **Step 5: Rebuild the page-7 fixtures** in `tests/_page_7_sentences.py`, exactly as in the Interfaces table. Update every importer of the renamed constructors (`rg -n "split_one|three_way_one|split_two" tests`).

- [ ] **Step 6: Extend `_VERDICT`** in `scripts/check_site_figures.py` with two more alternatives, written from Copy 1 and Copy 2 using `{_COUNT}` for each count:
  - `rf"Most runs at each budget ranked {_COUNT} first, but {_COUNT} also led in at least one run; these finite-particle estimates do not establish the exact ranking or the size of the gap\."`
  - the two-others form, `… but {_COUNT} and {_COUNT} each also led …`

  The two existing alternatives stay as they are.

- [ ] **Step 7: Update the two fixture consumers.**
  - **`tests/test_site_figure_style.py`**, `SENTENCE_LISTS` becomes four lists:
    - `"unanimous_first"`: `unanimous_one(), split_two(), clip_replay(), shipped_impersonator()`
    - `"unanimous_second"`: `majority_one(), unanimous_two(), …, shipped_impersonator()`
    - `"three_counts"`: `three_way_split_one(), majority_two(), …, slower_impersonator()`
    - `"two_others"`: `majority_two_others_one(), split_two(), …, shipped_impersonator()`

    `test_the_sentence_lists_cover_both_verdict_forms_and_a_rounded_one` is renamed `test_the_sentence_lists_cover_every_verdict_form_and_a_rounded_one` and unpacks four lists. It asserts:
    - `first[2]` starts "Every run" and `second[6]` starts "Every run";
    - `"two masses and three masses each led"` is in `first[6]`;
    - `second[2]` starts "Most runs at each budget ranked one mass first, but two masses also led";
    - `"one mass, two masses and three masses each led"` is in `three[2]`;
    - `three[6]` starts "Most runs at each budget ranked two masses first, but three masses also led";
    - `"but two masses and three masses each also led"` is in `two_others[2]`;
    - the existing checks are kept: `"1.00 for two"`, `"2,000"`/`"20,000"`, and "faster"/"slower".
  - **`tests/test_check_site_figures.py`:**
    - `UNANIMOUS_SECOND` uses `majority_one()` in place of `split_one()`.
    - Add `MAJORITY_TWO_OTHERS = sentences(majority_two_others_one(), majority_two(), clip_replay(), shipped_impersonator())` and `THREE_WAY = sentences(three_way_split_one(), split_two(), clip_replay(), slower_impersonator())`.
    - Parametrise `test_a_well_formed_page_7_passes` over all four, with ids `unanimous_first`, `second`, `majority_two_others` and `three_way`.
    - Rename `test_the_valid_fixtures_hold_both_verdicts_and_a_rounded_one` to `test_the_valid_fixtures_hold_every_verdict_and_a_rounded_one`. It asserts the verdict form at index 2 and index 6 of each of the four, plus `"1.00 for two" in UNANIMOUS_SECOND[4]`.

- [ ] **Step 8: Delete the closing line and update its pin.**
  - Delete `how-many-masses.qmd:138` and the blank line after it.
  - In `tests/test_site_figure_style.py`, keep the `CLOSING_SENTENCE` constant but rename it `RETIRED_CLOSING_SENTENCE`.
  - `test_page_7_new_prose_makes_no_exact_claim` keeps its name and gets a new docstring: "The retired closing sentence is gone, no page text says 'exact posterior', and no forbidden phrase is read anywhere; the verdict's caution is pinned on the render by `_VERDICT`." It asserts:
    - `_read_count(everything, RETIRED_CLOSING_SENTENCE) == 0`
    - `_read_count(everything, "exact posterior") == 0`
    - `_read_count(body, "can be punished by arithmetic") == 1`
    - the `FORBIDDEN_PHRASES` loop, unchanged.

- [ ] **Step 9: Run the page-7 tests.**
  - Run: `uv run pytest -q tests/test_model_study.py tests/test_check_site_figures.py tests/test_site_figure_style.py -k "page_7 or verdict or sentence_list or prose_pattern or valid_fixtures or well_formed"`
  - Expected: all pass.

- [ ] **Step 10: Mutation-check, against the whole suite.** Use `PYTHONDONTWRITEBYTECODE=1`, remove every `__pycache__` between runs, and check `git status --porcelain` is empty after each restore. Each mutant must make at least one test fail:
  1. strict majority becomes `>=`;
  2. the majority is checked at the main budget only;
  3. the two budgets are pooled;
  4. "each also" becomes "also" in Copy 2;
  5. the dissenting counts are listed from the main budget only;
  6. the `_VERDICT` majority alternative is deleted.

  Record each mutant's failing tests in the report.

- [ ] **Step 11: Run the gate** (format check, lint, full suite) as separate calls, then commit as a separate call: `git commit` with the subject "Say that most page-7 runs rank two masses first".

---

### Task 2: Range-study medians set apart (fix 1)

**Files:**
- Modify:
  - `src/clocks/_echo_study.py` (`range_study_figure`, at about lines 375-390)
  - `site/story/gravitational-echolocation.qmd` (the range-study cell's two `fig-cap` and two `fig-alt` entries, at about lines 237-242)
  - `scripts/check_site_figures.py` (the range-study `EXPECTED_ALT` entry, at about lines 451-457)
- Test:
  - `tests/test_echo_study.py` (the pins at about lines 600-615 and 760-772, plus one new test)
  - `tests/test_generated_assets.py` (`test_the_range_caption_counts_the_studys_runs_and_ranges`, at about lines 921-951)
  - `tests/test_site_figure_style.py` (the page-8 `PAGE_CELLS` pin of this cell's options, wherever it is)

**Interfaces:**
- Consumes: nothing from Task 1.
- Produces: the module constant `MEDIAN_OFFSET = 1.04` in `src/clocks/_echo_study.py`. It is the factor by which the median-spread line sits left of each range and the median-error line sits right.

- [ ] **Step 1: Write the failing test** `test_range_study_medians_are_set_apart_by_series`, in `tests/test_echo_study.py`. Draw the figure in both themes with the committed study. For each panel, assert:
  - `one(ax, "median-spread").get_xdata() == [r / MEDIAN_OFFSET for r in ranges]` (approx);
  - `one(ax, "median-error").get_xdata() == [r * MEDIAN_OFFSET for r in ranges]` (approx);
  - `one(ax, "runs")` x-values are each in `ranges`, exactly;
  - the x tick locations equal `ranges`;
  - `one(ax, "median-error").get_zorder() > one(ax, "median-spread").get_zorder()`, so the error circle is drawn on top;
  - the top and bottom panels have identical median x-data.

  Update the existing pins at about lines 610 and 767-769 to the same per-series values. The `[2.0, 4.0]` fixture becomes `[2.0 / MEDIAN_OFFSET, 4.0 / MEDIAN_OFFSET]` for the spread and `[2.0 * MEDIAN_OFFSET, 4.0 * MEDIAN_OFFSET]` for the error. Everything else in those tests stays.

- [ ] **Step 2: Run it and confirm it fails.**
  - Run: `uv run pytest -q tests/test_echo_study.py -k "median"`
  - Expected: FAIL. The x-data are the unshifted ranges, and the z-orders are equal.

- [ ] **Step 3: Implement.**
  - Add `MEDIAN_OFFSET = 1.04`.
  - Plot the median spread at `range / MEDIAN_OFFSET` and the median error at `range * MEDIAN_OFFSET`.
  - Give the median-error line `zorder=2.1`.
  - The runs, ticks, `_label_lines` anchors and `_label_pass_counts` keep using the unshifted `ranges`.

- [ ] **Step 4: Add Copy 3** to both `fig-cap` entries, both `fig-alt` entries and the `EXPECTED_ALT` entry. Extend `test_the_range_caption_counts_the_studys_runs_and_ranges` to assert that Copy 3 is in each caption. Update the page-8 `PAGE_CELLS` options pin for this cell so it matches the new options text exactly.

- [ ] **Step 5: Run the touched tests until they pass.**
  - Run: `uv run pytest -q tests/test_echo_study.py tests/test_generated_assets.py tests/test_site_figure_style.py tests/test_check_site_figures.py`
  - If a prose-number or alt-coverage guard reports the new clause, the clause has no digits, so the failure is a pin to update, not a number to bind. Update it, and say which pin in the report.

- [ ] **Step 6: Mutation-check, against the whole suite.** Each must fail:
  1. the offsets are swapped (error left, spread right);
  2. the runs are shifted along with the medians;
  3. the `zorder` is removed;
  4. only the top panel is shifted;
  5. Copy 3 is removed from one alt entry.

- [ ] **Step 7: Gate, then commit** with the subject "Set the range-study medians apart so neither hides the other".

---

### Task 3: Draw order and fills (fixes 2, 3, 7)

**Files:**
- Modify:
  - `site/method/the-particle-filter.qmd` (the ESS cell, at about lines 185-188)
  - `src/clocks/_figures.py` (`_draw_profile` clocks, at about lines 115-123)
  - `src/clocks/_blob_figures.py` (`twin_profiles_figure` rates panel, at about lines 462-492)
- Test:
  - `tests/test_site_figure_style.py` (one new test)
  - `tests/test_figures.py`
  - `tests/test_blob_figures.py`

**Interfaces:** none consumed or produced.

- [ ] **Step 1: Write the three failing tests.**
  - **`test_the_ess_target_line_is_drawn_beneath_the_trace`** (in `test_site_figure_style.py`, a source-contract test):
    - Find the one plot cell of `site/method/the-particle-filter.qmd` that calls `ax_ess.axhline`, using `_plot_cells`.
    - Parse it with `ast`.
    - Assert that this call has a keyword `zorder` whose constant value is below 2. Matplotlib's `Line2D` default is 2, and the trace's `ax_ess.plot` call sets no `zorder`.
    - Assert that `ax_ess.plot` has no `zorder` keyword.
  - **`test_density_clock_markers_sit_above_the_spine`** (in `test_figures.py`):
    - Draw the density figure through its existing public builder in both themes.
    - On the profile axes, assert `one(ax, "clocks").get_zorder() > ax.spines["bottom"].get_zorder()`, and that it is greater than the z-order of `true-profile` and `median-profile`.
  - **`test_twin_diamonds_are_filled_and_drawn_between_the_bars_and_the_truth`** (in `test_blob_figures.py`), in both themes:
    - `to_hex(rates_twin.get_markerfacecolor()) == colors.background`, with alpha 1;
    - `rates_twin.get_markeredgecolor()` is still `colors.belief_alt`;
    - `noise.get_zorder() < rates_twin.get_zorder() < rates_truth.get_zorder()`;
    - the legend order pinned at about lines 204-208 is unchanged. That test already exists; run it.

- [ ] **Step 2: Run them and confirm all three fail.**

- [ ] **Step 3: Implement.**
  - `zorder=1.5` on the method page's `axhline`.
  - `zorder=3` on the `_draw_profile` clock markers.
  - `markerfacecolor=colors.background` on the twin diamonds, with their `zorder` kept at 3.
  - `zorder=4` on the truth-rate dots.
  - Call order is unchanged, so the legend order stays.

- [ ] **Step 4: Run** `uv run pytest -q tests/test_figures.py tests/test_blob_figures.py tests/test_site_figure_style.py` until it passes.

- [ ] **Step 5: Mutation-check, against the whole suite.** Revert each of the four edits in turn. Each must fail a test.

- [ ] **Step 6: Gate, then commit** with the subject "Draw markers above the lines and spines that hid them".

---

### Task 4: Impersonator left panel and convergence label (fixes 4, 6)

**Files:**
- Modify:
  - `src/clocks/_impersonator.py` (`_draw_worlds`, at about lines 256-300)
  - `src/clocks/_worlds_figures.py` (`convergence_figure`'s "truth" annotation, at about lines 293-300)
- Test:
  - `tests/test_impersonator.py` (about lines 547, 575-580, 589-606, 626-630, 645-662)
  - `tests/test_worlds_figures.py`

**Interfaces:** none consumed or produced.

- [ ] **Step 1: Write the failing tests.**
  - **`test_left_panel_clocks_and_stems_stay_readable`** (in `test_impersonator.py`). In both themes, on the left (worlds) axes:
    - The z-order of `clocks` and `sixth-clock` is 2.75. That is above the bottom spine (2.5) and below `truth-masses` (3).
    - `to_hex(sixth_clock.get_markerfacecolor()) == colors.background`, with alpha 1, and its edge is still `colors.ink`.
    - `truth_stems.get_linewidth()[0] > impersonator_stems.get_linewidth()[0]`, and `truth_stems.get_zorder() < impersonator_stems.get_zorder()`.
  - **Changes to the existing tests in `test_impersonator.py`:**
    - Split the shared face expectation at about lines 575-580, so the left panel's sixth clock expects an opaque background face and the right panel's stays transparent.
    - Remove only `("sixth-clock", "face")` from `HOLLOW` at about lines 626-630. `gap-sixth` and `impersonator-masses` stay hollow.
    - The opacity, edge, transform and stem-style checks at about lines 589-606 and 645-662 stay. So does the check at line 547 that nothing opaque is drawn above the truth dots.
  - **`test_convergence_truth_label_sits_right_of_the_axes`** (in `test_worlds_figures.py`). In both themes:
    - Draw the figure with `fig.canvas.draw()`.
    - For each panel's "truth" annotation, assert that its window extent's `x0` is at least the axes window extent's `x1`.
    - Assert that its extent lies inside `fig.bbox`.
    - Assert that the figure size is unchanged from today's: read it before the fix and pin those numbers.

- [ ] **Step 2: Run them and confirm they fail.**

- [ ] **Step 3: Implement.**
  - **In `_draw_worlds`:**
    - `zorder=2.75` on `clocks` and `sixth-clock`, and `markerfacecolor=colors.background` on `sixth-clock`.
    - The truth stems get `linewidth` equal to 1.6 × `rcParams["lines.linewidth"]` and `zorder=1.9`.
    - The impersonator stems keep the default width, with `zorder=2`.
    - Change only the left panel's artists. The right panel's drawing is untouched.
  - **The "truth" label:** `xytext=(3, 0)`, `ha="left"`, `va="center"`, `annotation_clip=False`. If the label then falls outside the figure, widen the right margin with the figure's existing layout mechanism, keeping the figure size. Say in the report which mechanism you used.

- [ ] **Step 4: Run** `uv run pytest -q tests/test_impersonator.py tests/test_worlds_figures.py tests/test_site_figure_style.py tests/test_check_site_figures.py` until it passes.

- [ ] **Step 5: Mutation-check, against the whole suite.** Each must fail:
  1. clock `zorder` 2.75 back to the default;
  2. the sixth-clock face back to `"none"`;
  3. the truth stems at the same width;
  4. the truth stems drawn above the dashed stems;
  5. the label back to `ha="right"` with `xytext=(-2, 3)`;
  6. `annotation_clip=False` removed. If the label lies inside the axes data limits, this mutant may survive. Then report it as equivalent, with the reason.

- [ ] **Step 6: Gate, then commit** with the subject "Keep the impersonator clocks and convergence label clear of the data".

---

### Task 5 (controller): render, look, mutation campaign, merge gate

- [ ] **Step 1: Render the branch head locally** with Quarto 1.11.9 (`cd site && uv run --frozen quarto render`), then run `scripts/check_site_links.py`, `scripts/check_site_figures.py` and `scripts/check_site_story.py`. All three must pass.

- [ ] **Step 2: Compare the six figures before and after.** For each fixed figure, compare it with the render at `83dad34`, in both themes, at full size and cropped around each fix. The checks:
  - **Range study:** at 6.1 and at 8 in the mass panel, both medians are visible.
  - **ESS trace:** the observation-4 marker is visible above the dashed line.
  - **Density profile:** the clock squares are whole.
  - **Impersonator:** the sixth clock reads as open with the axis line hidden behind it, and the truth stem at x = 3 shows beside the dashed stem.
  - **Convergence:** the "truth" labels sit right of the data, uncut.
  - **Twin profiles:** the bars no longer cross the diamonds.
  - **Page 7:** the two-mass verdict reads as Copy 1, and the deleted line is gone.

  Record each check as seen or not seen.

- [ ] **Step 3: Run the whole-suite mutation campaign** in dedicated worktrees with `-m "slow or not slow"`, over every mutant listed in Tasks 1-4.

- [ ] **Step 4: Run the whole-branch review, then Codex xhigh on the PR**, rounds continuing until "VERDICT: READY TO MERGE".

- [ ] **Step 5: Check CI before merging.** CI, Site check and Replay report must succeed, not be skipped, on the full head SHA after `gh pr ready`.
