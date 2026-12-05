# Match the clocks: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: draft, revision 1 (2026-12-05), for Codex xhigh review.

**Goal:** Add the "Match the clocks" interactive to page 2, "One Clock Is Not Enough". The reader moves a candidate mass and compares each clock's predicted rate with its noise-free target, and so finds the mass–distance degeneracy by hand.

**Architecture:**
- A new library module, `src/clocks/_match_clocks.py`, builds the widget's payload from the demo_1d replay archive and `clocks.physics`. It also holds the widget's fixed text, a Python reference for the guess rules, and the function that prints the widget's HTML block.
- A classic script, `site/match-clocks.js`, holds a pure core, testable under Node, and a DOM layer that draws the widget.
- Page 2 gains an introduction, a hidden-until-initialised widget emitted by one `echo: false` / `output: asis` cell, and one bridging sentence.
- Page 3 gains one sentence.
- The rendered-site checks gain a page-2 widget check.

**Tech Stack:** Python 3.12+ with numpy (uv), pytest, Quarto 1.11.9, plain ES2020 JavaScript (no build step), Node 22 for tests only, Playwright (Chromium) for the one-time browser verification only.

**Spec:** `docs/plans/2026-12-05-match-the-clocks-design.md`, approved at revision 8. Read it in full before any task. The spec binds; this plan argues from it, and where they differ the spec wins.

## Global Constraints

- The widget makes no data requests and has no third-party runtime dependency. Its script is plain ES2020, a classic script (not an ES module), with no build step.
- Python is the only source of numbers. The payload comes from `assets/replays/demo_1d.npz` and `clocks.physics`, and the script holds no physical constants.
- The targets are the truth's noise-free rates. Text never calls them "readings". They are "target rates".
- "Within the noise" means |predicted − target| ≤ σ, inclusive, on the unrounded value. It is a display rule, never called a statistical test.
- Weak-field rule: a guess is outside the model if, at any of the three clocks, whether in use or not, m / r > weak_field_limit / 2. That limit is `clocks.physics.WEAK_FIELD_LIMIT` = 0.1.
- Distance is `Math.sqrt(dx * dx + d * d)` in JavaScript, matching `clocks.physics`. Never `Math.hypot`.
- The guess is two integer indices, i for position and j for mass. The canonical conversion is x = (i + i0) / 20 and M = (j + j0) / 2000, with i0 = -160, j0 = 10, i in 0..320 and j in 0..290. The payload carries these values. No code reads a decimal back from a slider.
- Agreement with Python: rates within 1e-12; guess states and weak-field flags exactly equal.
- The truth is never marked in the widget.
- No percentage, "outer" or "inner" appears in new page 2 or page 3 prose (`test_pages_2_and_3_name_the_contour_levels_in_order`).
- No new page source line contains `{=html}`, `<figure`, `<video`, `<source`, `<iframe`, `.mp4` or `{{< video`. The `{=html}` fence is built by library code (`test_no_page_has_unpinned_video_markup`).
- The new module defines no function whose name ends in `_figure`, and page 2's new cell is not a plot cell. Page 2 must keep exactly one plot cell (`test_f1_caption_says_how_it_was_computed`, `_is_plot_cell`).
- The widget's elements never use the classes `light-content`, `dark-content`, `figure-light` or `figure-dark`.
- Wording rulings from the story rewrite apply: no "exact" for grid computations, contours "about", relative plausibility, potential differences.
- Phone width: no horizontal scroll at 360 CSS px. The drag target is at least 44 CSS px. A vertical swipe on the strip scrolls the page (`touch-action: pan-y`).
- Colours come from `clocks._style.palette("light")` and `palette("dark")`, as CSS custom properties in `site/styles.css`. Roles:
  - `belief`: the guess, in-use bars, filled dots;
  - `belief_alt`: bars that miss;
  - `threshold`: the zero line and band edges;
  - `grid`: the band fill;
  - `muted`: clocks not in use;
  - `ink`, `background`, `rule`: as named.
- The public repository rule: no local absolute paths, names or emails in committed files.
- Commits use quoted heredoc messages (`<<'MSG'`), and each carries the `Co-Authored-By` trailer of the model that wrote it.
- The full local gate before each commit: `uv run ruff format --check .`, `uv run ruff check .`, and `uv run pytest`.

## Review Focus

