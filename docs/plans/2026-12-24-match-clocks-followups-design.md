# Match the clocks follow-ups: design

Status: approved, revision 3 (2026-12-24). Codex xhigh returned SOUND
ENOUGH TO PLAN on revision 2 (`e640130`) in round 2, with three Minor
findings, applied here. Revision 2 took in round 1 on revision 1
(`9580374`): NOT YET SOUND, two Important and four Minor findings, all
accepted.

PR #36 put the "Match the clocks" interactive on page 2
(`site/story/one-clock-is-not-enough.qmd`; design
`docs/plans/2026-12-05-match-the-clocks-design.md`). Its final review left
five items unfixed, by ruling. This design closes three of them and records
why the other two stay: the search-index note (Non-goals) and a
disagreement between the JS and Python references on a zero-mass guess
placed exactly at a clock, which #36 ruled no reader can reach.

**Owner decisions (2026-12-24).** On "any open tasks?", I suggested the
interactive's phone and wording fixes as the next work. The owner replied
"Let's do your suggested next work". Offered three phone layouts (A: move
the map up on phones; B: A plus compact bar rows; C: sticky controls), the
owner chose "A".

## Intent

The interactive teaches by watching dots collect on the map while the
reader moves the guess. On a phone the sliders and the map do not fit on
one screen together (on the short phones measured, by a wide margin), so
the lesson cannot be seen while it happens. Two pieces of
wording read ambiguously, and the code that turns reader actions into state
changes has no automated test.

## Measured now (main at `c4ff90a`)

Page 2 rendered with Quarto 1.11.9 and measured in headless Chromium.
Offsets are in CSS px from the top of the strip (`.mc-strip`):

| viewport | sliders | bar rows | map |
|---|---|---|---|
| 375×667 | 87-239 | 310-642 | 746-885 |
| 360×640 | 83-235 | 306-638 | 742-874 |
| 390×844 | 91-243 | 314-646 | 750-896 |
| 1280×800 | 179-271 | 321-462 | 544-844 |

From the top of the sliders to the bottom of the map is 798 px at
375×667, 791 px at 360×640 and 805 px at 390×844, against roughly 550, 520
and 730 px of visible page once browser bars are counted. On desktop,
sliders and map fit on one screen together.

## Goals

1. **Phone layout (owner's choice A).** At widths up to 600 px (the
   widget's existing phone breakpoint), show the map heading, the map and
   the saved-fit summary directly after the sliders, before the bar rows.
   - Only the visual order changes, through CSS. The DOM order, and so the
     reading and tab order, is unchanged.
   - The moved elements are not focusable (the map is `aria-hidden`; the
     heading and summary are text), so focus order still matches visual
     order. The "Clear dots" button and the status line stay where they are
     in both orders: after the bar rows. My call: moving "Clear dots" with
     the map would put a focusable control visually before the checkboxes
     but after them in tab order.
   - Above 600 px nothing changes.
   - The full phone visual sequence, top to bottom: worked example and
     invitation, strip, sliders, map heading, map, saved-fit summary, rows
     heading, bar rows, band note, "Clear dots", status line.
   - Acceptance: at 375×667 and 360×640, measured from the top of the
     strip, the map's top is positive (below the sliders' bottom) and its
     bottom is at most 480 px (expected about 420), so strip, sliders and
     map fit in one screen with room for browser bars. The rows heading's
     top is below the summary's bottom, and "Clear dots" is below the band
     note. At 1280×800 the offsets in the table above are unchanged.
