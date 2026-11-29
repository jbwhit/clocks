# "How Many Masses?" Seed Spread and One-Mass Case Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revised after Codex xhigh plan review rounds 1 (NOT YET at 04a7662), 2 (NOT YET at 03f4270), 3 (NOT YET at 32ecacf, no Blocking) and 4 (NOT YET at f89d981, no Blocking), round 5 (Codex and Gemini both NOT YET at a7b566d, no Blocking or Critical) round 6 (Codex and Gemini both NOT YET at a113cbe, no Blocking or Critical), round 7 (Gemini SOUND ENOUGH TO IMPLEMENT, Codex no Blocking or Important) and round 8 (Codex SOUND ENOUGH TO IMPLEMENT) at 87265b5, the gate; trail on pull request #31.

**Goal:** Replace page 7's single-run numbers with a 30-seed spread, plus four runs at ten times the particles, for the existing two-mass scenario and a new one-mass case, all computed at site build time.

**Architecture:**
- A new private module, `src/clocks/_model_study.py`, holds:
  - the two cases;
  - the runs;
  - a validated summary;
  - the sentence functions, which write every run-dependent sentence;
  - one figure builder.
- `site/story/how-many-masses.qmd` computes each case once per build, in a setup cell before any inline expression uses it. Its plot cells draw that object in both themes.
- The rendered-site checker gains page checks: alt text, no unsubstituted expressions, and the sentences present in order.

**Tech Stack:** Python (uv), NumPy, Matplotlib through `clocks._style`, Quarto 1.11.9 (Jupyter engine, inline `` `{python} …` ``), pytest.

**Spec:** `docs/plans/2026-11-28-how-many-masses-design.md` (approved by Codex xhigh at 6c1aec0), with its round-4 Minors folded in:
- Task 2's fixture medians differ from both extrema, and its test checks the full set and count of points;
- Task 3's Occam closing line reads "can be punished by arithmetic".

## Global Constraints

- **Scenarios.** Both read `clocks._demos.demo_model_comparison`'s `scenario()` and `MODEL_KS`, never copies of them.
  - Two masses: the demo's truth.
  - One mass: x = 1.5, M = 0.05.
  - Both: `scenario().n_observations` (80) observations and data seed `scenario().seed` (42), with the `InferenceConfig` defaults for controls and `PriorConfig(*scenario().prior_ranges)`.
- **Main runs:** inference seeds `range(30)`, at 2,000 particles.
- **Tenfold runs:** inference seeds `(100, 101, 102, 103)`, at 20,000 particles.
- **No public API change.** `clocks.__all__` and `clocks.viz.__all__` stay unchanged, and `UPGRADE_NOTE` in `tests/test_api.py` is untouched.
- **No prose literals.** Every run-dependent number or ranking word in the page's new prose comes from a sentence function. Probabilities are rounded with `format(p, ".2f")`, and particle counts written with `f"{n:,}"`.
- **No overclaiming.** Nothing calls a run "the answer", "the truth" or "exact"; no range is presented as a confidence interval or a recovery rate; and nothing claims a range beyond the observed minimum and maximum (spec, anti-goals).
- **House figure style:** light and dark renderings through `style(theme)` and `show(fig)`, colours only from `Palette` fields.
- **Gate before each commit:** `uv run ruff format --check .`, `uv run ruff check .`, `git diff --check`, `uv run pytest -q`; also `uv run pytest -q -m slow` when slow tests change. Never verify and commit in one call.
- **Public repo:** no absolute local paths in committed files.

## Review Focus

1. **A failed or malformed run.** `summarize` raises `ValueError` naming the first bad seed (Task 1) for:
   - a NaN, a negative value or one above 1;
   - a row not summing to 1;
   - no rows;
   - a seed count that differs from the row count;
   - a row width other than `len(MODEL_KS)`.
2. **A tie for the leading K within a run.** A run leads for the lowest K among its maxima (NumPy `argmax`). The docstring says so, and so does the Reproducibility page, for readers (Tasks 1 and 3).
3. **Values that round to 0.00 or 1.00.** The sentences say the values are rounded to two decimals and print `0.00` and `1.00`, never `0`, `1.0` or scientific notation (Task 1).
4. **Coincident values in the figure.** The two-mass case's four tenfold runs are all exactly 0 for K=1, and its thirty main runs are 0 there too. The four tenfold runs are drawn fully separate. The thirty main runs are laid out in rank order at evenly spaced positions, as translucent markers, so equal values read as a solid strip and never as one dot. That is a stated limit: 30 markers of readable size cannot be fully separated in one band. Every point lies inside the axes in both themes (Task 2).
5. **The site build on the CI runner.** About 2.5 min more render time, within `site-check.yml`'s 15-minute limit. The page's own render time is measured locally (Task 3), and the runner's full render time is recorded from the first ready run (After the tasks).

---

### Task 1: The study module: cases, runs, summary and sentences

**Files:**
- Create: `src/clocks/_model_study.py`
- Test: `tests/test_model_study.py`

