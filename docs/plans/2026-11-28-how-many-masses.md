# "How Many Masses?" Seed Spread and One-Mass Case Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace page 7's single-run numbers with a 30-seed spread, plus four runs at ten times the particles, for the existing two-mass scenario and a new one-mass case, all computed at site build time.

**Architecture:**
- A new private module, `src/clocks/_model_study.py`, holds:
  - the two cases;
  - the runs;
  - a summary object;
  - the sentence functions;
  - one figure builder.
- `site/story/how-many-masses.qmd` computes each case once per build, then draws it in both themes and writes its prose by inline expressions from that same object.
- The rendered-site checker gains alt-text, substitution and prose-pattern checks for the page.

**Tech Stack:** Python 3.14 (uv), NumPy, Matplotlib through `clocks._style`, Quarto 1.11.9 (Jupyter engine, inline `` `{python} …` ``), pytest.

**Spec:** `docs/plans/2026-11-28-how-many-masses-design.md` (approved by Codex xhigh at 6c1aec0), with its round-4 Minors folded in here:
- Task 2's fixture median differs from both extrema, and its test checks the full set and count of points;
- Task 3's Occam closing line reads "can be punished by arithmetic".

## Global Constraints

- **Scenarios.** Both read `clocks._demos.demo_model_comparison`'s `scenario()` and `MODEL_KS`, never copies of them.
  - Two masses: the demo's truth.
  - One mass: x = 1.5, M = 0.05.
  - Both: 80 observations and data seed 42 (`scenario().seed`, `scenario().n_observations`), with the `InferenceConfig` defaults for controls.
- **Main runs:** inference seeds `range(30)`, at 2,000 particles.
- **Tenfold runs:** inference seeds `(100, 101, 102, 103)`, at 20,000 particles.
- **No public API change.** `clocks.__all__` and `clocks.viz.__all__` stay unchanged, and `UPGRADE_NOTE` in `tests/test_api.py` is untouched.
- **No prose literals.** Every probability in the page's new prose comes from a sentence function, rounded with `format(p, ".2f")`. No probability literal appears in the page outside the clip's description `div` (`#demo-model-comparison-text`), whose numbers are the archive's and are already checked.
- **No overclaiming.** Nothing calls any run "the answer", "the truth" or "exact"; no range is presented as a confidence interval or a recovery rate; and nothing claims a range beyond the observed minimum and maximum (spec, anti-goals).
- **House figure style:** light and dark renderings through `style(theme)` and `show(fig)`, colours only from `Palette` fields.
- **Gate before each commit:** `uv run ruff format --check .`, `uv run ruff check .`, `git diff --check`, `uv run pytest -q`; also `uv run pytest -q -m slow` when slow tests change. Never verify and commit in one call.
- **Public repo:** no absolute local paths in committed files.

## Review Focus

1. **A row of NaN, or one that does not sum to 1** (a failed run). `summarize` raises `ValueError` naming the seed. It never draws or reports a partial spread (Task 1).
2. **A tie for the leading K within a run.** A run leads for the lowest K among its maxima (NumPy `argmax`), and the docstring says so. A test pins a tie (Task 1).
3. **Values that round to 0.00 or 1.00.** The sentences print them as `0.00` and `1.00`, never `0` or `1.0`, and never with scientific notation. A test pins the format (Task 1).
4. **The tenfold markers in the dark theme.** They must be told apart from the main dots in both themes: a different marker shape and a different `Palette` role, asserted in the figure test (Task 2).
5. **The site build on the CI runner.** About 2.5 min more render time, within `site-check.yml`'s 15-minute limit. The pull request states the measured local render time of the page and the runner's full render time from the first ready run (Task 3).

---

### Task 1: The study module: cases, runs, summary and sentences

**Files:**
- Create: `src/clocks/_model_study.py`
- Test: `tests/test_model_study.py`

