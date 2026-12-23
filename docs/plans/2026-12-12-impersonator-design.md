# A third world that fits as well — design

Status: revision 6. Revision 3 followed Codex (GPT-6.3-Astra, xhigh) round 1
on `733a280` (5 Important, 3 Minor) and round 2 on `219deaa` (1 round-1
Important and 2 Minor not addressed; 3 new Important, 2 Minor; all accepted).
Revision 4 follows a Fable review of the plan: no number of clocks settles two
masses against three, because a near-split of one mass matches any clocks as
closely as you like (measured below), so the remedy and claim discipline no
longer lean on counting equations against unknowns. Revision 5, from the same
review, pins the new sentences' placement at source rather than with a
rendered section check. Revision 6 follows Codex's plan round 6: more clocks
do not in general rule out far-apart impersonators (it found another such
world within one standard error at all six clocks), so the page claims only
the demonstrated pair, and states the near-split point as arbitrarily close
fits at any finite set of clocks. Source: an outside review of the
inference core by GPT-6.3-Astra on 2026-12-11 (main at `18c0e0a`), finding 1,
whose numbers the author recomputed with the library before writing this
(marked "measured"). The owner asked for this track on 2026-12-12.

## Intent

Page 7, "How Many Masses?", shows that the filter's runs do not settle two
masses against three for the demo's two-mass truth, and leaves it there ("These
runs leave the exact posterior ranking of two masses against three open"). The
reader is left thinking the method is merely noisy. There is a sharper fact
behind it: with five clocks, a three-mass world reproduces the two-mass truth's
noise-free clock readings *exactly*. Every possible dataset from these clocks
is then exactly as likely under that world as under the truth, so no amount of
data makes one of the two fit better than the other. One more clock, close to
the left mass, breaks the tie between these two worlds. This turns a
disappointing result into the page's lesson: where the clocks stand limits
what the readings can tell apart, and placement can fix it.

Equal fits are not equal evidence. Evidence averages the likelihood over each
model's prior (the page's "Occam's razor, automatic" section), so data can
still move the posterior odds between two and three masses. The page must say
this next to the example, and must not present the impersonator as the reason
the runs tie or lean as they do.

## The fact (measured)

The demo (`clocks._demos.demo_model_comparison`): clocks at x = −6, −3, 0, 3, 6,
a perpendicular track offset of 1, noise σ = 0.005, 80 observations; truth
masses 0.045 at x = −2 and 0.030 at x = 3; prior box x ∈ [−8, 8],
M ∈ [0.005, 0.15].

- A three-mass model has six unknowns; five clocks give five equations. The
  count suggests one number is left free; what establishes it is a solution
  at which the 5×6 Jacobian has rank 5, around which an exact one-parameter
  family of such worlds exists (round 1 confirmed rank 5 here).
- Fixing the lightest mass at 0.01 and solving the five equations gives masses
  0.01000000, 0.03452028 and 0.03007771 at x = −2.67444159, −1.81902173 and
  3.01136096: in place of the mass at −2 there are two lighter ones either
  side of it, and the mass at 3 barely moves. Total mass is not conserved
  (0.075 against 0.07459799), so the page must not call it an exact split.
  The solver's residual is zero to binary64 at the five clocks; with the
  rounded values above, the largest rate difference is 3.9e−9. The standard
  error of an 80-reading mean is σ/√80 = 5.6e−4. The world is ordered and
  inside the prior box.
- Weak-field validity is the library's: the *summed* potential at each clock,
  |2Φ| ≤ 0.1, as `clock_rates` enforces (`src/clocks/physics.py` ~88–156); a
  single mass's M/r is not enough. At x = −2.25, |2Φ| is 0.098540 for the
  truth and 0.093046 for the impersonator, so both are valid there. At
  x = −2.1 the truth's is 0.101098 and `clock_rates` raises
  `PhysicsDomainError` (round 1, measured).
- A sixth clock at x = −2.25 (same offset) separates the two worlds by 5.2
  standard errors of an 80-reading mean.

## What the reader gets

A new section on page 7 after "These runs leave the exact posterior ranking of
two masses against three open." and before the closing link to the last page.
Working title "A third world that fits as well":

1. **The counting argument**, in two or three sentences: three masses have six
   numbers to choose and five clocks give five readings, so there is room for
   a whole family of worlds that all match; the figure shows one member.
