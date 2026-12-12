# A third world that fits as well — design

Status: draft for review. Source: an outside review of the inference core by
GPT-6.3-Astra on 2026-12-11 (main at `18c0e0a`), finding 1, whose numbers the
author recomputed with the library before writing this (marked "measured").
The owner asked for this track on 2026-12-12.

## Intent

Page 7, "How Many Masses?", shows that the filter's runs do not settle two
masses against three for the demo's two-mass truth, and leaves it there ("These
runs leave the exact posterior ranking of two masses against three open"). The
reader is left thinking the method is merely noisy. There is a sharper reason:
with five clocks, a three-mass world can reproduce the two-mass truth's clock
readings *exactly*, so no amount of data from these clocks can tell the two
apart. One more clock, in the right place, can. This turns a disappointing
result into the page's lesson: the experiment's design limits what it can
measure, and design can fix it.

## The fact (measured)

The demo (`clocks._demos.demo_model_comparison`): clocks at x = −6, −3, 0, 3, 6,
a perpendicular track offset of 1, noise σ = 0.005, 80 observations; truth
masses 0.045 at x = −2 and 0.030 at x = 3; prior box x ∈ [−8, 8],
M ∈ [0.005, 0.15].

- A three-mass model has six unknowns; five clocks give five equations. So at
  regular points a one-parameter family of three-mass worlds gives the five
  clocks exactly the truth's noise-free rates.
- Fixing the lightest mass at 0.01 and solving the five equations gives masses
  0.01000000, 0.03452028 and 0.03007771 at x = −2.67444159, −1.81902173 and
  3.01136096: the mass at −2 splits into two, and the mass at 3 barely moves.
  The solver's residual is zero to binary64 at the five clocks; with the
  rounded values above, the largest rate difference is 3.9e−9. The standard
  error of an 80-reading mean is σ/√80 = 5.6e−4. The world is ordered, inside
  the prior box, and weak-field valid (largest M/r = 0.030).
- A sixth clock at x = −2.25 (same offset) separates the two worlds by 5.2
  standard errors of an 80-reading mean.

## What the reader gets

A new section on page 7 after "These runs leave the exact posterior ranking of
two masses against three open." and before the closing link to the last page.
Working title "A third world that fits as well":

1. **The counting argument**, in two or three sentences: three masses have six
   numbers to choose, five clocks give five readings, so one number is left
   free.
2. **The figure** (light and dark renderings, like the page's others), two
   panels:
   - left: the track with the five clocks and the candidate sixth, and the two
     worlds' masses as stems (height = mass), the truth in one style and the
     three-mass world in another;
   - right: for each of the six clocks, the impersonator's predicted rate
     minus the truth's, in standard errors of an 80-reading mean; five points
     at zero and the sixth clock's far from it, with a ±1 band.
3. **Computed sentences**: the impersonator's masses and positions; how closely
   its rates match at the five clocks (in standard errors, stated as a bound);
   the separation at the sixth clock.
4. **The remedy**, with a backward link to "Where to Put the Clocks" (page 4),
   whose row of clocks cannot tell a mass from its mirror image: the same idea
   in one dimension. Where the clocks stand decides which worlds can be told
   apart.

## Claim discipline

- Every number on the page comes from code run at build time, through
  sentence functions that read the same object the figure draws (the page's
  existing rule since #31).
- The page does **not** claim that the filter, given the sixth clock, would
  settle two against three: that was not run. It says only what is computed:
  that these two worlds differ there. Nor does it claim that six clocks rule
  out every impersonator: with six equations and six unknowns, other isolated
  three-mass solutions may exist, and a four-mass model would again have a
  free number.
- The impersonator explains why the runs *can* tie; it does not claim it is
  the reason this particular dataset's runs lean the way they do.
- Keep the existing sentence "In the model, splitting a mass among two or
  three nearby positions … changes the clocks' pull only a little"; the new
  section makes it exact.

## Build

- New private module `src/clocks/_impersonator.py`: from the demo's packaged
  scenario, solve for the three-mass world with the lightest mass fixed at
  0.01 (a constant in the module), using a deterministic solver started from a
  fixed guess (the plan picks scipy's root finder or a hand-written Newton
  step with the analytic Jacobian). It fails loudly unless: the solve
  converged; the rate residual at the five clocks is below 1e−12; the world is
  ordered, inside the prior box and weak-field valid; and the Jacobian at the
  solution has rank 5 (so the family is genuinely one-dimensional there).
  Also: the figure function, and the sentence functions.
- The sixth clock's position −2.25 is a module constant. The plan may move it
  if a position separating the worlds more clearly is found, provided it
  stays a round number inside the prior box.
- Site: the new section and cells in `site/story/how-many-masses.qmd`; the
  figure, alt text and sentences registered in `scripts/check_site_figures.py`
  (`Fig` entry, `EXPECTED_ALT`, `EXPECTED_PROSE` and the page's sentence
  list), following the existing entries for the page.
- Build cost: one small solve; no inference runs.

## Testing

- Unit tests for `_impersonator.py`: the solution matches the measured values
  above to 1e−8; each validity check fails loudly when its condition is broken
  (a non-converging start, a world outside the box, an unordered world); the
  sentences are the exact copy for the shipped values; the figure draws six
  clocks and five plus two stems.
- The rendered page passes the three site checks, with the new figure, alt
  text and sentences required in place and in order.
- The existing page-7 figures and sentences are unchanged.

## Non-goals

- Running the filter with six clocks.
- Changing the demo, its archive, or the clip.
- Changing page 4 beyond nothing: the link runs from page 7 back to page 4.