**Interfaces:**
- Produces, in `clocks._model_study`:
  - `MAIN_SEEDS: tuple[int, ...] = tuple(range(30))`, `MAIN_PARTICLES = 2000`, `TENFOLD_SEEDS = (100, 101, 102, 103)`, `TENFOLD_PARTICLES = 20000`, `ONE_MASS_X = 1.5`, `ONE_MASS_M = 0.05`.
  - `@dataclass(frozen=True) class Case`: `name: str`, `truth: MassConfig`, `true_k: int`.
  - `one_mass_case() -> Case` (`name="one mass"`, `true_k=1`) and `two_mass_case() -> Case` (`name="two masses"`, `true_k=2`).
  - `run_case(case: Case, seeds: Sequence[int], n_particles: int) -> NDArray[np.float64]`: shape `(len(seeds), len(MODEL_KS))`, columns in `MODEL_KS` order, each row `[result.posterior_by_model[k] for k in MODEL_KS]` from `infer` on the case's fixed simulation.
  - `@dataclass(frozen=True) class Spread`:
    - `seeds: tuple[int, ...]`, `n_particles: int`;
    - `rows: NDArray`, `median: NDArray`, `minimum: NDArray`, `maximum: NDArray`, the last three each of shape `(3,)`;
    - `led: tuple[int, ...]`, the number of rows whose argmax is each K.
  - `summarize(rows: NDArray, seeds: Sequence[int], n_particles: int) -> Spread`.
  - `@dataclass(frozen=True) class CaseStudy`: `case: Case`, `main: Spread`, `tenfold: Spread`.
  - `study(case: Case) -> CaseStudy`: runs both budgets, serially (measured at about 80 s per case).
  - The sentence functions (exact copy below):
    - `spread_sentence(study: CaseStudy) -> str`;
    - `ranking_sentence(study: CaseStudy) -> str`;
    - `clip_sentence(study: CaseStudy, clip_posterior: Sequence[float]) -> str`.

**Exact copy.** `p(x)` means `format(x, ".2f")`; `n` is `len(spread.seeds)`; `N` is `spread.n_particles` written with `:,`; `K1, K2, K3` index `MODEL_KS` order.
- `spread_sentence`: `f"Over {n} runs with {N} particles per candidate, the median probability was {p(med1)} for one mass, {p(med2)} for two and {p(med3)} for three; the runs ranged from {p(lo1)} to {p(hi1)}, {p(lo2)} to {p(hi2)} and {p(lo3)} to {p(hi3)}."`, for `study.main`.
- `ranking_sentence`: `f"One mass led in {a} of the {n} runs, two masses in {b} and three in {c}; with {N10} particles, in {a10}, {b10} and {c10} of {n10}."`. The counts are `study.main.led` and `study.tenfold.led`, and `N10` and `n10` are `study.tenfold`'s.
- `clip_sentence`: `f"The animated run above, inference seed 42, ended at {p(clip2)} for two masses and {p(clip3)} for three; at the same budget, the {n} runs below ranged from {p(lo2)} to {p(hi2)} for two masses."`, where `clip2` and `clip3` are `clip_posterior`'s K=2 and K=3 entries, and the range is `study.main`'s.

- [ ] **Step 1: Confirm inline substitution on the pinned Quarto.**
  - Install Quarto 1.11.9 into a scratch directory, outside the repository, from its GitHub release tarball for this platform.
  - With that binary, render a throwaway `.qmd`, outside the repository, whose one cell sets `x = 0.123456` and whose text holds `` `{python} format(x, ".2f")` ``.
  - Expected: the HTML contains `0.12` and no `{python}`.
  - If substitution fails, stop and report. Do not change approach.
- [ ] **Step 2: Write the failing tests** in `tests/test_model_study.py`:
  - **`test_summarize_reports_each_candidates_median_and_extremes`:** rows `[[0.7, 0.2, 0.1], [0.5, 0.3, 0.2], [0.9, 0.08, 0.02]]` give `median == [0.7, 0.2, 0.1]`, `minimum == [0.5, 0.08, 0.02]`, `maximum == [0.9, 0.3, 0.2]` and `led == (3, 0, 0)`.
  - **`test_summarize_counts_a_tie_for_the_lower_count`:** the row `[0.0, 0.5, 0.5]` leads for K=2.
  - **`test_summarize_refuses_a_failed_run`:** parametrized over `[nan, 0.5, 0.5]` and `[0.5, 0.2, 0.2]` (sum 0.9). It raises `ValueError`, and the message names the seed.
  - **`test_spread_sentence_is_the_exact_copy`** and **`test_ranking_sentence_is_the_exact_copy`:**
    - Hand-made `CaseStudy` values give the sentences above verbatim.
    - The first case is a study in which K=2 leads every main run and K=3 leads two of four tenfold runs (`led == (0, 30, 0)` and `(0, 2, 2)`).
    - A second case includes values `0.004` and `0.996`, so `0.00` and `1.00` appear.
  - **`test_clip_sentence_compares_the_clip_with_the_main_range`:** `clip_posterior=(0.0, 0.399, 0.601)` gives `0.40`, `0.60` and the main K=2 range.
  - **`test_cases_reuse_the_demos_scenario`:**
    - `two_mass_case().truth` equals the demo's `true_params` split as `MassConfig`.
    - `one_mass_case().truth` is `positions == [[1.5]]` and `masses == [0.05]`.
    - Each `true_k` is set.
  - **`test_run_case_returns_one_normalized_row_per_seed`:** `run_case(two_mass_case(), (0, 1), 200)` has shape `(2, 3)`, its rows sum to 1 within `1e-9`, and every value is finite.
  - **`@pytest.mark.slow test_the_one_mass_staircase_holds_on_a_small_block`:** `summarize(run_case(one_mass_case(), range(5), 2000), …)` has `median[0] > median[1] > median[2]`.