2. **Wording.**
   - `WIDGET_TEXT["invite"]`: "Then put the right clock in use." becomes
     "Then also put the clock at x = 5 in use." The checkbox it refers to is
     labelled "Clock at x = 5"; "the right clock" can be read as "the
     correct clock". My call: keep it a fixed sentence, with a test that
     the "x = 5" in it equals the right-hand clock's position in the demo
     archive's payload, so a moved clock turns the test red.
   - Sentences without a subject get one. The #36 follow-up was about
     announcements such as "12 still fit the clocks in use", where the
     listener has to guess what "12" counts. The survivor sentences name
     the saved fits:
     - `surviving_one`: "One saved fit still fits the clocks in use, at
       x = {x}, M = {m}."
     - `surviving_many`: "{count} saved fits still fit the clocks in use,
       x from {x0} to {x1}, M from {m0} to {m1}."
     - `surviving_zero` ("None of the saved fits fits the clocks in use.")
       and `surviving_none_in_use` already name them and stay.

     The guess-state sentences get "This guess":
     - `state_fits_one`: "This guess fits the clock in use, within the noise."
     - `state_fits_many`: "This guess fits every clock in use, within the noise."
     - `state_misses`: "This guess misses at least one clock in use."
     - `state_outside` and `state_none` already read as sentences and stay.

     Complete announcements are pinned as literals in the Node tests, for
     example the checkbox announcement on a shortened keyboard route
     (Show me step 3; x to 2.40; M stepped one index at a time, visiting
     every value from 0.0905 to 0.0960 inclusive; then the clock at x = 5
     put in use; visiting only the endpoints leaves two survivors, not
     12): "This guess fits every clock in use,
     within the noise. 12 saved fits still fit the clocks in use, x from
     2.40 to 2.40, M from 0.0905 to 0.0960." The exact count and spans are
     whatever the route produces; the plan fixes the route.
   - Page prose that says "the centre and right clocks" (page 2 and the
     static figure's text) stays: next to "centre", "right" reads as a
     side.
3. **Testable transitions.** Move what each reader action does to the
   widget's state out of the page layer and into the pure core
   (`MatchClocksCore` in `site/match-clocks.js`), so the Node-run tests
   cover it:
   - the start state;
   - a slider change, a "Show me" press, a checkbox change and "Clear dots":
     each takes the state and the action and returns the new state and the
     status message to announce (or none);
   - the drag rules: when a touch becomes a drag (`INTENT_PX` sideways and
     more sideways than vertical; mouse and pen at once); that every
     accepted drag update evaluates the guess and saves it if it fits,
     even when the position index is unchanged; and that an update
     announces only on a drag's first update or when the guess moved.

   The page layer keeps reading events, measuring the strip, drawing, and
   writing the live region. Behaviour is unchanged; each transition gets
   Node tests with literal expected states and messages, as the existing
   `tests/test_match_clocks_js.py` cases do.

## Non-goals

- **The search index keeps the no-JavaScript note.** Quarto 1.11.9's
  search indexer removes the title block, the table of contents, and
  `script` and `style` elements, then indexes section text; it has no
  per-element exclusion class (its `noscript` removal is in a different function, not
  the search index). The workarounds (the note's text in CSS `content`, or
  rewriting `search.json` after the render) cost more than the harm: a
  search for "JavaScript" lists page 2.
- No change to desktop layout, the physics, the payload's numbers, the
  worked example or the static figure.
- No browser automation in CI (a non-goal of the original design too).
  The event listeners themselves stay covered only by the manual browser
  check below.
- No VoiceOver pass (the owner skipped it on #36).

## Constraints

- Every existing guard keeps passing: `tests/test_match_clocks.py`,
  `tests/test_match_clocks_js.py`, the rendered checks in
  `scripts/check_site_figures.py` (widget text shown before the script
  runs, `_MC_SHOWN_TEXT`) and the site link and story checks. Where a guard
  pins changed text, it is updated to the new text, not loosened.
- Node 18 or later; CI already requires it (`CLOCKS_REQUIRE_NODE=1`).
- The core stays free of `document` and `window`.
- Public repo: no local paths in committed files.

## Testing

- Node tests for each transition (goal 3), with mutation probes on the
  moved logic: each transition rule broken once must turn a test red. The
  probes include a drag update that skips evaluation when the index is
  unchanged.
- A CSS test pins the phone rule and reads only the 600 px media query's
  block (the existing `_css_blocks` helper in `tests/test_match_clocks.py`
  flattens media queries, so it cannot be used as is). It pins the root as
  a column and the order of every reordered element, so that the full
  sequence in goal 1 follows: neither the map ahead of the strip and
  sliders, nor "Clear dots" ahead of the checkboxes, passes.
- Manual browser check, recorded on the PR, on a fresh render of page 2:
  - measured at the four viewports above, against goal 1's acceptance
    numbers;
  - screenshots at 375×667 in both themes, looked at by a person or a
    model;
  - at 375×667 with touch emulation, every control exercised through real
    events, with the status text recorded after each: Show me 1, 2 and 3;
    the x slider and the M slider; set M to 0.0370, then a touch drag along
    the strip, which must save dots (at the starting mass 0.0185 no
    position fits, so a drag there saves nothing); the right clock's
    checkbox on and off; the left clock's checkbox on and off; the centre
    clock's checkbox off (no clock in use) and back on; "Clear dots".
  The event listeners themselves have no automated test; this check is
  their coverage.

## Left to the builder

- Whether the phone reorder uses wrapper elements around the bar group and
  the map group, or classes on the existing elements. Wrappers must not
  break the rendered checks' structure assertions; if they need updating,
  update them to pin the new structure.
- The exact names and signatures of the core transition functions.