The spec implies these failure modes, and they are the ones most likely to bite a reader. Each has a test in the named task.

1. **A drag that runs past either end of the strip**, or a pointer far above or below it. Expected: x clamps to index 0 or 320, and the guess stays valid. Test: `indexFromFraction` clamps (Task 2).
2. **Long sessions: more than 500 fitting guesses.** Expected: the oldest dots drop, re-saving a dot moves it to the newest end, and the summary counts only kept dots. Test: `test_dots_cap_and_recency` (Task 2).
3. **Unchecking every clock after saving fits.** Expected: every dot is hollow, and the summary says no clock is in use and claims no survivors. Test: `summaryText` with an empty in-use set (Task 2).
4. **The page with JavaScript off, or a script that fails to load.** Expected: only the introduction and the note show, and no dead control. Test: the rendered check requires the widget root to carry `hidden` and the note to sit outside it (Task 4). The browser check covers JavaScript off (Task 5).
5. **Theme switch while the widget is open.** Expected: colours follow Quarto's toggle with no reload. Test: the CSS palette pin covers both themes' selectors (Task 3). Task 5 toggles the theme in a browser.

---

## File map

| File | Responsibility | Task |
|---|---|---|
| `src/clocks/_match_clocks.py` (new) | payload, grid conversion, worked examples, Python reference rules, fixed text, HTML block | 1, 3 |
| `tests/test_match_clocks.py` (new) | payload, examples, reference rules, cutoff, fixed text, HTML block | 1, 3 |
| `site/match-clocks.js` (new) | pure core (`MatchClocksCore`) and DOM layer | 2, 3 |
| `tests/js/match_clocks_core_runner.js` (new) | Node harness: runs the core on a fixture and prints JSON | 2 |
| `tests/test_match_clocks_js.py` (new) | runs the harness under Node, compares with the Python reference | 2 |
| `site/styles.css` | widget styles and themed custom properties | 3 |
| `site/story/one-clock-is-not-enough.qmd` | introduction, cell, bridging sentence | 4 |
| `site/story/the-search.qmd` | one sentence | 4 |
| `site/_quarto.yml` | `resources` gains `match-clocks.js` | 4 |
| `scripts/check_site_figures.py` | `_match_clocks_failures` rendered check | 4 |
| `tests/test_check_site_figures.py` | tests for that check | 4 |
| `tests/test_site_figure_style.py` | `PAGE_CELLS` pin; geometry test extended | 4 |
| `tests/test_generated_assets.py` | resources pin extended | 4 |
| `.github/workflows/ci.yml`, `README.md` | Node setup and `CLOCKS_REQUIRE_NODE`; local note | 2 |

---

### Task 1: The payload, the grid and the Python reference rules

**Files:**
- Create: `src/clocks/_match_clocks.py`
- Test: `tests/test_match_clocks.py`

**Interfaces:**
- Consumes:
  - `clocks.viz.load_replay(path) -> Replay`;
  - `clocks._grid_posterior.clock_array_of(replay) -> ClockArray` and `CENTRE`;
  - `clocks.physics.clock_rates_batch(mass_positions, masses, clock_array)`;
  - `clocks.physics.WEAK_FIELD_LIMIT`.
- Produces:
  - `GRID_X_SCALE = 20`, `GRID_M_SCALE = 2000`, `ROW_STEP_COUNTS` as module constants.
  - `match_clocks_payload(replay: Replay) -> dict[str, object]`, JSON-serialisable, with exactly these keys:
    - `"clocks"`: a list of floats, the clock x positions;
    - `"track_offset"`: a float;
    - `"targets"`: a list of floats, the truth's noise-free rates in clock order;
    - `"sigma"`: a float;
    - `"weak_field_limit"`: a float;
    - `"centre"`: an int, the centre clock's index;
    - `"grid"`: `{"x": {"offset": -160, "scale": 20, "count": 321}, "m": {"offset": 10, "scale": 2000, "count": 291}}`;
    - `"examples"`: a list of three `{"i": int, "j": int}`.

    The key `"text"` is added in Task 3.
  - `x_of(i: int, payload) -> float` and `m_of(j: int, payload) -> float`: the canonical conversion.
  - `reference_rates(i, j, payload) -> list[float]`: through `clock_rates_batch`.
  - `reference_residuals(i, j, payload) -> list[float]`: (rate − target) / σ.
  - `reference_outside(i, j, payload) -> bool`: computes `m / sqrt(dx*dx + d*d) > limit / 2` at every clock.
  - `reference_state(i, j, in_use: tuple[bool, bool, bool], payload) -> str`: one of `"outside"`, `"none"`, `"fits"`, `"misses"`, checked in that order.
  - `classify(z: float) -> bool`: `abs(z) <= 1.0`.
  - `format_residual(z: float) -> str`: two decimals, rounded away from the cutoff, with a sign; zero is `"+0.00"`.

