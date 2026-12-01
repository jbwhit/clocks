# Story rewrite: design

Status: approved, revision 4 (2026-11-30). Codex xhigh returned SOUND
ENOUGH TO PLAN on f954c7a in round 4, with two Minor findings, both
applied. Revision 2 takes in Codex xhigh
spec round 1, which returned NOT YET SOUND with one Critical, six Important
and two Minor findings, all accepted, and the builder check's questions.
Revision 3 takes in round 2: no Critical findings, and three Important and
four Minor findings, all accepted. Revision 4 takes in round 3: no
Critical findings, and two Important and four Minor findings, all
accepted.

This is track 4 of the work that followed the 2026-11-17 audit
(`docs/audits/2026-11-17/README.md`, findings S2-S4, C1, and V1 in part).
It follows option B, which the owner chose on 2026-11-30: the full arc
with its new figures, delivered in three pull requests.

## Intent

The story pages read as a ladder of demos written partly for an auditor.
The audit's story review (`docs/audits/2026-11-17/reviewers/story.md`)
found the spine the site already has but does not show: **each page sets
two worlds that give the same clock readings beside each other, and asks
what it takes to tell them apart.** The pairs are:

- near and light against far and heavy;
- a mass and its mirror image;
- a wide, weak blob and a narrow, dense one;
- mass 1 and mass 2, swapped;
- two masses and three;
- a mass's direction and its distance.

This track rewrites the eight story pages and the landing page around
that spine. Every page opens with its question, and every page carries a
figure that shows the answer. No sentence describes something its figure
does not show.

**Reader (my call):** a numerate non-specialist who has heard of GPS and
relativity. Code stays folded for readers who want it, and the
mechanics stay in Part 2.

**Framing rule (Codex r1):** clock comparisons constrain differences in
potential, and the geometry and the model decide what those differences
can locate. The physics is a toy whose gravity is turned up to make the
effect visible. Real measurements are cited as measurements: GPS, and
the Tokyo Skytree comparison, which measured the redshift across a
height difference that had been surveyed independently. The toy's
curves are cited as illustrations of the model.

## Decided by the owner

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
- **Scope (2026-11-30):** option B: the full arc, its new figures, and
  three pull requests (structure; pages 1-4; pages 5-8).

## Goals

1. Put the eight pages in the approved order, under the approved
   titles. Page files take names that match the titles.
2. Give each page one question, stated in its first paragraph, and one
   figure that answers it.
3. Add seven new figures, F1-F7. Each is either a grid evaluation or a
   closed-form construction from the model, or is drawn from data
   already committed. None runs a new particle filter at site build
   time.
4. **The data rule.** Any text that states a result depending on a run
   or on committed data must be one of two kinds. This covers prose,
   captions, alt text and clip descriptions, so a number, a count, a
   timing or a shape change is included.
   - **(a)** It is generated at build time by a sentence function that
     reads the same data the figure draws.
   - **(b)** It is fixed text that a test checks against that data. The
     existing `test_description_numbers_are_the_archives` is the model
     for this.

   Text that states neither kind of result stays structural: what the
   figure shows, not what it found.

   **Kept clip descriptions:** the rule applies to the clip descriptions
   this rewrite keeps, not only to new text. Today's archive tests check
   selected numbers. Qualitative claims beside them, such as "each of
   the next few tightens it" or "the predicted slowing closes on the
   measured one", can change without any test failing. Each pull request
   audits every clip description and clip caption on its pages. For
   example, the 2D two-mass caption says "ten randomly placed clocks".
   Each qualitative claim is either made structural or checked against
   the archive by a test.
   - PR B: the 2D clip's caption and description (landing page and
     page 4), and the 1D clip's caption and description (page 3).
   - PR C: the two clips on page 6, the model-comparison clip on page 7
     (its 40/60 endpoint and the lead changes at readings 10 and 19 are
     already checked), and the 3D clip on page 8.

   **Generated text:** a source-only vocabulary test cannot establish
   what a sentence function will print. So each sentence function used
   on a story page gets a test on the text it actually returns.

   That test alone cannot catch a page that never calls the function,
   because the rendered checker skips pages with no `EXPECTED_PROSE`
   entry. So each pull request that adds a generated sentence to a page
   also adds that sentence's `EXPECTED_PROSE` entry. Comparisons that are only visual are
   not asserted. For example, nothing may claim that the cloud agrees
   with the exact posterior unless a sentence function measures it.
