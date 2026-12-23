# Honesty on uncertainty and impostors (Pages 5 and 8) — design

Status: revised draft for owner review (revision 2, addressing R1 design review).
Source: two independent reviews of page 8
(`site/story/gravitational-echolocation.qmd`) and page 5
(`site/story/point-or-blob.qmd`) at `main` `0c9cc79`, cross-checked by
independent verification reports and a full 384-case / 72-run rerun of the
shipped filter. Every number marked "measured" below was reproduced directly
from the committed assets, the verifier's full rerun, and the package at
`0c9cc79`.

## Intent

Nothing printed on page 5 or page 8 is false. Every count, median, spread and
figure reproduces from the shipped code and committed files. The problem is
what a careful reader walks away believing from what the pages choose to show
and omit.

**On page 8 ("Gravitational Echolocation")**, the three Important findings in
the verified review are one story:

1. **Far-range saturation looks like improvement.** The bottom panel of the
   reach figure plots unsigned distance error and reports band medians of 2%,
   4%, 16%, 23%, 44% and 28%. Without explanation, the drop from 44% to 28% in
   the farthest band invites the reader to think distance recovery somehow gets
   better at 6.35–8.00 head circumradii. In fact, errors become one-sided
   overestimates (126 of 128 cases in the two farthest bands). When the weak
   range signal fades, the uniform prior over the 3-D search cube and mass
   range favors distant, heavier solutions along the ambiguous $M/R^2$
   trade-off, so estimates cluster near a typical far-range distance (~8.95
   head circumradii in the farthest band). The farthest band's relative error
   falls only because the true mass sits closer to where those prior-pulled
   estimates already cluster (even a constant guess of 8.95 head circumradii
   drops its own median error from +57% in Band 4 to +26% in Band 5).
2. **Claimed spreads track range across bands, but tend to invert within far
   ranges.** The section "Does it know when it's lost?" says its figure "sets
   each run's errors against the spread the filter claims for itself." In fact,
   the figure plots individual run errors beside two separate per-range medians,
   discarding the run-level pairing. Across all six ranges, median spread rises
   67-fold alongside median error. Within the two farthest ranges (6.1 and 8.0
   circumradii), however, larger errors tend to come with *smaller* claimed
   spreads (at 6.1, Spearman −0.97 for position and −0.99 for mass; at 8.0,
   −0.55 for position and −0.97 for mass): runs whose estimates drift farthest
   outward run up against the prior's mass ceiling and search-box boundaries,
   which cuts off the outer tail of the posterior and narrows its reported
   spread even as the error grows.
3. **The only coverage check shown is too forgiving to detect undercoverage,
   while real 95% coverage dips on the population.** Page 8 reports that at 8
   circumradii the truth lay within three posterior standard deviations in 12
   of 12 range-study runs. That check is very forgiving — a blind prior-only
   filter with no data at all also passes 12 of 12 on the range study (the
   prior's 3 s.d. half-widths exceed the whole search box), and at 8
   circumradii all 12 mass intervals extend past the prior's upper bound of
   0.15 (the 3 s.d. check can still fail on rare cases: 9 of the 384 rerun
   population cases fail it). When the filter's actual 95% intervals are
   evaluated across all 384 population cases, overall coverage is 88.8% for
   distance (341/384) and 87.8% for mass (337/384), staying at 94–95% in the
   two nearest bands, dipping to 77–83% in bands 2–4, and hitting 100% (64/64)
   in band 5 because of the same far-range saturation.

**On page 5 ("Point or Blob?")**, the page asks "Is it even a point?" and
compares the demo's Gaussian blob (`sigma = 2.0`, total mass `0.0501`) only
against a narrower Gaussian twin (`sigma = 1.0`, joint gap `0.82` in
one-reading noise units). It never tests an actual point mass on the demo's
five clocks. A point mass fitted to those same five clocks is a *closer*
impostor than the Gaussian twin (joint gap `0.75` against `0.82`, and closer at
every single clock), though averaging repeated readings over the demo's 60
observations separates both from the blob.

The aim of this design is to tell general readers those exact truths in plain,
short sentences and legible figures, with zero run-dependent results in fixed
prose, while keeping the frozen preregistered population study untouched and
keeping CI build time modest.

## Measured facts (baseline `0c9cc79`)

All values below were verified against `assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`, `assets/echolocation_range_study.json`,
`assets/replays/demo_density.npz`, and the verifier's full 384-case / 72-run
filter rerun (which reproduced every posterior mean in
`assets/echolocation_population_study.json` with maximum coordinate difference
`0.0`).

### Page 8: population study and 384-case uncertainty diagnostic

Head circumradius `ECHO_R_HEAD = sqrt(3) ≈ 1.7321`; prior cube half-width
`ECHO_POSITION_HALFWIDTH = 16.0` (cube boundary lies at `16 / sqrt(3) ≈ 9.24`
head circumradii along the coordinate axes and up to `16.0` toward the corners;
median true-direction boundary distance in Band 5 is `10.85` head circumradii,
and the median largest absolute coordinate of Band 5 estimates is `81.8%` of
`16.0`); prior mass range `[0.005, 0.15]` (nominal midpoint `0.0775`);
population mass distribution log-uniform on `[0.02, 0.08]` (distribution median
`sqrt(0.02 * 0.08) = 0.04`, observed sample median `0.04127`, arithmetic
midpoint `0.05`, heaviest sampled mass `0.079925` against upper bound `0.080`).

| Band (head circumradii) | Pass count (Wilson 95%) | Signed dist. error med (IQR) | Overest. dist. | Med est. radius (head circ.) | Distance 95% cov (Wilson 95%) | Mass 95% cov (Wilson 95%) | 3 s.d. cov |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 (2.00–2.52) | 64/64 (94–100%) | +1% (−1 to +3%) | 34/64 | 2.21 | 61/64 (95%, 87–98%) | 61/64 (95%, 87–98%) | 63/64 |
| 1 (2.52–3.17) | 58/64 (81–96%) | +2% (−2 to +6%) | 43/64 | 2.83 | 61/64 (95%, 87–98%) | 60/64 (94%, 85–98%) | 64/64 |
| 2 (3.17–4.00) | 33/64 (40–63%) | +16% (+3 to +50%) | 54/64 | 4.19 | 52/64 (81%, 70–89%) | 49/64 (77%, 65–85%) | 60/64 |
| 3 (4.00–5.04) | 17/64 (17–38%) | +23% (+11 to +64%) | 58/64 | 5.89 | 53/64 (83%, 72–90%) | 53/64 (83%, 72–90%) | 62/64 |
| 4 (5.04–6.35) | 2/64 (1–11%) | +44% (+27 to +64%) | 63/64 | 8.12 | 50/64 (78%, 67–86%) | 50/64 (78%, 67–86%) | 62/64 |
| 5 (6.35–8.00) | 0/64 (0–6%) | +28% (+16 to +39%) | 63/64 | 8.95 | 64/64 (100%, 94–100%) | 64/64 (100%, 94–100%) | 64/64 |
| **All 384** | **174/384 (45.3%)** | — | **315/384** | — | **341/384 (88.8%)** | **337/384 (87.8%)** | **375/384** |

- **Bands 4–5 combined:** distance overestimated in 126/128 cases (63/64 in
  each); mass overestimated in the same 126/128 cases. Along the true
  direction, the cube boundary is reached before the `0.15` mass cap in 28/64
  cases in Band 4 and 48/64 cases in Band 5 (the mass cap is reached first in
  the remaining 36/64 and 16/64 cases).
- **Constant-distance benchmark:** guessing Band 5's median estimated radius
  (`8.95` head circumradii) for every case yields a median signed distance
  error of `+57.4%` (`+57%`) in Band 4 and `+25.6%` (`+26%`) in Band 5 (and a
  constant `8.90` gives `25.0%` in Band 5).
- **Coverage split at the log-uniform distribution median (`M = 0.04`):** for
  `M < 0.04` (`n = 182`), radial 95% coverage is `149/182` (`81.9%`) and mass
  95% coverage is `146/182` (`80.2%`). For `M >= 0.04` (`n = 202`), radial 95%
  coverage is `192/202` (`95.0%`) and mass 95% coverage is `191/202` (`94.6%`).
- **Direction error bounds:** strictly positive across all 384 cases, minimum
  `0.077702°` (rounds to `0.078°`), maximum `23.17°`.
- **Signed distance error bounds:** `-19.9%` to `+120.9%` (69 negative values;
  33 lie below `-0.02 * peak = -2.42%`, where the existing lower plot limit
  would clip them).
- **Mass baselines on the 384 population cases:** the oracle population
  arithmetic midpoint (`0.05`) passes 384/384; the filter's own nominal prior
  midpoint (`0.0775`) passes 212/384; the filter itself passes mass in 278/384
  (rejecting 106/384).
- **Frozen asset SHA-256 digests:**
  - `assets/echolocation_population_study.json`:
    `3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b`
  - `assets/echolocation_population_manifest.json`:
    `3ea0247f8dc1fa4e09b59e9d472d0c4ab005f4a4c4ed9ee07bb96bc189ae11e2`

### Page 8: range study (72 runs, `M = 0.080`, fixed off-axis direction)

- **Overall rank correlation** across all 72 runs: Spearman `(position_error,
  pos_std) = +0.887`, `(mass_error, mass_std) = +0.664`. Across the six range
  medians, median position spread rises `66.524`-fold (`67-fold`) and median
  position error rises `62.55`-fold (both strictly increasing across ranges).
- **Prior bounds along `ECHO_DIRECTION = (2, 3, 6)/7`:** cube boundary sits at
  `10.78` head circumradii (`18.67` model units). At `6.1` circumradii, the
  `M <= 0.15` mass ceiling caps the $M/R^2$ ridge at `8.35` circumradii — well
  inside the cube boundary (even the largest-error run has max coordinate
  `11.34` against `16.0`, while 97.5th-percentile masses reach `0.144–0.149`).
  At `8.0` circumradii, both bounds engage (`10.78` cube boundary vs `10.95`
  mass cap).
- **Within-range rank correlation** (`n = 12` per range):

| Range (circumradii) | Spearman(pos err, pos s.d.) | Spearman(mass err, mass s.d.) | Spearman(est. radius, pos s.d.) | Med est. radius (circ.) |
|---:|---:|---:|---:|---:|
| 2.0 | +0.007 | +0.154 | +0.902 | 2.00 |
| 2.6 | +0.112 | +0.077 | +0.902 | 2.61 |
| 3.5 | +0.413 | +0.476 | +0.979 | 3.58 |
| 4.6 | −0.657 | −0.154 | −0.476 | 5.04 |
| 6.1 | −0.965 | −0.986 | −0.993 | 6.96 |
| 8.0 | −0.545 | −0.965 | −0.958 | 8.97 |

- **Exact extrema at 6.1 circumradii:** the unique smallest position error is
  `0.286` model units, which is also the unique largest claimed spread
  `2.407` (seed 405, estimated radius `6.00`); the unique largest position
  error is `2.657` model units, which is also the unique smallest claimed
  spread `1.333` (seed 409, estimated radius `7.63`).
- **Counterexample to strict monotonicity at 8.0 circumradii:** seed 408 has
  the largest position error (`2.706`, spread `2.506`) while seed 409 has the
  smallest spread (`2.371`, error `2.563`), so the within-range pattern across
  both far ranges is described as a tendency rather than a strict ordering.
- **3 s.d. check at 8.0 circumradii:** passes 12/12, while all 12 mass
  3 s.d. intervals extend past the prior's upper bound (`0.15`) and 8 of 12
  span the entire population mass range (`[0.02, 0.08]`).

### Page 5: point-mass comparison on the density demo's five clocks

Demo truth (`assets/replays/demo_density.npz`): Gaussian line density with
`mu = 1.5`, `sigma = 2.0`, `A = 0.01` (total mass `M = A * sigma * sqrt(2*pi)
= 0.050133`), clocks at `x = -6, -3, 0, 3, 6`, `track_offset = 1.0`,
`noise_std = 0.005`, `n_observations = 60`. (The earlier equal-mass spreading
plot on page 5 uses `total_mass = 0.02` so a point mass on its dense track
stays inside `|2Φ| <= 0.1` directly above `x = 1.5`.)

| Candidate | Parameters | Largest 1-clock gap (1-obs σ) | Joint gap (1-obs σ) | Joint gap (60-obs mean noise) | Archived 60-obs Δ log-L |
|---|---|---:|---:|---:|---:|
| Gaussian twin (`TWIN_PROFILE`) | `mu=1.495, sigma=1.0, A=0.0191` (`M=0.047877`) | 0.5221 (at `x = 6`) | 0.8189 | 6.34 | −27.91 |
| Equal-mass point at truth centre | `x = 1.5, M = 0.050133` | 0.5253 (at `x = -3, 6`) | 0.7652 | 5.93 | −25.23 |
| **Fitted point mass** (analytic-Jacobian least squares on `clock_rates`) | **`x = 1.498918, M = 0.050992`** | **0.4881 (at `x = 6`)** | **0.7503** | **5.81** | **−24.18** |

- Signed per-clock residuals `(model_rate - truth_rate) / noise_std` at
  `x = (-6, -3, 0, 3, 6)`:
  - Twin: `(+0.1536, +0.5170, −0.2411, −0.2215, +0.5221)`
  - Fitted point: `(+0.0943, +0.4870, −0.2012, −0.1954, +0.4881)`
  - The fitted point sits strictly closer to the truth than the twin at
    **every single one** of the five clocks.
- **Against the 60-reading mean noise scale** (`1 / sqrt(60) = 0.12910`):
  - **Four of five** fitted point-mass residuals exceed `0.12910` (only the
    leftmost clock at `x = -6`, residual `+0.0943`, sits inside).
  - **All five** Gaussian twin residuals exceed `0.12910` (`x = -6` is
    `+0.1536`).
- **Weak-field validity** of the fitted point at the five clocks: max `|2Φ| =
  0.0566 <= 0.1` (valid; directly above `x = 1.50` it would be `0.102`, so a
  dense track curve is intentionally not drawn for it).
- **Clock-geometry effect:** the demo places no clock directly over the blob's
  centre at `x = 1.5` (the nearest clocks are at `0` and `3`, each `1.5` units
  away along the track). Shifting the clocks so one sits directly above `1.5`
  raises the point-vs-blob joint gap by 2.5× (to `1.91`).
- **Pixel separation on `twin_profiles_figure`:** `|point_rate - twin_rate|` is
  only `0.9–2.1` pixels on the absolute-rate panel (220 px tall), which is why
  the comparison uses a residual plot instead of a third marker there.

## Goals, non-goals, and anti-goals

### Goals

- Tell the unified uncertainty and saturation story on page 8 with legible,
  tested figures and short, plain, strictly guarded computed sentences: signed
  distance error and prior-driven far-range saturation, paired run-level error
  vs claimed spread (with zoomed linear far-range panels), and empirical 95%
  interval coverage by range band across the 384 population cases.
- Produce, independently validate, content-pin, and disclose a separate
  post-release diagnostic asset
  (`assets/echolocation_population_uncertainty.json`) from the frozen
  population manifest without touching any of the four frozen population-study
  files.
- Add a fitted point-mass comparison on page 5, showing that a point mass is a
  closer impostor for the demo's blob than the Gaussian twin at all five clocks
  (joint gap `0.75` against `0.82` in one-reading noise units) and showing how
  60 repeated readings separate both from the truth.
- Close the selected Minor page-8 items cleanly where they fit: verdict-band
  Wilson interval, signal-figure mass and noise reference, range-figure log
  x-axis and model-unit labels, nominal-prior mass baseline context, log y-axis
  on direction errors, even-sample median tests, and a SHA-256 pin on the
  frozen population release file.
- Keep CI build-time overhead modest (budget `< 2` seconds), keep all story
  prose short and plain for general readers, and keep provenance vocabulary
  strictly on `site/reproduce/reproducibility.qmd`.

### Non-goals

- Modifying any of the four frozen population-study files
  (`assets/echolocation_population_manifest.json`,
  `assets/echolocation_population_study.json`,
  `scripts/run_echolocation_population.py`, `src/clocks/_population_study.py`).
- Launching a `study_version: 2` population study or re-recording any replay
  archive (`assets/replays/*.npz`) or `assets/echolocation_range_study.json`.
- Computing the preregistered stratified-bootstrap interval in
  `_population_study.py` (would violate the freeze on that file; omission is
  already disclosed).
- Changing `demo_density`'s prior (amplitude cap or `(mu, sigma, M)`
  reparameterization), adding a constant-mass curve overlay to `ridge_figure`,
  or running an SMC model comparison of point vs blob on page 5 (page 5
  precedes model comparison on page 7).