- [ ] **Step 1: Write the failing tests** in `tests/test_match_clocks.py`, with a module-scoped `replay` fixture loading `assets/replays/demo_1d.npz` (the pattern of `tests/test_worlds_figures.py:38`):

```python
def test_payload_matches_the_archive(replay):
    p = match_clocks_payload(replay)
    assert p["clocks"] == [-5.0, 0.0, 5.0]
    assert p["track_offset"] == 1.0
    assert p["sigma"] == replay.meta["noise_std"] == 0.005
    assert p["weak_field_limit"] == WEAK_FIELD_LIMIT
    assert p["grid"] == {"x": {"offset": -160, "scale": 20, "count": 321},
                         "m": {"offset": 10, "scale": 2000, "count": 291}}
    truth = np.asarray(replay.arrays["true_params"], dtype=float)
    expected = clock_rates_batch(truth[:1].reshape(1, 1), truth[1:], clock_array_of(replay))[0]
    assert p["targets"] == expected.tolist()
    assert json.loads(json.dumps(p)) == p

def test_grid_bounds_are_the_prior_box(replay):  # x_of(0) == -8, x_of(320) == 8, m_of(0) == 0.005, m_of(290) == 0.15
def test_box_edges_must_be_whole_grid_steps(replay):
    # a copy of the replay with prior_ranges [[-8.01, 8], ...] makes match_clocks_payload raise ValueError naming the edge
def test_canonical_conversion_is_exact_decimal(replay):
    p = match_clocks_payload(replay)
    assert x_of(112, p) == -2.4 and m_of(250, p) == 0.13
    assert reference_outside(112, 250, p) is False
    assert reference_outside(112, 251, p) is True
def test_examples(replay):
    p = match_clocks_payload(replay)
    (s1, s2, s3) = p["examples"]
    assert (x_of(s1["i"], p), x_of(s2["i"], p), x_of(s3["i"], p)) == (0.0, 0.0, -2.0)
    assert (m_of(s1["j"], p), m_of(s2["j"], p), m_of(s3["j"], p)) == (0.0185, 0.037, 0.083)
    centre_only = (False, True, False)
    assert reference_state(s1["i"], s1["j"], centre_only, p) == "misses"
    assert reference_residuals(s1["i"], s1["j"], p)[1] > 2.0
    assert reference_state(s2["i"], s2["j"], centre_only, p) == "fits"
    assert reference_state(s3["i"], s3["j"], centre_only, p) == "fits"
def test_reference_outside_agrees_with_physics(replay):
    # on every 7th grid index pair: reference_outside is True exactly when
    # clocks.physics.clock_rates raises PhysicsDomainError for that world
def test_acceptance_points(replay):
    p = match_clocks_payload(replay)
    i, j = 208, 182          # x = 2.40, M = 0.096
    assert (x_of(i, p), m_of(j, p)) == (2.4, 0.096)
    assert reference_state(i, j, (False, True, False), p) == "fits"
    assert reference_state(i, j, (False, True, True), p) == "fits"
    s3 = p["examples"][2]
    assert reference_state(s3["i"], s3["j"], (False, True, True), p) == "misses"
def test_classify_and_format_at_the_cutoff():
    nxt = math.nextafter
    assert classify(1.0) and classify(-1.0)
    assert not classify(nxt(1.0, 2.0)) and not classify(nxt(-1.0, -2.0))
    assert classify(nxt(1.0, 0.0))
    assert format_residual(1.0) == "+1.00"
    assert format_residual(nxt(1.0, 2.0)) == "+1.01"
    assert format_residual(-1.00116) == "-1.01"
    assert format_residual(0.0) == "+0.00"
def test_reachable_near_miss(replay):
    p = match_clocks_payload(replay)
    i, j = 109, 167          # x = -2.55, M = 0.0885
    z = reference_residuals(i, j, p)[1]
    assert 1.001 < z < 1.002
    assert format_residual(z) == "+1.01"
    assert reference_state(i, j, (False, True, False), p) == "misses"
```