5. Give every figure a cell draws anywhere on the site alt text
   (`fig-alt`), and make the figure contract enforce complete coverage.
6. Close the carried items:
   - page 8's mass-tolerance sentence;
   - the `--video` wording;
   - the "toss-up" framing;
   - the story's use of the population study.

## Non-goals

- **The "Match the clocks" interactive.** It is the next track. Pages 2
  and 3 are written so that it can slot in later.
- **The landing-page hero visual (V6).**
- **Re-recording any demo or changing a demo's settings.** The replay
  archives in `assets/replays/` are used as they are.
- **New studies, or new filter runs at build time.** Seven cells run a
  filter while the site builds today:
  - the landing page;
  - pages 3 and 4;
  - two cells on page 7 (one study per case);
  - the method page;
  - Getting Started.

  This rewrite removes the cells on pages 3 and 4 (F2 and F3 replace
  them), which leaves five.
- **An "in pictures" section for the method page.**
- **Redirects beyond Quarto `aliases:`.**

## Anti-goals

The rewrite has failed, even if it renders, if any of these happen:

- Text breaks the data rule in goal 4.
- A claim is broader than the exact result. For example: "a symmetric
  ring cannot tell a mass from its mirror image". That claim is false
  for labelled channels and is already in `FORBIDDEN_CURRENT_CLAIMS` in
  `scripts/check_site_links.py`.
- Audit, provenance or protocol language returns to a story page,
  including through a reused sentence function.
- The live site is incoherent between pull requests. The site deploys
  on every merge, so after each merge every page's title, sidebar entry,
  landing-list entry and hand-off must be true of the site as it then
  stands.

## The spine, page by page

### Landing (`index.qmd`)

- **Opening:** the audit's rewrite, adapted under the framing rule.
  GPS corrects for Einstein; run the idea backwards; and clocks that
  disagree say something about where the mass is.
- **Video:** the existing 2D demo video stays. Its truth marker shows
  from the first frame, so the page does not ask the reader to guess.
- **Contents list:** each entry is the page's question, not an abstract
  summary.
- **The Sun:** the list ends by trailing the coda's own heading, "Could
  she feel the Sun?". The coda's text does not change.
- **Round-trip code cell:** it stays.

### 1. Clocks as Gravimeters: "Is this real?"

- **Order:** evidence first (GPS, then Skytree as described under the
  framing rule), the formula second.
- **Scale reveal:**
  - At Earth's surface, |2Φ/c²| is about 1.4×10⁻⁹. The toy allows |2Φ|
    up to 0.1, a ceiling about 7×10⁷ times larger.
  - The sentence ends on that comparison, between the model's allowed
    potential term and Earth's surface value. It does not describe the
    factor as a multiplier applied to the demos.
  - The factor is computed in a cell from the two constants, and the
    sentence links to Units and Scales.
- **Figure:** the existing curve, captioned as the model's curve.
- **Cut:** "gravity camera" (my call: nothing later uses it).

### 2. One Clock Is Not Enough: "Near and light, or far and heavy?"

- **Geometry:** the 1D demo's, throughout. The `demo_1d` archive's
  metadata gives clocks at -5, 0 and 5, `track_offset=1.0`, truth
  (2.5, 0.10), noise 0.005, and the prior box x ∈ [-8, 8],
  M ∈ [0.005, 0.15]. This resolves C1.