- [ ] **Step 3: Run them to see them fail.** Run `uv run pytest -q tests/test_model_study.py`. Expected: collection fails with `ModuleNotFoundError: clocks._model_study`.
- [ ] **Step 4: Implement `src/clocks/_model_study.py`** to the interfaces above.
  - `run_case` simulates once per call with `SimulationConfig(clock_array=scenario().clock_array, ground_truth=case.truth, noise=NoiseConfig(scenario().noise_std), n_observations=scenario().n_observations, seed=scenario().seed)`.
  - It infers per seed with `InferenceConfig(..., prior=PriorConfig(*scenario().prior_ranges), n_particles=n_particles, n_masses=MODEL_KS, seed=seed)`, exactly as `docs/plans/2026-11-28-how-many-masses-probe.py` does.
  - `summarize` validates with `np.isfinite` and `abs(row.sum() - 1) <= 1e-9`.
- [ ] **Step 5: Run the tests to see them pass.** Run `uv run pytest -q tests/test_model_study.py` and `uv run pytest -q -m slow tests/test_model_study.py`. Expected: all pass.
- [ ] **Step 6: Full gate, then commit.** Commit `src/clocks/_model_study.py` and `tests/test_model_study.py` with the message "Add the model-comparison seed study for page 7".

### Task 2: The spread figure

**Files:**
- Modify: `src/clocks/_model_study.py`
- Modify: `tests/test_site_figure_style.py`, to add `"src/clocks/_model_study.py"` to `LIBRARY_DRAWING_MODULES`
- Test: `tests/test_model_study.py`

**Interfaces:**
- Consumes: `CaseStudy`, `Spread` and `MODEL_KS` (Task 1); `Palette` (`clocks._style`).
- Produces `model_spread_figure(study: CaseStudy, colors: Palette) -> Figure`, at `figsize=(7.5, 4.2)` (a 750 × 420 image, the page default):
  - x positions 1, 2, 3, labelled `K = 1`, `K = 2`, `K = 3`; the true K's label gets `" (true)"`;
  - the y axis runs from 0 to 1, labelled `"posterior probability"`;
  - the main runs are `colors.belief` circles, jittered sideways by a fixed `np.random.default_rng(0)` within ±0.18;
  - each median is a short horizontal `colors.ink` line, from `k - 0.25` to `k + 0.25`;
  - the tenfold runs are `colors.belief_alt` diamonds, offset to `k + 0.32`;
  - a legend names "30 runs, 2,000 particles", "median" and "4 runs, 20,000 particles", the counts read from the study;
  - each artist group gets a gid: `main-runs`, `medians`, `tenfold-runs`.

- [ ] **Step 1: Write the failing test `test_the_figure_draws_exactly_the_studys_values`.**
  - The fixture `CaseStudy` has 5 main rows and 4 tenfold rows.
  - Every value differs across candidates and budgets, and each K's median differs from its minimum and maximum (round-4 Minor).
  - The test reads the plotted points back by gid and asserts, per K:
    - the multiset of main-run y values equals that column of `main.rows`, and there are 5 of them;
    - the tenfold y values equal that column of `tenfold.rows`, and there are 4;
    - the median line's y equals `main.median[k]`;
    - every point's x lies within its K's band.
  - It also asserts that main and tenfold artists differ in marker and colour, in both `style("light")` and `style("dark")` (Review Focus 4).
