# Match the clocks: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: approved, revision 8 (2026-12-05). Codex xhigh plan round 7 on revision 7: SOUND ENOUGH TO IMPLEMENT, with four Minor findings, folded in here.
- Revision 2 took in Codex xhigh plan round 1: NOT YET SOUND, with one Critical, five Important and three Minor findings, all accepted.
- Revision 3 took in round 2: NOT YET SOUND, with two Critical, five Important and three Minor findings, all accepted.
- Revision 4 took in round 3: NOT YET SOUND, with one Critical, four Important and two Minor findings, all accepted.
- Revision 5 took in round 4: NOT YET SOUND, with four Important findings and one Minor, all accepted.
- Revision 6 took in round 5: NOT YET SOUND, with four Important and two Minor findings, all accepted. It also took in the Gemini escalation review of revision 5.
- Revision 7 took in round 6: NOT YET SOUND, with five Important findings and one Minor, all accepted.
- Revision 8 folds in round 7's four Minor findings.
- The fixed text moves to Task 1, so Task 2 can rely on it.
- The rest of round 1's fixes are in the task text.

**Goal:** Add the "Match the clocks" interactive to page 2, "One Clock Is Not Enough". The reader moves a candidate mass and compares each clock's predicted rate with its noise-free target, and so finds the mass–distance degeneracy by hand.

**Architecture:**
- A new library module, `src/clocks/_match_clocks.py`, builds the widget's payload from the demo_1d replay archive and `clocks.physics`. It holds:
  - the payload, including the widget's fixed text;
  - a Python reference for the guess rules;
  - the function that prints the widget's HTML block.
- A classic script, `site/match-clocks.js`, holds a pure core, testable under Node, and a DOM layer that draws the widget.
- Page 2 gains:
  - an introduction;
  - a widget that stays hidden until initialised, emitted by one `echo: false` / `output: asis` cell;
  - one bridging sentence.
- Page 3 gains one sentence.
- The rendered-site checks gain a page-2 widget check.

**Tech Stack:** Python 3.12+ with numpy (uv), pytest, Quarto 1.11.9, plain ES2020 JavaScript (no build step), Node 22 for tests only, Playwright (Chromium) for the one-time browser verification only.

**Spec:** `docs/plans/2026-12-05-match-the-clocks-design.md`, approved at revision 8. Read it in full before any task. The spec binds; this plan argues from it, and where they differ the spec wins.

## Global Constraints

- The widget makes no data requests and has no third-party runtime dependency. Its script is plain ES2020, a classic script (not an ES module), with no build step.
- Python is the only source of numbers and text. The payload comes from `assets/replays/demo_1d.npz`, `clocks.physics` and `WIDGET_TEXT`. The script holds no physical constants and no reader-facing sentence.
- The targets are the truth's noise-free rates. Text never calls them "readings". They are "target rates".
- "Within the noise" means |predicted − target| ≤ σ, inclusive, on the unrounded value. It is a display rule, never called a statistical test.
- Weak-field rule: a guess is outside the model if, at any of the three clocks, whether in use or not, m / r > weak_field_limit / 2. That limit is `clocks.physics.WEAK_FIELD_LIMIT` = 0.1.
- Distance is `Math.sqrt(dx * dx + d * d)` in JavaScript, matching `clocks.physics`. Never `Math.hypot`.
- The guess is two integer indices: i for position, in 0..320, and j for mass, in 0..290.
  - The canonical conversion is x = (i + i0) / 20 and M = (j + j0) / 2000, with i0 = -160 and j0 = 10.
  - The payload carries these values.
  - No code reads a decimal back from a slider.
- A saved dot is the object `{i, j}`, both integers. Its key is `` `${i},${j}` ``.
- Agreement with Python: rates and residuals within 1e-12 on valid points. Guess states, weak-field flags, `classify` results and formatted residuals exactly equal.
- The truth is never marked in the widget.
- No percentage, "outer" or "inner" appears in new page 2 or page 3 prose (`test_pages_2_and_3_name_the_contour_levels_in_order`).
- No new or edited page source line contains `{=html}`, `<figure`, `<video`, `<source`, `<iframe`, `.mp4` or `{{< video`. Page 3's existing pinned video block stays as it is. The new `{=html}` fence is built by library code (`test_no_page_has_unpinned_video_markup`).
- The new module defines no function whose name ends in `_figure`, and page 2's new cell is not a plot cell. Page 2 keeps exactly one plot cell (`test_f1_caption_says_how_it_was_computed`, `_is_plot_cell`).
- The widget's elements never use the classes `light-content`, `dark-content`, `figure-light` or `figure-dark`.
- Wording rulings from the story rewrite apply: no "exact" for grid computations, contours "about", relative plausibility, potential differences.
- Phone width: no horizontal scroll at 360 CSS px. The drag target is at least 44 CSS px. A vertical swipe on the strip scrolls the page (`touch-action: pan-y`).
- Colours come from `clocks._style.palette("light")` and `palette("dark")`, as CSS custom properties `--mc-<role>` in `site/styles.css`. Roles:
  - `belief`: the guess, in-use bars, filled dots;
  - `belief_alt`: bars that miss;
  - `threshold`: the zero line and band edges;
  - `grid`: the band fill;
  - `muted`: clocks not in use;
  - `ink`, `background`, `rule`: as named.
- The public repository rule: no local absolute paths, names or emails in committed files.
- Commits use quoted heredoc messages (`<<'MSG'`), and each carries the `Co-Authored-By` trailer of the model that wrote it.
- The full local gate before each commit: `uv run ruff format --check .`, `uv run ruff check .`, and `uv run pytest`. Run the gate in its own tool call before the commit.

## Global Constraints, continued: event rules (the spec's "State rules", made operational)

These are part of the Global Constraints. Every dispatch for Tasks 2 and 3 carries them.

| Event | Evaluates the guess | Saves a dot if the guess fits | Status line |
|---|---|---|---|
| slider input (either slider) | yes | yes | the state sentence |
| drag update (each `pointermove` while captured; also `pointerdown` for a mouse or pen; for touch, only once horizontal intent is established, see Task 3) | yes | yes | the state sentence |
| "Show me" step n | yes, after setting (i, j) and centre-only | yes | `example_announce` |
| checkbox change | yes | **no**: dots are only re-evaluated | the state sentence, then the surviving sentence |
| Clear dots | no | no; the map stays empty until the next saving event | `cleared` |