- **The twin:**
  - The truth's twin is chosen so that the centre clock (x = 0,
    channel index 1) gets exactly the same noise-free rate:
    M_twin = M · r_twin / r_truth, with distances measured to that
    clock.
  - It must also lie inside the prior support defined under F1.
  - A printed pair of rates shows the match. The prose says the twins
    give the same noise-free rate, and so the same distribution of
    noisy readings, at that clock.

**New figure F1, the surviving worlds.** It is a grid evaluation of the
model's exact posterior in (x, M), in three panels: the centre clock
alone, the centre and right clocks, and all three.
- **Prior:** the filter's own support. The density is uniform on the
  archive's box and zero wherever **any** of the three clocks would
  violate the weak-field limit |2Φ| ≤ 0.1. That holds even in the panel
  that uses only the centre clock (Codex r1, Critical: at x = 5,
  M = 0.10, the centre clock is fine but the right clock sees
  |2Φ| = 0.20).
  - The support stays fixed across the panels; only the channels
    entering the likelihood change.
  - The support and likelihood come from the library's own functions,
    `clocks._support` and the Gaussian likelihood in
    `clocks.inference`, not from reimplementations. That way, "exact"
    means the same model the filter samples.
- **Likelihood:** Gaussian, on the archived rates for the first reading
  (the builder may use the first few, provided pages 2 and 3 use the
  same data), with the archive's noise scale.
- **What is numerical:** grid resolution, normalization and contouring.
  The caption says so plainly ("computed on a grid").
- **Prose:** written only after the builder has looked at the rendered
  figure. It describes shapes that hold for this fixed input.

**Also on the page:**
- **Cut:** the 5-clock, offset-2.0 plot.
- **Kept:** the noise-floor callout. It is reworded so that more
  readings tend to narrow the set of worlds, not that every reading
  shrinks it.

### 3. The Search: "How does a machine do what the last page did by hand?"

- **The filter in plain words:** a thousand guesses, re-scored after
  every reading. When the scores grow too uneven, the bad guesses are
  dropped and the good ones copied and nudged. That step is not taken
  after every reading: the 1D replay records no move proposals on 37 of
  its 50 updates.
  Tempering and Metropolis-Hastings go behind a link to Part 2.
  "Detective" is cut (my call).
- **Video:** the existing `demo_1d` video stays.

**New figure F2, the search from the prior.**
- **Rows:** archive frames. Row 0 is the cloud drawn from the prior;
  the builder picks a few later frames after looking.
- **Contours:** behind each row, F1's grid posterior for the same
  readings. Row n uses all three channels of `observations[:n]`, and
  row 0 shows the conditioned prior.
- **Claim:** none about agreement between cloud and contour, unless a
  sentence function measures it (goal 4).
- **Convergence figure:** it is redrawn from the archive's per-step
  `mean` and `cov`. The 400-particle rerun is deleted.
- **"What to notice":** its relative-uncertainty numbers come from a
  sentence function over the same archive.

### 4. Where to Put the Clocks: "Why not a neat row?"

The page replaces "Into the Plane".

**Two worlds:** a mass, and its mirror image across a row of clocks.

**The beat:**
- For one point mass, a noise-free rate s gives the potential exactly:
  Φ = (s² − 1)/2 = −M/d. So the ratio of two clocks' potentials is the
  inverse ratio of their distances, and each pair puts the mass on a
  set of fixed distance ratio in the mass's plane.
- With the perpendicular offset h, d² = |p − c|² + h².
  - For a ratio k = d₁/d₂ ≠ 1, the set is a circle with squared radius
    k²|c₁ − c₂|²/(1 − k²)² − h². That can come out as a single point,
    or as nothing.
  - For k = 1 it is the perpendicular bisector of the two clocks.
