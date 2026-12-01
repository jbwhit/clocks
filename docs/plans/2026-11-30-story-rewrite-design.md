# Story rewrite: design

Status: draft, 2026-11-30. Track 4 of the work that followed the
2026-11-17 audit (`docs/audits/2026-11-17/README.md`, findings S2-S4,
C1, C4, V1 in part). Option B, chosen by the owner on 2026-11-30: the
full arc with its new figures, in three pull requests.

## Intent

The story pages read as a ladder of demos written partly for an auditor.
The audit's story review (`docs/audits/2026-11-17/reviewers/story.md`)
found the spine the site already has and does not show: **each page sets
two worlds that give the same clock readings beside each other, and asks
what it takes to tell them apart.** Near and light against far and heavy;
a mass and its mirror image; a wide weak blob and a narrow dense one; mass
1 and mass 2 swapped; two masses and three; a mass's direction and its
distance.

This track rewrites the eight story pages and the landing page around
that spine. Every page opens with its question and carries a figure that
shows the answer, and no sentence describes something its figure does not
show.

**Reader (my call):** a numerate non-specialist who has heard of GPS and
relativity. Code stays folded for readers who want it. Mechanics stay in
Part 2.

## Decided by the owner

These are the owner's decisions, in their words where quoted:

- **Page order and titles (2026-11-18):** 1 Clocks as Gravimeters;
  2 One Clock Is Not Enough; 3 The Search; 4 Where to Put the Clocks;
  5 Point or Blob? (the density page, moved up from 7); 6 Two Hidden
  Masses; 7 How Many Masses?; 8 Gravitational Echolocation. Page 4 needs
  new content, not just a rename.
- **URLs:** "keeping existing URLs -- don't need to".
- **Provenance:** certification and provenance language stays off the
  story pages and lives on the Reproducibility page. A test already
  enforces this.
- **Page 8's mass tolerance (2026-11-26):** "reword, do not tighten the
  tolerance".
- **Page 8 and the population study (2026-11-29):** "leave the story's
  use of it to the rewrite". The use is decided in this document.
- **Scope (2026-11-30):** option B. That means the full arc, with the new
  figures, split into a structure pull request, then pages 1-4, then
  pages 5-8.

## Goals

1. Put the eight pages in the approved order and give them the approved
   titles. Page files take names that match the titles.
2. Give each page one question, stated in its first paragraph, and one
   figure that answers it.
3. Add seven new figures (F1-F7 below). Every one is either exact or
   drawn from data already committed. None runs a new particle filter at
   site build time.
4. Make every sentence that states a run-dependent number come from a
   sentence function that reads the same data the figure draws. This is
   the rule #31 established.
5. Give every figure a cell draws anywhere on the site alt text
   (`fig-alt`), and have the figure contract check it.
6. Close the carried items:
   - page 8's mass-tolerance sentence;
   - the `--video` wording;
   - the "toss-up" framing;
   - the story's use of the population study.

## Non-goals

These are outside this track:

- **The "Match the clocks" interactive.** It is the next track. Page 2
  and page 3 are written so that it can slot in later.
- **The landing-page hero visual (V6).**
- **Re-recording any demo or changing any demo's settings.** The
  replay archives in `assets/replays/` are used as they are.
- **New studies or new filter runs at build time.** Two cells already run
  a filter while the site builds: the landing page's round-trip cell and
  page 7's model study. Page 3's 400-particle rerun is removed (see F2).
- **An "in pictures" section for the particle-filter method page.**
- **Redirects beyond Quarto `aliases:`.**

## Anti-goals

The rewrite has failed, even if it renders, if any of these happen:

- A fixed sentence asserts a result that depends on a run. Example: "the
  filter's cloud splits into two".
- A claim is broader than what is exact. Example: "a symmetric ring
  cannot tell a mass from its mirror image". That claim is false for
  labelled channels and is already in `FORBIDDEN_CURRENT_CLAIMS` in
  `scripts/check_site_links.py`.
- Audit or provenance language comes back onto a story page.
- The live site is incoherent between pull requests. The site deploys on
  every merge, so each pull request must leave it readable.