- [ ] **Step 2: Run them to see them fail.**
  Run: `uv run pytest tests/test_match_clocks.py -q`
  Expected: an ImportError on `clocks._match_clocks`.
- [ ] **Step 3: Implement the module.**
  - **Example indices.** Step 2's mass is the centre-fit mass M = (M_t / r_t) · r(x), where r_t is the truth's centre distance; take the nearest j. Step 1's j is the nearest j to half of step 2's mass. Step 3 is at x = -2 (i = 120), with its own centre-fit mass.
  - **Box edges.** `match_clocks_payload` raises `ValueError` if `x_min * 20`, `x_max * 20`, `M_min * 2000` or `M_max * 2000` is not within 1e-9 of an integer.
  - **Formatting.** `format_residual` floors the magnitude to hundredths when `classify(z)` holds and ceils it otherwise, both computed on `abs(z) * 100`.
- [ ] **Step 4: Run them to see them pass.** Run the command from Step 2, expecting all to pass. Then run the full gate.
- [ ] **Step 5: Commit**: `git add src/clocks/_match_clocks.py tests/test_match_clocks.py`, with the message "Add the Match the clocks payload and reference rules".

---

### Task 2: The script's pure core, its Node tests, and CI

**Files:**
- Create: `site/match-clocks.js` (core only in this task), `tests/js/match_clocks_core_runner.js`, `tests/test_match_clocks_js.py`
- Modify: `.github/workflows/ci.yml`, `README.md:101`

**Interfaces:**
- Consumes: from Task 1, `match_clocks_payload`, `reference_rates`, `reference_residuals`, `reference_state`, `format_residual` and `classify`.
- Produces: a global `MatchClocksCore` object, also exported through `if (typeof module !== "undefined" && module.exports) module.exports = MatchClocksCore;`. Its members:
  - `xOf(i, p)` and `mOf(j, p)`, matching Task 1 exactly;
  - `rates(i, j, p) -> number[]`;
  - `residuals(i, j, p) -> number[]`;
  - `isOutside(i, j, p) -> boolean`;
  - `guessState(i, j, inUse, p) -> "outside" | "none" | "fits" | "misses"`;
  - `classify(z) -> boolean` and `formatResidual(z) -> string`, matching Task 1;
  - `indexFromFraction(f, count) -> int`: rounds `f * (count - 1)` and clamps to `0..count-1`;
  - `saveDot(dots, i, j) -> dots`: a new array; a re-saved key moves to the end; at most 500, oldest dropped;
  - `dotStates(dots, inUse, p) -> ("filled" | "hollow")[]`: filled only when `guessState` is `"fits"`;
  - `summaryText(dots, inUse, p, text) -> {saved: string, surviving: string}`. It fills Task 3's templates and covers the edge states in the spec's "State rules".

  The core never touches `document` or `window`. The file's DOM layer (Task 3) runs only `if (typeof document !== "undefined")`.

- [ ] **Step 1: Write the harness.**
  - `tests/js/match_clocks_core_runner.js` reads a fixture path from `process.argv[2]`, requires `../../site/match-clocks.js`, and evaluates every case.
  - It prints `JSON.stringify({rates, residuals, states, outside, formatted, classified, indices, dots, summaries})` to stdout.
  - The case shapes are whatever `tests/test_match_clocks_js.py` writes. That file is the one source of truth for the shapes.
