# Match the clocks follow-ups: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: draft, revision 1 (2026-12-24), awaiting Codex xhigh review.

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
  that embeds a changed sentence) to the new wording. Search the whole
  repository for each old sentence (`rg -F`), including
  `scripts/check_site_figures.py`, `tests/test_check_site_figures.py` and
  `site/`, and update every copy.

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
  - `dragStart(pointerType, x, y)` → drag `{x0, y0, sideways, updates: 0}`,
    `sideways` true unless `pointerType === "touch"`.
  - `dragMove(drag, x, y)` → `{drag, apply}`: a touch drag becomes sideways
    once |dx| ≥ `INTENT_PX` (8) and |dx| > |dy|; `apply` is whether this
    move updates the guess (true for every move once sideways).
  - `dragUpdate(state, drag, i, p)` → `{state, drag, message}`: sets `i`,
    `step: 0`, saves if it fits (also when `i` is unchanged), increments
    `drag.updates`; `message` is the state sentence on the drag's first
    update or when `i` changed, otherwise `null`.
  - `INTENT_PX` moves from the page layer into the core.

- [ ] **Step 1: Extend the runner** with a `transitions` case kind: each
  case names a payload and a list of actions (`{"do": "show", "n": 2}`,
  `{"do": "slide", "key": "j", "index": 171}`, `{"do": "toggle", "k": 2,
  "checked": true}`, `{"do": "clear"}`, `{"do": "dragStart", ...}`,
  `{"do": "dragMove", ...}`, `{"do": "dragUpdate", "i": ...}`), applied in
  order from `initialState(p)`; the answer is, per action, the resulting
  state (and drag, for drag actions) and message.

- [ ] **Step 2: Write the failing tests** in `tests/test_match_clocks_js.py`:
  - `test_initial_state`: `{i: 160, j: 27, inUse: [false, true, false],
    dots: [], step: 1}`.
  - `test_show_sequence`: Show 1, 2, 3 from the start; states and messages
    equal the three `ANNOUNCEMENTS` literals; dots after step 3 are
    `[(160, 64), (120, 156)]`.
  - `test_keyboard_route_names_survivors`: Show 3; slide `i` to 208; slide
    `j` one index at a time from 157 to 182; toggle clock 2 on. Assert the
    final message as a literal, and that its count and spans equal those
    computed in the test from `reference_state(i, j, (False, True, True), p)
    == "fits"` over the final dots. Then toggle clock 2 off and assert that
    message, then clear and assert `T["cleared"]` and no dots.
  - `test_slide_and_toggle_rules`: a slide to a fitting guess saves it,
    to a missing guess does not; a toggle never adds a dot; `step` is 0
    after slide and toggle and `n` after show.
  - `test_drag_rules`: mouse `dragStart` is sideways at once; for a touch
    drag, moves to offsets (7, 0) and then (8, 8) from the start point do
    not apply, and a move to (8, 7) does, as does every later move; a first
    `dragUpdate` announces; a second at the same `i` returns `null` but
    still saves a fitting guess that `clearDots` had removed (clear between
    the two updates); a third at a new `i` announces.
  - `test_transitions_do_not_mutate`: the input state and drag are deep-
    equal to copies taken before each call (checked inside the runner, and
    reported per action).

- [ ] **Step 3: Run** `CLOCKS_REQUIRE_NODE=1 uv run pytest
  tests/test_match_clocks_js.py -q`; expected: the new tests fail (no such
  functions).

- [ ] **Step 4: Implement the functions** in the core and export them.

- [ ] **Step 5: Make the page layer call them.** `onSlider`, `onShow`,
  `onCheckbox`, `onClear` and `dragTo`, and the `pointerdown`/`pointermove`
  handlers, reduce to: read the event, call the core, assign `w.state`
  (and the drag), redraw what that action redraws today (`onClear` still
  redraws only the map and summary), and `announce` a non-null message.
  `saveIfFits`, `stateSentence` and `joinParts` leave the page layer if
  nothing else uses them. Behaviour is unchanged.

- [ ] **Step 6: Run the gate**; expected: all pass.

- [ ] **Step 7: Commit** ("Move the widget's action rules into the tested core").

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
  - `test_block_groups`: the two groups exist once each, are children of
    the root, contain exactly the elements above in that order, and the
    root's element children after `.mc-sliders` are bar group, map group,
    clear button, status, in that order.
  - `test_phone_order_rule`: extract the body of the
    `@media (max-width: 600px)` block from `site/styles.css` with a brace-
    matching reader (not `_css_blocks`, which flattens media queries), then
    parse its rules. Pin: `#match-clocks` has `display: flex` and
    `flex-direction: column`; `#match-clocks .mc-map-group` has `order: 1`;
    `#match-clocks .mc-bar-group` has `order: 2`; `#match-clocks .mc-clear`
    and `#match-clocks .mc-status` have `order: 3`; no other rule in the
    file sets `order`. Outside the media block, no rule sets `order` or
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

- Render page 2 in a disposable worktree; run the measurement script
  against 375×667, 360×640, 390×844 and 1280×800; check the design's
  acceptance numbers; take 375×667 screenshots in both themes and look at
  them; run the control route from the design's Testing section (all three
  checkboxes, both sliders, the three Show me buttons, a drag at M = 0.0370,
  Clear dots) with touch
  emulation and record the status text after each action. Post the results
  on the PR.
- Whole-branch review, then Codex xhigh on the PR.