- Separating prior-vs-population mismatch from finite-particle Monte Carlo
  error in the 95% coverage shortfall (we state both candidly rather than
  running a separate prior-drawn SBC study).
- Overhauling `scripts/check_site_figures.py`'s `EXPECTED_PROSE` architecture
  site-wide or adding a rendered-HTML parser for `coda_table`.
- Changing the public API surface in `clocks/__init__.py` or `clocks.viz.__all__`.

### Anti-goals

- Never assert any run-dependent result — numerical *or* qualitative — in fixed
  prose on a story page. Every run-dependent claim comes from a tested sentence
  or figure function whose guards enforce every assertion in its wording. Fixed
  prose holds only definitions, model structure, and general conditional
  explanations.
- Never claim that matching posterior means proves identical posterior clouds.
- Never describe the cubic search box `[-16, 16]^3` as a spherical wall at
  radius `9.24`.
- Never overstate statistical properties: never say the 3 s.d. check "cannot
  fail" (9 of 384 population cases fail it), never say Bayesian 95% intervals
  are unconditionally "guaranteed" to cover 95% in every band or finite sample,
  and never claim unbiasedness alone implies a `0.67–0.89` median-to-s.d. ratio.
- Never present the 384 stratified population cases as a single homogeneous
  binomial sample (no pooled binomial Wilson interval on overall 341/384 or
  337/384 coverage; use per-band pointwise 95% Wilson intervals where each band
  is an i.i.d. stratum draw, and equal-weighted stratified summaries overall).
- Never present the post-release uncertainty diagnostic as a preregistered
  primary endpoint, let provenance terminology (`PROVENANCE_VOCABULARY`) appear
  on story pages, or write the banned two-word phrase checked by
  `test_only_historical_records_still_say_exactly_once` into any current-facing
  `.md` or `.qmd` file.

## Reader-facing changes: Page 8 (`site/story/gravitational-echolocation.qmd`)

All prose below is written in short, plain sentences for general readers. Every
digit that appears in fixed prose, captions, or alt text is listed in the
`PROSE_NUMBERS` contract under "Modules, site files, and tests that change".

### Section 1: "How far does the sense reach?"

**Changed figure — `reach_figure(population, colors)` (`src/clocks/_reach_figure.py`):**

- Size stays `7.5 × 5.4` inches (height 540 CSS px), two stacked panels sharing
  the logarithmic range x-axis (`2.00` to `8.00` head circumradii, ticks at the
  seven `RELIABILITY_RANGE_STRATUM_EDGES`, vertical band rules in `colors.grid`).
- **Underlying calculation change (`src/clocks/_reach_figure.py:65`):**
  update `angle_and_distance_error(truth, estimate)` to return **signed**
  relative radial error `(estimate_norm - true_norm) / true_norm` instead of
  `np.abs(estimate_norm - true_norm) / true_norm`, updating `CaseErrors`,
  `BandErrors.distance`, and `tests/test_reach_figure.py` accordingly.