- [ ] **Step 2: Write the failing tests** in `tests/test_match_clocks_js.py`.
  - **Node lookup.**
    - `NODE = shutil.which("node")`.
    - With no `node`, the tests call `pytest.fail` when `os.environ.get("CLOCKS_REQUIRE_NODE") == "1"`. Otherwise they call `pytest.skip("node not found; CI sets CLOCKS_REQUIRE_NODE=1 to require it")`.
    - A major version below 18 fails the same way.
  - **Fixture.** It is built from the Task 1 reference:
    - rates and residuals on every 5th (i, j) pair;
    - states and the outside flag on every grid pair for the in-use sets `(F,T,F)`, `(F,T,T)`, `(T,T,T)` and `(F,F,F)`;
    - every grid pair whose `m / r` at some clock lies within 1e-9 of `limit / 2`, including (112, 250) and (112, 251);
    - `formatResidual` and `classify` on `[1.0, -1.0, nextafter(1, 2), nextafter(1, 0), nextafter(-1, -2), 1.00116, -1.00116, 0.0, 0.004, -0.5]`.
  - **Assertions.**
    - Rates agree within 1e-12.
    - States, outside flags and formatted strings are equal.
    - `indexFromFraction(-0.5, 321) == 0`, `indexFromFraction(1.7, 321) == 320` and `indexFromFraction(0.35, 321) == 112`.
    - `test_dots_cap_and_recency`: saving 501 distinct keys keeps the last 500, and re-saving the first kept key moves it to the end.
    - `dotStates` with `inUse` all false is all `"hollow"`.
    - `summaryText` matches the expected strings, from Task 3's templates, for:
      - no dots;
      - one dot;
      - several dots with some survivors;
      - several dots with no survivors;
      - no clock in use.

    Until Task 3 adds `"text"`, the summary cases use a fixture `text` dict defined in the test. Task 3 switches them to the payload's.
- [ ] **Step 3: Run them to see them fail.**
  Run: `uv run pytest tests/test_match_clocks_js.py -q`
  Expected: the harness errors because `site/match-clocks.js` does not exist.
- [ ] **Step 4: Implement the core** in `site/match-clocks.js` as one IIFE that defines `MatchClocksCore`. Use `Math.sqrt(dx * dx + d * d)`.
- [ ] **Step 5: Run the tests to see them pass.** Then mutation-check one line: change `<=` to `<` in `classify`. Run with `PYTHONDONTWRITEBYTECODE=1`, confirm a red test, then restore the line and confirm `git status --porcelain` is empty.
- [ ] **Step 6: CI and README.**
  - In `ci.yml`, add an `actions/setup-node` step before "Install dependencies". Pin it to the action's latest release tag as an exact `vX.Y.Z` (`gh api repos/actions/setup-node/releases/latest --jq .tag_name`), with `node-version: "22"`.
  - Set `CLOCKS_REQUIRE_NODE: "1"` as `env` on both pytest steps.
  - In `README.md`, after line 101, add one sentence: the Node-based tests of `site/match-clocks.js` run when `node` (18 or later) is on the path and are skipped otherwise; CI requires them.
- [ ] **Step 7: Run the full gate, then commit**, with the message "Add the Match the clocks script core and its Node tests".

---

### Task 3: The widget: DOM layer, fixed text, HTML block and styles

**Files:**
- Modify: `src/clocks/_match_clocks.py`, `site/match-clocks.js`, `site/styles.css`, `tests/test_match_clocks.py`, `tests/test_match_clocks_js.py`

**Interfaces:**
- Consumes: Task 1's payload and Task 2's core.
- Produces:
  - `WIDGET_TEXT: dict[str, str]`, added to the payload as `"text"`.
  - `match_clocks_block(replay: Replay) -> str`: the full Markdown block the page cell prints.
  - Element ids that Task 4's rendered check uses: `match-clocks` (the widget root, which carries `hidden`), `match-clocks-data` (the `<script type="application/json">`) and `match-clocks-note` (inside `<noscript>`).
  - The script tag `<script src="../match-clocks.js" defer></script>`.