- **The GPS analogy:** GPS measures pseudoranges, which carry an
  additive unknown receiver clock bias. A fourth measurement lets the
  receiver solve for that bias together with position. Here the unknown
  mass is the extra unknown, and taking ratios removes it. The parallel
  is stated as an analogy.

**New figure F3, the circles.**
- **Left:** the 2D demo's eight clocks at `track_offset=3.0`, with
  noise-free rates from the 2D demo's truth. A few clock pairs are
  drawn, chosen so that their locus is a proper circle visible in the
  plot; the builder picks them.
- **Right:** the same number of clocks in a straight row, with the truth
  off the row's line and readings recomputed for that row.
  - Every circle is centred on the row's line, so each pair's circle
    passes through both the truth and its mirror image.
  - The exact claim, stated narrowly: reflection across the line
    through a row of clocks keeps every clock where it is, so every
    distance and every labelled channel's reading is unchanged.
  - That is the only mirror claim on the page; the ring version stays
    forbidden.
- **Geometry only.** A particle filter can lose one of two exact modes by
  chance, so no filter run is shown for the row.

**The video and the rest of the page:**
- **Video:** the 2D demo video stays. The prose says the filter scores
  each guess's predicted rates against noisy readings, and that the
  circles describe the noise-free geometry that scoring works within.
  It does not say the filter intersects circles.
- **Cut:** the asymmetry bullet, the "2D costs particles" callout and
  the 25-reading scatter.

### 5. Point or Blob?: "Is it even a point?"

The page is "Beyond Point Masses", moved and retitled.

**Two worlds:** Gaussian line densities of different widths.

**Kept:**
- the opening sentence ("ore bodies, …");
- the existing density demo figure;
- the existing spreading figure.

**New figure F4, the twin profiles.**
- **The pair:** a fixed literal pair, chosen in advance, not fitted at
  build time (Codex r1).
  - The truth is the density demo's: μ 1.5, σ 2.0, A 0.01, read by
    clocks at -6, -3, 0, 3 and 6, with `track_offset=1.0` and noise
    0.005.
  - The twin has width 1.0, with centre and amplitude from a one-off
    fit, rounded and written as literals: μ 1.495, A 0.0191.
  - The residuals are recomputed at build time.
- **The bar:** the twin's largest mismatch at any clock is below one
  noise standard deviation. A test pins it. With the rounded literals,
  Codex measured 0.522σ.
- **Plot:** both profiles above, and both sets of readings at the
  clocks.
- **Prose:** the mismatch is described against a single reading, and
  the text says repeated readings can resolve it. F4 shows ambiguity
  between Gaussian widths, not between arbitrary shapes.
- **Sentence:** a sentence function states the largest mismatch.

**New figure F5, the ridge.**
- **Data:** the `demo_density` archive's final cloud, in (σ, A).
- **Correlation:** a sentence function states the width-amplitude
  correlation and names its source.
  - The 500 displayed points give −0.9525.
  - The stored covariance of the full weighted cloud gives −0.9517.
  - The page uses one of these and says which.
- **Section:** F4 and F5 replace the asserted "A new degeneracy"
  section.

**Cut:** the rejuvenation-covariance lines, and the "Where this could
go" callout with its someday-maybe link (my call: the story ends on the
coda). This callout's "one last question" hand-off is fixed in PR A.

### 6. Two Hidden Masses: "Which is which?"

**Two worlds:** the same pair with its labels swapped.

**New figure F6, label switching.**
- **What is exact:** under the exchangeable prior, the likelihood is
  exactly symmetric under swapping complete sources,
  (x₁, M₁) ↔ (x₂, M₂). In the (x₁, x₂) projection, that swap is a
  reflection across the diagonal.
- **Data:** the `demo_multi_mass` archive's final cloud is a finite
  particle approximation to the ordered half. The filter accepts only
  states with x₁ < x₂; moves that cross are proposed and rejected.