**Interfaces:**
- Produces, in `clocks._model_study`:
  - **Constants:** `MAIN_SEEDS: tuple[int, ...] = tuple(range(30))`, `MAIN_PARTICLES = 2000`, `TENFOLD_SEEDS = (100, 101, 102, 103)`, `TENFOLD_PARTICLES = 20000`, `ONE_MASS_X = 1.5`, `ONE_MASS_M = 0.05`, `COUNT_WORDS = {1: "one mass", 2: "two masses", 3: "three masses"}`.
  - **`@dataclass(frozen=True) class Case`:** `name: str`, `truth: MassConfig`, `true_k: int`.
  - **`one_mass_case() -> Case`** (`name="one mass"`, `true_k=1`) and **`two_mass_case() -> Case`** (`name="two masses"`, `true_k=2`).
  - **`run_case(case: Case, seeds: Sequence[int], n_particles: int) -> NDArray[np.float64]`:** shape `(len(seeds), len(MODEL_KS))`, columns in `MODEL_KS` order. It simulates once, then gives one row per seed, `[result.posterior_by_model[k] for k in MODEL_KS]`, from `infer` on that one simulation's observations.
  - **`@dataclass(frozen=True) class Spread`:**
    - `seeds: tuple[int, ...]`, `n_particles: int`;
    - `rows: NDArray`, `median: NDArray`, `minimum: NDArray`, `maximum: NDArray`, the last three each of shape `(len(MODEL_KS),)`;
    - `led: tuple[int, ...]`, the number of rows whose argmax is each K, a tie going to the lowest K.
  - **`summarize(rows: NDArray, seeds: Sequence[int], n_particles: int) -> Spread`:** raises `ValueError` for every case in Review Focus 1. The messages:
    - `"no runs to summarize"`, checked first, before any shape check, so `summarize([], [], 1500)` raises it rather than an index error;
    - `f"{len(rows)} rows but {len(seeds)} seeds"`;
    - `f"rows have {width} columns, expected {len(MODEL_KS)}"`;
    - `f"seed {seed}: …"` for the first bad row (a non-finite value, a value outside `[0, 1]`, or a row sum more than `1e-9` from 1).
  - **`@dataclass(frozen=True) class CaseStudy`:** `case: Case`, `main: Spread`, `tenfold: Spread`.
  - **`study(case: Case) -> CaseStudy`:** `run_case(case, MAIN_SEEDS, MAIN_PARTICLES)`, then `run_case(case, TENFOLD_SEEDS, TENFOLD_PARTICLES)`, run serially (about 80 s per case), each summarized.
  - **The sentence functions** (exact copy below), and the archive check:
    - `spread_sentence(study: CaseStudy) -> str`;
    - `ranking_sentence(study: CaseStudy) -> str`;
    - `verdict_sentence(study: CaseStudy) -> str`;
    - `clip_sentence(study: CaseStudy, replay: Replay) -> str`;
    - `_check_clip_replay(study, replay)`.

**Exact copy.** `p(x)` means `format(x, ".2f")` and `N(s)` means `f"{s.n_particles:,}"`; indices 0, 1 and 2 are K = 1, 2 and 3 in `MODEL_KS` order.
- **`spread_sentence`,** for `s = study.main`:

  ```python
  f"Over {len(s.seeds)} runs with {N(s)} particles per candidate, the median estimated "
  f"probability, rounded to two decimals, was {p(s.median[0])} for one mass, "
  f"{p(s.median[1])} for two and {p(s.median[2])} for three; the runs ranged from "
  f"{p(s.minimum[0])} to {p(s.maximum[0])}, {p(s.minimum[1])} to {p(s.maximum[1])} "
  f"and {p(s.minimum[2])} to {p(s.maximum[2])}."
  ```
- **`ranking_sentence`,** with `m = study.main.led` and `t = study.tenfold.led`:

  ```python
  f"One mass led in {m[0]} of the {len(study.main.seeds)} runs, two masses in {m[1]} "
  f"and three in {m[2]}; with {N(study.tenfold)} particles, in {t[0]}, {t[1]} and "
  f"{t[2]} of {len(study.tenfold.seeds)}."
  ```
- **`verdict_sentence`:**
  - When exactly one K led every run at both budgets: `f"Every run, at both budgets, ranked {COUNT_WORDS[k]} first."`
  - Otherwise: `f"The runs disagree on which count ranks first: {listed} each led in at least one run."` Here `listed` joins `COUNT_WORDS[k]` for every K with a lead at either budget, in K order, as "a and b" for two and "a, b and c" for three: for example `"one mass, two masses and three masses each led in at least one run."`
- **`clip_sentence`:**

  ```python
  f"The animated run above, inference seed {replay.meta['seed']}, ended at {p(c2)} for "
  f"two masses and {p(c3)} for three; the {len(s.seeds)} runs below, at the same "
  f"budget, ranged from {p(s.minimum[1])} to {p(s.maximum[1])} for two masses."
  ```

  `c2` and `c3` are the replay's last `model_posterior` row at the positions of K = 2 and K = 3 in its `model_ks`, looked up by value, never by a fixed index. `s = study.main`.
- **`_check_clip_replay` raises `ValueError` unless:**
  - `replay.meta["demo"] == "demo_model_comparison"`;
  - `replay.meta["n_particles"] == study.main.n_particles`, compared with the study's value, never with a literal `2000`;
  - `replay.meta["n_observations"] == scenario().n_observations`;
  - `study.case.true_k == 2`.

  `clip_sentence` calls it first.