2. **The figure** (light and dark renderings, like the page's others), two
   panels:
   - left: the track with the five clocks and the candidate sixth, and the two
     worlds' masses as stems (height = mass), the truth in one style and the
     three-mass world in another. The truth's mass at 3 and the
     impersonator's at 3.011 are under a pixel apart at the page's width, so
     the two worlds' markers are drawn so that both stay visible (for example
     layered markers of different shapes, or an annotation; `_blob_figures.py`
     ~107–128 has a precedent);
   - right: for each of the six clocks, the impersonator's predicted rate
     minus the truth's, in standard errors of an 80-reading mean; five points
     at zero and the sixth clock's far from it, with a ±1 band.
3. **Computed sentences**: the impersonator's masses and positions; how closely
   its rates match at the five clocks (in standard errors, stated as a bound);
   the separation at the sixth clock.
4. **Fits are not evidence**: one or two sentences, by the example, saying
   that the data cannot make either world fit better, while the evidence,
   which averages over each model's prior, can still shift between the counts.
5. **The remedy**, with a backward link to "Where to Put the Clocks" (page 4),
   whose row of clocks cannot tell a mass from its mirror image: the same idea
   in one dimension. Where the clocks stand decides which worlds can be told
   apart: here one more clock, close to the left mass, breaks the tie between
   the two worlds shown. No number of clocks can rule out every near-split by
   fit alone: for any finite set of clocks, the pieces can be put close enough
   together to match the readings as closely as we like. Mass counts are
   compared by the evidence ("Occam's razor, automatic", linked in page).

## Claim discipline

- Every number in the new section comes from code run at build time, through
  sentence functions that read the same object the figure draws. (The page's
  existing literals, pinned by `tests/test_site_figure_style.py` ~6302–6340,
  are untouched.)
- The page does **not** claim that the filter, given the sixth clock, would
  settle two against three: that was not run. It says only what is computed:
  that these two worlds differ there. Nor does it claim that more clocks rule
  out far-apart impersonators in general: Codex (plan round 6) found another
  ordered, prior-supported world, with two left masses 0.86 apart, within one
  standard error at all six clocks, and the featured world matches the truth
  again at a sixth position near x = −1.022. The claim is confined to the pair
  shown and the clock at −2.25.
- The near-split point is stated as arbitrarily close fits: for any finite set
  of clocks and any tolerance, a mass split into two pieces close enough
  together matches the readings within that tolerance (measured: equal halves
  2×10⁻⁶ apart differ by under 10⁻¹⁰ standard errors at fifteen clocks, the
  five, the sixth and nine more; 0.02 apart, by under 0.004). A particular
  near-split can be told apart with sufficiently precise readings at a clock
  where its prediction differs. So the page says no number of clocks rules out every
  near-split *by fit alone*, and sends the comparison of mass counts, not of
  individual worlds, to the evidence.
- The impersonator says nothing about integrated evidence, so the page does
  not present it as explaining why the runs tie or lean as they do. It shows
  only that the data cannot make either world fit better.
- Keep the existing sentence "In the model, splitting a mass among two or
  three nearby positions … changes the clocks' pull only a little". The new
  section shows a case where the five rates match exactly; the page must not
  call it an exact split (total mass, and the right-hand mass's position and
  size, change). It contrasts the impersonator with that split into nearby
  pieces: its two left masses straddle the truth's, weigh together nearly as
  much (0.04452 against 0.045), and stand well apart (0.86). Only the whole
  three-mass world, not those two masses alone, matches the truth's rates at
  the five clocks.

## Build

- New private module `src/clocks/_impersonator.py`: from the demo's packaged
  scenario, solve for the three-mass world with the lightest mass fixed at
  0.01 (a constant in the module), using a deterministic solver started from a
  fixed guess (the plan picks scipy's root finder or a hand-written Newton
  step with the analytic Jacobian). It fails loudly unless: the solve
  converged; the rate residual at the five clocks is below 1e−12; the world is
  ordered and inside the prior box; both worlds pass `clock_rates` validation
  at all six clocks (the five and the sixth); and the Jacobian at the solution
  has rank 5 (so the family is genuinely one-dimensional there).
- One solution object feeds the figure and every sentence; the page's cells
  build it once.
  Also: the figure function, and the sentence functions.
- The sixth clock's position −2.25 is a module constant. The plan may move it
  if a position separating the worlds more clearly is found, provided it
  stays a round number inside the prior box.