- [ ] **Step 2: Run it to see it fail.** Run `uv run pytest -q tests/test_model_study.py::test_the_figure_draws_exactly_the_studys_values`. Expected: `ImportError` for `model_spread_figure`.
- [ ] **Step 3: Implement `model_spread_figure`, and register the module.** Add the module to `LIBRARY_DRAWING_MODULES`, so `test_every_figure_builder_module_is_scanned` and `test_library_drawing_code_has_no_unstyled_colour` cover it.
- [ ] **Step 4: Run the tests to see them pass.** Run `uv run pytest -q tests/test_model_study.py tests/test_site_figure_style.py`. Expected: all pass.
- [ ] **Step 5: Full gate, then commit.** Commit with the message "Draw page 7's seed spread in the house style".

### Task 3: The page, its guards, the rendered checks and provenance

**Files:**
- Modify:
  - `site/story/how-many-masses.qmd`
  - `site/reproduce/reproducibility.qmd` (the "Model-comparison runs" paragraph)
  - `scripts/check_site_figures.py`
  - `tests/test_site_figure_style.py`
  - `tests/test_generated_assets.py`
  - `tests/test_check_site_figures.py`

**Interfaces:**
- Consumes everything in Tasks 1 and 2.
- The page defines `one_mass = study(one_mass_case())` and `two_masses = study(two_mass_case())`, each in the plot cell that draws it, before its `for theme in THEMES:` loop.

**The page, in order.**
1. **"The question behind the question":** unchanged.
2. **A new section on one mass.** It says why the larger models can fit about as closely: splitting the mass among nearby, ordered positions, each above the prior's floor. Then:
   - its plot cell (code-folded; `renderings: [light, dark]`; the same `fig-cap` and `fig-alt` for both renderings), which computes `one_mass` and draws `model_spread_figure(one_mass, colors)`;
   - `` `{python} spread_sentence(one_mass)` `` and `` `{python} ranking_sentence(one_mass)` ``.
3. **"Occam's razor, automatic," rewritten per the spec.**
   - It keeps the point that the models are not nested.
   - It explains how prior averaging *can* lower evidence, with the staircase as the illustration.
   - The "vast regions … the data reject" clause goes.
   - It ends "Complexity isn't punished by rule; it can be punished by arithmetic."
4. **A two-mass section.**
   - K=1 is out by misfit.
   - The clip `<figure>` and its `#demo-model-comparison-text` description stay exactly as they are; its pinned numbers are the archive's.
   - Then `` `{python} clip_sentence(two_masses, clip_posterior)` ``, where `clip_posterior` is the archive's last `model_posterior` row, in `MODEL_KS` order, read with `load_replay` the way `site/story/beyond-point-masses.qmd` reads its archive.
   - The plot cell for `two_masses`, then `` `{python} spread_sentence(two_masses)` `` and `` `{python} ranking_sentence(two_masses)` ``.
   - The geometric note.
   - The conclusion: "not one; between two and three, the runs disagree". It makes no claim about the exact ranking.
5. **Removed:** the "Run it live" cell and the "Two runs, two answers" callout.

- [ ] **Step 1: Write the failing guards in `tests/test_site_figure_style.py`.**
  - **`test_page_7_prose_comes_from_its_studies`:** the page source holds, in this order:
    - one cell assigning `one_mass = study(one_mass_case())` and calling `model_spread_figure(one_mass, colors)`;
    - the two `one_mass` inline expressions;
    - the `clip_sentence(two_masses, clip_posterior)` expression;
    - one cell assigning `two_masses = study(two_mass_case())` and calling `model_spread_figure(two_masses, colors)`;
    - the two `two_masses` inline expressions.

    Each inline expression is matched whole, and no inline expression or figure call names the other case's object.
  - **`test_page_7_has_no_probability_literal_outside_the_clip_description`:** outside `#demo-model-comparison-text`, the page's prose (code cells and inline expressions excluded) matches no `\b[01]?\.\d+\b` and no `\d+%`.
  - **`test_page_7_makes_no_exact_claim`:** the prose holds none of "the answer", "the truth", "exact posterior", "confidence interval" or "recovery rate", and does hold "can be punished by arithmetic".
  - **The existing pins, updated:**
    - `PLOT_PAGES` keeps the page;
    - the embed, caption and description pins stay;
    - `_sentences_model_comparison` stays.