- **The state sentence** is one of `state_outside`, `state_none`, `state_fits_one` (exactly one clock in use), `state_fits_many` or `state_misses`.
- **`example_announce`** is "Step {n}: x = {x}, M = {m}. {state} {surviving} {saved}". It always includes the surviving sentence, with the saved-fit sentence last, as the spec requires.
- **Every status write** first empties the region, then writes the message in the next `requestAnimationFrame`. A new write cancels any pending one (`cancelAnimationFrame`), so only the latest message is spoken.
- **Start-up writes no status.** Drawing the start state leaves the status region empty; the first message comes from the reader's first action.
- **The outside state.** No bars are drawn and nothing is saved. Every row's text is `row_outside`. The map still marks the current guess, as the spec requires; that marker is drawn separately from the saved dots and is never one of them.
- **Slider outputs.** Each slider's visible `<output>` shows the same formatted value as its `aria-valuetext` (`x_value` or `m_value`), at start-up and after every slider, drag and example change. Each `<output>` carries `aria-live="off"`, so that only the status region speaks.
- **Filling templates.** `fill(template, values)` gets x as `xOf(i, p).toFixed(2)`, M as `mOf(j, p).toFixed(4)`, clock positions as `String(c)` (which prints `-5`, `0` and `5`, like Python's `:g`) and counts as integers. Where a message joins parts (`example_announce`, the state sentence followed by the surviving line), empty parts are dropped and the rest are joined with single spaces.
- **The summary.** The saved line is `saved_none`, `saved_one` or `saved_many`. The surviving line follows these rules, in order of precedence:
  1. With no clock in use, it is `surviving_none_in_use`, whether or not there are saved dots. The empty map with no clock in use, reached by unchecking the centre clock right after start-up, shows `saved_none` and `surviving_none_in_use`.
  2. Otherwise, with no saved dots, it is empty: the saved line already says `saved_none`.
  3. Otherwise, with no survivors, it is `surviving_zero`.
  4. Otherwise it is `surviving_one` or `surviving_many`.

## Review Focus

The spec implies these failure modes, and they are the ones most likely to bite a reader. Each has a test in the named task.

1. **A drag that runs past either end of the strip**, or a pointer far above or below it. Expected: x clamps to index 0 or 320. Test: `indexFromFraction` clamps (Task 2).
2. **Long sessions: more than 500 fitting guesses.** Expected: the oldest dots drop, re-saving a dot moves it to the newest end, and the summary counts only kept dots. Test: `test_dots_cap_and_recency` (Task 2).
3. **Unchecking every clock after saving fits.** Expected: every dot is hollow, and the summary says no clock is in use and claims no survivors. Test: the `dotStates` and `summaryText` cases with an empty in-use set (Task 2).
4. **JavaScript off, or a script that fails to load.**
   - With JavaScript off, only the introduction and the `<noscript>` note show.
   - If the script fails to load, the widget simply stays hidden. The note does not show then, and no dead control shows.

   Test: the rendered check requires the widget root to carry `hidden` and the note to sit in a `<noscript>` outside it (Task 4). The browser check covers JavaScript off (Task 5).
5. **Theme switch while the widget is open.** Expected: colours follow Quarto's toggle with no reload. Test: the CSS palette pin covers both themes' selectors (Task 3). Task 5 toggles the theme in a browser.

---

## File map

| File | Responsibility | Task |
|---|---|---|
| `src/clocks/_match_clocks.py` (new) | payload, grid conversion, worked examples, fixed text, Python reference rules (Task 1); HTML block (Task 3) | 1, 3 |
| `tests/test_match_clocks.py` (new) | payload, examples, reference rules, cutoff, fixed text (1); HTML block, styles (3) | 1, 3 |
| `site/match-clocks.js` (new) | pure core `MatchClocksCore` (2); DOM layer (3) | 2, 3 |
| `tests/js/match_clocks_core_runner.js` (new) | Node harness: runs the core on a fixture, prints JSON | 2 |
| `tests/test_match_clocks_js.py` (new) | runs the harness under Node, compares with the Python reference | 2 |
| `.github/workflows/ci.yml`, `README.md` | Node setup and `CLOCKS_REQUIRE_NODE`; local note | 2 |
| `site/styles.css` | widget styles, themed custom properties | 3 |
| `site/story/one-clock-is-not-enough.qmd`, `site/story/the-search.qmd`, `site/_quarto.yml` | page copy, cell, resource | 4 |
| `scripts/check_site_figures.py`, `tests/test_check_site_figures.py` | `_match_clocks_failures` and its tests | 4 |
| `tests/test_site_figure_style.py`, `tests/test_generated_assets.py` | `PAGE_CELLS` pin, geometry test, resources pin | 4 |

---

### Task 1: Payload, grid, fixed text and the Python reference rules

**Files:**
- Create: `src/clocks/_match_clocks.py`, `tests/test_match_clocks.py`

**Interfaces:**
- Consumes:
  - `clocks.viz.load_replay(path) -> Replay`;
  - `clocks._grid_posterior.clock_array_of(replay) -> ClockArray` and `CENTRE`;
  - `clocks.physics.clock_rates_batch(mass_positions, masses, clock_array)`;
  - `clocks.physics.WEAK_FIELD_LIMIT`;
  - `clocks.physics.PhysicsDomainError`.
- Produces:
  - `WIDGET_TEXT: dict[str, str]`, defined below.
  - `match_clocks_payload(replay: Replay) -> dict[str, object]`, JSON-serialisable, with exactly these keys:
    - `"clocks"`: a list of floats, the clock x positions;
    - `"track_offset"`: a float;
    - `"targets"`: a list of floats, the truth's noise-free rates in clock order;
    - `"sigma"`: a float;
    - `"weak_field_limit"`: a float;
    - `"centre"`: an int, `CENTRE`;
    - `"grid"`: `{"x": {"offset": ..., "scale": 20, "count": ...}, "m": {"offset": ..., "scale": 2000, "count": ...}}`, derived from the archive's prior box. For the x axis, offset = round(x_min × 20) and count = round((x_max − x_min) × 20) + 1; likewise for M with 2000. For demo_1d this gives offsets -160 and 10, and counts 321 and 291. The scales 20 and 2000 are the slider steps 0.05 and 0.0005, fixed by the spec.
    - `"examples"`: a list of three `{"i": int, "j": int}`. The i values are derived from the physical positions 0, 0 and -2 as `round(x × 20) − offset`. The j values are as in Step 3.
    - `"text"`: `WIDGET_TEXT`.
  - `x_of(i: int, payload) -> float` and `m_of(j: int, payload) -> float`: the canonical conversion.
  - `reference_outside(i, j, payload) -> bool`: `m / sqrt(dx*dx + d*d) > limit / 2` at any clock.
  - `reference_rates(i, j, payload) -> list[float]`, through `clock_rates_batch` with `ClockArray(positions=np.asarray(payload["clocks"]), track_offset=payload["track_offset"])` built from the payload, never from the replay, so that Task 2 can use a second payload. It is valid points only: the caller never passes an outside point.
  - `reference_residuals(i, j, payload) -> list[float]`: (rate − target) / σ, for valid points only.
  - `state_from_residuals(z: list[float], in_use: tuple[bool, bool, bool]) -> str`: `"none"` if no clock is in use; else `"fits"` if `classify(z[k])` holds for every k in use; else `"misses"`. Fit decisions go through `classify` and nowhere else.
  - `reference_state(i, j, in_use: tuple[bool, bool, bool], payload) -> str`: `"outside"` if `reference_outside`, else `state_from_residuals(reference_residuals(i, j, payload), in_use)`.
  - `classify(z: float) -> bool`: `abs(z) <= 1.0`.
  - `format_residual(z: float) -> str`: two decimals, with a sign.
    - Within the noise (`classify(z)` true), the magnitude is floored to hundredths of `abs(z) * 100`; otherwise it is ceiled.
    - The sign is `+` whenever the displayed hundredths are 0, so `0.0`, `-0.0` and `-0.004` all give `"+0.00"`; otherwise negatives use an ASCII hyphen-minus.

**`WIDGET_TEXT` (verbatim).**
- Placeholders in braces are filled by the script.
- Number formats in the filled text: x to 2 decimals, M to 4 decimals, clock positions like Python's `:g` (`-5`, `0`, `5`), counts as integers.

| key | value |
|---|---|
| `heading` | First, an example |
| `step1` | A light mass right under the centre clock, at x = 0. The centre clock's bar sits right of the band: the guess predicts a faster rate than the target, because a lighter mass slows a clock less. |
| `step2` | The same position, with the mass raised until the centre clock's bar sits in the band. This guess fits the target within the noise. |
| `step3` | The mass moved to x = -2 and raised until the bar is back in the band. A heavier mass farther away also fits the centre clock's target within the band: two very different worlds, and both fit the one clock. Worlds that give a clock exactly the same rate come next, under “Two worlds, one reading”. |
| `show_me` | Show me |
| `show_me_label` | Show me step {n} |
| `invite` | Now try guesses of your own with the centre clock alone, and watch the dots on the map. Then put the right clock in use. |
| `x_label` | Position x |
| `m_label` | Mass M |
| `x_value` | x = {x} |
| `m_value` | M = {m} |
| `rows_heading` | Predicted rate minus target rate, in noise standard deviations σ |
| `band_note` | The shaded band is ±1σ: a bar inside it is within the noise. |
| `clock_label` | Clock at x = {c} |
| `row_off` | {z}σ, not in use |
| `row_fits` | {z}σ, within the noise |
| `row_misses` | {z}σ, misses |
| `row_outside` | No rate: the guess is outside the model. |
| `map_heading` | Guesses that fitted every clock in use |
| `clear` | Clear dots |
| `cleared` | Dots cleared. |
| `state_outside` | Outside the model: this guess puts a clock past the weak-field limit. |
| `state_none` | No clock in use. Put a clock in use to compare. |
| `state_fits_one` | Fits the clock in use, within the noise. |
| `state_fits_many` | Fits every clock in use, within the noise. |
| `state_misses` | Misses at least one clock in use. |
| `example_announce` | Step {n}: x = {x}, M = {m}. {state} {surviving} {saved} |
| `saved_none` | No saved fits yet. |
| `saved_one` | One saved fit, at x = {x}, M = {m}. |
| `saved_many` | {count} saved fits, x from {x0} to {x1}, M from {m0} to {m1}. |
| `surviving_none_in_use` | No clock in use, so no saved fit is checked. |
| `surviving_zero` | None of the saved fits fits the clocks in use. |
| `surviving_one` | One still fits the clocks in use, at x = {x}, M = {m}. |
| `surviving_many` | {count} still fit the clocks in use, x from {x0} to {x1}, M from {m0} to {m1}. |
| `noscript` | The interactive needs JavaScript. The figure under “Which worlds survive”, further down, asks the same question of a noisy reading. |

The summary's precedence rules are in the event rules, under Global Constraints.

- [ ] **Step 1: Write the failing tests** in `tests/test_match_clocks.py`, with a module-scoped `replay` fixture loading `assets/replays/demo_1d.npz` (the pattern of `tests/test_worlds_figures.py:38`).

```python
def test_payload_matches_the_archive(replay):
    p = match_clocks_payload(replay)
    assert set(p) == {"clocks", "track_offset", "targets", "sigma", "weak_field_limit",
                      "centre", "grid", "examples", "text"}
    assert p["clocks"] == [-5.0, 0.0, 5.0]
    assert p["track_offset"] == 1.0
    assert p["centre"] == 1
    assert p["sigma"] == replay.meta["noise_std"] == 0.005
    assert p["weak_field_limit"] == WEAK_FIELD_LIMIT
    assert p["grid"] == {"x": {"offset": -160, "scale": 20, "count": 321},
                         "m": {"offset": 10, "scale": 2000, "count": 291}}
    assert p["text"] == WIDGET_TEXT
    truth = np.asarray(replay.arrays["true_params"], dtype=float)
    expected = clock_rates_batch(truth[:1].reshape(1, 1), truth[1:], clock_array_of(replay))[0]
    assert p["targets"] == expected.tolist()
    assert json.loads(json.dumps(p)) == p
```

Further tests, each named and asserting what follows:
- `test_grid_bounds_are_the_prior_box`: `x_of(0, p) == -8.0`, `x_of(320, p) == 8.0`, `m_of(0, p) == 0.005` and `m_of(290, p) == 0.15`.
- `test_box_edges_must_be_whole_grid_steps`: a replay copy with `prior_ranges` `[[-8.01, 8], [0.005, 0.15]]` raises `ValueError` mentioning `-8.01`. Do the same for an M edge of `0.0051`.
- `test_grid_follows_another_aligned_box`: a replay copy with `prior_ranges` `[[-6, 6], [0.01, 0.12]]` gives the grid `{"x": {"offset": -120, "scale": 20, "count": 241}, "m": {"offset": 20, "scale": 2000, "count": 221}}`, with `examples == [{"i": 120, "j": 17}, {"i": 120, "j": 54}, {"i": 80, "j": 146}]`: the same physical worlds as the shipped examples, at the new offsets. Every index in `examples` and `grid` is an `int` (`type(v) is int`).
- `test_canonical_conversion_is_exact_decimal`: `x_of(112, p) == -2.4`, `m_of(250, p) == 0.13`, `reference_outside(112, 250, p) is False` and `reference_outside(112, 251, p) is True`.
- `test_examples`:
  - `p["examples"] == [{"i": 160, "j": 27}, {"i": 160, "j": 64}, {"i": 120, "j": 156}]`;
  - so the x values are 0, 0 and -2, and the M values 0.0185, 0.037 and 0.083;
  - with only the centre clock in use, the states are `"misses"`, `"fits"` and `"fits"`;
  - step 1's centre residual (index `p["centre"]`) is greater than 2.0;
  - every example is inside the box and not outside the model.
- `test_reference_outside_agrees_with_physics`: on every 7th (i, j) pair, `reference_outside` is True exactly when `clocks.physics.clock_rates` raises `PhysicsDomainError` for that world.
- `test_acceptance_points`:
  - at (208, 182), with x = 2.4 and M = 0.096, the state is `"fits"` for centre only and for centre with right;
  - at step 3's indices, it is `"misses"` for centre with right.
- `test_classify_and_format_at_the_cutoff`, with `nxt = math.nextafter`:
  - `classify` is true at 1.0, -1.0, `nxt(1, 0)` and `nxt(-1, 0)`, and false at `nxt(1, 2)` and `nxt(-1, -2)`;
  - `format_residual` gives:
    - `1.0` → `"+1.00"` and `-1.0` → `"-1.00"`;
    - `nxt(1, 0)` → `"+0.99"` and `nxt(-1, 0)` → `"-0.99"`;
    - `nxt(1, 2)` → `"+1.01"` and `nxt(-1, -2)` → `"-1.01"`;
    - `-1.00116` → `"-1.01"`;
    - `0.0` → `"+0.00"`, `-0.0` → `"+0.00"`, `0.004` → `"+0.00"`, `-0.004` → `"+0.00"` and `-0.5` → `"-0.50"`.
- `test_state_precedence`:
  - `reference_state(112, 251, (False, False, False), p) == "outside"`: outside comes before no clock in use;
  - `reference_state(160, 64, (False, False, False), p) == "none"`;
  - `state_from_residuals` directly: `[1.0, -1.0, 0.0]` with all three in use is `"fits"`; `[nxt(1, 2), 0.0, 0.0]` with only the left clock in use is `"misses"`, and with only the centre in use is `"fits"`; any triple with none in use is `"none"`.
- `test_reachable_near_miss`: at (109, 167), x = -2.55 and M = 0.0885, the centre residual is in (1.001, 1.002), `format_residual` gives `"+1.01"`, and the centre-only state is `"misses"`.
- `test_widget_text_is_pinned`: `WIDGET_TEXT` equals the table above, key for key.
- `test_widget_text_avoids_banned_words`:
  - "reading" appears only in `noscript` and in `step3`'s quoted section title;
  - "exact" appears only in `step3`'s "exactly the same rate", which is about equal-ratio worlds, not a grid computation;
  - no value contains "%", "outer" or "inner".
- `test_widget_text_positions_match_the_examples`: `step1` contains `f"at x = {x_of(160, p):g}"` and `step3` contains `f"to x = {x_of(120, p):g}"`.

- [ ] **Step 2: Run them to see them fail.**
  Run: `uv run pytest tests/test_match_clocks.py -q`
  Expected: an ImportError on `clocks._match_clocks`.
- [ ] **Step 3: Implement the module.**
  - **Example indices.** Step 2's mass is the centre-fit mass (M_t / r_t) · r(x), where r_t is the truth's centre distance; take the nearest j. Step 1's j is the nearest j to half of step 2's mass. Step 3's i comes from x = -2, as in the Interfaces block, with its own centre-fit j. No index is a literal.
  - **Box edges.** Raise `ValueError` naming the edge if any box edge × its scale is not within 1e-9 of an integer.
- [ ] **Step 4: Run them to see them pass.** Then run the full gate.
- [ ] **Step 5: Commit** both files, with the message "Add the Match the clocks payload, text and reference rules".

---

### Task 2: The script's pure core, its Node tests, and CI

**Files:**
- Create: `site/match-clocks.js` (core only), `tests/js/match_clocks_core_runner.js`, `tests/test_match_clocks_js.py`
- Modify: `.github/workflows/ci.yml`, `README.md`

**Interfaces:**
- Consumes: Task 1's payload, including `"text"`; `reference_rates`, `reference_residuals`, `reference_outside`, `reference_state`, `classify` and `format_residual`; the dot shape and event rules above.
- Produces: a global `MatchClocksCore`, also exported through `if (typeof module !== "undefined" && module.exports) module.exports = MatchClocksCore;`. Its members:
  - `xOf(i, p)` and `mOf(j, p)`;
  - `rates(i, j, p) -> number[]` and `residuals(i, j, p) -> number[]`;
  - `isOutside(i, j, p) -> boolean`;
  - `stateFromResiduals(z, inUse) -> "none" | "fits" | "misses"`, matching Task 1's `state_from_residuals`, with every fit decision made by calling `classify`;
  - `guessState(i, j, inUse, p) -> "outside" | "none" | "fits" | "misses"`, where `inUse` is an array of three booleans: `"outside"` if `isOutside`, else `stateFromResiduals(residuals(i, j, p), inUse)`;
  - `classify(z)` and `formatResidual(z)`, matching Task 1 exactly;
  - `indexFromFraction(f, count) -> int`: `Math.round(f * (count - 1))`, clamped to `0..count-1`;
  - `saveDot(dots, i, j) -> dots`: a new array; a re-saved key moves to the end; at most 500, oldest dropped;
  - `dotStates(dots, inUse, p) -> ("filled" | "hollow")[]`: filled only when `guessState` is `"fits"`;
  - `stateSentence(i, j, inUse, p) -> string`: the state sentence of the event rules;
  - `summaryText(dots, inUse, p) -> {saved: string, surviving: string}`, filled from `p.text`;
  - `fill(template, values) -> string`: replaces `{name}` placeholders.
  - `exampleAnnounce(n, dots, inUse, p) -> string`: `example_announce` filled for step n's indices (`p.examples[n - 1]`), with the state sentence, the surviving line and the saved line, then with every run of whitespace collapsed to one space and the ends trimmed. Step 1 with no dots therefore reads "… Misses at least one clock in use. No saved fits yet.", with a single space.

  The core never touches `document` or `window`. Task 3's DOM layer runs only `if (typeof document !== "undefined")`.

- [ ] **Step 1: Write the harness.**
  - `tests/js/match_clocks_core_runner.js` reads a fixture path from `process.argv[2]` and requires `../../site/match-clocks.js`.
  - For each case it computes the core's answer and prints one JSON object with arrays `rates`, `residuals`, `outside`, `states`, `classified`, `formatted`, `indices`, `dots`, `dotStates`, `summaries`, `stateSentences`, `announcements` and `conversions` (`xOf` and `mOf` for the cases the fixture lists, including the synthetic grid).
  - The case shapes are defined by `tests/test_match_clocks_js.py`, which writes the fixture.
- [ ] **Step 2: Write the failing tests** in `tests/test_match_clocks_js.py`.
  - **Node lookup.**
    - `NODE = shutil.which("node")`.
    - With no `node`, or a major version below 18, the tests call `pytest.fail` when `os.environ.get("CLOCKS_REQUIRE_NODE") == "1"`. Otherwise they call `pytest.skip("node 18 or later not found; CI sets CLOCKS_REQUIRE_NODE=1 to require it")`.
  - **Fixture**, built from the Task 1 reference:
    - **Rates and residuals:** every 5th (i, j) pair that is *not* outside the model. Outside points never reach `reference_rates`.
    - **Outside flags and states:** every 5th (i, j) pair, valid or not, for all eight in-use masks.
    - **Boundary set:** every grid pair whose `m / r` at some clock is within 1e-9 of `limit / 2`, plus (112, 250) (valid; its ratio is exactly 0.05), (112, 251) (outside) and the reachable near miss (109, 167). Outside flags and states for all eight masks; rates, residuals and the formatted centre residual for the valid ones. (109, 167) must format as `"+1.01"`.
    - **Synthetic states:** `stateFromResiduals` against `state_from_residuals` for all eight masks and these residual triples, which put each clock exactly at and one step past the cutoff: `[1.0, -1.0, 0.0]`, `[-1.0, 0.0, 1.0]`, `[nextafter(1, 2), 0.0, 0.0]`, `[0.0, nextafter(-1, -2), 0.0]`, `[0.0, 0.0, nextafter(1, 2)]` and `[nextafter(1, 0), nextafter(-1, 0), 0.0]`. The fixture's states include these, and the test asserts that `[1.0, -1.0, 0.0]` under all three clocks is `"fits"`.
    - **Scalars** for `classify` and `formatResidual`: `[1.0, -1.0, nextafter(1, 2), nextafter(1, 0), nextafter(-1, -2), nextafter(-1, 0), 1.00116, -1.00116, 0.0, -0.0, 0.004, -0.004, -0.5]`.
    - **A second payload**, so that nothing in the core can be a hard-coded copy of demo_1d. It is a hand-built dict with `clocks` `[-4.0, 1.0, 6.0]`, `track_offset` 1.5, `sigma` 0.004, `weak_field_limit` 0.08, `centre` 1, and the grid of the second aligned box from Task 1 (offsets -120 and 20, counts 241 and 221). Its `targets` are `reference_rates(150, 80, second)`, x = 1.5 and M = 0.05; the test asserts that point is not outside. `examples` and `text` are copied from the demo_1d payload. Rates, residuals, outside flags and states for all eight masks are compared on every 11th (i, j) pair of this grid, rates and residuals on valid points only.
  - **Assertions.**
    - Rates and residuals agree within 1e-12.
    - `outside`, `states`, `classified` and `formatted` are equal element for element.
    - `test_index_from_fraction`: `(-0.5, 321)` → 0, `(1.7, 321)` → 320, `(0.35, 321)` → 112, `(0.35125, 321)` → 112 (112.4 rounds down) and `(0.351875, 321)` → 113 (112.6 rounds up). With a different count: `(1.2, 241)` → 240 and `(0.5, 241)` → 120.
    - `test_conversion_reads_every_grid_field`: a synthetic grid `{"x": {"offset": -50, "scale": 10, "count": 101}, "m": {"offset": 3, "scale": 1000, "count": 50}}` gives `xOf(7) == -4.3` and `mOf(4) == 0.007`, equal to Python's `x_of` and `m_of` on the same payload. Both scales differ from demo_1d's, so a literal 20 or 2000 in the core fails.
    - `test_dots_cap_and_recency`, asserting the full key order after each stage:
      - save 500 distinct keys, k = 0..499;
      - re-save key 250, which is neither oldest nor newest: the order is 0..249, 251..499, 250, the count stays 500, and key 250 appears exactly once;
      - save a new key 500: key 0, the oldest, drops, and key 1 is now first.
    - `test_dot_states_follow_the_clocks`: a fixed list of four dots: (120, 156), (208, 182), (204, 183) and (216, 192).
      - With centre only, all four are `"filled"`.
      - With centre and right, (120, 156) is `"hollow"` and the other three are `"filled"`.
      - With centre only again, all four are `"filled"`.
      - With none in use, all four are `"hollow"`.

      The test computes the expectation from `reference_state`, and asserts that these hard-coded outcomes hold.
    - `test_summary_text`, with the expected strings built from `WIDGET_TEXT` in Python:
      - no dots;
      - one dot;
      - the four-dot list under centre only;
      - the two dots (120, 156) and (208, 182) under centre and right: `saved_many` with x from -2.00 to 2.40 and M from 0.0830 to 0.0960, and `surviving_one` at x = 2.40, M = 0.0960, the surviving dot, not the first saved one;
      - centre and right, with three survivors whose spans differ from the saved spans: x 2.20 to 2.80 against -2.00 to 2.80, and M 0.0960 to 0.1010 against 0.0830 to 0.1010;
      - the single dot (120, 156) under centre and right: no survivors, so `surviving_zero`;
      - no clock in use, with the four dots;
      - no clock in use and no dots: `saved_none` and `surviving_none_in_use`.
    - `test_state_sentence`: one fits, many fits, misses, none and outside, against `WIDGET_TEXT`. It includes `stateSentence(112, 251, [false, false, false], p) == WIDGET_TEXT["state_outside"]`.
    - `test_example_announce`, always with the centre-only mask `[false, true, false]`, since a "Show me" press sets it: step 1 with the dot list `[]`; step 2 with `[(160, 64)]`, the list after its own fit is saved, because the caller saves before announcing; step 3 with `[(160, 64), (120, 156)]`. Each must equal to Task 5 Step 6's strings 1 to 3 as rebuilt from `WIDGET_TEXT` in Python.
    - `test_guess_state_at_exact_cutoff`: a synthetic payload copy with `sigma = 2**-8` and targets `[r0 - σ, r1 + σ, r2]`, where `r` is `reference_rates(160, 64, p)`. The test first asserts, in Python, that `reference_residuals(160, 64, synthetic)` is exactly `[1.0, -1.0, 0.0]`; the controller confirmed it is. It then asserts that `guessState(160, 64, [true, true, true], synthetic)` is `"fits"` in Node, matching `reference_state`, and that the same call with σ halved is `"misses"`. This catches an inline `< 1` in `guessState` that the archive's points cannot.
- [ ] **Step 3: Run them to see them fail.**
  Run: `CLOCKS_REQUIRE_NODE=1 uv run pytest tests/test_match_clocks_js.py -q`
  Expected: the harness errors because `site/match-clocks.js` does not exist.
- [ ] **Step 4: Implement the core** in `site/match-clocks.js` as one IIFE defining `MatchClocksCore`.
- [ ] **Step 5: Run the tests to see them pass**, with `CLOCKS_REQUIRE_NODE=1` set.
- [ ] **Step 6: CI and README.**
  - In `ci.yml`, add an `actions/setup-node` step before "Install dependencies". Pin it to the action's latest release as an exact `vX.Y.Z` tag (`gh api repos/actions/setup-node/releases/latest --jq .tag_name`), with `node-version: "22"`.
  - Set `env: {CLOCKS_REQUIRE_NODE: "1"}` on both pytest steps.
  - In `README.md`, add a new paragraph after the paragraph that ends "regression evidence, never population reliability estimates." (around line 106). It says that the Node-based tests of `site/match-clocks.js` run when `node` 18 or later is on the path, are skipped otherwise, and are required in CI.
- [ ] **Step 7: Run the full gate, then commit**, with the message "Add the Match the clocks script core and its Node tests".
- [ ] **Step 8: Mutation check, after the commit.**
  - Make a throwaway worktree of the committed head with `git worktree add --detach <scratch path> HEAD`, outside any tree a reviewer reads.
  - In it, with `PYTHONDONTWRITEBYTECODE=1` and `CLOCKS_REQUIRE_NODE=1`:
    - change `<=` to `<` in the core's `classify`, inside `try`/`finally` that restores the file;
    - run the **full** suite, slow tests included: `uv run pytest -q -o addopts=""` (the project's `addopts` otherwise deselects `slow`);
    - record which tests fail. Expected: the `classified` comparison at ±1, the synthetic `states` at `[1.0, -1.0, 0.0]`, and `test_guess_state_at_exact_cutoff`.
  - Confirm that worktree's `git status --porcelain` is empty afterwards, remove it, and record the result in the report.

---

### Task 3: The widget: HTML block, DOM layer and styles

**Files:**
- Modify: `src/clocks/_match_clocks.py`, `site/match-clocks.js`, `site/styles.css`, `tests/test_match_clocks.py`

**Interfaces:**
- Consumes: Task 1's payload and `WIDGET_TEXT`; Task 2's `MatchClocksCore`; the event rules.
- Produces:
  - `match_clocks_block(replay: Replay) -> str`: the full Markdown block the page cell prints.
  - Element ids:
    - `match-clocks`: the widget root, a `div` with the `hidden` attribute;
    - `match-clocks-data`: a `<script type="application/json">` inside the root;
    - `match-clocks-note`: a `<p>` inside a `<noscript>` that comes after the root and outside it.
  - The script tag `<script src="../match-clocks.js" defer></script>`, after the `<noscript>`.
  - Dots in the map SVG carry `data-i`, `data-j` and `data-state` (`filled` or `hollow`).

- [ ] **Step 1: Write the failing tests.**
  - `test_block_shape` parses `match_clocks_block(replay)` with `html.parser` and checks that:
    - the block's first line is "```{=html}" and its last line is "```";
    - exactly one element has id `match-clocks`: a `div` carrying `hidden`;
    - exactly one `<script type="application/json" id="match-clocks-data">` sits inside it, and its text parses to `match_clocks_payload(replay)`;
    - the root holds:
      - the heading and the three step texts from `WIDGET_TEXT`;
      - three buttons with `aria-label` "Show me step 1" to "Show me step 3";
      - an x slider `type="range" min="0" max="320" step="1"` and an M slider `min="0" max="290" step="1"`;
      - three checkboxes;
      - each slider and each checkbox with a `<label for>` naming it (`x_label`, `m_label`, and `clock_label` per clock), and an `<output aria-live="off">` for each slider;
      - the Clear dots button, with text `WIDGET_TEXT["clear"]`;
      - one `role="status" aria-live="polite"` element;
    - `<p id="match-clocks-note">` with `WIDGET_TEXT["noscript"]` sits in a `<noscript>` outside the root;
    - there is exactly one `<script src="../match-clocks.js" defer>`;
    - no element has a class in `{"light-content", "dark-content", "figure-light", "figure-dark"}`;
    - there is no `<figure>`;
  - `test_block_escapes_script_end`, with `WIDGET_TEXT` monkeypatched so one value contains `</script><b>`. Take the raw text between the data script's opening tag and the first following `</script>`. That raw body:
    - contains `\u003c/script>\u003cb>`;
    - contains no `<` at all;
    - gives back, through `json.loads`, a payload whose patched value is exactly `</script><b>`.
  - `test_styles_pin_the_palette`: reads `site/styles.css` and finds the `#match-clocks` custom-property blocks under:
    - the light selectors `.quarto-light #match-clocks` and `[data-bs-theme="light"] #match-clocks`;
    - the matching dark selectors.

    Each `--mc-<role>` value, with the role name using `-` for `_`, must equal `palette(theme).<role>` for every role in Global Constraints.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement.**
  - **Python.**
    - `match_clocks_block` emits the structure of the spec's "What the reader sees", in this order: the worked example, the invitation, the strip, sliders, rows, map, summary, Clear dots and the status.
    - It serialises the JSON with `json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")`.
  - **The DOM layer.** It runs only when `document` exists, on `DOMContentLoaded` or immediately if the DOM is already loaded. It reads `#match-clocks-data`, builds everything, binds the events in the event-rules table, draws the start state (step 1, centre only, no dots) without writing the status, and removes `hidden` last. The hit-area radius is computed after `hidden` is removed; a draw that finds the strip's width is 0 keeps the previous radius.
  - **Sliders** carry indices and set `aria-valuetext` to `fill(text.x_value, {x})` or `fill(text.m_value, {m})`, with x and M formatted as in the event rules.
  - **Drags.** `pointerdown` on the strip starts a capture. For a mouse or pen it also moves the guess, and every captured `pointermove` updates it. For touch, `pointerdown` only records the start point. Captured moves are ignored until horizontal intent is established: the pointer has moved at least 8 CSS px horizontally, and farther horizontally than vertically. From then on each move updates the guess. A browser can deliver a small move before it turns a vertical swipe into a scroll and sends `pointercancel`, so without this rule a swipe could move the guess. Each update converts the pointer's x fraction with `indexFromFraction(f, p.grid.x.count)`.
  - **The candidate mass** on the strip is a circle whose radius grows linearly with M, from the smallest at j = 0 to the largest at the top of the M range.
  - **The drag hit area** is an invisible circle around the guess. Its radius in SVG units is recomputed from the strip's rendered width on each draw (a `ResizeObserver`), so it spans at least 44 CSS px.
  - **Rows** use `row_off`, `row_fits` or `row_misses` with `formatResidual`, or `row_outside` with no bar for an outside guess.
  - **The map** draws one circle per dot with `data-*` attributes, plus the current guess.
  - **The summary** shows `summaryText`.
  - **Styles.** Append to `site/styles.css`:
    - the custom properties for both themes, using the existing `[data-bs-theme=…]` / `.quarto-…` selector pairs;
    - a layout with no horizontal overflow at 360 px;
    - `touch-action: pan-y` on the strip;
    - `#match-clocks[hidden] { display: none; }`, so that the hidden root stays hidden even without Bootstrap's `[hidden]` rule;
    - a strip at least 44 CSS px tall, with the line far enough from the SVG's edges that the whole hit circle lies inside it;
    - 44 px minimum height for buttons and checkbox rows.
- [ ] **Step 4: Run the tests to see them pass**, then run the full gate.
- [ ] **Step 5: Smoke-check in a browser before committing.** Write a scratch page (not committed) from `match_clocks_block`, with `site/styles.css` and `site/match-clocks.js` copied beside it. Serve it with `uv run python -m http.server` from that scratch directory and confirm in headless Chromium that:
  - the root loses `hidden`;
  - pressing "Show me step 2" puts "Fits the clock in use" in the status;
  - one `data-state="filled"` dot exists.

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
- Consumes: Task 3's `match_clocks_block`, element ids and script path; Task 1's `match_clocks_payload`.
- Produces:
  - `MATCH_CLOCKS_PROSE: tuple[str, ...]`, nine sentences, whitespace-folded with link text only: the eight sentences of the introduction, then the bridging sentence. They are pinned in the rendered typography, as `EXPECTED_PROSE` already is (`Earth’s`): Pandoc's smart punctuation turns each straight apostrophe into `’`, so `that clock's target` is pinned as `that clock’s target`.
  - `_match_clocks_failures(page: str, path: Path, output_dir: Path) -> list[str]` in `check_site_figures.py`. It is called from `_page_failures` as `failures.extend(_match_clocks_failures(page, path, output_dir))`, and returns `[]` for every page except `story/one-clock-is-not-enough.html`.

**Page 2 copy (verbatim).**

Insert this after the opening paragraph and before `## Two worlds, one reading`:

````markdown
## Match the clocks

Before reading on, try it. Here the clocks sit at x = -5, 0 and 5, each one
unit to the side of the line the mass lies on. Each clock has a target rate:
the rate the hidden mass gives it, without noise. A real reading is that rate
plus random noise whose standard deviation is the
[observation noise σ](../method/notation-and-glossary.qmd#term-sigma-obs), a
typical size rather than a bound: a single reading can land farther than σ
from the rate.

Below, you place a candidate mass on the line. For each clock, the
interactive draws a bar: the rate your guess predicts minus that clock's
target, in units of σ. A shaded band of ±1σ marks what counts as close, and
a guess fits when at least one clock is in use and the bar of every clock in
use lies inside the band. Some guesses are outside the model: a mass too heavy
for its distance from any of the three clocks would push that clock past the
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
````

The new cell runs before page 2's existing setup cell, so it imports what it needs itself. The setup cell, `_PAGE_2_SETUP`, and every other cell stay unchanged and in place.

In "Which worlds survive", after "The figure answers it for the first noisy reading in the demo's archive.", add:

> It is the question the interactive above asked, now put to that noisy reading rather than to the noise-free target rates.

**Page 3 copy (verbatim).** After "How does a machine do what the last page did by hand?", add:

> It does what the last page's interactive let you do, for many guesses at once: it predicts each clock's rate for every guess, compares those predictions with each noisy reading in turn, and weighs the guesses by how well they match.

- [ ] **Step 1: Write the failing tests.**
  - **`test_site_figure_style.py`.**
    - `PAGE_CELLS["story/one-clock-is-not-enough.qmd"]` gains, as its first entry, `PinnedCell("#| echo: false\n#| output: asis", _PAGE_2_MATCH)`. `_PAGE_2_MATCH` is the new cell's program exactly as above, comment line included.
    - Extend `test_page_2_fixed_geometry_is_the_archives` to require "Here the clocks sit at {positions}, each one unit to the side of the line the mass lies on." Its index in the folded text must come before the index of "## Two worlds, one reading".
  - **`test_generated_assets.py`:** the resources pin becomes `['    - "media/*.mp4"', '    - "media/*.png"', '    - "match-clocks.js"']`.
  - **`test_check_site_figures.py`:** a helper writes a synthetic output directory under `tmp_path`, containing `story/one-clock-is-not-enough.html` and `match-clocks.js`.
    - The passing page wraps the real `match_clocks_block(load_replay(demo_1d))` HTML (the fence lines dropped) in:
      - `<section id="match-the-clocks"><h2>Match the clocks</h2>` with the introduction paragraphs;
      - a `<section id="which-worlds-survive">` holding the bridging sentence, then an `<img>` after it.
    - Then there is one test per rule. Each removes or alters one thing, and asserts a failure message naming the rule. Some rules have more than one negative fixture, listed with the rule. The rules:
      1. `section#match-the-clocks` missing, or its `h2` text is not "Match the clocks";
      2. there is not exactly one `#match-clocks`, or it is not a `div` with `hidden`, or it is not inside `section#match-the-clocks`;
      3. the root lacks the three "Show me step n" buttons, the two range inputs or the `role="status"` element, or any of those controls is not visible, or its visible text lacks `WIDGET_TEXT`'s `heading`, `step1`, `step2`, `step3` or `invite`. Visibility is one rule, shared with rule 7: an element is visible when neither it nor any ancestor up to `<html>` is marked hidden by the `_is_marked_hidden` rules, with exactly one exemption here, the `hidden` attribute on the root itself, which the script removes. `script` bodies never count as text. Negative fixtures: the example text moved into a `<div hidden>` inside the root; the example text present only in the JSON payload; the root wrapped in a `<div hidden>`; the two sliders alone moved into a `<div hidden>` inside the root, with the example text left visible;
      4. the id `match-clocks-data` occurs other than exactly once in the page, counted over every element, or that one element is not a `script` of `type="application/json"` inside the root;
      5. its JSON does not parse (a failure message, never an exception), or does not equal `match_clocks_payload(load_replay(demo_1d))`;
      6. across the whole page, `<head>` included, there is not exactly one `<script src>` naming `match-clocks.js`; or that one script will not run as a classic script: it has a `type` other than none, `""` or `text/javascript`, or it carries `nomodule`, or it lies inside a `template` or `noscript`; or its `src` is not `../match-clocks.js`; or `output_dir / "match-clocks.js"` is missing or its bytes differ from `site/match-clocks.js`. Negative fixtures: a second `<script src="../match-clocks.js">` in `<head>`, outside both sections; the one script inside a `<template>`; the one script with `type="application/json"`; the one script with `nomodule`;
      7. the id `match-clocks-note` occurs other than exactly once, or that element is not a `p` with an ancestor `noscript` and no ancestor `#match-clocks`, or the note is not visible by rule 3's rule, with exactly one exemption here: its `noscript` ancestor's tag-based hiding (that `noscript` is still checked for a `hidden` attribute or any other marker). Or its whitespace-folded text is not `WIDGET_TEXT["noscript"]`, or its `noscript` is not inside `section#match-the-clocks`. Negative fixture: `<div hidden><noscript><p id="match-clocks-note">…</p></noscript></div>` outside the widget, and `<noscript hidden>`;
      8. the prose rules:
         - the eight introduction sentences of `MATCH_CLOCKS_PROSE` must each appear, in order, in the visible `<p>` text of `section#match-the-clocks` that comes before `#match-clocks` in document order;
         - the bridging sentence must appear in the visible `<p>` text of `section#which-worlds-survive`, before that section's first `img` or `svg`. Negative fixture: the `<img>` moved before the bridging sentence.

      Each sentence is compared whitespace-folded, with link markup reduced to its text. The passing fixture uses the rendered typography (`’`), as Pandoc emits it.
    - `test_match_clocks_check_is_wired`: calls `_page_failures` on the synthetic page with the widget root removed, and asserts a match-clocks message is among the failures.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement.**
  - Make the page edits exactly as above, and add `"match-clocks.js"` to `_quarto.yml` resources.
  - **`_match_clocks_failures`.** It uses a small dedicated `HTMLParser` subclass, `_MatchClocksParser`, not `_FigureParser`, whose script handling discards bodies. The parser records:
    - every `script` element's `src`, across the whole page;
    - for every element, its tag, its attributes and its ancestor stack, each ancestor with its tag and attributes, so that the visibility rule can walk the full chain;
    - the text of `script#match-clocks-data`, kept apart from all other text;
    - per element, its visible text, script bodies excluded, with the visibility rules of rules 3 and 7;
    - visible `<p>` text per section, in document order, skipping hidden subtrees by the same rules as `_is_marked_hidden`.
- [ ] **Step 4: Render and check.**
  - Run the full gate.
  - Render with Quarto 1.11.9, using the binary path the controller supplies: `uv run --frozen <quarto> render site`.
  - Run `uv run --frozen python scripts/check_site_links.py`, `scripts/check_site_figures.py` and `scripts/check_site_story.py`. All must report no failures.
  - Record the render time.
- [ ] **Step 5: Commit**, with the message "Put the Match the clocks interactive on page 2".

---

### Task 5: Browser verification on the rendered site

This task produces a report, not product code. Fixes it finds go back to the task that owns the code, as a fix round. The controller runs it, or dispatches it, with Playwright (Chromium) on the rendered site, served by `uv run python -m http.server` from `site/_output`.

**Files:**
- Create: none committed. The Playwright script and screenshots stay in the controller's scratch directory.
- The report is posted on PR #36.

- [ ] **Step 1: Screenshots.** Take them in light and dark at 1280 px and at 360 px, before and after "Show me step 3". At 360 px, check `document.documentElement.scrollWidth <= 360`.
- [ ] **Step 2: Keyboard-only acceptance**, on a fresh page load. The start state is step 1: i = 160, j = 27, centre clock only, no dots. Use Tab and arrow keys only, on this exact route, with x moved before M on each leg:
  1. x left 40 times, from 160 to 120;
  2. M up 129 times, from 27 to 156;
  3. x right 88 times, to 208;
  4. M up 26 times, to 182.

  Then check the right clock with the space bar, and assert:
  - the dot `data-i="120" data-j="156"` has `data-state="hollow"`, and the dot `data-i="208" data-j="182"` has `data-state="filled"`;
  - the saved line is "64 saved fits, x from -2.00 to 2.40, M from 0.0725 to 0.0960.";
  - the surviving line is "12 still fit the clocks in use, x from 2.40 to 2.40, M from 0.0905 to 0.0960.";
  - the live status is `state_fits_many` followed by that surviving line.

  These counts were computed by Codex and confirmed by the controller in Node with the reference rules.
- [ ] **Step 3: Touch.** In a Chromium context with `hasTouch` at 360 px:
  - a horizontal drag on the strip moves the guess, and afterwards the x output and the x slider's `aria-valuetext` both equal `x_value` for the slider's new index;
  - a vertical swipe scrolls the page and changes nothing else. On a fresh page, press "Show me step 3" (x = -2, M = 0.083; one dot). Drive the swipe with CDP touch events (`Input.dispatchTouchEvent`), including a small move before the scroll begins, and record with a listener that at least one `pointermove` reached the strip before `pointercancel`; if none did, the check is inconclusive and says so. Start the swipe on the strip at x = +2 (i = 200), away from the guess, where an accidental move would land on a guess that fits the centre clock. Assert the page scrolled, and that the guess, both slider values and outputs, and the dot keys are unchanged;
  - the hit circle's bounding box is at least 44 × 44 CSS px and lies inside the strip SVG's bounding box.
- [ ] **Step 3b: Outside and checkbox-only events.**
  - Set x to 112 and M to 250 by setting each slider's value directly, with one `input` event each. (112, 250) is valid, and its bars are visible. Snapshot the saved dot keys. Press M Up once, to (112, 251), which is outside. Assert:
    - the status is `state_outside`, all three rows' text is `row_outside`, and no bar is drawn;
    - the dot keys equal the snapshot;
    - the current-guess marker on the map is at (112, 251), so it still tracks the sliders.
  - With the centre clock alone, repeat this from (98, 204), valid and fitting the centre clock, to (98, 205), where the left clock crosses the weak-field limit while the centre residual would still fit. Assert that the dot keys gain (98, 204) and never (98, 205): a save handler that checks residuals alone fails here.
  - Press step 2, then Clear dots, so the map is empty while the guess fits the centre clock. Check the right clock, and assert the map has no dots. Uncheck it, and assert again. The guess misses with centre and right and fits with the centre alone, so the uncheck is the change that would expose an accidental save.
  - Drag or step the M slider so the mass grows, and assert the candidate circle's radius grows.
- [ ] **Step 4: JavaScript off.** In a context with `javaScriptEnabled: false`, the introduction and the `#match-clocks-note` text show, and no widget control is visible.
- [ ] **Step 5: Theme toggle.** Click Quarto's theme toggle with the widget open. The computed `--mc-belief` on `#match-clocks` changes to the dark palette's value.
- [ ] **Step 6: Worked example and announcements**, on a fresh page load. Before each of the first three presses, uncheck the centre clock and check the left and right clocks, so that each press must turn the centre on and the others off. Install a `MutationObserver` on the status element that records every value of its text. After each press, assert:
  - only the centre checkbox is checked;
  - the slider values are the step's (i, j), and each slider's visible `<output>` text and its `aria-valuetext` both equal the expected `x_value` and `m_value` strings for that step, not merely each other;
  - the status text, exactly, in this sequence:
    1. step 1: "Step 1: x = 0.00, M = 0.0185. Misses at least one clock in use. No saved fits yet."
    2. step 2: "Step 2: x = 0.00, M = 0.0370. Fits the clock in use, within the noise. One still fits the clocks in use, at x = 0.00, M = 0.0370. One saved fit, at x = 0.00, M = 0.0370."
    3. step 3: "Step 3: x = -2.00, M = 0.0830. Fits the clock in use, within the noise. 2 still fit the clocks in use, x from -2.00 to 0.00, M from 0.0370 to 0.0830. 2 saved fits, x from -2.00 to 0.00, M from 0.0370 to 0.0830."
    4. step 2, with no checkbox change: "Step 2: x = 0.00, M = 0.0370. Fits the clock in use, within the noise. 2 still fit the clocks in use, x from -2.00 to 0.00, M from 0.0370 to 0.0830. 2 saved fits, x from -2.00 to 0.00, M from 0.0370 to 0.0830."
    5. Clear dots: "Dots cleared.", and the map has no dots.
    6. step 2: the same text as in 2.
    7. step 2 again, an identical announcement: the observer records an empty value, then the same text again.

  These strings follow from `WIDGET_TEXT` and the event rules. Task 5 rebuilds them from `WIDGET_TEXT` in Python before comparing, so a wording change fails here only if the widget disagrees with the text.
- [ ] **Step 7: Accessibility tree.** Assert the accessible names of the three buttons, both sliders (including `aria-valuetext`) and the checkboxes equal the `WIDGET_TEXT` values they are built from. Assert the status region is still empty after the page has loaded, the widget has lost `hidden`, and two animation frames have passed, so that a queued start-up write would have landed. Assert both outputs show the start values, "x = 0.00" and "M = 0.0185". At the end of Step 2's keyboard route, capture the accessibility tree's text for the status region and the summary (Playwright's `ariaSnapshot`), and assert it holds the saved and surviving lines asserted there.
- [ ] **Step 8: Report**, posted on the PR: each check with pass or fail, and the evidence. The VoiceOver pass in the spec's Testing section is asked of the owner. The PR records its result, or that it was not done.

---

## Order and dependencies

Tasks 1 → 2 → 3 → 4 → 5 run strictly in order. Each consumes the previous tasks' interfaces.