- Site: the new section and cells in `site/story/how-many-masses.qmd`. The
  existing contracts that must be extended, not bypassed:
  - `scripts/check_site_figures.py`: the page's `Fig` entry, `EXPECTED_ALT`,
    `EXPECTED_PROSE` and sentence list. Prose order alone is checked
    independently of figures, ~1418–1427, so moving every new sentence above
    the figure would pass it; the sentences' placement relative to the new
    figure is pinned at source instead, by the page's cell-order test and a
    pin of the section's blocks in `tests/test_site_figure_style.py`;
  - `tests/test_site_figure_style.py` (~2494–2504, 3016–3055, 3106–3109,
    3207–3228): drawing modules, assignments, the page's plot-cell count and
    its prose patterns, extended to require the one shared solution object;
  - `tests/_page_7_sentences.py` and `tests/test_check_site_figures.py`
    (~1535–1576): fixtures extended;
  - `scripts/check_site_links.py` (~267–273): register the backward link to
    page 4 as a required content link.
- Figure inventory: `tests/test_generated_assets.py` ~443 `(0, 0, 0, 2)` →
  `(0, 0, 0, 3)` and ~466 `(4, 5, 2, 7)` → `(4, 5, 2, 8)` (round 2 measured
  both failing when the third plot is added).
- Provenance: `site/reproduce/reproducibility.qmd` (~110–116) says page 7's
  "two figures" come from fixed-data studies, pinned by
  `tests/test_generated_assets.py` (~160–174). It must name those two as the
  strip charts, and add that the third figure is a noise-free solve of the
  demo's equations, with no inference run; update the pin. (`site/index.qmd`
  ~100–103 promises this provenance.)
- Build cost: one small solve; no inference runs.

## Testing

- Unit tests for `_impersonator.py`, each chosen to kill a named mutant:
  - the solution matches the measured values to 1e−8, *and*, independently,
    the absolute rate residual at the five clocks is below 1e−12 with
    `rtol=0` (kills returning the printed, rounded parameters);
  - all six signed rate differences (impersonator minus truth, in standard
    errors) are recomputed in the test from `clock_rates` (kills a reversed
    subtraction);
  - the sentences are computed, not copied: with the observation count
    changed to 20, the reported separation halves (kills a hard-coded 5.2);
    with the shipped values they are the exact copy;
  - the figure: two panels; five clocks plus the sixth; five mass stems (two
    plus three) at the solved coordinates; the right panel's six points at
    the recomputed differences and its band at exactly ±1 (kills dropping the
    panel or the band);
  - each validity check fails loudly when broken, each by its own case, so
    that removing any one guard reddens a test (measured by round 2):
    a non-converging start; a world outside the box; an unordered world; the
    residual guard (a solver result with the second solved mass raised by
    2e−10, residual 1.34e−10, rank still 5); the rank guard (the fourth clock
    duplicated in place of the fifth: zero residual, rank 4); weak-field
    validation of the truth (sixth clock at −2.1); and weak-field validation
    of the impersonator alone (first true mass 0.0625, sixth clock at −0.925:
    truth |2Φ| = 0.0999514 passes, impersonator 0.1000524 fails).
  - so that these cases can be built, the solve, the validation and the
    sentences take the truth, clock positions, sixth clock and observation
    count as arguments; the page passes the demo's values.
  - signed differences: at a sixth clock of −3.5 the difference is
    −0.743540 SE (measured); the test checks the sign of the computed and the
    plotted value (kills `abs`).
  - computed sentences: with the first true mass changed to 0.043 the solved
    coordinates change and the separation at −2.25 is +5.280869 SE (kills a
    fixed parameter sentence and a scaled constant); the five-clock bound
    sentence responds to independently perturbed gaps.
  - visibility: the band and both nearly coincident mass markers are visible
    in both themes, with the chosen overlap treatment asserted (coordinates
    alone survive `set_visible(False)` and an opaque covering marker);
    `tests/_figure_artists.py` ~252–275 has helpers.
- The rendered page passes the three site checks, with the new figure, alt
  text and sentences required in order.
- The existing page-7 figures and sentences are unchanged.

## Non-goals

- Running the filter with six clocks.
- Changing the demo, its archive, or the clip.
- Changing page 4: the link runs from page 7 back to page 4.
- Claiming how the evidence for two against three behaves as data grows.
  Believed, not computed here: because the three-mass posterior stays spread
  along the family, the evidence ratio should still favour two masses, but
  only slowly. Stating it would need its own computation.