- [ ] **Step 1: Confirm notebook-order substitution on the pinned Quarto.**
  - Install Quarto 1.11.9 into a scratch directory, outside the repository, from its GitHub release tarball for this platform.
  - Render a throwaway `.qmd` outside the repository with `uv run --frozen --project <repository root> <that quarto> render <file>`, as CI does. `--project` is needed, since `uv` finds no `pyproject.toml` outside the repository. The file holds:
    - a cell setting `x = 0.123456`;
    - text holding `` `{python} format(x, ".2f")` ``;
    - a second cell setting `y = x * 2`;
    - text holding `` `{python} format(y, ".2f")` ``;
    - two plot cells with `renderings: [light, dark]`, each drawing a trivial figure inside `for theme in THEMES: with style(theme) as colors:` and calling `show(fig)`. Both give `fig-cap` as a two-entry list of identical strings, which `test_cell_gives_one_identical_caption_per_rendering` requires. The first gives `fig-alt` as one string, and the second as a two-entry list of identical strings.
  - Expected:
    - the HTML holds `0.12` and `0.25` in that order, and no `{python}`;
    - for each cell, whether both rendered images carry the alt text.
  - Record which `fig-alt` form puts the alt on both renderings. The page (Task 3) uses that form, and `tests/test_site_figure_style.py` pins it as two equal entries if it is the list form. Record also the HTML attribute the alt lands in, which Task 3's check (b) reads.
  - If substitution fails, stop and report. Do not change approach.