**Fixed text.** These strings go in `WIDGET_TEXT` verbatim. Placeholders in braces are filled by the script. A test pins every key.
- `heading`: "First, an example"
- `step1`: "A light mass right under the centre clock, at x = 0. The centre clock's bar sits right of the band: the guess predicts a faster rate than the target, because a lighter mass slows a clock less."
- `step2`: "The same position, with the mass raised until the centre clock's bar sits in the band. This guess fits the target within the noise."
- `step3`: "The mass moved to x = -2 and raised until the bar is back in the band. A heavier mass farther away also fits the centre clock's target within the band: two very different worlds, and both fit the one clock. Worlds that give a clock exactly the same rate come next, under “Two worlds, one reading”."
- `show_me`: "Show me". `show_me_label`: "Show me step {n}".
- `invite`: "Now try guesses of your own with the centre clock alone, and watch the dots on the map. Then put the right clock in use."
- `x_label`: "Position x". `m_label`: "Mass M". `x_value`: "x = {x}". `m_value`: "M = {m}".
- `rows_heading`: "Predicted rate minus target rate, in noise standard deviations σ". `band_note`: "The shaded band is ±1σ: a bar inside it is within the noise."
- `clock_label`: "Clock at x = {c}".
- `row_off`: "{z}σ, not in use". `row_fits`: "{z}σ, within the noise". `row_misses`: "{z}σ, misses".
- `map_heading`: "Guesses that fitted every clock in use". `clear`: "Clear dots". `cleared`: "Dots cleared."
- `state_outside`: "Outside the model: this guess puts a clock past the weak-field limit."
- `state_none`: "No clock in use. Put a clock in use to compare."
- `state_fits_one`: "Fits the clock in use, within the noise."
- `state_fits_many`: "Fits every clock in use, within the noise."
- `state_misses`: "Misses at least one clock in use."
- `example_announce`: "Step {n}: x = {x}, M = {m}. {state} {saved}"
- `saved_none`: "No saved fits yet."
- `saved_one`: "One saved fit, at x = {x}, M = {m}."
- `saved_many`: "{count} saved fits, x from {x0} to {x1}, M from {m0} to {m1}."
- `surviving_none_in_use`: "No clock in use, so no saved fit is checked."
- `surviving_zero`: "None of the saved fits fits the clocks in use."
- `surviving_one`: "One still fits the clocks in use, at x = {x}, M = {m}."
- `surviving_many`: "{count} still fit the clocks in use, x from {x0} to {x1}, M from {m0} to {m1}."
- `noscript`: "The interactive needs JavaScript. The figure under “Which worlds survive”, further down, asks the same question of a noisy reading."

Number formats: x to 2 decimals, M to 4, clock positions with `{c:g}`-style (`-5`, `0`, `5`). Negative numbers use an ASCII hyphen-minus.

- [ ] **Step 1: Write the failing Python tests.**
  - `test_widget_text_is_pinned`: compares `WIDGET_TEXT` with the list above.
  - `test_widget_text_avoids_banned_words`:
    - "reading" appears only in `noscript` and in `step3`'s quoted section title;
    - "exact" appears only in `step3`'s "exactly the same rate", which is about equal-ratio worlds, not a grid computation;
    - no value contains "%", "outer" or "inner".

    The positions in `step1` ("at x = 0") and `step3` ("to x = -2") equal `x_of` of the payload's examples, formatted with `:g`.
  - `test_block_shape`, which parses `match_clocks_block(replay)` with `html.parser` and checks:
    - the block starts with a line "```{=html}" and ends with "```";
    - it contains exactly one element with id `match-clocks`, carrying the `hidden` attribute;
    - its JSON script parses to `match_clocks_payload(replay)`, including `"text"`;
    - the `<noscript>` with `match-clocks-note` sits outside `#match-clocks`;
    - there is exactly one `<script src="../match-clocks.js" defer>`;
    - no element has a class in `{"light-content", "dark-content", "figure-light", "figure-dark"}`;
    - there is no `<figure>`;
    - the three buttons have `aria-label` "Show me step 1" to "Show me step 3";
    - the x slider is `type="range" min="0" max="320" step="1"` and the M slider is `min="0" max="290" step="1"`;
    - there is a live region with `role="status"` and `aria-live="polite"`;
    - no line of the block starts with four spaces. Indentation would turn HTML into a code block under `output: asis`.
  - `test_styles_pin_the_palette`: reads `site/styles.css` and finds the `#match-clocks` custom-property blocks for the light selectors (`.quarto-light #match-clocks`, `[data-bs-theme="light"] #match-clocks`) and the dark ones. It asserts each `--mc-<role>` value equals `palette(theme).<role>` for the roles in Global Constraints.