- [ ] **Step 2: Write the failing checker tests in `tests/test_check_site_figures.py`, for three new checks in `scripts/check_site_figures.py`:**
  - **(a) Visible text:** no rendered page's visible text contains `{python}`.
  - **(b) Alt text:** for `story/how-many-masses.html`, both renderings of each plot carry the same non-empty `alt`, equal to that cell's `fig-alt`. That alt is read from `EXPECTED_ALT: dict[str, tuple[str, ...]]`, a new constant beside `EXPECTED_FIGURES`.
  - **(c) Prose patterns:** the page's visible text, outside hidden, `aria-hidden` and folded-code elements, holds each sentence of `EXPECTED_PROSE: dict[str, tuple[re.Pattern[str], ...]]`. Each pattern is the exact copy of a Task 1 sentence with every `p(…)` as `[01]\.\d\d` and every count as `\d+`.

  Fixture HTML pages show each check failing on:
  - a leftover `{python}`;
  - a missing, empty or mismatched alt;
  - a sentence missing from the page, or present only in a hidden element.
- [ ] **Step 3: Run them to see them fail.** Run `uv run pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py`. Expected: the new tests fail.
- [ ] **Step 4: Rewrite the page, and update the figure manifest.** Rewrite `site/story/how-many-masses.qmd` as above. Set `EXPECTED_FIGURES["story/how-many-masses.html"]` to `(Fig("plot", 420), Fig("clip", 420, "demo_model_comparison"), Fig("plot", 420))`.
- [ ] **Step 5: Implement the three checks** in `scripts/check_site_figures.py`, reusing `_FigureParser`'s text and hiding logic, and add their failures to `figure_failures`.
- [ ] **Step 6: Update the Reproducibility page and its pin.**
  - In `site/reproduce/reproducibility.qmd`, replace the sentences about the "executed cell … 25-observation, 400-particle calculation" with the two fixed-data studies. For each case they name:
    - 80 observations and data seed 42;
    - 30 runs at 2,000 particles (inference seeds 0–29) and 4 at 20,000 (seeds 100–103);
    - that they are computed at each build.
  - Keep the archive sentence ("its final estimate is K=2: 0.3990 and K=3: 0.6010") and the sentence on horizon and budget.
  - Update `tests/test_generated_assets.py`'s pin to the new sentences.
- [ ] **Step 7: Run the unit suite to see it pass.** Run `uv run pytest -q`. Expected: all pass.
- [ ] **Step 8: Render, check and time it.**
  - Run `quarto render site` with the Step-1 Quarto 1.11.9 binary.
  - Then run `uv run python scripts/check_site_figures.py`. Expected: `Figure contract OK: 10 pages, 19 figures checked.`
  - Record the page's render time.
  - Open the rendered page in both themes and confirm the figures and the inline sentences read correctly.
- [ ] **Step 9: Full gate, then commit.** Commit with the message "Rebuild page 7 on seed spreads, with a one-mass case".

### Task 4: The single-seed test (audit T3)

**Files:**
- Modify: `tests/test_api.py`, at `test_infer_model_comparison_returns_model_probabilities` and `test_model_comparison_result_to_dict_includes_nested_results`

**Interfaces:** none.

- [ ] **Step 1: Change the inference test.** Replace `assert result.best_model == 2` with:
  - `result.posterior_by_model[1] < 1e-3`;
  - `abs(sum(result.posterior_by_model.values()) - 1) < 1e-9`;
  - `result.best_model == max(result.posterior_by_model, key=result.posterior_by_model.get)`.
- [ ] **Step 2: Change the serialization test.** Replace `assert payload["best_model"] == 2` with `assert payload["best_model"] == result.best_model`.
- [ ] **Step 3: Show both still catch a breakage.**
  - Temporarily make `best_model` return `min(...)` in place of `max(...)`, wherever `ModelComparison` computes it (`src/clocks/inference.py`).
  - Run `uv run pytest -q tests/test_api.py`. Expected: the inference test fails.
  - Restore it, and confirm `git status --porcelain` shows only `tests/test_api.py`.
- [ ] **Step 4: Full gate, then commit.** Commit with the message "Assert what model comparison reliably delivers, not one seed's pick".
