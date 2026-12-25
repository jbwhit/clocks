# Match the clocks follow-ups: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: approved, revision 5 (2026-12-24). Codex xhigh returned SOUND
ENOUGH TO IMPLEMENT on revision 4 (`a700fd0`) in round 4, with one Minor,
applied here. Revision 4 took in Codex xhigh
plan round 3 on revision 3 (`90c36ca`): NOT YET SOUND, one Important and
one Minor finding, both accepted. Revision 3 took in round 2 on revision 2
(`8ca423a`): NOT YET SOUND, two Important and two Minor, all accepted. Revision 2 took in round 1 on revision 1
(`15879d9`): NOT YET SOUND, four Important and three Minor, all accepted.

**Goal:** On phones, show the map right after the sliders; name what each
status sentence is about; and move the widget's action-to-state rules into
the Node-tested core.

**Architecture:** Three independent tasks on one branch. Task 1 changes
fixed text in `WIDGET_TEXT` and its pins. Task 2 adds pure transition
functions to `MatchClocksCore` and makes the page layer call them. Task 3
wraps two groups of the widget's HTML in plain `div`s and reorders them on
phones with a flex column and CSS `order`.

**Tech Stack:** Python 3.14 via uv, pytest, Node 18+ (the core's tests),
Quarto 1.11.9 (render), Chromium via Playwright (manual check only).

**Spec:** `docs/plans/2026-12-24-match-clocks-followups-design.md`
(approved: Codex SOUND ENOUGH TO PLAN in round 2; revision 3).

## Global Constraints

- The core (`MatchClocksCore` in `site/match-clocks.js`) touches neither
  `document` nor `window`, and holds no reader-facing sentence: every
  sentence comes from `p.text`.
- No guard is loosened. A guard that pins changed text or structure is
  updated to pin the new text or structure.
- Desktop (wider than 600 px) layout is unchanged: at 1280×800 the strip-
  relative offsets are sliders 179-271, bar rows 321-462, map 544-844
  (±2 px).
- Node 18 or later; CI sets `CLOCKS_REQUIRE_NODE=1`.
- Public repo: no absolute local paths in committed files.
- Grid facts for test values (demo_1d payload): x index `i` ↔
  x = (i − 160)/20, so i = 208 is x = 2.40; M index `j` ↔ M = (j + 10)/2000,
  so j = 171 is 0.0905 and j = 182 is 0.0960. Clocks at −5, 0, 5; the centre
  is index 1. Examples: (160, 27), (160, 64), (120, 156).
- Gate before every commit: `uv run ruff format --check .`,
  `uv run ruff check .`, `CLOCKS_REQUIRE_NODE=1 uv run pytest -q`.

## Review Focus

1. A reader on a 360 px phone drags the guess: the map must be visible
   under the sliders and dots must still appear (Task 3, manual check).
2. A screen-reader user toggles a clock with saved fits: the announcement
   must say what the count counts (Task 1 wording, Task 2 route test).
3. A drag that stays on one grid position across updates must still save a
   fitting guess, and must not re-announce (Task 2).
4. A keyboard user tabbing through on a phone: tab order must match the
   visual order (Task 3: only non-focusable elements move).
5. The hidden root before the script runs must stay hidden on phones
   (Task 3: the flex rule must not override `#match-clocks[hidden]`).

---

### Task 1: Wording

**Files:**
- Modify: `src/clocks/_match_clocks.py` (`WIDGET_TEXT`)
- Modify: `tests/test_match_clocks.py` (`_EXPECTED_TEXT`; new test)
- Modify: `tests/test_match_clocks_js.py` (`ANNOUNCEMENTS`, any other
  literal using the changed sentences)

**Interfaces:**
- Produces: the new `WIDGET_TEXT` values below, used by Task 2's literals.

- [ ] **Step 1: Update `_EXPECTED_TEXT` to the new values (failing test)**

  Exact new values:
  - `invite`: "Now try guesses of your own with the centre clock alone, and
    watch the dots on the map. Then also put the clock at x = 5 in use."
  - `state_fits_one`: "This guess fits the clock in use, within the noise."
  - `state_fits_many`: "This guess fits every clock in use, within the noise."
  - `state_misses`: "This guess misses at least one clock in use."
  - `surviving_one`: "One saved fit still fits the clocks in use, at x = {x}, M = {m}."
  - `surviving_many`: "{count} saved fits still fit the clocks in use, x from {x0} to {x1}, M from {m0} to {m1}."

  Every other key keeps its value.

- [ ] **Step 2: Add `test_invite_names_the_right_hand_clock(p)`** in
  `tests/test_match_clocks.py`: the invite contains
  `WIDGET_TEXT["clock_label"]`'s position wording for the largest clock,
  i.e. `f"x = {max(p['clocks']):g}"` appears in `WIDGET_TEXT["invite"]`,
  and `max(p["clocks"])` is not the centre clock's position.

- [ ] **Step 3: Run** `uv run pytest tests/test_match_clocks.py -q`;
  expected: the pin test fails on the six keys.

- [ ] **Step 4: Change `WIDGET_TEXT`** to the new values.

- [ ] **Step 5: Update the literal announcements** in
  `tests/test_match_clocks_js.py` (`ANNOUNCEMENTS` and any other literal
  that embeds a changed sentence) to the new wording. Search the
  repository for each old sentence (`rg -F`) and update copies in
  production text (`src/`, `site/`, `scripts/`) and in active test
  expectations (`tests/`). Leave quotations in `docs/` alone: they are
  history (the approved designs and plans quote the old wording on
  purpose).

- [ ] **Step 6: Run the gate**; expected: all pass.

- [ ] **Step 7: Commit** ("Name what the widget's status sentences count").

### Task 2: Transitions in the core

**Files:**
- Modify: `site/match-clocks.js`
- Modify: `tests/js/match_clocks_core_runner.js`
- Modify: `tests/test_match_clocks_js.py`

**Interfaces:**
- Consumes: Task 1's text (through the payload).
- Produces, on `MatchClocksCore` (state objects are plain
  `{i, j, inUse, dots, step}`; functions never mutate their inputs):
  - `initialState(p)` → state: the first example's `i, j`, centre clock
    only, no dots, `step: 1`.
  - `slide(state, key, index, p)` → `{state, message}`; `key` is `"i"` or
    `"j"`. Sets the index, `step: 0`, saves the guess if it fits, and
    `message` is the state sentence.
  - `show(state, n, p)` → `{state, message}`: the example's `i, j`, centre
    clock only, `step: n`, saves if it fits; `message` is
    `exampleAnnounce(n, …)` on the new state.
  - `toggleClock(state, k, checked, p)` → `{state, message}`: sets clock
    `k`, `step: 0`, never saves; `message` joins the state sentence and the
    surviving line, skipping an empty part, with one space.
  - `clearDots(state, p)` → `{state, message}`: no dots, everything else
    unchanged, `message` is `p.text.cleared`.
  - `dragStart(pointerId, pointerType, x, y)` → drag `{id, x0, y0,
    sideways, updates: 0}`, `id` the pointer id, `sideways` true unless
    `pointerType === "touch"` (mouse and pen start sideways).
  - `dragMove(drag, x, y)` → `{drag, apply}`: a touch drag becomes sideways
    once |dx| ≥ `INTENT_PX` (8) and |dx| > |dy|, with dx and dy measured
    from `(x0, y0)` and either sign; `apply` is whether this move updates
    the guess (true for every move once sideways). The returned drag keeps
    `id`.
  - `dragUpdate(state, drag, i, p)` → `{state, drag, message}`: sets `i`,
    `step: 0`, saves if it fits (also when `i` is unchanged), increments
    `drag.updates`; `message` is the state sentence on the drag's first
    update (even when `i` equals the current index) or when `i` changed,
    otherwise `null`. The returned drag keeps `id`.
  - `INTENT_PX` moves from the page layer into the core.

- [ ] **Step 1: Extend the runner** with a `transitions` case kind: each
  case names a payload and a list of actions (`{"do": "show", "n": 2}`,
  `{"do": "slide", "key": "j", "index": 171}`, `{"do": "toggle", "k": 2,
  "checked": true}`, `{"do": "clear"}`, `{"do": "dragStart", ...}`,
  `{"do": "dragMove", ...}`, `{"do": "dragUpdate", "i": ...}`), applied in
  order from `initialState(p)`. The answer for a case is
  `{initial, results}`: `initial` is `initialState(p)`, and `results` has
  one entry per action, `{state, drag, apply, message, unchanged}`. `drag`
  is the current drag after the action (`null` before any `dragStart`; a
  drag carries across non-drag actions, so a clear between two drag
  updates leaves it in place); `apply` is the `dragMove` result's flag and
  `null` for every other action; `message` is the action's message, `null`
  where the action announces nothing (`dragStart`, `dragMove`, a silent
  `dragUpdate`). A `dragUpdate` action applies to the current drag.
  `unchanged` is whether the state and drag passed in are deep-equal to
  copies taken before the call.

- [ ] **Step 2: Write the failing tests** in `tests/test_match_clocks_js.py`:
  - `test_initial_state`: `{i: 160, j: 27, inUse: [false, true, false],
    dots: [], step: 1}`.
  - `test_show_sequence`: Show 1, 2, 3 from the start; messages equal the
    three `ANNOUNCEMENTS` literals; the states are, in full,
    `{i: 160, j: 27, inUse: [false, true, false], dots: [], step: 1}`,
    `{i: 160, j: 64, inUse: [false, true, false], dots: [(160, 64)],
    step: 2}` and `{i: 120, j: 156, inUse: [false, true, false],
    dots: [(160, 64), (120, 156)], step: 3}` (dots as `{i, j}` objects).
  - `test_keyboard_route_names_survivors`: Show 3; slide `i` to 208; slide
    `j` one index at a time from 157 to 182; toggle clock 2 on. Assert the
    final message as a literal, and that its count and spans equal those
    computed in the test from `reference_state(i, j, (False, True, True), p)
    == "fits"` over the final dots. Then toggle clock 2 off and assert that
    message, then clear and assert `T["cleared"]` and no dots.
  - `test_slide_and_toggle_rules`, each with literal expected states and
    messages:
    - at `j = 64`, slide `i` from 160 to 172 (a miss: the message is
      `T["state_misses"]` and no dot is added), then to 165 (a fit: the
      message is `T["state_fits_one"]` and `(165, 64)` is appended);
      `step` is 0 after each;
    - Show 2, clear, toggle clock 2 on, toggle clock 2 off: no dots after
      either toggle, and each message is the literal joined sentence;
    - Show 2, then clear at once: `dots: []`, and `i, j, inUse, step` are
      exactly as after Show 2 (`step: 2`);
    - toggle clocks 0 and 2 on (mask `[true, true, true]`), toggle clock 1
      off (mask `[true, false, true]`), then Show 2: `inUse` is
      `[false, true, false]` and `step: 2`;
    - Show 2, clear, toggle clock 2 on, then slide `i` to 165 (a fit for
      the centre clock alone, a miss with clock 2 in use): the message is
      `T["state_misses"]` and `dots: []`.
  - `test_drag_rules`:
    - mouse and pen `dragStart` are sideways at once; touch is not;
    - for a touch drag, moves to offsets (7, 0), (8, 8) and (8, −9) from
      the start point do not apply; (8, 7) applies, and so does every later
      move, including (0, 50); a separate touch drag moving to (−8, 7)
      applies (leftward counts);
    - Show 2 (`i = 160`, `j = 64`, a fit), then `dragStart(1, "mouse", 0,
      0)`, then:
      1. `dragUpdate` to `i = 160` (unchanged, first update): message
         `T["state_fits_one"]`, `updates: 1`;
      2. clear;
      3. `dragUpdate` to `i = 160`: message `null`, `dots: [(160, 64)]`
         (it saved the fit again), `updates: 2`;
      4. `dragUpdate` to `i = 161`: message `T["state_fits_one"]`,
         `dots: [(160, 64), (161, 64)]`, `step: 0`, `updates: 3`;
      5. `dragUpdate` to `i = 172`: message `T["state_misses"]`, `dots`
         still exactly `[(160, 64), (161, 64)]`, `step: 0`, `updates: 4`;
    - Show 2, clear, toggle clock 2 on, `dragStart(2, "mouse", 0, 0)`,
      `dragUpdate` to `i = 165`: message `T["state_misses"]`, `dots: []`;
    - `id` survives every drag result.
  - `test_transitions_do_not_mutate`: `unchanged` is true for every action
    of every case above.

- [ ] **Step 3: Run** `CLOCKS_REQUIRE_NODE=1 uv run pytest
  tests/test_match_clocks_js.py -q`; expected: the new tests fail (no such
  functions).

- [ ] **Step 4: Implement the functions** in the core and export them.

- [ ] **Step 5: Make the page layer call them.** Behaviour is unchanged:
  - `start()` builds its state with `core.initialState(p)`.
  - `onSlider`, `onShow`, `onCheckbox` and `onClear` read the control,
    call the core, assign `w.state`, redraw exactly what they redraw today
    (slider, show and checkbox: everything via `draw`; clear: only the map
    and the summary), and `announce` the message.
  - `pointerdown`: same guards as today (a drag already live, or a button
    other than 0, is ignored); capture the pointer; `drag =
    core.dragStart(event.pointerId, event.pointerType, x, y)`; mouse and pen
    then update at once (the drag is already sideways); touch waits.
  - `pointermove`: ignored unless `drag` is live and `event.pointerId ===
    drag.id`; `({drag, apply} = core.dragMove(drag, x, y))`; update only if
    `apply`.
  - An update (`dragTo`) measures the strip; with zero width it returns
    without touching state or drag (no update consumed, as today). Else it
    computes `i`, calls `core.dragUpdate`, assigns the returned state and
    drag, redraws everything via `draw` (also when `message` is `null`),
    and announces only a non-null message.
  - `pointerup`, `pointercancel` and `lostpointercapture` end the drag
    when `event.pointerId === drag.id`, as today.
  - `saveIfFits`, `stateSentence` and `joinParts` leave the page layer if
    nothing else uses them.

- [ ] **Step 6: Run the gate**; expected: all pass.

- [ ] **Step 7: Commit** ("Move the widget's action rules into the tested core").

- [ ] **Step 8: Focused mutation probes (implementer).** Against the
  committed tree (`git status --porcelain` empty before each mutant),
  break each rule once in `site/match-clocks.js`, run
  `CLOCKS_REQUIRE_NODE=1 uv run pytest tests/test_match_clocks_js.py -q`,
  record which tests failed, then `git checkout -- site/match-clocks.js`
  and confirm `git status --porcelain` is empty again. One mutant at a
  time:
  1. `show` keeps the previous `inUse`;
  2. `show` does not save a fitting guess;
  3. `slide` does not save a fitting guess;
  4. `slide` returns the previous guess's sentence;
  5. `toggleClock` saves a fitting guess;
  6. `toggleClock` omits the surviving line;
  7. `clearDots` resets `step` to 0;
  8. `initialState` starts with every clock in use;
  9. `dragStart` treats pen like touch;
  10. `dragMove` uses `dx` instead of `|dx|`;
  11. `dragMove` uses `|dx| >= |dy|` instead of `>`;
  12. `dragMove` returns `apply: true` before the drag is sideways;
  13. `dragUpdate` skips evaluation when `i` is unchanged;
  14. `dragUpdate` announces only when `i` changed;
  15. `dragUpdate` announces on every update;
  16. a transition mutates its input state (e.g. `state.dots.push`);
  17. the save rule evaluates the guess against the centre clock alone;
  18. `dragUpdate` saves on every update, fitting or not;
  19. `dragUpdate` announces the previous guess's sentence;
  20. `dragMove` drops `Math.abs` from `dy`.
  Every mutant must turn at least one test red; put the table (mutant,
  failing tests) in the report. If a mutant survives, add the test that
  kills it, commit it after the gate, and rerun that mutant.

- [ ] **Step 9: Whole-suite mutation campaign (controller).** After the
  task review, the controller reruns the same 20 mutants against the whole
  suite in a separate, clean worktree that nobody else reads:
  `PYTHONDONTWRITEBYTECODE=1`, every `__pycache__` removed between
  mutants, each mutant applied and restored in `try/finally`, a green
  baseline run before the first mutant and after the last, and
  `git status --porcelain` empty between mutants. Every run, baselines
  and mutants alike, is the whole suite including the slow tests:
  `PYTHONDONTWRITEBYTECODE=1 CLOCKS_REQUIRE_NODE=1 uv run pytest -q -m
  "slow or not slow"` (4,397 tests at `90c36ca`). The table (mutant,
  failing tests across the suite) goes on the PR.

### Task 3: Phone layout

**Files:**
- Modify: `src/clocks/_match_clocks.py` (`match_clocks_block`)
- Modify: `site/styles.css`
- Modify: `tests/test_match_clocks.py`
- Modify if a structure pin needs it: `scripts/check_site_figures.py`,
  `tests/test_check_site_figures.py`

**Interfaces:**
- Produces: `div.mc-bar-group` holding the rows heading, `.mc-rows` and
  `.mc-note`, in that order; `div.mc-map-group` holding the map heading,
  `.mc-map` and `.mc-summary`, in that order. DOM order of the root's
  children after the sliders: bar group, map group, `.mc-clear`,
  `.mc-status` (unchanged reading and tab order).

- [ ] **Step 1: Failing tests** in `tests/test_match_clocks.py`:
  - `test_block_groups`: the two groups exist once each and contain
    exactly the elements above in that order; the root's element children
    are, in order and with nothing else: the data `script`, `h3.mc-heading`,
    `ol.mc-steps`, `p.mc-invite`, `svg.mc-strip`, `div.mc-sliders`,
    `div.mc-bar-group`, `div.mc-map-group`, `button.mc-clear`,
    `p.mc-status`.
  - `test_phone_order_rule`: extract the body of the
    `@media (max-width: 600px)` block from `site/styles.css` with a brace-
    matching reader (not `_css_blocks`, which flattens media queries), then
    parse its rules. Pin: `#match-clocks` has `display: flex` and
    `flex-direction: column`; `#match-clocks .mc-map-group` has `order: 1`;
    `#match-clocks .mc-bar-group` has `order: 2`; `#match-clocks .mc-clear`
    and `#match-clocks .mc-status` have `order: 3`; `#match-clocks
    .mc-clear` has `align-self: flex-start`; no other rule in the file
    sets `order`. Outside the media block, no rule sets `order` or
    makes the root a flex container.
  - `test_hidden_root_stays_hidden`: `#match-clocks[hidden]` keeps
    `display: none` and appears in the file; the phone flex rule's selector
    is exactly `#match-clocks` (lower specificity than
    `#match-clocks[hidden]`).

- [ ] **Step 2: Run them**; expected: fail.

- [ ] **Step 3: Wrap the groups** in `match_clocks_block`, and add the phone
  rules inside the existing 600 px media block. `.mc-clear` gets
  `align-self: flex-start` there so the button keeps its width.

- [ ] **Step 4: Run the gate**; update any rendered-check structure pin
  that the wrappers break so that it pins the new structure, and keep the
  negative fixtures at `tests/test_check_site_figures.py` around lines
  2196-2209 failing for the same reasons.

- [ ] **Step 5: Commit** ("Show the map under the sliders on phones").

### After the tasks (controller)

- Render page 2 in a disposable worktree; measure with the controller's
  scratch Playwright script (not committed): for each viewport, the
  bounding boxes of `.mc-strip`, `.mc-sliders`, `.mc-rows`, `.mc-map`,
  `.mc-summary`, the rows heading, `.mc-note`, `.mc-clear` and
  `.mc-status`, relative to the strip's top; at 375×667, 360×640, 390×844
  and 1280×800; check the design's
  acceptance numbers; take 375×667 screenshots in both themes and look at
  them; run the control route from the design's Testing section (all three
  checkboxes, both sliders, the three Show me buttons, a drag at M = 0.0370,
  Clear dots) with touch
  emulation and record the status text after each action, read after
  the next animation frame (the status is written one frame late). The
  drag runs at M = 0.0370 across x indices 149-171 (the centre-only fits
  at that mass) and must add at least one `data-i`/`data-j` pair on the
  map that was not there before it (Show 2 already saved `(160, 64)`).
  Post the results on the PR.
- Whole-branch review, then Codex xhigh on the PR.