- [ ] **Step 2: Run them to see them fail**, with `uv run pytest tests/test_match_clocks.py -q`.
- [ ] **Step 3: Implement.**
  - **Python.** Add `WIDGET_TEXT`, add `"text"` to the payload, and write `match_clocks_block`. The HTML structure follows the spec's "What the reader sees". The block carries the JSON with `<` escaped as `<`.
  - **The script's DOM layer.** It finds `#match-clocks` and reads `#match-clocks-data`. Then it:
    - builds the strip SVG, rows, map, summary and status;
    - binds sliders, checkboxes, buttons, Clear dots and pointer events;
    - removes `hidden` last, after everything is built.
  - **Rules.**
    - **Sliders:** carry indices and set `aria-valuetext` to the formatted value.
    - **Drags:** use `indexFromFraction`, and update on each `pointermove` while captured.
    - **Status messages:** empty the region and write the new message in the next `requestAnimationFrame`.
    - **Clock-set changes**, from a checkbox or a "Show me" button: the status appends the surviving sentence.
    - **Example buttons:** announce with `example_announce`.
    - **The drag hit area:** an invisible circle whose radius in SVG units is recomputed from the rendered scale on each draw (a `ResizeObserver` on the strip), so it spans at least 44 CSS px.
  - **Styles.** Append to `site/styles.css`:
    - the custom properties for both themes, using the existing `[data-bs-theme=…]` / `.quarto-…` selector pairs;
    - a layout with no horizontal overflow at 360 px;
    - `touch-action: pan-y` on the strip;
    - 44 px minimum targets for buttons and checkbox rows.
  - **Node tests.** Switch `tests/test_match_clocks_js.py`'s summary cases to the payload's `text`.
- [ ] **Step 4: Run the tests to see them pass.** Run `uv run pytest tests/test_match_clocks.py tests/test_match_clocks_js.py -q`, then the full gate.
- [ ] **Step 5: Smoke-check in a browser before committing.** Write a scratch page (not committed) that loads `site/styles.css`, the printed block and the script from `file://`. Confirm in headless Chromium that:
  - the widget becomes visible;
  - pressing "Show me step 2" puts the status in "fits".

  The controller supplies Playwright.
- [ ] **Step 6: Commit**, with the message "Draw the Match the clocks widget".

---

### Task 4: Pages, configuration and the rendered check

**Files:**
- Modify:
  - `site/story/one-clock-is-not-enough.qmd`, `site/story/the-search.qmd`, `site/_quarto.yml`
  - `scripts/check_site_figures.py`
  - `tests/test_check_site_figures.py`, `tests/test_site_figure_style.py`, `tests/test_generated_assets.py`

**Interfaces:**
- Consumes: Task 3's `match_clocks_block`, the element ids and the script path.
- Produces: `_match_clocks_failures(page: str, path: Path) -> list[str]` in `check_site_figures.py`, called from `_page_failures` for page 2 only.

**Page 2 copy (verbatim).**

Insert this after the opening paragraph and before `## Two worlds, one reading`:

```markdown
## Match the clocks

Before reading on, try it. Here the clocks sit at x = -5, 0 and 5, each one
unit to the side of the line the mass lies on. Each clock has a target rate:
the rate the hidden mass gives it, without noise. A real reading is that rate
plus random noise whose standard deviation is the
[observation noise σ](../method/notation-and-glossary.qmd#term-sigma-obs), a
typical size rather than a bound: a single reading can land farther than σ
from the rate.

Below, you place a candidate mass on the line. Each clock you put in use
compares the rate your guess predicts with its target, in units of σ, and
counts a bar within one σ of zero as close. Some guesses are outside the
model: a mass too heavy for its distance from any of the three clocks would
push that clock past the
[weak-field limit](../method/notation-and-glossary.qmd#term-weak-field), and
the model refuses such a world even when that clock is not in use.

```{python}
#| echo: false
#| output: asis
from pathlib import Path

from clocks._match_clocks import match_clocks_block
from clocks.viz import load_replay

# A cell runs in its page's directory: the archive is two levels up.
print(match_clocks_block(load_replay(Path("../../assets/replays/demo_1d.npz"))))
```
```

The new cell runs before page 2's existing setup cell, so it imports what it needs itself. The setup cell, `_PAGE_2_SETUP`, and every other cell stay unchanged and in place.

In "Which worlds survive", after "The figure answers it for the first noisy reading in the demo's archive.", add: "It is the question the interactive above asked, now put to that noisy reading rather than to the noise-free target rates."

**Page 3 copy (verbatim).** After "How does a machine do what the last page did by hand?", add: "It makes the move the last page's interactive let you make, predicting each clock's rate for a guess and comparing, for many guesses at once, and weighs the guesses against each noisy reading in turn."