## The spine, page by page

Each entry gives the question, the two worlds, the beats and the figures.
"Existing" means the figure stays as it is apart from added alt text.

### Landing (`index.qmd`)

- **Opening:** the audit's rewrite, adapted. GPS corrects for Einstein;
  run the idea backwards; a set of clocks that disagree tells you where
  the mass is.
- **Video:** the existing 2D demo video stays. Its truth marker shows
  from the first frame, so the page does not ask the reader to guess
  first.
- **Contents list:** each page's question, not an abstract summary.
- **Trailing question:** the list ends by trailing page 8's question,
  "could she feel the Sun?".
- **Round-trip code cell:** stays.

### 1. Clocks as Gravimeters: "Is this real?"

- **Order:** evidence first (GPS, then the Tokyo Skytree), the formula
  second.
- **Scale reveal:**
  - At Earth's surface, 2Φ/c² is about 1.4×10⁻⁹. The toy allows |2Φ| up
    to 0.1, so it turns gravity up tens of millions of times.
  - The factor is computed in a cell from those two constants, not
    typed.
  - The sentence links to Units and Scales.
- **Figure:** the existing rate-against-distance curve.
- **Cut:** the "gravity camera" metaphor (my call; nothing later uses
  it).

### 2. One Clock Is Not Enough: "Near and light, or far and heavy?"

**Geometry.** This page uses the 1D demo's geometry throughout: clocks
at -5, 0 and 5, `track_offset=1.0`, truth at x = 2.5 with M = 0.10.

- This resolves C1, where the prose and code disagreed on 1.0 and 2.0.
- The twin of the truth is chosen so that the x = 0 clock reads exactly
  the same. Its mass is M_twin = M · r_twin / r_truth, with distances
  measured to that clock.
- A printed pair of readings shows the twins agree at that clock.

**New figure F1, the surviving worlds.**
- **Panels:** three. Each shows the exact posterior in (x, M) on a grid,
  given clock 0 alone, clocks 0 and 5, and all three clocks.
- **Data:** the first reading of the committed `demo_1d` archive.
- **Prior:** the archive's own uniform prior box.
- **Construction:** no filter runs. This is an exact density on a grid,
  so its shape is a fact about the data, not about a seed.
- **Prose:** it describes the shapes only after the builder has looked
  at the rendered figure, and in words that stay true for that fixed
  input.

**Cut:** the 5-clock, offset-2.0 comparison plot, which F1 replaces.

**Kept:** the noise-floor callout.

**Hand-off:** "the next page shows a machine doing this search".

### 3. The Search: "How does a machine do what the last page did by hand?"

- **Meet the filter.** The "Meet the detective" paragraph is rewritten
  in plain words: a thousand guesses, re-scored after every reading, the
  bad ones dropped and the good ones copied and nudged. The technical
  terms (tempering, Metropolis-Hastings) move behind a link to Part 2.
  "Detective" is cut (my call).