- [ ] **Step 2: Write the failing tests** in `tests/test_model_study.py`.
  - **Two helpers** build fixtures from hand-made rows:
    - `_study(main_rows, tenfold_rows, main_particles=1500, tenfold_particles=12000, case=two_mass_case())` builds a `CaseStudy` through `summarize` itself, with `seeds=range(len(rows))`. Its default budgets are deliberately not the real ones, so a hardcoded `2,000` or `20,000` fails;
    - `_replay(posterior_last_row, **meta)` builds an object with `.meta` and `.arrays` (`model_ks`, `model_posterior`). Its `model_posterior` has a distinct earlier row before the last, so reading the first row fails.
  - **`test_summarize_reports_each_candidates_median_extremes_and_leads`:**
    - Rows `[[0.7, 0.2, 0.1], [0.5, 0.3, 0.2], [0.9, 0.08, 0.02], [0.1, 0.2, 0.7]]` give `median == [0.6, 0.2, 0.15]`, `minimum == [0.1, 0.08, 0.02]` and `maximum == [0.9, 0.3, 0.7]`.
    - The leads are `led == (3, 0, 1)`, so a K=3 win is counted.
  - **`test_summarize_counts_a_tie_for_the_lower_count`:** the row `[0.0, 0.5, 0.5]` gives `led == (0, 1, 0)`.
  - **`test_summarize_refuses_a_failed_or_malformed_run`**, parametrized. A valid row `[0.6, 0.3, 0.1]` with seed 7 comes first, then the bad row with seed 9. The message must contain `"seed 9"`. The bad rows:
    - `[nan, 0.5, 0.5]`;
    - `[-0.1, 0.1, 1.0]`, only the lower bound;
    - `[0.5, 0.2, 0.2]`, the sum;
    - `[1.0 + 5e-10, 0.0, 0.0]`, which only the upper bound catches, since its sum is within `1e-9`.

    Also parametrized, each matching its exact message: no rows; three rows with two seeds; and rows of width 2.
  - **`test_spread_sentence_is_the_exact_copy`:**
    - Main rows have distinct values in every cell, with medians from different source rows per K.
    - A second case uses main values `0.004` and `0.996`, so `0.00` and `1.00` appear.
    - The expected sentences are written out as literals in the test.
  - **`test_ranking_sentence_is_the_exact_copy`:** 10 main rows whose leads are `(6, 3, 1)` and 7 tenfold rows whose leads are `(0, 2, 5)`, all six counts distinct. The expected literal includes `12,000` and `of 7`.
  - **`test_verdict_sentence_follows_the_leads`**, parametrized:
    - every row led by K=1 at both budgets gives `"Every run, at both budgets, ranked one mass first."`;
    - the leads `(0, 30, 0)` and `(0, 3, 1)` give `"The runs disagree on which count ranks first: two masses and three masses each led in at least one run."`;
    - the leads `(6, 3, 1)` and `(0, 2, 5)` give `"The runs disagree on which count ranks first: one mass, two masses and three masses each led in at least one run."`;
    - every row led by K=2 at both budgets gives `"Every run, at both budgets, ranked two masses first."`, and by K=3 the same with "three masses".
  - **`test_clip_sentence_compares_the_clip_with_the_main_range`:**
    - `_replay(...)` with `model_ks=(2, 3, 1)` and a last posterior row of `(0.123, 0.877, 0.0)`, so a fixed index fails, plus `seed=7`, `demo="demo_model_comparison"`, `n_particles=1500` (the fixture study's) and `n_observations=80`. It gives `seed 7`, `0.12`, `0.88` and the main K=2 range, verbatim.
    - Parametrized cases with another demo, another particle count, another observation count, and `one_mass_case()` each raise `ValueError`.
  - **`test_cases_reuse_the_demos_scenario`:**
    - `np.testing` comparisons: `two_mass_case().truth.positions` against `scenario().true_params[:2].reshape(2, 1)`, and its `masses` against `scenario().true_params[2:]`.
    - With `monkeypatch` replacing `clocks._demos.demo_model_comparison.scenario` by one returning a `Scenario` whose `seed` is 7 and `n_observations` 9, `run_case` (with `simulate` and `infer` recorded) simulates with seed 7 and 9 observations. A module that copied the constants fails.
    - `one_mass_case().truth.positions == [[1.5]]`, `masses == [0.05]`.
    - The `true_k` values are 2 and 1.
  - **`test_run_case_wires_seeds_budget_data_and_settings`:**
    - `monkeypatch` replaces both `clocks._model_study.simulate` and `clocks._model_study.infer` with recorders.
    - The `infer` recorder returns `{1: 0.2, 2: 0.3, 3: 0.5}` for seed 5 and `{1: 0.1, 2: 0.6, 3: 0.3}` for seed 8.
    - `run_case(two_mass_case(), (5, 8), 321)` returns exactly `[[0.2, 0.3, 0.5], [0.1, 0.6, 0.3]]`, so repeating the first result fails.
    - `simulate` was called once, with:
      - `seed == 42` and `n_observations == 80` (literals);
      - the case's truth;
      - `noise.observation_std == 0.005`;
      - the demo's clock array, compared with `np.testing` on `positions` and with `==` on `track_offset`, since these dataclasses hold arrays and `==` between instances raises.
    - `infer` saw:
      - seeds `[5, 8]` and `n_particles` 321;
      - `n_masses == (1, 2, 3)`;
      - `prior.position_range == (-8.0, 8.0)` and `prior.mass_range == (0.005, 0.15)`;
      - the default controls;
      - the `simulate` result's observations object, for both calls.
      - `clock_array` the same object `simulate` was given (`is`), and `noise.observation_std` equal to it, for both calls.
  - **`test_study_runs_both_budgets_with_their_seeds`:** `monkeypatch` replaces `run_case` with a recorder returning distinct valid rows per call. The calls are exactly `[(case, tuple(range(30)), 2000), (case, (100, 101, 102, 103), 20000)]`, written as literals, not through the module's constants. `study.main` and `study.tenfold` hold those runs' summaries, in that order.
  - **`@pytest.mark.slow test_each_case_runs_on_a_small_block`**, parametrized over both cases. `rows = run_case(case, range(5), 2000)` has shape `(5, 3)`, finite values and rows summing to 1 within `1e-9`. Then:
    - for one mass, `summarize(...).median[0] > median[1] > median[2]`;
    - for two masses, `median[0] < 1e-3`.
- [ ] **Step 3: Run them to see them fail.** Run `uv run pytest -q tests/test_model_study.py`. Expected: collection fails with `ModuleNotFoundError: clocks._model_study`.
- [ ] **Step 4: Implement `src/clocks/_model_study.py`** to the interfaces above.
  - `run_case` builds its configurations as `docs/plans/2026-11-28-how-many-masses-probe.py` does, importing `infer` and `simulate` into the module namespace so the tests can patch them.
  - `summarize` validates before computing anything, row by row in seed order.
- [ ] **Step 5: Run the tests to see them pass.** Run `uv run pytest -q tests/test_model_study.py` and `uv run pytest -q -m slow tests/test_model_study.py`. Expected: all pass.
- [ ] **Step 6: Full gate, then commit.** Commit `src/clocks/_model_study.py` and `tests/test_model_study.py` with the message "Add the model-comparison seed study for page 7".

### Task 2: The spread figure

**Files:**
- Modify: `src/clocks/_model_study.py`
- Modify: `tests/test_site_figure_style.py`, to add `"src/clocks/_model_study.py"` to `LIBRARY_DRAWING_MODULES`
- Test: `tests/test_model_study.py`

**Interfaces:**
- Consumes: `CaseStudy`, `Spread` and `MODEL_KS` (Task 1); `Palette` (`clocks._style`).
- Produces `model_spread_figure(study: CaseStudy, colors: Palette) -> Figure`, at `figsize=(7.5, 4.2)` (a 750 × 420 image):
  - **Axes:**
    - one band per K, centred at x = K itself (1, 2, 3, never the column index), with ticks labelled `K = 1`, `K = 2`, `K = 3`; the true K's label gets `" (true)"`;
    - `ylim(-0.05, 1.05)` and the y label `"posterior probability"`;
    - `xlim(0.5, 3.5)`; each K's points all lie inside its own band, `[K - 0.45, K + 0.45]`, so a group never crosses the midpoint to the next K.
  - **The main runs:** `colors.belief` circles (`marker="o"`, `markersize=4`, `alpha=0.6`). They are laid out in rank order, independently for each K: the run with the r-th smallest value (stable sort) sits at `K - 0.38 + 0.48 * r / (n - 1)`, and a lone run (`n == 1`) sits at `K - 0.14`. Distinct values show the distribution's shape left to right; equal values form an evenly spaced strip (about 3 pixels apart at 30 runs).
  - **The medians:** one `colors.ink` horizontal line per K, from `K - 0.38` to `K + 0.10`.
  - **The tenfold runs:** `colors.belief_alt` diamonds (`marker="D"`, `markersize=5`, `markeredgewidth=0`, opaque), run `i` at `K + 0.18 + 0.08 * i`, so the last sits at `K + 0.42`. At the page's 100 dpi, adjacent centres are about 16 pixels apart and a diamond's fill is about 10 wide, leaving about 6 pixels between edges. The gap from a group's last diamond to the next K's first circle (0.20 units) is wider than the gap between the budgets within one K (0.08), so each group reads as its own.
  - **The caption and the alt text** both say that the circles are the main runs, ranked by value within each count, so that coincident runs form a strip, and that the diamonds are the four runs at ten times the particles.
  - **A figure legend,** above the axes and outside them: `fig.legend(..., loc="outside upper center", ncol=3, frameon=False)`. `style()` turns on constrained layout (`figure.constrained_layout.use`), which reserves the space for an `outside` legend, so no `subplots_adjust` is used. It names `f"{n} runs, {N:,} particles"`, `"median"` and `f"{n10} runs, {N10:,} particles"`, from the study, and so covers no point.
  - **The x label** is `"number of masses"`.
  - **Artists.** One `Line2D` per group per K, nine in all, made with `ax.plot(..., linestyle="none")` for the two marker groups. Their gids are `f"main-runs-{K}"`, `f"medians-{K}"` and `f"tenfold-runs-{K}"`, so `tests/_figure_artists.py`'s `one()` finds each.
  - **Capacity.** `model_spread_figure` raises `ValueError` if `study.tenfold` has more than 4 runs, since its layout holds four diamonds per band.

- [ ] **Step 1: Write the failing tests.**
  - **`test_the_figure_draws_exactly_the_studys_values`:**
    - The fixture, through Task 1's `_study`, has 5 main rows and 4 tenfold rows. Every value differs across candidates and budgets, each K's median comes from a different source row, and each median differs from its minimum and maximum.
    - The test reads each artist with `one(fig, gid)` and asserts, per K:
      - **The main runs.** Their `(x, y)` pairs, sorted by x, equal `zip(K - 0.38 + 0.48 * r / 4 for r in range(5), sorted(column))`, so the values and their rank-order positions are pinned together.
      - **The tenfold runs.** Their `(x, y)` pairs are `(K + 0.18 + 0.08 * i, tenfold.rows[i, k_index])` for `i` in 0 to 3, so the budgets cannot overlap.
      - **The median.** Its x data are exactly `[K - 0.38, K + 0.10]`, and its y data are both `main.median[k_index]`.
      - **The marker groups.** Both have `get_linestyle() == "None"`. The main runs have `alpha == 0.6` and `get_markersize() == 4`. The tenfold runs have `alpha` of `None` or `1.0` and `get_markersize() == 5`.
      - **Every artist draws.** `tests/_figure_artists.py`'s `assert_shown(artist, "marks")` holds for the six marker artists, and `assert_shown(artist, "line")` for the three medians. Each median also has `get_linestyle() == "-"` and `get_linewidth() > 0`. So hiding an artist, zeroing a marker size or blanking the median stroke fails.
      - **The frame.** `tuple(fig.get_size_inches()) == (7.5, 4.2)`, `ax.get_ylabel() == "posterior probability"`, `list(ax.get_xticks()) == [1, 2, 3]`, `ax.get_xlim() == (0.5, 3.5)` and `ax.get_ylim() == (-0.05, 1.05)`.
      - **The bands.** Every x lies within `[K - 0.45, K + 0.45]` for its own K.
    - Five tenfold rows raise `ValueError`.
  - **`test_the_figure_labels_its_counts_and_truth`:**
    - The fixture of 5 main rows at 1,500 particles and 4 tenfold rows at 12,000 gives legend texts `"5 runs, 1,500 particles"`, `"median"` and `"4 runs, 12,000 particles"`.
    - The tick labels are `"K = 1"`, `"K = 2 (true)"` and `"K = 3"` for `two_mass_case()`, and `"K = 1 (true)"`, `"K = 2"` and `"K = 3"` for `one_mass_case()`.
    - The x label is `"number of masses"`. After `fig.canvas.draw()`, in display coordinates, the legend's bounding box lies above the axes' (`legend.y0 >= axes.y1`) and inside the figure (`legend.y1 <= fig.bbox.y1`), since `show` saves without `bbox_inches` and would clip it.
  - **`test_the_figure_uses_its_palette_roles`**, in both `style("light")` and `style("dark")`: the main runs' colour equals `colors.belief`, the tenfold runs' colour `colors.belief_alt`, and the medians' colour `colors.ink`, with markers `"o"` and `"D"`.
  - **`test_coincident_runs_stay_visible`**, in both themes, after `fig.canvas.draw()`:
    - The fixture's tenfold rows are all `[0.0, 0.5, 0.5]`, and its 30 main rows are all 0 for K=1.
    - In display coordinates (`ax.transData`), adjacent tenfold points per K leave at least 3 pixels between marker edges. The width subtracted is the marker's drawn fill: `MarkerStyle("D")`'s path, transformed by its own `get_transform()`, then `get_extents().width * markersize * dpi / 72`, plus the line's `markeredgewidth * dpi / 72` (0 here). So a spacing of 0.05 fails. The test also asserts `markeredgewidth == 0`.
    - Adjacent main points per K are at least 1.5 pixels apart (centre to centre), so a shrunken spacing fails, and a lone run sits at `K - 0.14`.
    - Every point lies strictly inside the axes' x and y limits.
- [ ] **Step 2: Run them to see them fail.** Run `uv run pytest -q tests/test_model_study.py -k "figure or coincident"`. Expected: `ImportError` for `model_spread_figure`.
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
- Produces the page's variables, each defined in a code-folded setup cell, never a plot cell, before any inline expression or plot cell uses it:
  - `one_mass = study(one_mass_case())`;
  - `two_masses = study(two_mass_case())`;
  - `clip_replay = load_replay(Path("../../assets/replays/demo_model_comparison.npz"))`, as `site/story/beyond-point-masses.qmd` reads its archive.

**The page, in order.**
1. **"The question behind the question":** unchanged.
2. **A new section, "One mass".**
   - **The framing:** these runs show how the *estimated* probabilities vary with SMC randomness for one fixed dataset. Both budgets are finite-particle estimates.
   - **Why the larger models can fit about as closely:** splitting the mass among nearby, ordered positions, each above the prior's mass floor.
   - **Then:**
     - the setup cell for `one_mass`;
     - its plot cell (code-folded; `renderings: [light, dark]`; `fig-cap` as a two-entry list of identical strings; `fig-alt` in the form Task 1, Step 1 recorded, the same text for both renderings);
     - then, as one paragraph: `` `{python} spread_sentence(one_mass)` `` `` `{python} ranking_sentence(one_mass)` `` `` `{python} verdict_sentence(one_mass)` ``.
3. **"Occam's razor, automatic," rewritten per the spec.**
   - It keeps the point that the models are not nested.
   - It explains that evidence averages the likelihood over each model's prior, on its ordered, weak-field-valid support, and that this *can* lower a larger model's evidence. The staircase is the illustration.
   - The "vast regions … the data reject" clause goes.
   - It keeps the link `[prior](../method/notation-and-glossary.qmd#term-prior)`, the page's only link to that glossary entry, which `scripts/check_site_links.py` requires. Every link the page has today stays.
   - It ends "Complexity isn't punished by rule; it can be punished by arithmetic."
4. **A section, "Two masses".**
   - K=1 is out by misfit, not by the razor.
   - Then the setup cell for `two_masses` and `clip_replay`.
   - The clip `<figure>` and its `#demo-model-comparison-text` description stay exactly as they are.
   - Then `` `{python} clip_sentence(two_masses, clip_replay)` ``.
   - The plot cell for `two_masses`.
   - Then, as one paragraph: `` `{python} spread_sentence(two_masses)` `` `` `{python} ranking_sentence(two_masses)` `` `` `{python} verdict_sentence(two_masses)` ``.
   - The geometric note.
   - The closing sentence, exactly: "These runs leave the exact posterior ranking of two masses against three open."
   - Physical values in the new prose are written only in these forms: `$x = 1.5$`, `$M = 0.05$` and the retained `$x = 3.0$`.
5. **Removed:** the "Run it live" cell and the "Two runs, two answers" callout.

Each plot cell's executable body (after its `#|` option lines) is exactly the following, with `<obj>` the case's object and nothing else, no imports included. Imports and assignments live in the setup cells.

```python
for theme in THEMES:
    with style(theme) as colors:
        fig = model_spread_figure(<obj>, colors)
        show(fig)
```

- [ ] **Step 1: Write the failing source guards in `tests/test_site_figure_style.py`.**
  - **`test_page_7_computes_each_study_before_using_it`:**
    - In source order, the page holds:
      1. the `one_mass` setup cell;
      2. the `one_mass` plot cell;
      3. the three `one_mass` inline expressions;
      4. the `two_masses` setup cell, which also assigns `clip_replay`;
      5. the clip figure;
      6. the `clip_sentence(two_masses, clip_replay)` expression;
      7. the `two_masses` plot cell;
      8. the three `two_masses` inline expressions.
    - Each inline expression is matched whole.
    - The assignments sit at a cell's top level, outside any loop. The check walks every `ast.Name` with `Store` context in every `{python}` cell (`ast.walk`, not only `tree.body`), so a reassignment inside a loop or block fails.
    - Each plot cell's executable body equals the four-line form above, compared as text after its `#|` lines, so `model_spread_figure(study(...), colors)` fails.
    - Each of `one_mass`, `two_masses` and `clip_replay` is assigned exactly once in the page, at a setup cell's top level, with exactly the expression the Interfaces block gives.
    - No expression or figure call names the other case's object.
  - **`test_page_7_new_prose_has_no_number_literal`:**
    - The scope is the text from the "One mass" heading to the end. It excludes the clip description `div`, the clip's `{=html}` block, every `{python}` cell and every inline expression. Whitespace is normalized to single spaces before every check here and in the next test, with case preserved, so the allowed physical values and the closing sentence are compared verbatim. Only the forbidden-phrase check of the next test casefolds.
    - The three allowed physical values (`$x = 1.5$`, `$M = 0.05$`, `$x = 3.0$`) are removed first.
    - What remains matches none of:
      - `\d*\.\d+`, any decimal;
      - `\d+\s*/\s*\d+`, any fraction, spaced or not;
      - `\d+(?:\.\d+)?\s*\\?%`, a percent, with or without TeX's backslash;
      - `\d+(?:\.\d+)?[eE][-+]?\d+`, scientific notation (`9e-1`);
      - `\d+\s+of\s+(?:the\s+)?\d+`, a hardcoded count of runs (`3 of 4`).
    - A table of strings shows each pattern catching `0.64`, `.35`, `2/3`, `1 / 3`, `40%`, `$40\%$`, `9e-1` and `3 of 4`, and passing the allowed values.
  - **`test_page_7_new_prose_makes_no_exact_claim`:** in the same scope:
    - the prose holds none of "is the answer", "the right answer", "the true posterior", "confidence interval" and "recovery rate";
    - it holds the closing sentence exactly once, verbatim;
    - it holds "can be punished by arithmetic";
    - "exact posterior" appears only in that closing sentence.
  - **The existing pins:**
    - the embed, caption, description and `_sentences_model_comparison` pins stay as they are;
    - `PLOT_PAGES` keeps the page.
- [ ] **Step 2: Write the failing checker tests in `tests/test_check_site_figures.py`**, against `figure_failures` on a fixture output directory.
  - **The three checks, added to `scripts/check_site_figures.py`:**
    - **(a)** No visible text on any `.html` page, listed in `EXPECTED_FIGURES` or not, contains `{python}`.
    - **(b)** `EXPECTED_ALT = {"story/how-many-masses.html": (one_mass_alt, two_masses_alt)}` gives each plot figure's alt, in plot order, skipping the clip. Both renderings of the n-th plot must carry exactly the n-th string.
    - **(c)** `EXPECTED_PROSE = {"story/how-many-masses.html": (...)}`: patterns for the sentences in rendered order, built from Task 1's exact copy:
      1. spread, ranking and verdict for one mass;
      2. the clip sentence;
      3. spread, ranking and verdict for two masses.

      Each probability is `(?:0\.\d{2}|1\.00)`, each count `\d+`, and each particle count `\d{1,3}(?:,\d{3})*`. The verdict pattern matches either verdict form, for any count words. The patterns must be found in visible text, in order, without overlap.
    - **Visible text.** `_FigureParser.texts` records only elements with an `id`, so the checks use a new visible-text stream. It holds all text outside `hidden`, `aria-hidden="true"`, `<script>` and `<style>` elements, and outside any closed `<details>` (Quarto's code fold is one; `_FigureParser`'s `_is_marked_hidden` already treats a `<details>` without `open` as hidden) and any `<pre>`. Ordinary paragraphs and visible inline `<code>` are included, because Pandoc renders a leaked expression as `<code>{python} spread_sentence(one_mass)</code>`.
    - **Sentences only in prose.** The prose patterns (c) match only text outside `<code>`, so a sentence is never satisfied by code.
    - **Failure messages.** Check (b) reports one failure per rendering, `f"{page}: figure {index} {theme}-content: alt {actual!r}, expected {expected!r}"`, following `_plot_failures`'s per-rendering form. `index` is the figure's position among all of the page's figures, clips included, as `_figure_list_failures` numbers them (figures 1 and 3 on page 7); the n-th `EXPECTED_ALT` string goes with the n-th plot. Check (c) reports `f"{page}: prose {i}: not found in order"` for the first sentence it cannot match, and stops there.
    - **Manifest validation.** `figure_failures` reports a failure, not a silent skip, for:
      - an `EXPECTED_ALT` or `EXPECTED_PROSE` key that is not in `EXPECTED_FIGURES`;
      - an `EXPECTED_ALT[page]` whose length differs from that page's count of `Fig("plot", …)` entries. This is one failure, `f"{page}: {len(alts)} alt strings for {plots} plots"`, and the page's per-plot alt checks are then skipped, never raising.
    - **The existing `autouse` fixture.** `one_expected_page` in `tests/test_check_site_figures.py` patches only `EXPECTED_FIGURES`. It is extended to set `EXPECTED_ALT` and `EXPECTED_PROSE` to `{}` as well, so the existing tests keep their meaning.
  - **The fixtures:**
    - **Two valid pages**, each reporting no failures: one with the unanimous verdict before the clip and the disagreeing one after it, and one the other way round. Both use the right prose (including `2,000` and `20,000`), alts and figures.
    - **One fixture per defect**, each asserting exactly the failure list given:
      - a `{python}` left on an unlisted page, and separately on the listed page 7, each in Pandoc's real form, `<code>{python} spread_sentence(one_mass)</code>`, beside otherwise valid prose: one failure each;
      - a wrong alt on the light rendering only, then on the dark only: one failure each;
      - the two plots' alts swapped: four failures, for figures 1 and 3 (the checker numbers every figure, the clip included), light then dark for each;
      - an empty alt on one rendering: one failure;
      - one case's spread sentence deleted: one failure;
      - a spread sentence and a ranking sentence swapped: one failure;
      - malformed probabilities `1.87`, `0.5` and `0.123`, each in its own fixture: one failure each;
      - a key missing from `EXPECTED_FIGURES`, parametrized over `EXPECTED_ALT` and `EXPECTED_PROSE`; an `EXPECTED_ALT` entry with one string for two plots; and one with three strings for two plots: one failure each.
    - **A sentence found only where the prose check must not look**, as five separate fixtures, each holding one exclusion and nothing else, each reporting one prose failure:
      - an element with a `hidden` attribute;
      - an element with `aria-hidden="true"`;
      - visible inline `<code>…</code>`, with no `<pre>` and no `<details>`;
      - a `<pre>…</pre>`, with no `<code>` and no `<details>`;
      - a closed `<details><p>…</p></details>` (no `open` attribute and no class), with no `<pre>` and no `<code>`.
    - **Code blocks may show source.** A `<pre>` and a closed `<details>`, each holding the text `{python}`, are not reported by check (a).
    - **The page-7 fixtures use the real patterns.** `tests/test_check_site_figures.py` captures `REAL_PROSE = check_site_figures.EXPECTED_PROSE["story/how-many-masses.html"]` at import, before `one_expected_page` patches the module. The valid pages and the prose-defect fixtures (deleted, swapped, malformed) patch `EXPECTED_PROSE` to `{PAGE: REAL_PROSE}`. So a weakened real pattern fails them.
    - **The real manifests are pinned** (in `tests/test_site_figure_style.py`):
      - `EXPECTED_ALT` and `EXPECTED_PROSE` hold `"story/how-many-masses.html"`;
      - `EXPECTED_ALT`'s two strings equal the page's two `fig-alt` values;
      - `EXPECTED_PROSE["story/how-many-masses.html"]` has exactly seven patterns.
      - The real patterns reject malformed sentences: a probability of `1.87`, `0.5` or `0.123`, and a particle count of `2000` without its comma, each by `fullmatch`.
      - Pattern i fully matches sentence i of `[spread(one), ranking(one), verdict(one), clip(two), spread(two), ranking(two), verdict(two)]`. Those sentences are built by Task 1's functions on fixture studies, once with the unanimous verdict first and once with it second, compared as two strict ordered lists, not a pairwise `zip`. So a deleted, extra or reordered pattern fails. A third list, whose disagreeing verdict names three counts (`a, b and c`), checks the verdict pattern against both disagreeing forms.
- [ ] **Step 3: Run them to see them fail.** Run `uv run pytest -q tests/test_site_figure_style.py tests/test_check_site_figures.py`. Expected: the new tests fail.
- [ ] **Step 4: Rewrite the page, and update the figure manifest.** Rewrite `site/story/how-many-masses.qmd` as above, filling `EXPECTED_ALT` from its `fig-alt` values. Set `EXPECTED_FIGURES["story/how-many-masses.html"]` to `(Fig("plot", 420), Fig("clip", 420, "demo_model_comparison"), Fig("plot", 420))`.
- [ ] **Step 5: Implement checks (a)–(c)** in `scripts/check_site_figures.py`, reusing `_FigureParser`'s text and hiding logic, and add their failures to `figure_failures`.
- [ ] **Step 6: Update the Reproducibility page and its pin.**
  - In `site/reproduce/reproducibility.qmd`, replace the sentences about the "executed cell … 25-observation, 400-particle calculation". The new sentences describe the two fixed-data studies, naming for each case:
    - 80 observations and data seed 42;
    - 30 runs at 2,000 particles (inference seeds 0–29) and 4 at 20,000 (seeds 100–103);
    - that they are computed at each build;
    - that a run counts as led by the count with the highest estimated probability, a tie going to the smaller count.
  - Rewrite the following "neither number" sentence so it names the estimates it refers to: the clip's endpoint and each run's estimate.
  - Keep the archive sentence ("its final estimate is K=2: 0.3990 and K=3: 0.6010") and the sentence on horizon and budget.
  - Update `tests/test_generated_assets.py`'s pins to the new sentences.
- [ ] **Step 7: Run the unit suite to see it pass.** Run `uv run pytest -q`. Expected: all pass.
- [ ] **Step 8: Render, check and time it.**
  - From `site/`, run `uv run --frozen <quarto 1.11.9> render` (the whole site, which also redraws the clips on a first build).
  - Then, from `site/` again, run `time uv run --frozen <quarto 1.11.9> render story/how-many-masses.qmd` with the clip media already fresh, and record that as the page's time.
  - From the repository root, run `uv run --frozen python scripts/check_site_links.py` and `uv run --frozen python scripts/check_site_figures.py`. Expected: both pass, the second printing `Figure contract OK: 10 pages, 19 figures checked.`
  - Open the rendered page in both themes and confirm that the figures, the alt text and the inline sentences read correctly.
- [ ] **Step 9: Full gate, then commit.** Commit with the message "Rebuild page 7 on seed spreads, with a one-mass case".

### Task 4: The single-seed tests (audit T3)

**Files:**
- Modify: `tests/test_api.py`, at `test_infer_model_comparison_returns_model_probabilities` and `test_model_comparison_result_to_dict_includes_nested_results`

**Interfaces:** none.

- [ ] **Step 1: Change the inference test.** Replace `assert result.best_model == 2` with:
  - `result.posterior_by_model[1] < 1e-3`;
  - `abs(sum(result.posterior_by_model.values()) - 1) < 1e-9`;
  - `result.best_model == max(result.posterior_by_model, key=result.posterior_by_model.get)`.
- [ ] **Step 2: Change the serialization test.**
  - Replace `assert payload["best_model"] == 2` with `assert payload["best_model"] == result.best_model`.
  - Add, with `other = 3 if result.best_model != 3 else 2`: `dataclasses.replace(result, best_model=other).to_dict()["best_model"] == other`. That result type is a frozen dataclass (`src/clocks/results.py`). A serializer hardcoded to either 2 or 3 then fails on every platform.
- [ ] **Step 2b: Add `test_infer_model_comparison_reports_the_posteriors_argmax`.** It uses `monkeypatch` to replace `clocks.api.build_model_comparison` with a stand-in:
  - `update` is a no-op;
  - `evidence()` returns `{"posterior": {1: 0.1, 2: 0.2, 3: 0.7}, "log_evidence": {1: -3.0, 2: -2.0, 3: -1.0}}`;
  - `filters` is `{}`.

  `infer` on a two-observation simulation then reports `best_model == 3`, so a winner hardcoded to 2 fails.
- [ ] **Step 3: Show each assertion catches its breakage.** Make each mutation, then restore it and confirm `git status --porcelain` shows only `tests/test_api.py`:
  - **`best_model`'s `max` changed to `min`** in `src/clocks/api.py`. Run `uv run pytest -q tests/test_api.py`. Expected: the inference test and the argmax test fail.
  - **`best_model=2` hardcoded** there. Expected: the argmax test fails.
  - **`"best_model": self.best_model` changed to `"best_model": 2`** in `src/clocks/results.py`. Expected: the serialization test fails.
- [ ] **Step 4: Full gate, then commit.** Commit with the message "Assert what model comparison reliably delivers, not one seed's pick".

### After the tasks (coordinator)

When the pull request is marked ready:
- record the "Render site" step's duration from the first `Site check` run on the implementation head;
- record the page's local render time (Task 3, Step 8);
- state both in the pull request body.