- [ ] **Step 1: Write the failing tests.**
  - **`test_site_figure_style.py`:**
    - `PAGE_CELLS["story/one-clock-is-not-enough.qmd"]` gains, as its first entry, `PinnedCell("#| echo: false\n#| output: asis", _PAGE_2_MATCH)`. `_PAGE_2_MATCH` is the new cell's program exactly as in the page copy above, comment line included.
    - Extend `test_page_2_fixed_geometry_is_the_archives` to require "Here the clocks sit at {positions}, each one unit to the side of the line the mass lies on." It must sit before `## Two worlds, one reading`, and that heading's position in the folded text must come after it.
  - **`test_generated_assets.py`:** the resources pin becomes `['    - "media/*.mp4"', '    - "media/*.png"', '    - "match-clocks.js"']`.
  - **`test_check_site_figures.py`:** tests for `_match_clocks_failures` against small synthetic HTML pages written to `tmp_path`. One passing page, then one failure per rule. Each failure names its rule:
    1. no `section#match-the-clocks` (Quarto's id for the new heading's section) whose `h2` text is "Match the clocks";
    2. the widget root missing or not `hidden`;
    3. zero or two `#match-clocks-data`;
    4. JSON that does not equal `match_clocks_payload(load_replay(demo_1d))`;
    5. no `<script src>` ending in `match-clocks.js`, or one that does not resolve to an existing file relative to the page;
    6. `#match-clocks-note` missing or inside the widget;
    7. a fixed intro sentence missing from the page's visible prose. The check holds the two introduction paragraphs' sentences and the "Which worlds survive" sentence as a tuple `MATCH_CLOCKS_PROSE` of exact strings, whitespace-folded.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement.**
  - Make the page edits exactly as above.
  - Add `"match-clocks.js"` to `_quarto.yml` resources.
  - Write `_match_clocks_failures` using the module's existing HTML parser. Text inside `hidden` subtrees is already excluded from `prose_text`, so the intro sentences are searched in visible prose.
- [ ] **Step 4: Render and check.**
  - Run the full gate.
  - Render with Quarto 1.11.9, which the controller supplies: `uv run --frozen quarto render site`. Use the controller's binary path.
  - Run `uv run --frozen python scripts/check_site_links.py`, `scripts/check_site_figures.py` and `scripts/check_site_story.py`. All must print OK.
  - Record the render time. The budget is unchanged: the new cell only reads the archive.
- [ ] **Step 5: Commit**, with the message "Put the Match the clocks interactive on page 2".

---

### Task 5: Browser verification on the rendered site

This task produces a report, not product code. Fixes it finds go back to the task that owns the code, as a fix round. The controller runs it, or dispatches it with Playwright (Chromium) on the rendered `_output`, served by `python -m http.server` from `site/_output`.

**Files:**
- Create: none committed. The Playwright script and screenshots stay in the controller's scratch directory.
- The report is posted on PR #36, with screenshots attached by the controller.

- [ ] **Step 1: Screenshots.** Take them in light and dark at 1280 px and at 360 px, before and after "Show me step 3". Check for no horizontal scrollbar at 360 px: `document.documentElement.scrollWidth <= 360`.
- [ ] **Step 2: Keyboard-only acceptance**, from the spec's "State rules":
  - Tab to the M and x sliders and use the arrow keys to reach (i = 120, j = 156) and (i = 208, j = 182) with only the centre clock in use.
  - Then check the right clock.
  - Record the summary text: one filled and one hollow, by the summary's words.
- [ ] **Step 3: Touch.** In a Chromium context with `hasTouch` at 360 px:
  - a horizontal drag on the strip moves the guess;
  - a vertical swipe starting on the strip scrolls the page;
  - the hit circle's rendered size is at least 44 CSS px.
- [ ] **Step 4: JavaScript off.** In a context with `javaScriptEnabled: false`, the introduction and the note show, and no widget control is visible.
- [ ] **Step 5: Theme toggle.** Click Quarto's theme toggle with the widget open. The `--mc-belief` computed value changes to the dark palette's.
- [ ] **Step 6: Accessibility tree.** Record:
  - the accessible names of the three buttons, both sliders (including `aria-valuetext`) and the checkboxes;
  - the status text after step 2, after step 3, and after step 2, Clear dots, step 2.
- [ ] **Step 7: Report**, posted on the PR: each check with pass or fail, and the evidence. The VoiceOver pass in the spec's Testing section is asked of the owner. The PR records its result, or that it was not done.

---

## Order and dependencies

Tasks 1 → 2 → 3 → 4 → 5 run strictly in order. Each consumes the previous task's interfaces.
