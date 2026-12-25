# Match the clocks follow-ups: design

Status: draft, revision 1 (2026-12-24), awaiting Codex xhigh review.

PR #36 put the "Match the clocks" interactive on page 2
(`site/story/one-clock-is-not-enough.qmd`; design
`docs/plans/2026-12-05-match-the-clocks-design.md`). Its final review left
four items unfixed, by ruling. This design closes three of them and records
why the fourth stays.

**Owner decisions (2026-12-24).** On "any open tasks?", I suggested the
interactive's phone and wording fixes as the next work. The owner replied
"Let's do your suggested next work". Offered three phone layouts (A: move
the map up on phones; B: A plus compact bar rows; C: sticky controls), the
owner chose "A".

## Intent

The interactive teaches by watching dots collect on the map while the
reader moves the guess. On a phone the map is off-screen whenever a slider
is in reach, so the lesson cannot be seen while it happens. Two pieces of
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

On every phone width the map's bottom is more than 600 px below the top of
the sliders. On desktop, sliders and map fit on one screen together.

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
   - Acceptance: at 375×667 and 360×640, the map's bottom is at most 480 px
     below the top of the strip (expected about 420), so strip, sliders and
     map fit in one screen with room for browser bars. At 1280×800 the
     offsets in the table above are unchanged.
2. **Wording.**
   - `WIDGET_TEXT["invite"]`: "Then put the right clock in use." becomes
     "Then also put the clock at x = 5 in use." The checkbox it refers to is
     labelled "Clock at x = 5"; "the right clock" can be read as "the
     correct clock". My call: keep it a fixed sentence, with a test that
     the "x = 5" in it equals the right-hand clock's position in the demo
     archive's payload, so a moved clock turns the test red.
   - Status sentences get a subject:
     - `state_fits_one`: "This guess fits the clock in use, within the noise."
     - `state_fits_many`: "This guess fits every clock in use, within the noise."
     - `state_misses`: "This guess misses at least one clock in use."
     - `state_outside` and `state_none` already read as sentences and stay.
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
     more sideways than vertical; mouse and pen at once), and when a drag
     update announces (first update, or the guess moved).

   The page layer keeps reading events, measuring the strip, drawing, and
   writing the live region. Behaviour is unchanged; each transition gets
   Node tests with literal expected states and messages, as the existing
   `tests/test_match_clocks_js.py` cases do.

## Non-goals

- **The search index keeps the no-JavaScript note.** Quarto 1.11.9's
  search indexer removes only `script` and `style` elements and has no
  exclusion class (its `noscript` removal is in a different function, not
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
  moved logic: each transition rule broken once must turn a test red.
- A CSS test pins the phone rule: inside the 600 px media query, the root
  lays out as a column and the map group is ordered before the bar rows.
- Manual browser check, recorded on the PR: page 2 rendered and measured at
  the four viewports above, against goal 1's acceptance numbers, with
  screenshots at 375×667 in both themes looked at by a person or a model;
  a touch drag and a slider change at 375 px still save dots and update the
  map.

## Left to the builder

- Whether the phone reorder uses wrapper elements around the bar group and
  the map group, or classes on the existing elements. Wrappers must not
  break the rendered checks' structure assertions; if they need updating,
  update them to pin the new structure.
- The exact names and signatures of the core transition functions.