- **Plot:** the cloud, its reflection, and the diagonal. Both halves
  describe the same physical configurations.
- **The point:** averaging across labels gives an estimate in which the
  two masses coincide. The average of two right answers is a wrong one.

**Prose:**
- Narrate the 2D two-mass video under the data rule.
- Remove the "normalized ordered version" lines.
- Rename the "an honest limitation" heading.
- **Superposition figure:** it stays at `track_offset=2.0` with its
  disclosure. At 1.0, its 0.075 point mass breaks the weak-field limit
  (Codex r1).

### 7. How Many Masses?: "Who told you there were two?"

- **Light edit:** the page was rebuilt in #31. Add the question, trim
  the remaining audit voice while keeping what the reader needs (the
  strips show the spread over filter seeds on one dataset), and keep
  every sentence function.
- **"Every page so far fixed the number":** qualified, since the
  continuous-density page now comes earlier. The weak one-mass fit is
  described as true of the illustrated case.
- **Toss-up:** the two-mass scenario stays but is not called a toss-up
  (my call). The page asserts no odds. The existing sentence function
  that counts which model leads (`ranking_sentence` in
  `_model_study.py`) states the lead count instead.
- **The clip's 40/60 description:** it falls under goal 4(b). It is
  already archive-checked; the plan confirms that.

### 8. Gravitational Echolocation: "How far does the sense reach?"

**Kept:**
- the premise;
- the signal-against-range figure. Its noise line is captioned as a
  single-observation reference, which repeated observations can get
  under.
- the 3D demo video.

**Moved:** the Q-matrix derivation goes to the evidence section of
`method/the-particle-filter.qmd`, and page 8 links to it.

**"How far does the sense reach?":**
- **Figure:** F7, plus one new story-voice sentence function, for the
  pass counts by distance band.
- **Not on page 8:** `overall_sentence`, which speaks of the
  preregistered bootstrap (provenance language), and the Wilson chart.
  Both stay on Reproducibility, which page 8 links to.

**New figure F7, direction against distance.**
- **Data:** the 384 population cases. Each case's posterior mean, from
  the release, is joined to its true position in the manifest.
  - The existing loader in `_population_study.py` validates the join by
    case index and ID, but drops `truth["position"]` from the records it
    returns.
  - The plan therefore specifies how F7 gets the matched position: the
    loader returns it, or a sibling function returns it under the same
    validation. F7 never joins the two files itself.
- **Plotted per case, against range:**
  - the angle between the posterior mean and the true position;
  - |‖p̂‖ − ‖p‖| / ‖p‖.
- **Zero radius:** an estimated radius of zero raises an error; no case
  has one, and a test asserts it.
- **Summary:** each band's median and scatter, from a sentence function.
- **Physics:**
  - The leading far-field gradient gives direction, together with a
    trade-off between mass and range.
  - Curvature is the next term that helps break that trade-off. Higher
    terms and the prior also inform range.
  - Claims stay bounded to the study's one-source setup and its sampled
    population.

**"Does it know when it's lost?":**
- **Figure:** the 72-run range study, captioned as errors against the
  filter's claimed spread, not as proof of calibration.
- **The three-sigma sentence:** "the truth lay within three posterior
  standard deviations in all runs" stays only if a sentence function
  computes it from the study data. Otherwise it goes.
- **The mass tolerance, reworded:**
  - The mass check is loose in both studies.
  - In the range study, a fixed guess at the middle of the nominal mass
    interval (0.0775) lies within 0.0025 of the true 0.080.
  - In the population study, a fixed guess of 0.05 passes for every
    true mass in [0.02, 0.08], and every case that passes on position
    also passes on mass.
  - So the verdict rests on position. These facts are computed by
    sentence functions, and nothing claims the mass check "means more"
    anywhere.

**Verdict:** bounded to this setup and stated as a sample result, with
no new thresholds and no "reach" or horizon claim.
- It states the farthest distance band in which most cases passed the
  study's existing rule, with that band's count and edges. In the
  release that is 33 of 64, at 3.17-4.00 head circumradii.