- **Top panel (`direction`):**
  - Plots angle between estimated and true direction in degrees for all 384
    cases, with per-band median dots and IQR vertical bars.
  - **Change:** switch y-axis from linear to **logarithmic** (`ax.set_yscale("log")`),
    with limits padded multiplicatively below `min(direction_deg)` (`0.077702°`)
    and above `max(direction_deg)` (`23.17°`), e.g. `(lo / 1.4, hi * 1.4)`.
  - Guard: `reach_figure` checks `errors.direction_deg.min() > 0` and raises
    `ValueError` naming the offending `case_id` if any plotted case has zero
    angle (`angle_and_distance_error` itself still returns `0.0` for parallel
    vectors so `test_angle_is_stable_when_parallel` remains unchanged).
  - Why: stops Bands 0–1 from being crushed into the bottom 2–4% of the panel
    (Minor #9).
- **Bottom panel (`distance`):**
  - **Change:** plot signed relative distance error `(est_r - true_r) / true_r`
    on a **linear** y-axis, replacing the old shared y-limit formula
    (`ax.set_ylim(-0.02 * peak, 1.08 * peak)` at line 163, which would clip 33
    negative release errors!) with panel-specific padded bounds that include
    `0.0` and all negative values:
    `lo = min(0.0, float(values.min()))`, `hi = max(0.0, float(values.max()))`,
    `span = (hi - lo) or 1.0`, `ax.set_ylim(lo - 0.06 * span, hi + 0.08 * span)`.
  - Add a horizontal dashed zero reference line (`ax.axhline(0.0,
    color=colors.threshold, linestyle="--", gid="zero-distance")`).
  - Label: `"signed distance error (fraction of true)"`.
  - Per-band median dots and IQR vertical bars summarize the signed errors
    (`+1%`, `+2%`, `+16%`, `+23%`, `+44%`, `+28%`), showing the whole middle
    half lifting strictly above zero from Band 2 onward.
- Caption and alt text updated to state: logarithmic vertical axis for
  direction error; signed relative distance error with a dashed zero line,
  where positive values mean the estimate sits farther from the head than the
  truth.

**Changed and new sentences in this section (`src/clocks/_reach_figure.py`):**

- `band_passes_sentence(population)`: **unchanged.**
- `direction_sentence(population)`: **unchanged.**
- `distance_sentence(population)`: **changed** to report signed relative
  distance error, explaining the sign in plain words.
  - Data: `band_errors(population)` (whose `.distance` field holds signed
    `(q25, median, q75)`).
  - Formatting helper: explicit `+` for positive rounded percentages, Unicode
    minus `−` for negative, unsigned `0%` for zero.
  - Sentence shape:
    > Median signed distance error, as a share of the true distance (positive
    > means too far), nearest band first, with the middle half in brackets:
    > +1% (−1 to +3%); +2% (−2 to +6%); +16% (+3 to +50%); +23% (+11 to +64%);
    > +44% (+27 to +64%); +28% (+16 to +39%).
- **New sentence — `saturation_sentence(population)`:** placed immediately
  after `distance_sentence(population)`. Explains the Band 5 drop directly from
  `population` (using `ECHO_R_HEAD`) without making spherical-wall claims, and
  demonstrates the arithmetic with the constant-distance benchmark.
  - Data: `population` (Bands 4 and 5 signed distance errors, estimated radii
    `||mean[:3]|| / ECHO_R_HEAD`, and true radii `range_r`).
  - Constant-distance benchmark computed from `population`: let `r_far` be
    Band 5's median estimated radius (`8.95` head circumradii); compute the
    median signed relative error `(r_far - true_r) / true_r` of guessing that
    fixed distance `r_far` for every case in Band 4 (`+57%`) and Band 5
    (`+26%`).
  - Strict guards (every qualitative claim checked; raises `ValueError`
    otherwise):
    - In both Band 4 and Band 5 individually, strictly more than half of cases
      overestimate distance (`over_b4 > n_b4 / 2` and `over_b5 > n_b5 / 2`);
    - Band 5's median signed distance error is strictly positive and strictly
      smaller than Band 4's (`0 < med_err_b5 < med_err_b4`);
    - Band 5's median estimated radius is strictly larger than Band 4's
      (`med_est_b5 > med_est_b4`), and Band 5's median true distance sits
      strictly above Band 4's and below `r_far` (`med_true_b4 < med_true_b5 <
      r_far`);
    - The constant-`r_far` benchmark's median signed error is strictly positive
      in both bands and strictly drops from Band 4 to Band 5
      (`0 < const_err_b5 < const_err_b4`).
  - Sentence shape:
    > The smaller error in the farthest band is not a real improvement. In the
    > two farthest bands, the filter placed the mass too far out in 126 of the
    > 128 cases, with median estimated distances of 8.12 and 8.95 head
    > circumradii. Simply guessing a fixed 8.95 head circumradii for every case
    > in those two bands would itself drop the median error from +57% to +26%,
    > because truths in the farthest band sit closer to where the far-range
    > estimates already cluster.
- Followed by one short fixed mechanism sentence (purely general/conditional,
  zero run-dependent claims):
  > When the range signal becomes ambiguous, a uniform prior over the wide
  > search cube and mass range favors distant, heavier worlds that keep the
  > leading gradient unchanged, pulling weak-signal estimates outward until the
  > box and mass bounds cap them.

**Removed content in this section:** the unsigned wording of `distance_sentence`
and the unsigned bottom panel of `reach_figure`.

### Section 2: "What an exterior mass shows the head" (Minor #6 — Open Question 3 resolved)

Resolved per recommendation: keep the single `M = 0.080` curve rather than
adding a second `M = 0.020` curve, and label its mass and noise reference
clearly.

- Keep the existing inline signal plot cell (`7.5 × 4.2`, height 420 CSS px)
  plotting `np.max(np.abs(q @ rates))` on a log y-axis against linear range
  `2.0` to `10.0` head circumradii.
- **Changes to the cell and its caption/alt:**
  - Curve annotation: `f"differential signal (M = {ECHO_M_TRUE:.3f})"`
    (`"differential signal (M = 0.080)"`).
  - Horizontal dashed line annotation: `"one contrast’s noise s.d."` (replacing
    `"noise of one observation"`).
  - Caption and alt text explicitly state:
    - the fixed mass `M = 0.080` (the upper bound of the population's mass
      range) along the range study's off-axis direction (avoiding the banned
      phrase `"one fixed direction"` tested by
      `test_page_8_range_study_paragraph_is_the_studys`);
    - that the curve is the largest absolute component across 26 orthonormal
      contrasts, while the dashed line marks one contrast component's noise
      standard deviation (`0.001`), not the largest noise across all 26
      contrasts — a one-reading scale reference rather than a detection limit.
  - Bind the caption/alt literals `0.080`, `26`, and `0.001` in `PROSE_NUMBERS`
    with dedicated caption/alt location checks (see Minor #10 contract below).
- **Removed content:** the label `"noise of one observation"` on the dashed
  line and in the caption/alt (added in pieces to `FORBIDDEN_CURRENT_CLAIMS` in
  `scripts/check_site_links.py`).

### Section 3: "Does it know when it's lost?"

*(Resolved per Open Question 1: replace the 3 s.d. check on page 8 with the
384-case population 95% coverage check, leaving the frozen 12/12 block-400
record on Reproducibility. Open Question 2 — three plots vs two — remains open
for the owner; the specification below details the recommended three-plot
layout.)*

**1. Lead-in prose + upgraded `range_study_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- Lead-in paragraph fixes the misdescription (Important #2) and adds a properly
  qualified Gaussian reference caveat (Important #5, Minor #7) using plain words
  (no unbound digits):
  - Keeps the opening sentence pinned by
    `test_page_8_range_study_paragraph_is_the_studys` (`"These are the range
    study's runs: the mass placed at each of the study's ranges, and the whole
    experiment repeated at each with different random seeds. They describe this
    setup, not a general success rate; [Reproducibility](...) describes the
    settings and how they were fixed before these seeds were run."`).
  - Replaces the inaccurate final sentence with:
    > The figure compares each range’s median error with its median claimed
    > spread. Even for a well-behaved Gaussian error bar, the median error sits
    > below one standard deviation — roughly two-thirds of it in one dimension
    > and nine-tenths in three equal dimensions — and comparing per-range
    > medians alone cannot show whether a single run’s claimed spread tracks
    > its own error.
- **Changes to `range_study_figure(study, colors)`** (public facade
  `clocks.viz.range_study_figure`, signature unchanged, size stays `7.5 × 5.4`,
  height 540 CSS px):
  - Shared x-axis switched to **logarithmic scale** (`ax_mass.set_xscale("log")`)
    with ticks at the study's exact ranges (`ranges`, formatted `{r:g}`) and
    `NullLocator()` for minor ticks, matching `reach_figure` and the geometric
    sweep grid `(2.0, 2.6, 3.5, 4.6, 6.1, 8.0)`.
  - Explicit units added to both y-axis labels:
    - Top: `"position error (model units)"`
    - Bottom: `"mass error (model units)"`
  - Keep individual error dots, median error circles, median spread squares,
    dashed pass limits, direct line labels, and pass counts along the top.
  - Caption and alt text updated to state logarithmic range axis, model units,
    and that the lines compare per-range medians rather than pairing individual
    runs.
- **New sentence right below `range_study_figure` — `range_spread_sentence(study)`**
  (retiring `lost_sentence(study)` since page 8 replaces the 3 s.d. check):
  - Data: `study` (`assets/echolocation_range_study.json`).
  - Strict guards (matching every claim in the words):
    - Keeps the existing **rounded** growth guard
      `float(f"{spread_ratio:.0f}") < 2` (consistent with `lost_sentence`'s
      exact contract: `1.4` refused, `1.6` accepted as `2-fold`, `Minor #10`);
    - Guards the median-error claim explicitly: verifies that `med_position_error`
      strictly increases from closest to farthest range
      (`farthest["med_position_error"] > closest["med_position_error"]`) and
      has positive Spearman rank correlation across the study's ranges for both
      `med_position_error` and `med_pos_std` (raising `ValueError` otherwise);
    - Preserves compatibility with synthetic fixtures that mutate `pos_std`
      without mutating `std` (`pos_std == hypot(*std[:3])` is checked directly
      on the committed asset in `tests/test_echo_study.py`).
  - Sentence shape:
    > From the closest range to the farthest, the filter’s median claimed
    > position spread grows about 67-fold alongside the rising median error.

**2. New figure — `paired_spread_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- Directly answers the paired run-level requirement while resolving the
  legibility issue identified in review (on a single log-log panel spanning two
  decades of `pos_std`, the 12 runs at `8.0` occupy only ~30 horizontal pixels
  and the 12 runs at `6.1` occupy ~37 pixels).
- **Layout:** `7.5 × 5.4` inches (height 540 CSS px), **`2 × 2` panels**
  (left column position, right column mass):
  - **Top row — all 72 runs, log-log** (`gid="paired-position-all"`,
    `gid="paired-mass-all"`):
    - Top-left: x = `"claimed position spread (model units)"` (`pos_std`),
      y = `"position error (model units)"` (`position_error`), log-log.
    - Top-right: x = `"claimed mass spread (model units)"` (`mass_std`),
      y = `"mass error (model units)"` (`mass_error`), log-log.
    - Dashed diagonal `y = x` (`colors.threshold`, `linestyle="--"`,
      `gid="equality"`), labeled `"error = spread"`, plus a subtle dashed
      rectangle (`colors.grid`, `linestyle=":"`, `gid="far-zoom-box"`) marking
      the axis limits of the zoomed bottom panel directly beneath it.
  - **Bottom row — zoomed view of the two farthest ranges (`6.1` and `8.0`),
    linear axes** (`gid="paired-position-far"`, `gid="paired-mass-far"`):
    - Bottom-left: linear `pos_std` vs linear `position_error` for the 24 runs
      at `6.1` and `8.0` circumradii (measured horizontal spans with `style()`
      constrained layout: `123 px` for `6.1`, `167 px` for `8.0` — 4–5× wider
      than the unzoomed log panel).
    - Bottom-right: linear `mass_std` vs linear `mass_error` for the same 24
      runs (measured horizontal spans: `225 px` for `6.1`, `222 px` for `8.0`).
    - Dashed diagonal `y = x` (`colors.threshold`, `linestyle="--"`) drawn
      where it intersects the zoomed box.
  - **Series encoding (strictly `Palette` colours + distinct marker shapes for
    colourblind safety in both themes):**
    - Four nearer ranges (`2.0–4.6`, 48 runs, top row only): circles (`"o"`),
      `colors.belief`, `alpha=0.45`, `gid="near-runs"`, legend `"nearer ranges"`.
    - Second-farthest range (`6.1`, 12 runs, top & bottom): squares (`"s"`),
      `colors.belief_alt`, `alpha=0.9`, `zorder=3`, `gid="far-near-runs"`,
      legend `"6.1 circumradii"` (formatted from `ranges[-2]`).
    - Farthest range (`8.0`, 12 runs, top & bottom): diamonds (`"D"`),
      `colors.truth`, `alpha=0.9`, `zorder=4`, `gid="farthest-runs"`, legend
      `"8.0 circumradii"` (formatted from `ranges[-1]`).
    - Legend placed in the open upper-left of the top-left panel.
- **Visual check required during implementation:** inspect rendered light and
  dark PNGs at 750×540 to verify that markers, labels, and the zoom box do not
  collide.
- **New sentence right below `paired_spread_figure` — `paired_spread_sentence(study)`:**
  - Data: `study` (`assets/echolocation_range_study.json`).
  - Plain words for general readers: omits `"rank correlation"` / Spearman
    jargon on the story page (exact Spearman coefficients are recorded on
    Reproducibility under `#sec-figures`) and describes the within-range
    relationship accurately as a **tendency** across both far ranges, anchored
    by the concrete `6.1` extrema.
  - Strict guards (every single claim enforced; raises `ValueError` otherwise):
    - Overall across all runs: `spearman(position_error, pos_std) > 0` AND
      `spearman(mass_error, mass_std) > 0`;
    - Within **both** far ranges (`ranges[-2]` and `ranges[-1]`, i.e., `6.1`
      and `8.0`): `spearman(position_error, pos_std) < 0` AND
      `spearman(mass_error, mass_std) < 0`;
    - At the second-farthest range (`ranges[-2]`, `6.1`): checks the **actual
      unique extrema** — the run with the unique maximum `position_error` must
      be the exact same run as the unique minimum `pos_std`, AND the run with
      the unique minimum `position_error` must be the exact same run as the
      unique maximum `pos_std` (a swap of two runs' spreads that breaks either
      extremum fails the guard).
  - Sentence shape:
    > Pairing each run’s error with its own claimed spread reverses the story
    > inside the two farthest ranges. Overall across all 72 runs, larger errors
    > go with wider claimed spreads, yet inside both far ranges the pattern
    > tilts the other way: runs with larger errors tend to claim smaller
    > spreads. At 6.1 circumradii, the run with the largest position error
    > (2.66 model units) claimed the smallest spread (1.33), while the run with
    > the smallest error (0.29) claimed the largest spread (2.41).
- Followed by one short fixed conditional mechanism sentence (zero
  run-dependent assertions):
  > When a weak-signal estimate drifts outward toward the prior’s mass ceiling
  > or the sides of the search cube, those bounds cut off the far tail of the
  > filter’s cloud of guesses, narrowing the claimed spread even as the
  > estimate moves farther from the truth.

**3. New figure — `coverage_figure(diagnostic, colors)` (`src/clocks/_uncertainty_diagnostic.py`):**

- Brief lead-in paragraph introduces the check in plain story voice (zero
  provenance jargon, zero run-dependent claims), defines **both** intervals
  before the reader sees them (Important #5, Minor #11), and links to
  `../reproduce/reproducibility.qmd#sec-population-uncertainty`:
  > Because the range study tests one heavy mass at a fixed direction, we also
  > check the filter’s uncertainty intervals across the full randomized
  > population study
  > ([Reproducibility](../reproduce/reproducibility.qmd#sec-population-uncertainty)).
  > For each case, the filter’s final cloud of guesses gives a central 95%
  > interval for distance and one for mass. The figure plots the share of cases
  > in each range band whose interval contains the truth; each vertical bar
  > shows the sampling uncertainty (a 95% Wilson interval) in that band’s
  > measured share, not the filter’s own error bar.
  *(The `"95%"` literals in this paragraph and caption are bound in
  `PROSE_NUMBERS` to `COVERAGE_LEVEL = 0.95`.)*
- Size: `7.5 × 4.2` inches (height 420 CSS px), single panel mirroring
  `population_study_figure` on Reproducibility:
  - x-axis: `"range (head circumradii)"`, **logarithmic scale** from `2.00` to
    `8.00`, ticks at `RELIABILITY_RANGE_STRATUM_EDGES`, vertical band dividers
    in `colors.grid`, minor locator `NullLocator()`.
  - y-axis: `"cases inside 95% interval"`, linear scale from `0.0` to `1.05`,
    ticks at `[0.0, 0.25, 0.5, 0.75, 1.0]` formatted as
    `["0%", "25%", "50%", "75%", "100%"]`.
  - Horizontal dashed reference line at `0.95` (`colors.threshold`,
    `linestyle="--"`, `gid="nominal-95"`), directly annotated `"95% nominal"`
    above the line at the left edge.
  - Per range band `i` (`0..5`), at geometric centre `mid = sqrt(lo * hi)` with
    log-symmetric visual offsets `mid / 1.04` (distance) and `mid * 1.04`
    (mass), explained in the caption as visual separation within each band:
    - **Distance 95% interval:** `colors.belief`, circle marker `"o"`, vertical
      nominal 95% pointwise Wilson score bar (`gid="radial-rate-{i}"`,
      `gid="radial-interval-{i}"`).
    - **Mass 95% interval:** `colors.belief_alt`, diamond marker `"D"`,
      vertical nominal 95% pointwise Wilson score bar (`gid="mass-rate-{i}"`,
      `gid="mass-interval-{i}"`).
  - Legend in `loc="lower left"` (open space below 60%):
    `"distance 95% interval"` and `"mass 95% interval"`.
- **Two short, plain computed sentences right below `coverage_figure`
  (`src/clocks/_uncertainty_diagnostic.py`), letting the figure carry the
  band-by-band table (Minor #11):**
  1. `coverage_summary_sentence(diagnostic)`:
     - Data: all 384 cases in `diagnostic` (equal-weighted stratified overall
       counts/percentages, plus per-band radial and mass coverage rates for
       bands 0–1, bands 2–4, and band 5). No pooled binomial Wilson interval is
       computed or printed.
     - Strict guards (every qualitative and numerical clause checked; raises
       `ValueError` otherwise):
       - All six bands have equal size `n` (e.g. `64`);
       - Bands 0–1 (both distance and mass): every rate is in `[0.90, 1.00]`
         (near the 95% mark);
       - Bands 2–4 (both distance and mass): every rate is strictly below `0.90`
         and strictly below the minimum of Bands 0–1 (`max(mid) < min(near)` and
         `max(mid) < 0.90`);
       - Band 5: **exact equality** `radial_covered == n` AND `mass_covered == n`
         (so `"100% (all 64 cases)"` is impossible to print if even one Band 5
         case misses!).
     - Sentence shape (computed min–max percentages, ~50 words across two short
       sentences):
       > Across all 384 population cases, the filter’s 95% interval held the
       > true distance in 341 cases (89%) and the true mass in 337 (88%).
       > Coverage stayed near the nominal mark in the two closest bands (94% to
       > 95%), dipped to 77% to 83% in the middle three bands, and hit 100%
       > (all 64 cases) in the farthest band.
  2. `coverage_mass_split_sentence(diagnostic, manifest)`:
     - Data: split of `diagnostic.cases` at `m_mid = math.sqrt(lo * hi)` from
       `manifest["population"]["mass"]["bounds"]` (`0.04`), explicitly named as
       the median of the study's mass distribution (distinguishing it from the
       arithmetic midpoint `0.05` in the mass-check paragraph below, Minor #12).
     - Strict guard: verifies both groups are non-empty and that the radial 95%
       coverage rate for lighter masses (`M < m_mid`) is strictly below the
       rate for heavier masses (`M >= m_mid`).
     - Sentence shape:
       > Splitting the cases at 0.04, the median of the study’s mass
       > distribution, shows where the misses fall: the 95% distance interval
       > caught 192 of 202 heavier masses (95%), against 149 of 182 lighter
       > ones (82%).
- Followed by a short fixed explanatory paragraph with **zero run-dependent
  results** (Important #1, Important #5):
  > A dip below nominal coverage on a chosen population is not automatically a
  > bug in the filter. Exact Bayesian 95% intervals hit 95% on average across
  > truths drawn from the filter’s own prior under the assumed model; that
  > average does not automatically hold inside each individual range band, in a
  > finite sample, or when a finite particle cloud approximates the posterior.
  > Here the study draws masses from a narrower, lighter population than the
  > filter’s wide search prior, so weak-signal intervals can lean outward away
  > from lighter truths while covering truths that already sit near the outer
  > prior region (finite-particle error may also contribute, and the two are
  > not separated here).

**4. Mass-check paragraph (`range_mass_sentence` + updated `population_mass_sentence`, Minor #8 & #11):**

- `range_mass_sentence(study)`: **unchanged.**
- `population_mass_sentence(population, manifest)` (`src/clocks/_reach_figure.py`):
  **updated** to break the 100-word run-on into three short sentences, disclose
  that the arithmetic midpoint (`0.05`) uses population bounds the filter is
  never given, and contrast it against the filter's own nominal prior midpoint
  (`0.0775`, read from `ECHO_MASS_RANGE`).
  - Data: `population`, `manifest`, `ECHO_MASS_RANGE`.
  - Guards: keeps all existing checks (arithmetic midpoint passes bounds, no
    position-pass fails mass), plus verifies the filter passes strictly more
    cases on mass than the nominal prior midpoint (`filter_passed > prior_passed`,
    `278 > 212`).
  - Sentence shape:
    > In the population study, a fixed guess of 0.05 — halfway between the
    > population’s mass bounds of 0.02 and 0.08 — would pass every case on
    > mass, though it uses bounds the filter is never given. Guessing the
    > middle of the filter’s own prior instead (0.0775) would pass 212 of the
    > 384 cases on mass, compared with 278 for the filter (106 rejected). Even
    > so, every case that placed the mass within 1 model unit of its true
    > position also passed on mass, so in this study a case passed exactly when
    > it passed on position.

**Removed content in this section:**
- The misdescriptive sentence `"The figure sets each run's errors against the spread the filter claims for itself, which shows whether the two grow together, not by itself whether the filter is calibrated."` (added in pieces to `FORBIDDEN_CURRENT_CLAIMS` in `scripts/check_site_links.py`).
- `lost_sentence(study)` and its 12-of-12 three-standard-deviation claim on
  page 8 (the frozen 12/12 record stays on Reproducibility).

### Section 4: "Verdict" (Important #1, Minor #4, Minor #10)

- `BandErrors` (`src/clocks/_reach_figure.py:33-41`): **extended** with
  `wilson_lower: float` and `wilson_upper: float`, copied from `summary` inside
  `_band_errors` so `reach_verdict_sentence` reads them directly without a
  second pass or mismatched type (`Minor #10`).
- `reach_verdict_sentence(population)` (`src/clocks/_reach_figure.py`):
  **changed** to include the verdict band's nominal 95% Wilson interval (in
  plain words).
  - Guard logic: checks whether `farthest.wilson_lower <= 0.5 <= farthest.wilson_upper`.
    - When the interval straddles 50% (as in the release: `33/64 = 52%`,
      95% Wilson interval `40% to 63%`), appends `", leaving it open whether
      the true rate there is above half"`.
    - When `farthest.wilson_lower > 0.5`, omits that clause so prose never
      contradicts its interval.
  - Sentence shape (on the committed release):
    > In this sample, the farthest band in which most cases passed was 3.17 to
    > 4.00 head circumradii, where 33 of 64 passed (52%, 95% Wilson interval
    > 40% to 63%), leaving it open whether the true rate there is above half;
    > the largest median direction error in any band was 6.7°.
- **New sentence — `uncertainty_verdict_sentence(study, diagnostic)`**
  (`src/clocks/_uncertainty_diagnostic.py`), placed right after
  `reach_verdict_sentence(population)` so Verdict carries **zero** run-dependent
  claims in fixed prose (Important #1):
  - Data: `study` (`echolocation_range_study.json`) and `diagnostic`
    (`echolocation_population_uncertainty.json`).
  - Strict guards: verifies that in `study` median claimed position spread
    widens across ranges (`farthest["med_pos_std"] > closest["med_pos_std"]`
    and `spearman(ranges, med_pos_std) > 0`), that both far ranges
    (`ranges[-2]` and `ranges[-1]`) have negative position and mass
    error-vs-spread Spearman correlations, AND that in `diagnostic` overall
    radial and mass 95% coverage sit below 95% while middle bands (2–4) dip
    below 90%.
  - Sentence shape:
    > The uncertainty checks add a caution: claimed spreads widen with range
    > overall yet tend to shrink as errors grow inside the two farthest ranges,
    > and on this population the filter’s 95% intervals covered 89% of true
    > distances and 88% of true masses overall.
- Fixed Verdict prose stays concise and unchanged in structure (`"The surrogate
  poses a coherent inverse problem..."` ... `"It comes with its conditions
  attached: this noise level, this prior, this particle budget, this pass
  rule."`), with `test_page_8_verdict_is_a_sample_result` updated to pin both
  computed sentences.

### Explicit disposition of all Minor and Suggestion page-8 items (`track-c-verified.md`)

| Verified report # | Issue | Decision | Why |
|---|---|---|---|
| #4 (Minor) | Verdict band is a majority by 1 case (33/64, Wilson 40–63%); no interval on page 8 | **Include** | Directly prevents over-reading a 1-case majority; computed from `BandErrors` (extended from `stratum_summary`), costs zero build time. |
| #5 (Suggestion) | Preregistered stratified-bootstrap interval omitted on Reproducibility | **Exclude** | Hard constraint: `src/clocks/_population_study.py` is frozen and must not change; omission is already disclosed and pinned. |
| #6 (Minor) | Signal figure omits mass (`0.080`) and direction; compares max of 26 contrasts against 1-contrast `1σ` | **Include** | Clarifying `"differential signal (M = 0.080)"`, `"one contrast’s noise s.d."`, and the caption fixes the ambiguity cleanly without matched-filter jargon. (Single curve retained per resolved Open Question 3.) |
| #7 (Minor) | Range figure: no y units, linear x on geometric grid, median-vs-s.d. 0.67–0.89 Gaussian reference, far-range bias | **Include** | Log x-axis and `(model units)` y-labels match `reach_figure`; lead-in prose notes the qualified Gaussian reference; paired `2 × 2` figure + saturation prose expose the bias. |
| #8 (Suggestion) | Mass baseline (`0.05`) uses population bounds the filter lacks (`0.0775` passes 212/384 vs filter 278/384) | **Include** | Three short sentences in `population_mass_sentence` make the comparison fair and show the filter beats its own prior midpoint on mass. |
| #9 (Minor) | `reach_figure` linear y-axes flatten near bands; pass rule not shown | **Partial** | Switch top panel (`direction error`) to log y-axis so bands 0–1 are readable. Keep bottom panel linear because it now shows signed error crossing zero (with negative lower limit). Do not draw a 1-D pass line because the 3-D pass sphere couples angle and distance. |
| #10 (Minor) | `summarize` median test gap (`median_low` and `mean` mutants survive) | **Include** | Targeted addition to `tests/test_echo_study.py` (even-sized asymmetric fixture + direct check of `median-spread` on committed data). |
| #11 (Minor) | Rendered-page regex checks match shape only; `coda_table` unchecked | **Exclude** | Verified report rates risk low (no Quarto freeze; sentence functions unit-tested on committed data); refactoring `EXPECTED_PROSE` site-wide is a separate track. |
| #12 (Minor) | `assets/echolocation_population_study.json` has no content pin; 11/12 IQRs unpinned | **Include** | Pinning the release's SHA-256 in `tests/test_generated_assets.py` does not touch the frozen file, and pinning all 6 bands' direction and signed-distance IQRs in `tests/test_reach_figure.py` is cheap and tight. |
| #14 (Suggestion) | Range study shares observation/inference seed and reuses 400–411 across ranges | **Exclude** | `assets/echolocation_range_study.json` is a frozen block-400 record; changing seeds would require a new reserved-block run. |

## Reader-facing changes: Page 5 (`site/story/point-or-blob.qmd`)

### Opening and unchanged sections (Minor #9)

- **Opening paragraph ("From particles to fields"):** update the penultimate
  sentence so it stays accurate once a point mass is compared later on the page,
  while keeping the opening question `"Is it even a point?"` required by
  `scripts/check_site_story.py`:
  - Old: `"The worlds this page compares are such profiles, Gaussian line densities of different widths, and the particle filter on top is the same one as before. Is it even a point?"`
  - New: `"The filter on this page searches only such profiles, Gaussian line densities of different widths, using the same particle filter as before. Is it even a point?"`
- `density_figure` (checked by `test_the_cloud_size_in_the_prose_is_the_archives`): **unchanged.**
- **"What spreading the mass does to clocks":** plot stays unchanged; add a
  brief phrase to its caption noting the illustrative total mass (`0.02`,
  bound in `PROSE_NUMBERS` to the cell's `total_mass = 0.02` assignment,
  distinguishing it cleanly from the demo's total mass `~0.0501`, addressing
  verified issue #19).
- "Two widths, nearly the same rates", `twin_profiles_figure`, and
  `twin_gap_sentence`: **unchanged** (so existing readers see the two Gaussian
  bell curves and absolute tick rates clearly without 1–2 px marker
  collisions).
- "A ridge in the final cloud", `ridge_figure`, `ridge_sentence`, and the
  closing hand-off paragraph to page 6: **unchanged.**

### New subsection: "Could a point mass pass for this blob?"

Placed immediately after the closing paragraph of "Two widths, nearly the same
rates" ("The twin is one Gaussian against another, which is all this model can
draw...") and before "## A ridge in the final cloud".

**1. Build-time solver and contract (`src/clocks/_blob_figures.py`, Important #6):**

- New frozen dataclass `PointImpostor`:
  - `position: float` (fitted `x`)
  - `mass: float` (fitted `M`)
  - `truth_position: float` (`mu` from `replay.arrays["true_params"]`)
  - `truth_mass: float` (`A * sigma * sqrt(2 * pi)` from `replay.arrays["true_params"]`)
  - `x_range: tuple[float, float]` (`replay.meta["prior_ranges"][0]`, so
    `point_comparison_figure(impostor, colors)` takes one data argument,
    matching `PRIVATE_FIGURE_INPUTS`)
  - `clock_x: NDArray[np.float64]`
  - `point_gaps: NDArray[np.float64]` (`(point_rates - truth_rates) / noise_std`)
  - `twin_gaps: NDArray[np.float64]` (`(twin_rates - truth_rates) / noise_std`)
  - `point_joint_gap: float` (`||point_gaps||_2`)
  - `twin_joint_gap: float` (`||twin_gaps||_2`)
  - `n_observations: int`
- New function `fit_point_impostor(replay: Replay) -> PointImpostor`:
  - Performs a local nonlinear least-squares fit of `(x0, M)` starting from
    `(true_mu, truth_mass)` to minimize the normalized residual vector
    `r(x0, M) = (clock_rates(MassConfig([[x0]], [M]), clocks) - truth_rates) / noise_std`
    over bounds `x0 in [x_low, x_high]`, `M in [0, inf)`.
  - **Analytic Jacobian (mandatory):** rather than finite differences (which
    gave bound-scaled optimality `2.8e-6` in testing and would fail a tight
    guard), supply the exact analytic Jacobian of `r(x0, M)` (verified against
    complex-step differentiation to `1.4e-14`):
    for each clock $c_i$ at perpendicular offset $h$, with
    $d_i = \sqrt{(c_i - x_0)^2 + h^2}$, $\Phi_i = -M / d_i$, and
    $y_i = \sqrt{1 + 2\Phi_i}$:
    $$\frac{\partial r_i}{\partial x_0} = \frac{-M (c_i - x_0)}{\sigma_{\text{obs}} \, d_i^3 \, y_i}, \qquad \frac{\partial r_i}{\partial M} = \frac{-1}{\sigma_{\text{obs}} \, d_i \, y_i}.$$
  - Solver settings: `scipy.optimize.least_squares(..., jac=jac, bounds=([x_low, 0.0], [x_high, np.inf]), xtol=1e-14, ftol=1e-14, gtol=1e-14)`.
  - **Measured performance on `demo_density.npz`:** `0.83 ms` (6 evaluations),
    `x = 1.498917757`, `M = 0.050992139`, unscaled analytic gradient norm
    `||J^T r||_inf = 2.25e-09`, SciPy bound-scaled `result.optimality = 1.46e-08`.
    (Because the residual is nonzero at the optimum, `ftol=1e-14` terminates
    once `||x - x*|| ~ 1e-10`, where `||J^T r||_inf ~ 2e-9`.)
  - **Loud acceptance guards** (every guard fails with `ValueError` or
    `PhysicsDomainError` and a clear message):
    - `result.success` is `True`;
    - unscaled analytic gradient `float(np.max(np.abs(jac(result.x).T @ result.fun))) < 1e-6`
      and SciPy `result.optimality < 1e-5` (2+ orders of magnitude margin above
      measured `2.25e-9` / `1.46e-8` on the archive and `1.41e-8` / `1.39e-7`
      on the shifted-clock test fixture);
    - solved `x` lies strictly inside `prior_ranges[0]` (`x_low < x < x_high`)
      and `M > 0`;
    - explicit final evaluation of `clock_rates(MassConfig([[x]], [M]), clocks)`
      succeeds inside the weak-field domain (`|2Φ| <= 0.1`).
  - **Shifted-clock test fixture (Important #6):** shifting clocks by `+1.5`
    places a clock directly above `mu = 1.5`, where the initial point
    `(1.5, 0.050133)` already violates the weak-field limit (`|2Φ| = 0.100265 >
    0.1`) and sits on a symmetry saddle point. Therefore:
    - Use a **`+0.5` clock shift** (`[-5.5, -2.5, 0.5, 3.5, 6.5]`, initial
      `|2Φ| = 0.0709 <= 0.1`) as the valid non-archive test fixture to kill
      hardcoded constants (measured solution: `x = 1.828275`, `M = 0.050604`,
      joint gap `0.9274`, `||J^T r||_inf = 1.41e-08`, `opt = 1.39e-07`);
    - Use the **`+1.5` clock shift** (`[-4.5, -1.5, 1.5, 4.5, 7.5]`) as an
      explicit loud-failure test asserting `PhysicsDomainError` with `match=...`.
  - Exercise this exact solver configuration and tolerances on both macOS arm64
    and Linux CI (`ci.yml`) via `tests/test_blob_figures.py`.
- Page 5's setup cell builds `point_impostor = fit_point_impostor(replay)` once
  and passes that single object to the new figure and sentence functions.

**2. New figure — `point_comparison_figure(impostor: PointImpostor, colors: Palette)` (`src/clocks/_blob_figures.py`, Minor #8 — Open Question 4 resolved):**

Resolved per recommendation: include both the `±1` single-reading noise band
and the narrower `±1/√60` 60-reading average noise band.

- Size: `7.5 × 4.2` inches (height 420 CSS px), single panel:
  - x-axis: `"position along the track"`, limits matching `impostor.x_range`
    (`[-8, 8]`), ticks at the five clocks `[-6, -3, 0, 3, 6]`.
  - y-axis: `"rate minus truth (one-reading noise σ)"`, linear scale spanning
    `[-lim, +lim]` where `lim = max(1.15, 1.15 * max(|twin_gaps|, |point_gaps|))`.
  - Horizontal dashed zero line (`colors.truth`, `linestyle="--"`,
    `gid="truth-zero"`), marking exact agreement with the true Gaussian blob.
  - Outer shaded band from `-1` to `+1` (`colors.threshold`, `alpha=0.10`,
    `linewidth=0`, `zorder=0`, `gid="one-reading-band"`), labeled
    `"±1 single-reading noise"`.
  - Inner shaded band from `-1/sqrt(n_obs)` to `+1/sqrt(n_obs)` (`±0.129` for
    60 readings; `colors.ordered[0]`, `alpha=0.18`, `linewidth=0`, `zorder=1`,
    `gid="mean-reading-band"`), labeled `f"±1 noise of {n_obs}-reading mean"`.
  - At each clock position `c` in `clock_x`, two stems nudged horizontally by
    `±0.22` strictly for visual separation (so markers never collide, explicitly
    disclosed in caption and alt text as visual offset rather than different
    clock positions, Minor #8):
    - Left (`c - 0.22`): **Gaussian twin (`σ = 1`)**, `colors.belief_alt`,
      dashed stem (`gid="twin-stems"`) topped with open diamond `"D"`
      (`gid="twin-gaps"`, matching `twin_profiles_figure`).
    - Right (`c + 0.22`): **fitted point mass**, `colors.belief`, solid stem
      (`gid="point-stems"`) topped with filled circle `"o"` (`gid="point-gaps"`).
  - Marker on the zero line at `x = impostor.truth_position` (`1.5`,
    `colors.truth`, `"v"`, labeled `"blob centre"`, `gid="truth-centre"`) so
    the reader sees that the blob sits halfway between the clocks at `0` and
    `3`.
  - Legend placed in `loc="lower left"` (verified clear of stems in both
    themes).
- **What the reader sees (Minor #8):** at every clock, both candidates stay
  well inside the `±1` single-reading noise band, and the fitted point mass has
  a shorter stem than the Gaussian twin at all five clocks. Against the
  narrower 60-reading band (`±0.129`), **four of the five** point-mass
  residuals sit outside (only the leftmost clock at `x = -6`, `+0.094`, stays
  inside), while **all five** twin residuals sit outside (`x = -6` is
  `+0.154`), showing how averaging 60 readings separates both from the blob.

**3. New computed sentences (`src/clocks/_blob_figures.py`, Important #6 & Minor #11):**

- `point_impostor_sentence(impostor: PointImpostor) -> str`:
  - Uses **"a fitted point mass"** (never claims global optimality).
  - Guards: asserts `impostor.point_joint_gap < impostor.twin_joint_gap`, and
    appends `" — closer at every one of the 5 clocks"` only when
    `np.all(np.abs(impostor.point_gaps) < np.abs(impostor.twin_gaps))` holds.
  - Sentence shape (two short plain sentences):
    > An actual point mass comes even closer than the Gaussian twin. A point
    > mass fitted to these five clocks sits at x = 1.50 with mass 0.0510
    > (against the blob’s centre of 1.5 and total mass of 0.0501): its largest
    > one-clock gap is 0.49 noise standard deviations, at x = 6, and its
    > distance across all 5 clocks is 0.75, against 0.52 and 0.82 for the twin
    > — closer at every one of the 5 clocks.
- `point_repeated_readings_sentence(impostor: PointImpostor) -> str`:
  - Computes `point_mean_sep = impostor.point_joint_gap * sqrt(n_obs)` (`5.8`)
    and `twin_mean_sep = impostor.twin_joint_gap * sqrt(n_obs)` (`6.3`).
  - Explains the noise-averaging scaling in plain words (no unexplained
    `"standard errors"` jargon, Minor #11).
  - Sentence shape:
    > On one reading, neither the fitted point mass nor the twin stands out
    > from the noise. Averaged over the demo’s 60 independent readings, random
    > noise shrinks by a factor of √60, putting the fitted point 5.8 and the
    > twin 6.3 average-reading noise units away from the truth.
- Followed by a short fixed context paragraph (zero run-dependent claims,
  addressing Minor #9 geometry caveat and scope):
  > That close match depends on where the clocks sit: here the blob’s centre
  > lies halfway between two clocks, with no clock directly overhead where a
  > point mass’s sharper peak would stand out most. Note also that the demo’s
  > blob carries more mass than the lighter illustrative curves in the
  > spreading plot above. Because the density filter searches only Gaussian
  > profiles inside its prior box, it never pits a point mass against a blob;
  > comparing models of different shapes takes model comparison, which comes
  > two pages later.

### Explicit disposition of all Page-5 items (`track-d-verified.md`, Minor #9)

| Verified report # | Issue | Decision | Why |
|---|---|---|---|
| #14 (Suggestion) | Page 5 never compares an actual point mass, and a point fits the demo's clocks closer than the twin | **Include** | Owner-decided core addition: `fit_point_impostor`, `point_comparison_figure`, two computed sentences, and updated opening paragraph. |
| #15 (Suggestion) | Demo prior's amplitude cap (`A <= 0.030`) cannot represent narrow profiles of true mass | **Exclude** | Verified report confirmed the cap does not change the demo's 60-reading conclusion and is not the main cause of the one-reading posterior; changing the prior would require re-recording `demo_density.npz`. |
| #16 (Suggestion) | Quantify one-reading bars vs 60-reading filter | **Include** | `point_comparison_figure` adds the `±1/√60` band and `point_repeated_readings_sentence` states the 5.8 and 6.3 average-reading separations directly. |
| #17 (Suggestion) | Width–amplitude ridge is mostly constant total mass; overlay constant-mass curve | **Exclude** | Out of scope for this pass; the page already explains the width–amplitude trade-off honestly and `ridge_figure` stays unchanged. |
| #18 (Suggestion) | Twin came from a one-off fit and has 4.5% less mass than truth | **Exclude** | Page 5 already states the twin was "chosen in advance and fixed", and Reproducibility already cites `TWIN_PROFILE`. |
| #19 (Suggestion) | Clock placement halves point-vs-blob separation; spreading plot uses mass `0.02` vs demo's `0.0501` | **Include** | Naturally addressed in the spreading plot caption (`0.02`, bound in `PROSE_NUMBERS`) and the new subsection's fixed geometry/mass note. |

## The new diagnostic asset

### Hard freeze boundary

These four files are the frozen, preregistered population release and **must
not change** (verified by `git diff` and SHA-256 pins):

- `assets/echolocation_population_manifest.json`
- `assets/echolocation_population_study.json`
- `scripts/run_echolocation_population.py`
- `src/clocks/_population_study.py`

### New files

- `assets/echolocation_population_uncertainty.json` — committed post-release
  diagnostic asset (pretty-printed with `indent=2`, matching
  `run_echolocation_population.py`; projected size **~443 KB**, or ~321 KB
  compact, Minor #12).
- `src/clocks/_uncertainty_diagnostic.py` — private library module: case runner,
  strict JSON reader/validator, release-mean cross-check, per-band coverage
  summaries, `coverage_figure`, `coverage_summary_sentence`,
  `coverage_mass_split_sentence`, and `uncertainty_verdict_sentence`. Imports
  `matplotlib` lazily inside `coverage_figure` (never at module import time),
  so `spawn` workers never start Matplotlib.
- `scripts/run_echolocation_uncertainty_diagnostic.py` — thin CLI with two
  subcommands: `record` and `reproduce`.

### Production (`record`)

`run_diagnostic_case(truth_position, truth_mass, observation_seed, inference_seed,
controls)` in `src/clocks/_uncertainty_diagnostic.py`:

1. Validates seeds and geometry with `clocks._scenarios`'s existing helpers
   (`_nonnegative_seed`, `_validate_echolocation_truth`).
2. Runs the same observation simulation and particle filter update loop as the
   population study (`_simulate_echolocation_observations`,
   `build_echolocation_filter`, `for obs in contrasts: pf.update(obs)`).
3. Extracts from `pf.estimate()` and `pf.state` (passing `pf.state.weights`
   directly to `_weighted_quantile`, matching `_scenarios.py:660-673`):
   - `mean` (4 floats), `std` (4 floats), `pos_std = hypot(*std[:3])`,
     `mass_std = std[3]`, `ess`, `distinct`;
   - `marginal_95_lower` / `marginal_95_upper` (weighted 0.025 and 0.975
     quantiles of each column of `particles` via `_weighted_quantile`), and
     inclusive coverage flags `marginal_95_covered`;
   - `radial_95_lower` / `radial_95_upper` (weighted 0.025 and 0.975 quantiles
     of particle radii `np.linalg.norm(particles[:, :3], axis=1)`), and
     inclusive coverage flag `radial_95_covered` against
     `float(np.linalg.norm(truth_position))`;
   - `covered_3sigma` (`all(|mean - truth| <= 3 * std)`).

CLI invocation (run once on the development Mac with single-threaded BLAS,
matching the release environment, after code + unit tests pass review and CI):

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py record \
  --revision <SHA> --workers 5
```

Preconditions checked **before any worker starts** AND **rechecked immediately
before publication** (Important #7):
- Clean git tree (`git status --porcelain --untracked-files=normal` empty);
- `HEAD == <SHA>` (40 lowercase hex characters);
- `assets/echolocation_population_manifest.json` and
  `assets/echolocation_population_study.json` tracked by git and valid;
- `assets/echolocation_population_uncertainty.json` does not exist (published
  via no-replace publication: temp file -> fsync -> `os.link` -> unlink ->
  dir fsync).

Post-run cross-check before writing (consistent exact-zero contract,
Important #7):
- Computes `max_mean_diff_vs_release` across all `384 × 4` posterior mean
  coordinates against the loaded frozen `assets/echolocation_population_study.json`.
- Refuses to publish unless `max_mean_diff_vs_release == 0.0` (consistent with
  the loader's `status == "diagnostic"` rule and the CI content pin; measured
  on the release platform: `0.0`).
- Validates the serialized JSON bytes with `load_uncertainty_diagnostic(...)`
  before linking into `assets/echolocation_population_uncertainty.json`.
- Budgeted offline runtime: ~4–5 minutes on 5 workers (comparable to the 268 s
  release; unbenchmarked until run).

### Schema (`assets/echolocation_population_uncertainty.json`, schema version 1)

Strict JSON (`indent=2`, matching `run_echolocation_population.py`): duplicate
keys and non-finite constants (`NaN`, `Infinity`) are rejected; missing or
unknown keys are rejected at every level; strict types (`int` never `bool`,
`float` finite never `int`/`bool`). Nothing derived (no band counts,
percentages, or Wilson intervals) is stored.

- **Top-level fields (exact set):**
  - `schema_version`: `1`
  - `study`: `"echolocation_population_uncertainty_diagnostic"`
  - `study_version`: `1`
  - `status`: `"diagnostic"` (or `"reproduction"` for `reproduce` outputs)
  - `manifest_semantic_sha256`: equals `manifest["semantic_sha256"]`
  - `release_sha256`: 64 lowercase hex SHA-256 of
    `assets/echolocation_population_study.json`
  - `generating_revision`: 40 lowercase hex git commit SHA
  - `controls`: exact match to `manifest["controls"]`
  - `max_mean_diff_vs_release`: finite float `>= 0.0` (verified by the loader
    to equal the actual max coordinate difference between stored `mean`s and
    `release.cases[i].mean`; required to be **strictly `0.0`** when
    `status == "diagnostic"`, and unrestricted finite `>= 0.0` when
    `status == "reproduction"` so cross-platform reproductions can record
    observed drift honestly)
  - `environment`: exact 6-key allowlist `{python, numpy, scipy, os,
    os_release, machine}` (non-empty strings; no paths, hostnames, or usernames)
  - `cases`: 384 objects in `case_index` order `0..383` (or non-empty sorted
    subset for `status == "reproduction"`).
- **Per-case fields (exact set):**
  - `case_id`, `case_index`, `stratum_index`, `range_r`, `mass`: exact match to
    manifest.
  - `mean`: 4 finite floats, `mean[3] > 0`.
  - `std`: 4 finite floats, all `>= 0`.
  - `pos_std`: finite float `>= 0`, verified within `rel_tol=1e-12,
    abs_tol=1e-15` of `math.hypot(*std[:3])`.
  - `mass_std`: exact match to `std[3]`.
  - `radial_95_lower`, `radial_95_upper`: finite floats with
    `0 <= radial_95_lower <= radial_95_upper`.
  - `radial_95_covered`: bool, verified equal to
    `radial_95_lower <= float(np.linalg.norm(truth_position)) <= radial_95_upper`.
  - `marginal_95_lower`, `marginal_95_upper`: 4 finite floats each,
    elementwise `lower[i] <= upper[i]`.
  - `marginal_95_covered`: 4 bools, verified elementwise equal to
    `lower[i] <= truth[i] <= upper[i]`.
  - `covered_3sigma`: bool, verified equal to
    `all(abs(mean[i] - truth[i]) <= 3.0 * std[i] for i in range(4))`.
  - `ess`: finite float with `0 < ess <= controls["n_particles"] + 1e-9`.
  - `distinct`: int with `1 <= distinct <= controls["n_particles"]`.

### Verification, pre-pin gate, reproduce check, and content pins (Important #2 & #7)

Because the frozen release did not store particle clouds, spreads, or quantiles,
matching every published posterior mean (`max_mean_diff_vs_release == 0.0`) is
a strong consistency check on the recording machine — **not** proof of
bit-identical posterior clouds, and CI cannot compare interval bounds against
the release. Closing the gap between recording and pinning therefore takes four
explicit layers:

1. **Unit-tested quantile & coverage logic (before recording):**
   - `tests/test_uncertainty_diagnostic.py` tests the extraction helper on a
     small synthetic weighted-particle cloud with analytically known quantiles
     and deliberately chosen truths that **distinguish**:
     - weighted vs unweighted quantiles (highly uneven weights shifting the
       2.5% and 97.5% bounds);
     - radial quantiles (`||p[:3]||`) vs coordinate quantiles (`p[:, 0..2]`);
     - covered cases vs uncovered misses (testing `False` flags for radial 95%,
       mass 95%, coordinate 95%, and 3 s.d., including a case that passes
       3 s.d. while failing every 95% interval).
2. **Independent pre-pin cross-check against the full 384-case rerun (before
   committing `POPULATION_UNCERTAINTY_HASH`):**
   - Immediately after `record` writes
     `assets/echolocation_population_uncertainty.json` and before its SHA-256
     is pinned in `tests/test_generated_assets.py`, run a one-time verification
     comparing all 384 cases of the newly recorded diagnostic against the
     independent verifier rerun (`rerun_population.json`, which covers all 43
     radial misses, 47 mass misses, and 9 three-sigma misses): require exact
     agreement on all `384 × 6` boolean flags (`radial_95_covered`,
     `marginal_95_covered[0..3]`, `covered_3sigma`), `max_mean_diff == 0.0`,
     and interval bounds (`radial_95_lower/upper`, `marginal_95_lower/upper`)
     agreeing within `1e-12` (expected `0.0`, allowing only 1-ULP weight
     scaling differences from `w / w.sum()` in the verifier script). Record the
     verification summary in the recording PR.
3. **`reproduce` subcommand and acceptance gate:**
   ```sh
   OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
     uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce \
     --output "<path>"
   ```
   - Runs by default on the six `DIAGNOSTIC_CASE_IDS`
     (`echolocation-population-v1-release-s00-c000` through
     `echolocation-population-v1-release-s05-c000`, Minor #12), or on an
     explicit `--cases <id,...>` list, with the same clean-tree and
     outside-`assets/` output preconditions as `run_echolocation_population.py`.
   - Writes a `status: "reproduction"` JSON via no-replace publication, prints
     per-case differences against `assets/echolocation_population_uncertainty.json`
     (`mean`, `std`, `radial_95_lower/upper`, `marginal_95_lower/upper`,
     coverage flags, `ess`, `distinct`), reports completeness, and exits `0`
     regardless of numerical differences (matching
     `run_echolocation_population.py`'s diagnostic convention).
   - **Who evaluates and what blocks acceptance:** because all six default
     `DIAGNOSTIC_CASE_IDS` happen to cover both distance and mass in the
     release, before pinning `POPULATION_UNCERTAINTY_HASH` and merging the
     recording PR the operator runs BOTH the default 6-case `reproduce` AND a
     targeted `--cases` spot-check including miss cases
     (`echolocation-population-v1-release-s00-c027`, which misses radial 95%,
     all four marginals, and 3 s.d., and
     `echolocation-population-v1-release-s03-c005`, which misses radial 95% and
     all four marginals while passing 3 s.d.), and posts both outputs on the
     PR. The reviewer checks both outputs and blocks pinning/merge if the
     default run is incomplete or if **any** numeric difference is non-zero or
     **any** boolean flag disagrees on the recording machine.
4. **Content pins and CI internal-consistency checks:**
   - `tests/test_generated_assets.py`:
     - `POPULATION_RELEASE_HASH`: pins raw SHA-256 of
       `assets/echolocation_population_study.json` (closing Minor #12 without
       touching the frozen file).
     - `POPULATION_UNCERTAINTY_HASH`: pins raw SHA-256 of
       `assets/echolocation_population_uncertainty.json` and verifies
       `release_sha256 == POPULATION_RELEASE_HASH`, `status == "diagnostic"`,
       `len(cases) == 384`, and `max_mean_diff_vs_release == 0.0`.
   - `tests/test_uncertainty_diagnostic.py` (default `uv run --frozen pytest`,
     no inference rerun): loads all 384 cases via `read_uncertainty_diagnostic`,
     verifying strict schema, exact `mean` match against the frozen release,
     interval ordering (`0 <= radial_95_lower <= radial_95_upper`,
     `marginal_95_lower <= marginal_95_upper`), exact recomputation of every
     coverage flag from stored bounds/mean/std and manifest truth, `pos_std`
     and `mass_std` consistency, `ess`/`distinct` bounds, and pinned per-band
     radial/mass 95% counts and mass-split totals.
   - Adds `"assets/echolocation_population_uncertainty.json"` to
     `.github/workflows/site-check.yml` (`on.pull_request.paths`) and
     `tests/test_site_check_workflow.py`.

### Disclosure on `site/reproduce/reproducibility.qmd`

All provenance and protocol language lives on `reproducibility.qmd` (never on
story pages, guarded by `PROVENANCE_VOCABULARY` in
`tests/test_generated_assets.py`):

1. **CI `site.yml` bullet** (`#ci`):
   - Under committed data files: add the `paired-spread` and
     `population-coverage` figures alongside `density`, `range-study`,
     `population-study`, and `direction-and-distance`.
   - Under committed replay archive and the library: add the `point-comparison`
     figure on Point or Blob? alongside `Where to Put the Clocks` and the
     `twin-profile` figure.
   - Update `DEPLOY_SOURCE_COUNTS` in `tests/test_generated_assets.py`:
     - `story/point-or-blob.html`: `(1, 1, 1, 1)` → `(1, 1, 2, 1)`
     - `story/gravitational-echolocation.html`: `(2, 0, 0, 1)` → `(4, 0, 0, 1)`
     - Totals: `(4, 5, 2, 8)` → `(6, 5, 3, 8)`.
2. **`**Replay data.**` paragraph** (`#sec-figures`):
   - Add one sentence naming the point-comparison figure on Point or Blob?:
     computed at the `demo_density` archive's five clocks by analytic-Jacobian
     nonlinear least squares on `clock_rates` (`fit_point_impostor` in
     `src/clocks/_blob_figures.py`), with no inference run.
   - *Watch `EXPECTED_CLAIMS` word counts:* `Claim("twin", "sec-figures", "p",
     4, inside=3)` counts every occurrence of `"twin"` on the page; avoid
     repeating `"twin"` in the new sentence (e.g., refer to `"the two Gaussian
     profiles above"`) and add `Claim("point-comparison", "sec-figures", "p",
     2, inside=1)`.
3. **`**Echolocation range study.**` subsection** (`#sec-figures`):
   - Leave the existing block-400 protocol and summary sentences untouched
     (including the frozen 12/12 3 s.d. diagnostic record).
   - Add one sentence noting that the paired-spread figure on Gravitational
     Echolocation is drawn from the same certified block-400 records in
     `assets/echolocation_range_study.json`, and recording the exact Spearman
     rank correlations (`+0.887` position / `+0.664` mass overall; `−0.965` /
     `−0.986` at `6.1` circumradii; `−0.545` / `−0.965` at `8.0` circumradii;
     keeping technical correlation coefficients off the story page, Minor #11).
4. **New sibling subsection `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}`**
   placed immediately after `### Echolocation population study {#sec-population-study}`
   and before `## Locked Python dependencies`:
   - Keeps `#sec-population-study` and its pinned `POPULATION_DEPARTURES`
     paragraph completely intact.
   - Discloses clearly (and pinned as a **required rendered claim** in
     `EXPECTED_CLAIMS` in `scripts/check_site_figures.py`, Important #7):
     - The preregistered population release (`assets/echolocation_population_manifest.json`,
       `assets/echolocation_population_study.json`, `scripts/run_echolocation_population.py`,
       `src/clocks/_population_study.py`) is frozen and unchanged; it did not
       store posterior spreads, credible intervals, or particle clouds.
     - `assets/echolocation_population_uncertainty.json` is a separate,
       **post-release diagnostic** computed from the same frozen 384-case
       manifest and controls after the release was inspected; it is not a
       preregistered endpoint and does not replace the release.
     - States accurately what the cross-check establishes (Important #2): on
       the recording machine, rerunning the filter reproduced every published
       posterior mean (`max_mean_diff_vs_release = 0`), a consistency check
       that does not recover or prove bit-identical original particle clouds;
       CI checks the committed SHA-256 pins, mean match against the release,
       interval ordering, coverage flags, and summary counts without rerunning
       inference on Linux, where cross-platform floating-point drift remains
       **unmeasured**.
     - Gives the `reproduce` command on the six default diagnostic cases (and
       notes `--cases` for spot-checking miss cases), and links the PR record.
   - Never uses the banned phrase checked by
     `test_only_historical_records_still_say_exactly_once`.

## Modules, site files, and tests that change

### Library and scripts

| File | Change |
|---|---|
| `src/clocks/_reach_figure.py` | Switch `angle_and_distance_error` to signed relative radial error `(est_r - true_r) / true_r`; extend `BandErrors` with `wilson_lower` and `wilson_upper`; switch `reach_figure` top panel to log y-axis (strictly-positive guard) and bottom panel to signed error + dashed zero line + padded negative-safe y-limits (avoiding clipping 33 negative release errors); update `distance_sentence`; add `saturation_sentence` (with constant-distance benchmark and strict guards); update `population_mass_sentence` (three short sentences, nominal prior midpoint `0.0775` vs oracle `0.05`); update `reach_verdict_sentence` (Wilson interval with straddling-50% logic). |
| `src/clocks/_echo_study.py` | Upgrade `range_study_figure` (log x-axis with range ticks, `(model units)` y-axis labels); replace `lost_sentence` with `range_spread_sentence` (keeping the rounded `< 2` fold guard and adding rising median-error guards); add `paired_spread_figure` (`2 × 2`, `7.5 × 5.4`, top row all 72 runs log-log, bottom row zoomed linear `6.1` and `8.0`) and `paired_spread_sentence` (guarding overall positive correlations, both far ranges' negative correlations, and unique 6.1 min/max extrema). |
| `src/clocks/_uncertainty_diagnostic.py` *(new)* | `COVERAGE_LEVEL = 0.95`, `DiagnosticCaseOutcome`, `DiagnosticCaseRecord`, `UncertaintyDiagnostic`, `BandCoverage`, `run_diagnostic_case`, `load_uncertainty_diagnostic`, `read_uncertainty_diagnostic`, `load_diagnostic_reproduction`, `compare_diagnostic_reproduction`, `band_coverage`, `coverage_figure` (lazy matplotlib import), `coverage_summary_sentence`, `coverage_mass_split_sentence`, `uncertainty_verdict_sentence`. |
| `scripts/run_echolocation_uncertainty_diagnostic.py` *(new)* | CLI with `record --revision <SHA>` (clean-tree and HEAD checks both before workers start and immediately before no-replace publication; refuses publish unless `max_mean_diff_vs_release == 0.0`) and `reproduce --output <path> [--cases ...]` (defaults to the full-prefixed `DIAGNOSTIC_CASE_IDS`). |
| `src/clocks/_blob_figures.py` | Add `PointImpostor`, `fit_point_impostor` (analytic Jacobian, `xtol=ftol=gtol=1e-14`, `||J^T r||_inf < 1e-6`, `optimality < 1e-5`, strict weak-field check), `point_comparison_figure`, `point_impostor_sentence`, `point_repeated_readings_sentence`. |
| `assets/echolocation_population_uncertainty.json` *(new)* | Committed 384-case post-release uncertainty diagnostic (`indent=2`, ~443 KB), recorded once by the runner after independent 384-case verification against `rerun_population.json`. |

*(Unchanged: `src/clocks/__init__.py`, `src/clocks/viz.py`,
`src/clocks/_population_study.py`, `scripts/run_echolocation_population.py`,
`assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`,
`assets/echolocation_range_study.json`, `assets/replays/demo_density.npz`,
`site/reproduce/architecture.qmd`, `README.md`.)*

### Site pages and workflows

| File | Change |
|---|---|
| `site/story/gravitational-echolocation.qmd` | Load `diagnostic` in setup cell; update `reach_figure` caption/alt, `distance_sentence`, and add `saturation_sentence(population)` + general mechanism note; update signal cell labels/caption/alt (`M = 0.080`, one contrast's noise s.d. `0.001`, 26 contrasts); rewrite "Does it know when it's lost?" with upgraded `range_study_figure` + `range_spread_sentence`, new `2 × 2` `paired_spread_figure` + `paired_spread_sentence`, new `coverage_figure` + `coverage_summary_sentence` + `coverage_mass_split_sentence` + qualified general explanation + link to `#sec-population-uncertainty`, and updated mass-check prose; add `uncertainty_verdict_sentence(study, diagnostic)` beside `reach_verdict_sentence(population)` in Verdict. |
| `site/story/point-or-blob.qmd` | Restrict opening paragraph's "such profiles" clause to what the density filter searches (keeping `"Is it even a point?"`); note `0.02` total mass in the spreading plot caption; compute `point_impostor = fit_point_impostor(replay)` once in setup cell; add subsection "Could a point mass pass for this blob?" with `point_comparison_figure`, `point_impostor_sentence`, `point_repeated_readings_sentence`, and fixed geometry/scope note. |
| `site/reproduce/reproducibility.qmd` | Update `site.yml` deploy bullet, `**Replay data.**` paragraph, and `**Echolocation range study.**` (adding paired figure note and Spearman correlations); add `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}`. |
| `.github/workflows/site-check.yml` | Add `"assets/echolocation_population_uncertainty.json"` to `on.pull_request.paths`. |

### Site checks and test suite (including Minor #10 explicit contracts)

| File | Change |
|---|---|
| `scripts/check_site_figures.py` | Update `EXPECTED_FIGURES` (Page 5: add `Fig("plot", 420)`; Page 8: add `Fig("plot", 540)` for `paired_spread_figure` and `Fig("plot", 420)` for `coverage_figure`); update `EXPECTED_ALT` for changed and new plots; update `EXPECTED_PROSE` patterns (`_DISTANCE`, new `_SATURATION`, `_RANGE_SPREAD` replacing `_LOST`, `_PAIRED_SPREAD`, `_COVERAGE_SUMMARY`, `_COVERAGE_MASS_SPLIT`, `_POPULATION_MASS`, `_REACH_VERDICT`, `_UNCERTAINTY_VERDICT`, `_POINT_IMPOSTOR`, `_POINT_REPEATED`); update `EXPECTED_CLAIMS` (`_DEPLOY_ITEM`, `_REPLAY_FIGURES`, `Claim("point-comparison", "sec-figures", "p", 2, inside=1)`, and **required** `Claim(_POPULATION_UNCERTAINTY_DISCLOSURE, "sec-population-uncertainty", "p")` + `Claim("post-release diagnostic", "sec-population-uncertainty", "p")`). |
| `scripts/check_site_links.py` | Add `CONTRACT` row `("content", "story/gravitational-echolocation.html", "reproduce/reproducibility.html", "sec-population-uncertainty")`; add `"sets each run's errors " + "against the spread"` and `"noise of one " + "observation"` to `FORBIDDEN_CURRENT_CLAIMS` constructed in pieces because `_current_prose_files()` scans `scripts/*.py` including itself (`Minor #10`). |
| `tests/test_uncertainty_diagnostic.py` *(new)* | Unit tests killing named mutants: small weighted-particle fixture with analytically known quantiles distinguishing weighted vs unweighted, radial vs coordinate, and testing both hits and misses (including a 3 s.d.-pass / 95%-miss case); strict JSON/type/bound validation; flipped `radial_95_covered`/`marginal_95_covered`/`covered_3sigma` flags rejected; non-zero `max_mean_diff_vs_release` rejected for `status == "diagnostic"` and mismatched value rejected for both statuses; lazy `matplotlib` import check in fresh interpreter; pinned per-band radial/mass 95% counts and mass-split totals on committed file; `coverage_figure` artists/scales/palette in both themes; strict guard mutation tests for `coverage_summary_sentence` (e.g. 63/64 in Band 5 must raise!), `coverage_mass_split_sentence`, and `uncertainty_verdict_sentence`; `@pytest.mark.slow` test running `run_diagnostic_case` on a non-release truth. |
| `tests/test_run_echolocation_uncertainty_diagnostic.py` *(new)* | CLI precondition tests (dirty tree before start AND dirty tree / moved HEAD before publication, wrong HEAD, missing release, existing target, `--output` inside `assets/`, unknown/duplicate `--cases`), non-zero `max_mean_diff_vs_release` refusal, no-replace publication, reproduction comparison output. |
| `tests/test_reach_figure.py` | Update `test_case_errors_by_hand` for signed distance error; test log top y-axis (including `<= 0` error guard) and signed bottom panel + dashed zero line + lower limit below min negative error (verifying zero of the 33 release errors below `-2.42%` are clipped); update `distance_sentence`, `saturation_sentence` + guard tests (each clause mutated independently, including Band 4/5 overestimation and constant-distance benchmark drop), `population_mass_sentence` (nominal midpoint `0.0775` and guard tests), and `reach_verdict_sentence` (Wilson interval from `BandErrors` and both straddling/non-straddling branches); pin all 6 bands' direction and signed-distance IQRs independently (closing Minor #12). |
| `tests/test_echo_study.py` | Update `range_study_figure` tests for log x-axis and `(model units)` y-labels; add even-sized asymmetric fixture for all four `summarize` medians and direct check of `median-spread` + `pos_std == hypot(*std[:3])` on committed study (closing Minor #10); replace `lost_sentence` tests with `range_spread_sentence` tests (preserving rounded `1.4` refused / `1.6` accepted behavior and testing rising median-error guard); add tests for `paired_spread_figure` (`2 × 2` panels, log-log top row, zoomed linear bottom row, diagonal line, zoom box, 3 range groups, palette compliance in both themes) and `paired_spread_sentence` (swapping seeds 408 and 409 at 6.1 must fail the extrema guard; sign guards for overall and both far ranges `6.1` and `8.0`). |
| `tests/test_blob_figures.py` | Add unit tests for `fit_point_impostor`: analytic Jacobian verified against central finite differences; independent residual check against `clock_rates`; stationarity (`||J^T r||_inf < 1e-6`) and optimality checks; `+0.5` shifted-clock synthetic replay (`x ≈ 1.83, M ≈ 0.0506, gap ≈ 0.93`) killing hardcoded constants; `+1.5` shifted-clock fixture raising `PhysicsDomainError` (matched); out-of-box solution guard; `point_comparison_figure` (both bands, 5 clocks × 2 offset stems, truth centre mark, palette in both themes); `point_impostor_sentence` (exact copy on archive + branch when point isn't closer at every clock); `point_repeated_readings_sentence` (scales with `sqrt(n_observations)` when `n_observations` changes). |
| `tests/test_generated_assets.py` | Add `POPULATION_RELEASE_HASH` and `POPULATION_UNCERTAINTY_HASH` pins + tests; update `DEPLOY_SOURCE_COUNTS`, `_deploy_item`, `REPLAY_DATA_ENDING`, and `test_the_range_caption_counts_the_studys_runs_and_ranges`. |
| `tests/test_site_figure_style.py` | Register `clocks._uncertainty_diagnostic` and `clocks._echo_study` in `PRIVATE_FIGURE_MODULES` and `src/clocks/_uncertainty_diagnostic.py` in `LIBRARY_DRAWING_MODULES`; register `paired_spread_figure` (`540`), `coverage_figure` (`420`), and `point_comparison_figure` (`420`) in `PRIVATE_FIGURE_HEIGHTS` and `PRIVATE_FIGURE_INPUTS`; update `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `PAGE_SENTENCES`, `test_page_8_patterns_fit_the_sentences` (indexed tuple), and `test_lost_pattern_refuses_a_fractional_fold` → `test_range_spread_pattern_refuses_a_fractional_fold` (`Minor #10`); add `PROSE_NUMBERS` rows for every new digit literal in captions/alts/body (`0.080`, `26`, `0.001`, and `95%` on page 8; `0.02` in page 5's spreading plot caption — keeping `paired_spread_figure` and `point_comparison_figure` captions in plain words so range values and `60` stay generated by the plot legends and sentence functions) and split `test_page_8_bound_numbers_are_body_prose` so body rows check `_body_paragraphs(_PAGE_8)` while caption/alt rows check their plot cell's `_option_entries(...)` (`Minor #10`); update `_population_subsection` boundary (`### Echolocation population uncertainty diagnostic`) and page-8 section tests (`test_page_8_figure_words_are_the_data`, `test_page_8_mass_check_is_qualified`, `test_page_8_range_study_paragraph_is_the_studys`, `test_page_8_verdict_is_a_sample_result`). |
| `tests/test_site_check_workflow.py` | Add `"assets/echolocation_population_uncertainty.json"` to `test_site_check_runs_when_the_figure_data_change`. |
| `tests/test_check_site_figures.py`, `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py`, `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html` | Update Page 8 sentence fixture (`_LOST` → `_RANGE_SPREAD`), update `reproducibility-render.html` from a clean Quarto 1.11.9 render, and add claim tests for `#sec-population-uncertainty` and `point-comparison`. |

## Approaches considered

### 1. Sourcing the population 95% coverage numbers

- **Approach A (chosen): Separate committed post-release diagnostic asset
  (`assets/echolocation_population_uncertainty.json`)** generated once from the
  frozen manifest by a dedicated runner, cross-checked for exact zero mean
  difference against the frozen release and independently verified across all
  384 cases against `rerun_population.json` before pinning, with a `reproduce`
  command and required Reproducibility disclosure.
  - Keeps all four frozen population-study files strictly untouched, keeps CI
    site-build overhead small, and makes all 384 coverage flags and interval
    bounds inspectable and content-pinned.
- **Approach B (rejected): Compute coverage at site build time (full 384 cases
  or a 48-case subset).**
  - All 384 cases would add 5–20 minutes to every CI site render (threatening
    the 15-minute job timeout) and expose published numbers to unmeasured
    cross-platform BLAS drift. A 48-case subset is too noisy (in the original
    review it gave 79% against the full 384's 88.8%).
- **Approach C (rejected): Run a new `study_version: 2` population study
  replacing v1.**
  - Disproportionate protocol overhead for adding uncertainty diagnostics of
    the same frozen manifest, and would force superseding the already-published
    v1 figures and provenance record.

### 2. Showing paired error-vs-spread and coverage on page 8

- **Approach A (chosen): Three focused figures in "Does it know when it's
  lost?"** — upgraded `range_study_figure` (across-range medians and pass
  limits), new `2 × 2` `paired_spread_figure` (all 72 runs log-log above,
  zoomed linear `6.1` and `8.0` below so the within-range inversion is legible),
  and new `coverage_figure` (population 95% radial and mass coverage by band
  against the 95% line).
  - Each plot answers one question from one dataset; preserves the public
    `clocks.viz.range_study_figure` contract; gives 123–225 px horizontal width
    to the far-range clusters instead of squeezing them into 30–37 px.
- **Approach B (rejected as default; retained as Open Question 2 alternative):
  Move `range_study_figure` off page 8 and show only `paired_spread_figure` and
  `coverage_figure`.**
  - Shortens page 8 by one figure (and `paired_spread_figure`'s top row still
    shows all 72 runs climbing with spread), at the cost of removing the
    range-indexed pass-count and tolerance view from page 8.
- **Approach C (rejected): Plot `error / spread` ratio against range inside
  `range_study_figure`, or keep a single `1 × 2` log-log `paired_spread_figure`.**
  - `error / spread` hides whether the claimed spread actually *shrank* as
    error grew; an unzoomed `1 × 2` log-log scatter compresses the 12 runs at
    `8.0` into ~30 horizontal pixels.

### 3. Adding the point-mass comparison on page 5

- **Approach A (chosen): Dedicated subsection and residual plot
  (`point_comparison_figure`) solved at build time (~0.83 ms measured) via
  analytic-Jacobian least squares (`fit_point_impostor(replay)`), keeping
  `twin_profiles_figure` intact.**
  - Avoids the measured 0.9–2.1 px collision between twin and point mass on
    `twin_profiles_figure`'s absolute-rate panel and avoids plotting a Dirac
    delta on a continuous mass-density axis; displays both the `±1`
    single-reading and `±1/√60` 60-reading bands clearly.
- **Approach B (rejected): Overlay a third marker and vertical stem directly on
  `twin_profiles_figure`.**
  - Unreadable marker overlap at 750×540 and mixes a point mass onto a
    continuous line-density axis.
- **Approach C (rejected): Add an SMC Bayes-factor comparison of point mass vs
  Gaussian blob on page 5.**
  - Out of scope, introduces model comparison two pages before page 7 develops
    evidence, and would require either slow build-time SMC runs or a new
    committed study archive.

## Risks and build-time budget

### Build-time budget (Quarto 1.11.9 CI render)

Current CI site render (`site-check.yml`, 15-minute timeout) takes ~5 minutes,
dominated by clip rendering. Only `fit_point_impostor` has been benchmarked so
far; the remaining entries are plausible budgets to be confirmed during
implementation (Minor #12).

| Addition | Computation at build time | Measured / budgeted cost |
|---|---|---|
| Page 5 `fit_point_impostor(replay)` | 2-parameter analytic-Jacobian `least_squares` on 5 clocks | `0.83 ms` (**measured**, 100-run avg) |
| Page 5 `point_comparison_figure` (light + dark) | 2 Matplotlib renders (750×420) | ~0.25 s *(budget)* |
| Page 8 `reach_figure` + `range_study_figure` + signal updates | Same data, axis/label changes only | ~0 s delta *(budget)* |
| Page 8 `paired_spread_figure` (light + dark) + sentence | Reads already-loaded 72-run JSON, 2 renders (750×540) | ~0.35 s *(budget)* |
| Page 8 `read_uncertainty_diagnostic` + `coverage_figure` (light + dark) + sentences | Parses + validates ~443 KB JSON (384 cases), 2 renders (750×420) | ~0.35 s *(budget)* |
| **Total added CI site-build time** | **Zero SMC runs at build time** | **< 2.0 s** *(budget)* |

Offline one-time developer budget before committing the diagnostic asset: ~4–5
minutes for `record` (5 workers) and ~6–8 seconds for the `reproduce` runs.

### Technical and maintenance risks

1. **Cross-platform BLAS drift during `record`.** If `record` were run on a
   different architecture or BLAS build than the original macOS arm64 release,
   particle resampling paths could diverge and fail the
   `max_mean_diff_vs_release == 0.0` gate (cross-platform drift is unmeasured).
   *Mitigation:* record on the same macOS arm64 environment with single-threaded
   BLAS variables (`OMP_NUM_THREADS=1`, etc.), matching the verifier's rerun
   which achieved `0.0` difference across all 384 cases; CI validates the
   committed JSON without rerunning inference.
2. **Cross-platform solver tolerance in `fit_point_impostor`.** Minor BLAS or
   libm differences on Linux CI could shift `result.optimality` slightly.
   *Mitigation:* use the exact analytic Jacobian (verified to `1.4e-14`) with a
   2+ order-of-magnitude guard margin (`||J^T r||_inf < 1e-6`, `optimality <
   1e-5` vs measured `2.25e-9` / `1.46e-8`), verified on both macOS and Linux
   by `ci.yml`.
3. **Stale rendered-claim fixtures (`tests/data/reproducibility-render.html` and
   `tests/test_check_site_claims.py` / `test_check_site_copies.py`).** Editing
   `reproducibility.qmd`'s deploy bullet, `**Replay data.**`, or adding
   `#sec-population-uncertainty` will fail claim tests unless the HTML fixture
   and `EXPECTED_CLAIMS` are updated in lockstep, and adding `"twin"` anywhere
   else breaks `Claim("twin", ..., 4, inside=3)`. *Mitigation:* regenerate
   `reproducibility-render.html` from a clean Quarto 1.11.9 render and run the
   full test suite plus all three site-check scripts before merge.
4. **Stale source pins in `tests/test_site_figure_style.py` and
   `tests/test_generated_assets.py`.** Both files pin exact cell ASTs, inline
   expressions, `PROSE_NUMBERS` (including body-vs-caption placement on page 8),
   caption substrings, `DEPLOY_SOURCE_COUNTS`, and `PROVENANCE_VOCABULARY`.
   *Mitigation:* every pin is enumerated in the table above so the
   implementation plan updates each explicitly rather than loosening guards.
5. **Visual legibility in light and dark themes.** Even with the upgraded
   `2 × 2` `paired_spread_figure` (123–225 px horizontal spans in the zoomed
   far-range panels) and `point_comparison_figure`'s nested bands + offset
   stems, label placement must be verified visually. *Mitigation:* inspect both
   light and dark rendered PNGs at full and mobile widths before finalizing, and
   run `off_palette` and artist-visibility checks in unit tests.
6. **Log y-axis on `reach_figure`'s direction panel with synthetic zero-angle
   tests.** Existing tests in `tests/test_reach_figure.py` may pass synthetic
   studies where `mean[:3]` equals `truth_position` (angle `0.0`).
   *Mitigation:* audit existing figure-drawing fixtures so they use strictly
   positive angles, while `reach_figure` fails loudly with a clear `ValueError`
   if any plotted angle is `<= 0`.

## Open question for the owner

*(Open questions 1, 3, and 4 from draft 1 were resolved in the design above
following review: replace the 3 s.d. check on page 8 and keep the historical
12/12 record on Reproducibility; keep a single `M = 0.080` signal curve with
clear mass and 1-of-26 noise labels; show both the `±1` and `±1/√60` bands on
page 5's point comparison.)*

1. **Three plots in Page 8's "Does it know when it's lost?" (`range_study_figure`
   + `paired_spread_figure` + `coverage_figure`), or two?**
   - *Recommendation:* keep all three plots (five plots plus one clip on page 8
     total), conditional on visual confirmation of the `2 × 2` paired plot in
     light and dark themes. Each plot answers a distinct question:
     `range_study_figure` shows the across-range 67-fold rise alongside pass
     counts and limits, `paired_spread_figure` exposes the within-range
     inversion with zoomed linear far-range panels, and `coverage_figure` shows
     384-case population 95% coverage.
   - *Alternative:* move `range_study_figure` off page 8 (keeping it in
     `clocks.viz` / `scan_echolocation_range.py`) and show only
     `paired_spread_figure` and `coverage_figure` on page 8, stating the
     67-fold across-range rise in prose (`paired_spread_figure`'s top row still
     shows all 72 runs climbing with spread).

## Revision history

All twelve findings from `design-review-r1.md` (Important 1–7, Minor 8–12) and
the four open questions were independently checked against the repository code,
committed assets, and full rerun before revising:

- **Important 1 (fixed prose asserting run-dependent results):** Verified
  against `prompt-B1.md`. Resolved by moving every run-dependent quantitative
  and qualitative claim out of fixed prose into strictly guarded sentence
  functions (`saturation_sentence`, `paired_spread_sentence`,
  `coverage_summary_sentence` with exact `64/64` guard on Band 5, and new
  `uncertainty_verdict_sentence` in Verdict). Fixed prose now states only
  definitions and general conditional mechanisms.
- **Important 2 (matching means ≠ identical clouds; CI bounds check; unmeasured
  drift):** Verified against `_population_study.py` and `reproducibility.qmd`.
  Resolved by stating accurately that zero mean difference is a consistency
  check on the recording machine (not proof of identical clouds), specifying
  what CI actually verifies (pins, means against release, internal consistency
  of bounds/flags/summaries), and aligning the Reproducibility disclosure with
  the existing statement that cross-platform drift is unmeasured.
- **Important 3 (paired-spread extrema and `range_spread_sentence` guards):**
  Verified against `assets/echolocation_range_study.json` (confirmed `8.0`
  seeds 408/409 counterexample and `6.1` unique extrema). Resolved by requiring
  `paired_spread_sentence` to guard overall positive correlations, both far
  ranges' (`6.1` and `8.0`) negative correlations, and the exact unique min/max
  extrema at `6.1`; describing the broader pattern as a tendency; and adding
  rising median-error guards to `range_spread_sentence`.
- **Important 4 (cube geometry and saturation mechanism):** Verified against
  `_scenarios.py`, `echolocation_population_study.json`, and `rerun_range.json`
  (confirmed Band 5 median cube-boundary distance `10.85` circumradii, median
  max-coordinate `81.8%` of `16`, and `6.1` max coordinate `11.34`, and further
  verified that the `0.15` mass cap engages before the cube boundary at `6.1`
  and in `36/64` Band 4 / `16/64` Band 5 cases). Resolved by dropping
  spherical-wall wording, accurately describing the cube and mass-cap prior
  mechanism, and demonstrating the Band 5 error drop via the computed
  constant-distance benchmark (`8.95` circumradii -> `+57%` in Band 4 vs `+26%`
  in Band 5) inside `saturation_sentence`.
- **Important 5 (statistical qualifications and interval distinction):**
  Verified `375/384` (`9` failures) on the 3 s.d. check in `rerun_population.json`.
  Resolved by replacing `"cannot fail"` with accurate forgiving-check language,
  qualifying Bayesian 95% coverage to exact posteriors averaged over the
  matching prior-predictive distribution, qualifying two-thirds / nine-tenths
  as a 1-D / 3-D isotropic Gaussian reference, and explicitly distinguishing
  each case's 95% posterior interval from each band's 95% Wilson sampling bar.
- **Important 6 (point-fit solver contract and shifted-clock fixture):**
  Verified in Python that 2-point finite differences yield optimality `2.77e-6`
  (failing our draft `1e-10` guard) and that a `+1.5` clock shift violates
  weak-field validity at the start (`|2Φ| = 0.100265`) and lands on a symmetry
  saddle point if mass is clamped. Resolved by naming it "a fitted point mass"
  (`fit_point_impostor`), specifying the exact analytic Jacobian (verified to
  `1.4e-14`), demonstrated guard thresholds (`||J^T r||_inf < 1e-6`,
  `optimality < 1e-5` vs measured `2.25e-9` / `1.46e-8` in `0.83 ms`), CI
  cross-platform validation, a valid `+0.5` shifted-clock fixture (`x ≈ 1.83,
  M ≈ 0.0506, gap ≈ 0.93`), and a `+1.5` loud-failure test.
- **Important 7 (recording-to-pinning verification gap and inconsistencies):**
  Verified that all six default `DIAGNOSTIC_CASE_IDS` cover distance and mass
  in `rerun_population.json`. Resolved by requiring (a) a small analytical
  weighted-particle unit test distinguishing weighted/unweighted,
  radial/coordinate, and hits/misses, (b) an independent 384-case diff of
  bounds and flags against `rerun_population.json` before the first pin,
  (c) consistent `max_mean_diff_vs_release == 0.0` across `record`, loader
  (`status == "diagnostic"`), and CI pin, (d) an explicit operator/reviewer
  evaluation and blocking gate on `reproduce` including miss-case spot checks
  (`s00-c027`, `s03-c005`), (e) rechecking clean tree and `HEAD` immediately
  before publication, and (f) making `#sec-population-uncertainty` a required
  rendered claim in `EXPECTED_CLAIMS`.
- **Minor 8 (60-reading band counts and stem offset explanation):** Verified
  `1/sqrt(60) = 0.12910`: 4 of 5 point residuals (`x = -6` is `0.0943`) and all
  5 twin residuals (`x = -6` is `0.1536`) exceed it. Resolved by stating both
  counts separately and explaining that horizontal stem offsets separate
  markers visually rather than shifting clock locations.
- **Minor 9 (page 5 opening, `0.02` vs `0.0501`, geometry caveat, issue
  disposition):** Verified against `point-or-blob.qmd` and `check_site_story.py`.
  Resolved by scoping the opening sentence to what the density filter searches
  (preserving `"Is it even a point?"`), noting `0.02` in the spreading plot
  caption, adding a short clock-geometry/mass context note, and adding an
  explicit disposition table for `track-d-verified.md` issues #14–#19.
- **Minor 10 (six existing implementation contracts):** Verified every line
  reference in `_reach_figure.py` (confirmed 33 negative errors below
  `-0.02 * peak`), `test_site_figure_style.py`, `check_site_links.py`, and
  `_echo_study.py` / `test_echo_study.py`. Resolved by specifying all six
  contracts explicitly (signed helper + negative-safe lower limit; Wilson
  fields on `BandErrors`; split body vs caption/alt `PROSE_NUMBERS` checks;
  indexed pattern table and `_LOST` → `_RANGE_SPREAD` test update; concatenated
  pieces in `FORBIDDEN_CURRENT_CLAIMS`; rounded fold guard and `pos_std`-only
  fixture compatibility).
- **Minor 11 (general-reader prose density, jargon, and paired-plot
  legibility):** Verified Agg pixel geometry (`1 × 2` gave only `30 px` at
  `8.0` and `37 px` at `6.1`). Resolved by replacing the 24-number band list
  with a concise `coverage_summary_sentence` (letting `coverage_figure` carry
  all six bands), splitting `population_mass_sentence` into three short
  sentences, removing/explaining technical jargon (moving Spearman coefficients
  to Reproducibility), and upgrading `paired_spread_figure` to a `2 × 2`
  (`7.5 × 5.4`) layout giving `123–225 px` horizontal span in the zoomed linear
  far-range panels.
- **Minor 12 (smaller numeric and workflow corrections):** Verified all six
  items in Python (`0.077702°` min direction error; `0.079925` max sampled mass
  vs `0.080` bound; `0.04` log-uniform distribution median vs `0.04127` sample
  median vs `0.05` arithmetic midpoint; `321 KB` compact / `443 KB` `indent=2`
  projected JSON size; full `echolocation-population-v1-release-` case ID
  prefix; build-time table distinguishing measured `0.83 ms` point fit from
  unbenchmarked budgets). All six corrected directly.
- **Open questions 1–4:** Resolved questions 1, 3, and 4 directly in the design
  following the aligned recommendations, leaving only question 2 (three plots
  vs two on page 8) open for owner sign-off.