- **Video:** the existing `demo_1d` video stays.
- **New figure F2, the search from the prior.**
  - **Cloud strip:** the `demo_1d` archive's cloud in (x, M) at frame 0
    (the prior) and after a handful of readings. The builder picks the
    frames after looking.
  - **Overlay:** each frame shows the exact grid posterior from F1's
    machinery for the same readings, as a contour. The reader can then
    see that the cloud covers the region the exact answer covers.
  - **Convergence figure:** it is redrawn from the archive's per-step
    mean and covariance. The 400-particle rerun on the page is deleted.
  - **"What to notice":** its numbers ("about 10% after the first
    reading, about 2% after twenty-five") come from a sentence function
    over the archive.

### 4. Where to Put the Clocks: "Why not a neat row?"

The page replaces "Into the Plane".

**Two worlds:** a mass and its mirror image across a row of clocks.

**The beat:**
- For one point mass, the ratio of two clocks' potentials is the inverse
  ratio of their distances to it. So each pair of readings puts the mass
  on a circle of fixed distance ratio (an Apollonius circle) in the
  mass's plane.
- GPS intersects spheres of known distance; this intersects circles of
  known distance ratio.
- The geometry is exact for one point mass in this model. That includes
  the perpendicular `track_offset`, because d² = |p − c|² + h² keeps
  every equal-ratio set a circle or a line.

**New figure F3, the circles.**
- **Left panel:** the 2D demo's eight clocks, at their `track_offset` of
  3.0, with noise-free readings from the 2D demo's truth. A few pairs'
  circles all pass through the truth.
- **Right panel:** the same number of clocks in a straight row. Every
  circle is centred on the row's line, so every pair of circles that
  meets at the truth also meets at its mirror image.
- **The exact claim, stated narrowly:** reflection across the line
  through a row of clocks leaves every clock where it is, so every
  channel reads the same. This is the only mirror claim the page makes;
  the ring version stays forbidden.
- **Construction:** geometry only, with no filter run.
- **Not done:** a filter run on the row is deliberately not shown. A
  particle filter can lose one of two exact modes by chance, and a
  figure that did so would mislead.

**Kept:** the 2D demo video, framed as the filter doing this
intersection with noisy readings.

**Cut:**
- the asymmetry bullet;
- the "2D costs particles" callout, whose promise nothing later keeps;
- the scatter of surviving hypotheses after 25 readings, which F3
  replaces.

### 5. Point or Blob?: "Is it even a point?"

The page is "Beyond Point Masses", moved and retitled.

**Two worlds:** a wide, weak profile and a narrow, dense one.

**Kept:**
- the opening sentence ("ore bodies, …"), as the page's reason to exist;
- the existing density demo figure;
- the existing spreading figure.

**New figure F4, the twin profiles.**
- **Choice of twins:** two Gaussian line densities of clearly different
  widths, chosen at build time by least squares. One width is fixed and
  the centre and amplitude are fitted, so that the demo's five clock
  readings agree.
- **Plot:** both profiles above, with both sets of readings at the
  clocks.
- **Sentence:** a sentence function states the largest mismatch, in
  units of the observation noise.

**New figure F5, the ridge.**
- **Data:** the `demo_density` archive's final cloud, in (σ, A).
- **Sentence:** a sentence function gives the width-amplitude
  correlation. It was measured at −0.95 for this draft; the page
  computes it.
- **Section:** these replace the asserted "A new degeneracy" section.

**Cut:**
- the implementation lines about the rejuvenation move's covariance,
  which belong in Part 2;
- the "Where this could go" callout, along with its someday-maybe link
  (my call, so the story ends on page 8's coda).

### 6. Two Hidden Masses: "Which is which?"

**Two worlds:** the same pair with labels swapped.

**New figure F6, label switching.**
- **Data:** the `demo_multi_mass` archive's final cloud in (x₁, x₂).
  The library keeps x₁ < x₂, so the cloud lies on one side of the
  diagonal.
- **Mirror copy:** its reflection across the diagonal is drawn beside
  it. Because the likelihood is exactly symmetric under the swap, the
  reflection is the other half of the unlabelled posterior.
- **Diagonal:** marked as the line the filter never crosses.
- **The point:** the average of the two halves lands on the diagonal,
  between two right answers, which is a wrong one.

**Prose:**
- Narrate the 2D two-mass video: what to watch for and when.
- Remove the "normalized ordered version" implementation lines.
- Rename the "an honest limitation" heading.

**Superposition figure:** it stays, with its offset already disclosed.
Whether to bring it onto `track_offset=1.0` (C4) is left to the builder.
If its numbers change, its caption and the sentence after it must be
recomputed and checked.

### 7. How Many Masses?: "Who told you there were two?"

- **Light edit:** the page was rebuilt in #31.
  - Add the question.
  - Remove the remaining audit voice ("Both budgets are finite-particle
    estimates …" is shortened, not deleted: the reader must still learn
    that the strips are spread over filter seeds on one dataset).
  - Keep every sentence function.
- **Toss-up:** the page keeps the two-mass scenario but does not call it
  a toss-up. The #31 measurement shows two masses leading in 28 of 30
  runs at 2,000 particles and 3 of 4 at 20,000. So the page describes
  the strip through the existing sentence functions and asserts no odds.
  This is my call; the owner may want the word back.

### 8. Gravitational Echolocation: "How far does the sense reach?"

**Kept:**
- the premise (lines 7-21 today);
- the signal-against-range figure;
- the 3D demo video.

**Moved:** the Q-matrix derivation goes to the evidence section of
`method/the-particle-filter.qmd`, and page 8 links to it.

**"How far does the sense reach?"**
- **Lead study:** the population study leads. It is the larger study,
  with 384 cases and random directions, masses and ranges, so its answer
  generalizes further.
- **Figure:** `population_study_figure`, already built for the
  Reproducibility page.
- **Sentences:** `bands_sentence` and `overall_sentence`.

**New figure F7, direction against distance.**
- **Data:** for each of the 384 cases, the angle between the posterior
  mean and the true position, and the relative range error, both
  against range.
- **Source:** both are computed from `assets/echolocation_population_study.json`
  and its manifest. The draft's own probe gave median direction errors
  from 0.5° to 6.7°, and median range errors from 2% to 44%, across the
  six bands. The page computes its own.
- **The beat:** direction survives while distance goes, which is page 2's
  problem returning from outside. The 1/R² gradient gives direction;
  only the 1/R³ curvature gives distance.
- **Code:** a module function with tests, as in `_population_study.py`.

**"Does it know when it's lost?"**
- **Figure:** the range study (`range_study_figure`, 72 runs) stays as
  the calibration figure: the filter's claimed uncertainty grows with
  its error.
- **Mass-tolerance sentence:** it is reworded as the owner asked. It
  says what the 0.04 check does establish: little, for this range study.
  The mass prior's centre (0.0775) lies within 0.0025 of the true mass
  (0.080), so an estimate that learned nothing about mass would pass.
  A cell computes that gap. In the population study, where true masses
  run from 0.02 to 0.08, the check means more, and the page says so only
  if a sentence function shows it.

**Verdict:** it gives a verdict, bounded to this setup. A sense of place
out to some range and a sense of direction beyond it, with both numbers
from sentence functions.

**Coda:** it stays as written and ends the page.

**Reproduce callout:** it leaves the page. Its commands are already on
the Reproducibility page. The `uv run demo-echolocation-3d` line there,
or wherever it lands, must say what the command does since #30: it
records a run and writes `.npz` and `.png`, plus `.mp4` with `--video`.

## The new figures, summarized

| # | Page | Source | Exact or data? | Build cost |
|---|---|---|---|---|
| F1 | 2 | grid posterior over the first `demo_1d` reading | exact | grid, < 1 s |
| F2 | 3 | `demo_1d` archive frames plus F1's grid contours; convergence from archive | committed data | < 2 s |
| F3 | 4 | Apollonius circles from noise-free readings | exact | < 1 s |
| F4 | 5 | least-squares twin profile | exact (deterministic fit) | < 1 s |
| F5 | 5 | `demo_density` archive final cloud | committed data | < 1 s |
| F6 | 6 | `demo_multi_mass` archive final cloud and its reflection | committed data, exact symmetry | < 1 s |
| F7 | 8 | population study and manifest | committed data | < 1 s |

**Code.** Figure builders live in `src/clocks/` and follow the existing
pattern: a `*_figure(data, colors)` builder, `THEMES`, `style` and
`show`, light and dark renderings. Sentence functions live beside their
builder. The plan decides which module each goes in, within the
500-line guideline.

**Render time.** CI's site render takes about 4 min 52 s today. This
track must not lengthen it by more than 30 s, and should shorten it,
since page 3's rerun goes.

## Delivery: three pull requests

Each pull request has its own plan reviewed by Codex, its own
implementation and its own merge gate. Each leaves the live site
coherent.

**PR A, structure.**
- **Moves and titles:**
  - `git mv` the renamed pages: `the-search-in-one-dimension` becomes
    `the-search`, `into-the-plane` becomes `where-to-put-the-clocks`,
    and `beyond-point-masses` becomes `point-or-blob`.
  - Reorder the sidebar and give it the new titles.
  - Set Quarto `aliases:` on each renamed page, so old links redirect.
- **Links:**
  - Fix the landing contents list's links and order. Its prose comes in
    PR B.
  - Fix every "next page" hand-off for the new order.
  - Fix every cross-link: `rg` finds them in `site/`, `README.md`,
    `scripts/check_site_*.py` and the tests listed in the appendix.
- **Page 4's title:** "Where to Put the Clocks" with today's content
  would describe something the page does not do. So in PR A the page is
  titled "Into the Plane" and only its file moves; PR B retitles it.
  The other two retitles fit their current content.
- **Assets:** no new figures.

**PR B, the landing page and pages 1-4.**
- F1, F2 and F3, plus the prose for those pages as described above.
- Alt text on every figure on these pages.

**PR C, pages 5-8.**
- F4-F7, and the prose for those pages.
- The Q-matrix move and the carried page 8 items.
- Alt text for every remaining cell-drawn figure on the site, including
  Part 2 and Part 3.

**Who writes what:**
- Prose is written by Claude.
- Self-contained figure builders and sentence functions with clear
  inputs and outputs may be implemented by Codex.
- The reviewer of any piece is always from a different family than its
  author.

## Checks that move with the pages

- **`scripts/check_site_figures.py`:** its `EXPECTED_ALT` and
  `EXPECTED_PROSE` entries change, and `EXPECTED_ALT` gains an entry for
  each figure.
- **`scripts/check_site_links.py`:**
  - Its contract rows follow the renamed paths.
  - Any row whose source text goes away is removed with a stated
    reason, not silently.
  - `FORBIDDEN_CURRENT_CLAIMS` stays and gains nothing unless a review
    finds a new false claim.
- **Pinned passages:** `tests/test_site_figure_style.py` keeps the
  pinned whole-cell form from #28. Each changed passage is re-pinned.
  The provenance-off-story test keeps passing unchanged.
- **New code:** each new figure builder and sentence function gets unit
  tests with exact expected values where the input is literal. Where an
  input is computed from `rng` output, the tests compare at
  `rtol=1e-12`, because archives recorded on arm64 differ in low bits
  from Linux runners (#27).

## Left to the builder

- Which frames F2 shows, and the exact number of circles F3 draws.
- Module placement and names, within the patterns above.
- Wording, under the rules above. Each figure's prose is written only
  after the builder has looked at the rendered figure in both themes.
- Whether F1 uses one reading or a few, provided pages 2 and 3 use the
  same data.
- Whether to bring the page 6 superposition figure onto
  `track_offset=1.0`.

## My calls, for the owner to check

1. **The reader:** a numerate non-specialist.
2. **Metaphors:** cut "gravity camera" and "detective".
3. **Page 4:** geometry only (F3), no filter run on the row of clocks.
4. **The "toss-up" word:** dropped from page 7 (see above).
5. **Page 8 lead:** the population study leads, and the 72-run range
   study stays as the calibration figure.
6. **The someday-maybe callout:** dropped from the story.
7. **The Reproduce callout:** off page 8.
8. **Alt text:** required on every cell-drawn figure site-wide, enforced
   by the figure contract.
9. **Redirects:** Quarto `aliases:` on renamed pages.
10. **Page 4 in PR A:** keeps the title "Into the Plane" until PR B
    gives it its content.

## Appendix: files that reference story paths today

`site/_quarto.yml`, `site/index.qmd`, every `site/story/*.qmd`,
`site/method/notation-and-glossary.qmd`,
`site/method/units-and-scales.qmd`,
`site/reproduce/getting-started.qmd`,
`site/reproduce/reproducibility.qmd`, `scripts/check_site_figures.py`,
`scripts/check_site_links.py`, `tests/test_site_figure_style.py`,
`tests/test_generated_assets.py`, `tests/test_check_site_figures.py`,
`docs/someday-maybe.md`.