- It states the largest median direction error over the bands, 6.74° in
  the release.
- Both come from sentence functions.

**Coda:** stays. Its last ends the page, and "never distance" is
bounded to the assumed clocks and baseline.

**Reproduce callout:** removed. Getting Started and Reproducibility
already describe what `demo-echolocation-3d` writes since #30.

## The new figures, summarized

| # | Page | Source | Kind | Build cost |
|---|---|---|---|---|
| F1 | 2 | grid over the first `demo_1d` reading, with the filter's support and likelihood | grid evaluation of the exact model posterior | < 1 s |
| F2 | 3 | `demo_1d` frames, with F1's grid contours behind them; convergence from the archive | committed data | < 2 s |
| F3 | 4 | equal-ratio sets from noise-free rates | closed form | < 1 s |
| F4 | 5 | a fixed literal twin pair, residuals recomputed | the library's numerical quadrature | < 1 s |
| F5 | 5 | `demo_density` final cloud | committed data | < 1 s |
| F6 | 6 | `demo_multi_mass` final cloud and its reflection | committed data, exact symmetry | < 1 s |
| F7 | 8 | population release joined to its manifest | committed data | < 1 s |

**Code layout.** Builders follow the existing pattern: a
`*_figure(data, colors)` function with `THEMES`, `style`, `show`, and
light and dark renderings. Sentence functions sit beside their builder,
and the plan places the modules within the 500-line guideline.

**Render time.** #31 reported the CI site render at about 4 min 52 s.
This track's limit is no more than 30 s on top of that. The per-figure
costs in the table are estimates, and the plan measures the real render
time once each pull request is built.

## Delivery: three pull requests

Each has its own plan, reviewed by Codex, its own implementation and its
own merge gate. Every check update lands in the same pull request as the
change that needs it.

**PR A: structure.**
- **Renames, with `git mv`:**
  - `the-search-in-one-dimension` becomes `the-search`, retitled
    "The Search";
  - `into-the-plane` becomes `where-to-put-the-clocks`, with its title
    still **"Into the Plane"** in the page, the sidebar and the landing
    list until PR B;
  - `beyond-point-masses` becomes `point-or-blob`, retitled
    "Point or Blob?".
- **Order and aliases:** the sidebar is reordered, and Quarto
  `aliases:` go on each renamed page.
- **Landing contents list:** only the order, links and titles change.
  Today's one-line descriptions stay.
- **Hand-offs:** every hand-off sentence or opening the new order makes
  false is fixed:
  - The density page's "one last question … could you feel gravity?"
    now leads to Two Hidden Masses.
  - Page 4's closing link (the "2D costs particles" callout, which
    links to Two Hidden Masses) now leads to Point or Blob?.
  - How Many Masses now hands off to Echolocation.
  - How Many Masses' opening, "Every page so far fixed the number of
    masses", is qualified, because Point or Blob? now comes before it.
    PR C may reword it again.
  - Two Hidden Masses' hand-off is checked.
- **Cross-links:** every link to a renamed page is fixed (see the
  appendix).
- **Checks that change with it:**
  - `EXPECTED_FIGURES` (paths, heights, counts, order);
  - the link contract rows;
  - in `tests/test_generated_assets.py`, every read of a renamed path
    (it reads those files apart from the density-link pin), and the
    density-link pin itself;
  - the paths in `tests/test_site_figure_style.py` and
    `tests/test_check_site_figures.py`.
- **Verified in the rendered site:** that each alias redirects, and the
  reading order (previous and next links).

**PR B: the landing page and pages 1-4.**
- **Figures and prose:** F1-F3, and the prose described above.
- **Page 4's hand-off:** it must make sense with the density page as it
  then stands (pre-PR C).
- **Page 4's links:** the glossary's link labels for page 4
  (`notation-and-glossary.qmd`, rows for r_ij and y) take the new
  title, as does any other "Into the Plane" label.
- **`EXPECTED_ALT` and `EXPECTED_PROSE`:** gain entries for these pages.
  Today both maps name only How Many Masses? and Reproducibility.
- **Tests replaced:** the 2D rerun tests that the deleted scatter makes
  obsolete give way to geometry tests for F3.
- **Pinned cells:** whole-cell pins are updated for every new `fig-alt`
  header. The current pin rejects an added header.
- **Alt text:** every figure on these pages gets it.

**PR C: pages 5-8.**
- **Figures and prose:** F4-F7, and the prose described above.
- **Moves and carried items:** the Q-matrix move and page 8's carried
  items.
- **Reproducibility:** the sentence that defers the study's explanation
  "to the story rewrite" (`reproduce/reproducibility.qmd`, in the
  population study's subsection) is updated to point to page 8, and its
  pin in `tests/test_site_figure_style.py` with it.
- **`test_generated_assets.py`:** its literal echolocation counts are
  updated or replaced.
- **`EXPECTED_PROSE`:** gains entries for every generated sentence on
  pages 5-8, including those for F4, F5 and F7, the pass counts by band,
  the mass-tolerance facts and the verdict.
- **Alt text, site-wide:** every remaining cell-drawn figure gets alt
  text, including Part 2 and Part 3. `check_site_figures.py` then
  switches from checking only the pages that have entries to requiring
  an entry for every figure.

**Authors and reviewers.** Prose is written by Claude. Self-contained
builders and sentence functions with clear inputs and outputs may be
implemented by Codex. A reviewer always comes from a different family
than the author.

## Checks, in general

- **Link checker:** `FORBIDDEN_CURRENT_CLAIMS` stays. A contract row
  whose source text goes away is removed with a stated reason.
- **Pinned passages:** they keep the whole-cell form from #28, and each
  changed passage is pinned again. The test that keeps provenance off
  the story pages passes unchanged.
- **New builders and sentence functions:** unit tests use exact values
  for literal inputs. Inputs computed from `rng` output are compared at
  `rtol=1e-12` (#27: arm64 and Linux differ in low bits).

## Left to the builder

- Which frames F2 shows, and which clock pairs F3 draws.
- Module placement and names.
- Wording, under the rules above. Prose is written only after looking
  at the rendered figure in both themes.
- Whether F1 uses one reading or a few, provided pages 2 and 3 use the
  same data.

## My calls, for the owner to check

1. The reader is a numerate non-specialist.
2. Cut the "gravity camera" and "detective" metaphors.
3. Page 4 is geometry only, with no filter run on the row of clocks.
4. Page 7 drops the word "toss-up".
5. Page 8 leads with F7 and the pass counts by band. The population
   Wilson chart and its protocol sentence stay on Reproducibility, and
   the 72-run range study stays as the comparison of error against
   claimed spread.
6. The someday-maybe callout and page 8's Reproduce callout leave the
   story.
7. Alt text is required on every cell-drawn figure site-wide.
8. Quarto `aliases:` cover renamed pages.
9. Page 4 keeps the title "Into the Plane" until PR B.
10. Page 8's verdict uses the study's own pass rule for "place" and adds
    no new thresholds.

## Appendix: files that reference story paths today

`site/_quarto.yml`, `site/index.qmd`, every `site/story/*.qmd`,
`site/method/notation-and-glossary.qmd`,
`site/method/units-and-scales.qmd`,
`site/reproduce/getting-started.qmd`,
`site/reproduce/reproducibility.qmd`, `scripts/check_site_figures.py`,
`scripts/check_site_links.py`, `tests/test_site_figure_style.py`,
`tests/test_generated_assets.py`, `tests/test_check_site_figures.py`,
`docs/someday-maybe.md`.
