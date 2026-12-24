# Honesty on uncertainty and impostors (Pages 5 and 8) — design

Status: approved (revision 4 with round-4 minor fixes).
Baseline: `main` `0c9cc79`. Every value marked "measured" was reproduced from
committed assets, the verifier's 384-case / 72-run rerun, and the package at
`0c9cc79`.

## Intent

Nothing printed on page 5 (`site/story/point-or-blob.qmd`) or page 8
(`site/story/gravitational-echolocation.qmd`) is false; the issue is what
readers infer from what each page omits.

- **Page 8 ("Gravitational Echolocation")** has one connected uncertainty
  story: (1) unsigned distance error drops from 44% in Band 4 to 28% in Band 5,
  which looks like better sensing even though far-band estimates mostly
  overshoot near a radius set by the prior; (2) "Does it know when it's lost?"
  claims to pair each run's error with its spread while plotting unpaired
  per-range medians, hiding that inside the two farthest ranges larger errors
  tend to come with smaller spreads; (3) its only coverage check (12/12 within
  3 s.d.) is so forgiving that even an unconditioned uniform prior passes it
  everywhere (its 3 s.d. half-widths exceed the prior's own half-widths), while
  actual 95% population coverage dips to 77–83% in Bands 2–4.
- **Page 5 ("Point or Blob?")** asks "Is it even a point?" yet tests the blob
  only against a narrower Gaussian twin, never an actual point mass — which
  fits the five clocks closer than the twin at every clock.

This design tells both truths in short, plain sentences and legible figures,
keeps every run-dependent claim inside a strictly guarded function, leaves the
frozen preregistered population release untouched, and targets a CI site-build
budget of under 2 s.

## Measured facts (baseline `0c9cc79`)

Verified against `assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`,
`assets/echolocation_range_study.json`, `assets/replays/demo_density.npz`, and
the verifier's rerun (max posterior-mean coordinate difference vs release:
`0.0`).

### Page 8: population study and 384-case uncertainty diagnostic

`ECHO_R_HEAD = sqrt(3) ≈ 1.7321`; search cube `[-16, 16]^3` (boundary `9.24`
circumradii on-axis to `16.0` at corners; Band 5 median true-direction boundary
`10.85`, median max-coordinate `81.8%` of `16.0`); prior mass `[0.005, 0.15]`
(midpoint `0.0775`); population mass log-uniform `[0.02, 0.08]` (distribution
median `0.04`, sample median `0.04127`, arithmetic midpoint `0.05`, max
`0.079925`). Unconditioned uniform prior 3 s.d. half-widths are `27.71` per
coordinate and `0.1256` for mass, exceeding the prior's half-widths (`16` and
`0.0725`), not its full widths (`32` and `0.145`).

|Band (circ.)|Pass (Wilson 95%)|Signed dist. err (IQR)|Over|Med est. `r`|Est–true `r` (P / S)|Dist. 95% (Wilson)|Mass 95% (Wilson)|3 s.d.|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|0 (2.00–2.52)|64/64 (94–100%)|+1% (−1 to +3%)|34/64|2.21|+0.917 / +0.911|61/64 (95%, 87–98%)|61/64 (95%, 87–98%)|63/64|
|1 (2.52–3.17)|58/64 (81–96%)|+2% (−2 to +6%)|43/64|2.83|+0.707 / +0.780|61/64 (95%, 87–98%)|60/64 (94%, 85–98%)|64/64|
|2 (3.17–4.00)|33/64 (40–63%)|+16% (+3 to +50%)|54/64|4.19|+0.494 / +0.538|52/64 (81%, 70–89%)|49/64 (77%, 65–85%)|60/64|
|3 (4.00–5.04)|17/64 (17–38%)|+23% (+11 to +64%)|58/64|5.89|+0.113 / +0.175|53/64 (83%, 72–90%)|53/64 (83%, 72–90%)|62/64|
|4 (5.04–6.35)|2/64 (1–11%)|+44% (+27 to +64%)|63/64|8.12|+0.335 / +0.293|50/64 (78%, 67–86%)|50/64 (78%, 67–86%)|62/64|
|5 (6.35–8.00)|0/64 (0–6%)|+28% (+16 to +39%)|63/64|8.95|+0.289 / +0.249|64/64 (100%, 94–100%)|64/64 (100%, 94–100%)|64/64|
|**All 384**|**174/384 (45.3%)**|—|**315/384**|—|—|**341/384 (88.8%)**|**337/384 (87.8%)**|**375/384**|

- **Bands 4–5:** median true `r` `5.6861` / `7.1218`; median est `r` `8.1203` /
  `8.9481`; distance and mass overestimated in the same 126/128 cases. Cube
  boundary precedes the `0.15` mass cap along the true direction in 28/64
  (Band 4) and 48/64 (Band 5). Guessing fixed `r = 8.9481` gives median signed
  error `+57.37%` (Band 4) and `+25.65%` (Band 5).
- **Mass-median split (`M = 0.04`):** `M < 0.04` (`n = 182`): radial 95%
  `149/182` (`81.9%`), mass `146/182` (`80.2%`). `M >= 0.04` (`n = 202`):
  radial `192/202` (`95.0%`), mass `191/202` (`94.6%`).
- **Extrema & baselines:** direction error `[0.077702°, 23.17°]`; signed
  distance error `[-19.9%, +120.9%]` (69 negative; 33 below `-2.42%`, clipped
  by the current `-0.02 * peak` limit). Mass pass counts: oracle `0.05`
  `384/384`, prior midpoint `0.0775` `212/384`, filter `278/384` (106 rejected).
- **Diagnostic spot-check cases:** `echolocation-population-v1-release-s00-c027`
  misses radial 95%, all 4 marginals, and 3 s.d.;
  `echolocation-population-v1-release-s03-c005` misses radial 95% and all 4
  marginals while passing 3 s.d. All six default `s0N-c000` cases cover both.
- **Frozen SHA-256 digests:** study
  `3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b`; manifest
  `3ea0247f8dc1fa4e09b59e9d472d0c4ab005f4a4c4ed9ee07bb96bc189ae11e2`.

### Page 8: range study (72 runs, `M = 0.080`, `ECHO_DIRECTION = (2, 3, 6)/7`)

- **Across ranges:** overall Spearman `(pos_err, pos_std) = +0.887`,
  `(mass_err, mass_std) = +0.664`. Across the 6 range medians, `med_pos_std`
  rises `66.524`-fold (`0.0419` to `2.7897`), `med_position_error` `62.55`-fold,
  and `med_mass_std` `16.35`-fold (`0.001841` to `0.030094`), all Spearman
  `+1.0`.
- **Approximate ridge bounds:** cube at `10.7772` circumradii; constant-$M/R^2$
  mass cap (`0.15`) at `8.3528` (for `6.1`) and `10.9545` (for `8.0`). Four of
  twelve `6.1` radial 97.5% quantiles exceed `8.3528` (up to `8.4923`).
- **Within-range Spearman (`n = 12`):**

|Range|`(pos err, pos s.d.)`|`(mass err, mass s.d.)`|`(est. r, pos s.d.)`|Med est. `r`|
|---:|---:|---:|---:|---:|
|2.0|+0.007|+0.154|+0.902|2.00|
|2.6|+0.112|+0.077|+0.902|2.61|
|3.5|+0.413|+0.476|+0.979|3.58|
|4.6|−0.657|−0.154|−0.476|5.04|
|6.1|−0.965|−0.986|−0.993|6.96|
|8.0|−0.545|−0.965|−0.958|8.97|

- **Extrema & zoom overlap:** at `6.1`, seed 405 has unique min `position_error`
  (`0.286`) and unique max `pos_std` (`2.407`); seed 409 has unique max error
  (`2.657`) and unique min `pos_std` (`1.333`). At `8.0`, seed 408 has max error
  (`2.706`, s.d. `2.506`) while seed 409 has min s.d. (`2.371`, error `2.563`).
  Inside the `6.1`–`8.0` bounding boxes (`mass_std ∈ [0.0200, 0.0375]`,
  `mass_error ∈ [0.00116, 0.0449]`; `pos_std ∈ [1.333, 3.823]`,
  `position_error ∈ [0.286, 2.706]`): 9/12 `4.6` runs fall in the mass box,
  0/12 in the position box.
- **Other checks:** 12/72 stored `pos_std` values (`np.linalg.norm`) differ from
  `math.hypot(*std[:3])` by up to `4.44e-16`. At `8.0`, 3 s.d. passes 12/12
  while all 12 mass intervals exceed `0.15` and 8/12 span `[0.02, 0.08]`.
  Centred Gaussian median `|error|/s.d.` is `0.6745` (1-D) and `0.8881` (3-D
  independent equal-variance coordinates using combined `pos_std`).

### Page 5: point-mass comparison on `assets/replays/demo_density.npz`

Truth: Gaussian `mu = 1.5`, `sigma = 2.0`, `A = 0.01` (`M = 0.050133`), clocks
`(-6, -3, 0, 3, 6)`, `track_offset = 1.0`, `noise_std = 0.005`, `n_obs = 60`.

|Candidate|Parameters|Max 1-clock gap|Joint gap (1-obs σ)|60-obs mean units|Archived Δ log-L|
|---|---|---:|---:|---:|---:|
|Gaussian twin (`TWIN_PROFILE`)|`mu=1.495, σ=1.0, A=0.0191` (`M=0.047877`)|0.5221 (`x=6`)|0.8189|6.343|−27.91|
|Equal-mass point at truth|`x=1.5, M=0.050133`|0.5253 (`x=-3,6`)|0.7652|5.928|−25.23|
|**Fitted point mass**|**`x=1.498918, M=0.050992`**|**0.4881 (`x=6`)**|**0.7503**|**5.812**|**−24.18**|

- Signed gaps `(model - truth) / noise_std`: twin `(+0.1536, +0.5170, −0.2411,
  −0.2215, +0.5221)` (5/5 exceed `1/√60 = 0.12910`); fitted point `(+0.0943,
  +0.4870, −0.2012, −0.1954, +0.4881)` (closer at **all 5 clocks**; 4/5 exceed
  `0.12910`, `x = -6` inside).
- Weak-field & shifts: at the 5 clocks max `|2Φ| = 0.0566 <= 0.1`; directly
  above `x = 1.50` gives `|2Φ| = 0.101984 > 0.1` (inadmissible). Shifted `+0.5`
  fixture (`[-5.5..6.5]`): valid start (`|2Φ| = 0.0709`), converges to
  `x = 1.828275`, `M = 0.050604`, joint gap `0.927405`, `||J^T r||_inf =
  1.41e-8`, `optimality = 1.39e-7`. Shifted `+1.5` (`[-4.5..7.5]`): start
  `(1.5, 0.050133)` violates `|2Φ| = 0.100265 > 0.1` (off-centre start gives
  `x = 2.535009`, `M = 0.047643`, joint gap `1.905590`). On
  `twin_profiles_figure` (220 px tall), `|point - twin|` is `0.9–2.1` px.

## Goals, non-goals, and anti-goals

- **Goals:** show page 8's signed far-range error/saturation, paired run-level
  error vs spread, and 384-case 95% coverage; produce, verify, reproduce, pin,
  and disclose `assets/echolocation_population_uncertainty.json`; add page 5's
  fitted point-mass comparison; close selected Minor page-8 items (verdict
  Wilson interval, signal labels, range-figure log x/units, prior mass baseline,
  log direction axis, median tests, release SHA-256 pin).
- **Non-goals:** editing the four frozen population-study files; launching
  `study_version: 2`; re-recording replays or the range study; adding the
  stratified bootstrap; altering `demo_density`'s prior or `ridge_figure`;
  running SMC model comparison on page 5 or SBC; refactoring `EXPECTED_PROSE`
  site-wide; changing public APIs (`clocks/__init__.py`, `clocks.viz.__all__`).
- **Anti-goals:** run-dependent claims in fixed prose; computed prose asserting
  more than its guards check; equating matching posterior means with identical
  clouds; calling `[-16, 16]^3` a spherical wall; claiming 3 s.d. "cannot fail";
  pooled binomial Wilson intervals on stratified cases; predicting fitted-point
  rates at inadmissible clock locations (`|2Φ| > 0.1`); provenance terms
  (`PROVENANCE_VOCABULARY`) on story pages; writing the banned phrase checked by
  `test_only_historical_records_still_say_exactly_once` into current-facing
  `.md`/`.qmd` files.

## Reader-facing changes: Page 8 (`site/story/gravitational-echolocation.qmd`)

All story prose is short and plain; secondary metrics (Spearman/Pearson
coefficients, Gaussian reference ratios) live on Reproducibility.

### Section 1: "How far does the sense reach?"

- **Changed `reach_figure(population, colors)` (`src/clocks/_reach_figure.py`):**
  `7.5 × 5.4` in (540 px), shared log range x-axis (`2.00`–`8.00` circumradii,
  stratum ticks/dividers). Switch `angle_and_distance_error` to **signed**
  relative radial error `(est_r - true_r) / true_r` (updating `CaseErrors` and
  `BandErrors.distance`).
  - *Top (`direction`):* log y-axis, limits `(lo / 1.4, hi * 1.4)`. Guard:
    raise `ValueError` naming `case_id` if any plotted angle is `<= 0`
    (`angle_and_distance_error` keeps returning `0.0` for parallel vectors).
  - *Bottom (`distance`):* linear y-axis, dashed zero line (`colors.threshold`,
    `gid="zero-distance"`), label `"signed distance error (fraction of true)"`,
    negative-safe limits replacing `-0.02 * peak`:
    `lo = min(0.0, values.min())`, `hi = max(0.0, values.max())`,
    `span = (hi - lo) or 1.0`, `ylim(lo - 0.06 * span, hi + 0.08 * span)`.
  - Update caption/alt for log direction axis and signed error with zero line.
- **Sentences (`src/clocks/_reach_figure.py`):** `band_passes_sentence` and
  `direction_sentence` unchanged.
  - *Updated `distance_sentence(population)`* (explicit `+`, `−`, `0%`):
    > Median signed distance error, as a share of the true distance (positive
    > means too far), nearest band first, with the middle half in brackets:
    > +1% (−1 to +3%); +2% (−2 to +6%); +16% (+3 to +50%); +23% (+11 to +64%);
    > +44% (+27 to +64%); +28% (+16 to +39%).
  - *New `saturation_sentence(population)`* (uses `ECHO_R_HEAD`): let `r_far`
    be Band 5's unrounded median estimated radius (`||mean[:3]|| / ECHO_R_HEAD`,
    `8.9481` head circumradii on the release), and compute the constant-distance
    benchmark's median signed relative error `(r_far - true_r) / true_r` in
    Band 4 (`const_err_b4`, `+57.37%`) and Band 5 (`const_err_b5`, `+25.65%`).
    Guards raise `ValueError` unless `over_b4 > n_b4 / 2`, `over_b5 > n_b5 / 2`,
    `0 < med_err_b5 < med_err_b4`, `med_est_b5 > med_est_b4`,
    `med_true_b4 < med_true_b5 < r_far`, `0 < const_err_b5 < const_err_b4`, and
    (as a sanity guard against firing on a tightly tracking Band 5) Band 5
    `|pearson| < 0.5` and `|spearman| < 0.5` (treating zero-variance `est_r_b5`
    as `0.0` and refusing degenerate `true_r_b5` or `NaN`). The prose lets the
    fixed-distance comparison carry the point, while Reproducibility records
    Band 5's exact correlations:
    > A smaller percentage error in the farthest band need not mean better range
    > sensing. In the two farthest bands, the filter placed the mass too far out
    > in 126 of 128 cases. Its median estimates were 8.12 and 8.95 head
    > circumradii. Even a fixed guess of 8.95 head circumradii for every case in
    > both bands would show the same drop: its median error falls from +57% in
    > the second-farthest band to +26% in the farthest. The median true distance
    > in the farthest band is closer to that guess.

    *(Reworded in the final review wave of PR #40 for clarity: the two percentages are the fixed guess's own errors.)*
  - *Fixed conditional note* immediately after:
    > When the range signal fades, a distant heavy mass looks much like a nearby
    > light one. Among solutions with similar signals, a uniform prior over the
    > wide search box and mass range favors distant, heavier worlds, which can
    > pull weak-signal estimates outward toward those bounds.
- **Removed:** unsigned distance panel and unsigned `distance_sentence`.

### Section 2: "What an exterior mass shows the head"

*(Settled: single `M = 0.080` curve.)* Keep the `7.5 × 4.2` in (420 px) semilog
plot; change labels to `f"differential signal (M = {ECHO_M_TRUE:.3f})"` and
`"one contrast’s noise s.d."` (banning `"noise of one observation"` in
`FORBIDDEN_CURRENT_CLAIMS`). Caption/alt state fixed mass `0.080` along the
range study's off-axis direction (avoiding banned `"one fixed direction"`), 26
orthonormal contrasts, and one contrast's noise s.d. `0.001` as a one-reading
scale reference; bind `0.080`, `26`, `0.001` in `PROSE_NUMBERS`.

### Section 3: "Does it know when it's lost?"

*(Settled: replace 3 s.d. check on page 8 with 384-case 95% coverage, keeping
the 12/12 record on Reproducibility. Open Question 1 below asks whether to keep
all three plots or drop `range_study_figure` from page 8; recommended
three-plot layout specified here.)*

**1. Lead-in + upgraded `range_study_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- Keep the sentences pinned by
  `test_page_8_range_study_paragraph_is_the_studys`, replacing the misdescriptive
  final sentence (omitting Gaussian ratios from story prose):
  > The figure compares each range’s median error with its median claimed
  > spread, not each individual run’s error with its own spread.
- `range_study_figure` (`7.5 × 5.4` in, 540 px; signature unchanged): log
  shared x-axis (`ranges` ticks, `NullLocator()` minor ticks), y-labels
  `"position error (model units)"` and `"mass error (model units)"`; update
  caption/alt.
- **New `range_spread_sentence(study)`** (retires `lost_sentence`; guards:
  rounded fold `float(f"{spread_ratio:.0f}") >= 2` so `1.4` fails and `1.6`
  passes; both `med_pos_std` and `med_position_error` strictly higher at
  farthest than closest and positively Spearman-correlated with range):
  > From the closest range to the farthest, the filter’s median claimed position
  > spread grows about 67-fold alongside rising median position error.

**2. New `paired_spread_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- `7.5 × 5.4` in (540 px), **`2 × 2` panels** (position left, mass right):
  - *Top row (all 72 runs, log-log):* `gid="paired-position-all"` (`pos_std` vs
    `position_error`) and `gid="paired-mass-all"` (`mass_std` vs `mass_error`),
    dashed `y = x` (`colors.threshold`, `gid="equality"`, `"error = spread"`),
    and dotted zoom box (`colors.grid`, `linestyle=":"`, `gid="far-zoom-box"`)
    matching the bottom axes.
  - *Bottom row (only the 24 runs at `6.1` and `8.0`, linear):*
    `gid="paired-position-far"` and `gid="paired-mass-far"` (123–225 px far-run
    widths vs 30–37 px unzoomed), with `y = x` where it intersects each box.
  - *Positive zoom bounds (shared by bottom axes and top box):* verify all
    plotted spreads and errors are strictly positive (raising `ValueError`
    otherwise); from the 24 far-range points `[lo, hi]` with `span = hi - lo`,
    set lower bound `max(0.5 * lo, lo - 0.05 * span)` and upper bound
    `hi + 0.05 * span`, keeping every top-panel box edge strictly positive on
    log axes (mass error lower limit `0.000581 > 0`, not `-0.00103`).
  - *Palette & shapes:* nearer `2.0–4.6` (top only): `"o"`, `colors.belief`,
    `alpha=0.45`, `gid="near-runs"`; `ranges[-2]` (`6.1`, both rows): `"s"`,
    `colors.belief_alt`, `alpha=0.9`, `zorder=3`, `gid="far-near-runs"`;
    `ranges[-1]` (`8.0`, both rows): `"D"`, `colors.truth`, `alpha=0.9`,
    `zorder=4`, `gid="farthest-runs"`. Legend upper-left of top-left panel.
  - *Caption/alt:* explicitly tell readers the lower panels repeat only the
    squares and diamonds (the two farthest ranges), omitting nearer-range
    circles that fall inside the box (no hardcoded range digits).
  - *Figure-level pairing test:* extract plotted `(x, y)` coordinates from every
    scatter artist in both rows, assert exact `(spread, error)` pairs per range
    group, and assert that independently sorting the two arrays fails the figure
    test directly. Visually inspect light/dark 750×540 PNGs before finalizing.
- **New `paired_spread_sentence(study)`** (guards: overall positive Spearman
  for both position and mass; negative Spearman for both position and mass
  inside **both** `ranges[-2]` and `ranges[-1]`; at `ranges[-2]`, unique max
  `position_error` is exact unique min `pos_std` and unique min error is exact
  unique max `pos_std`):
  > Pairing each run’s error with its own claimed spread reverses the story
  > inside the two farthest ranges. Overall across all 72 runs, larger errors go
  > with wider spreads, yet inside both far ranges larger errors tend to come
  > with smaller spreads. At 6.1 circumradii, the run with the largest position
  > error (2.66 model units) claimed the smallest spread (1.33), while the run
  > with the smallest error (0.29) claimed the largest spread (2.41).
- *Fixed conditional note:*
  > When a weak-signal estimate presses against the search box or mass limit,
  > those bounds can cut off the outer tail of the filter’s cloud and narrow its
  > claimed spread.

**3. New `coverage_figure(diagnostic, colors)` (`src/clocks/_uncertainty_diagnostic.py`):**

- *Lead-in* (links to `#sec-population-uncertainty`; both `"95%"` occurrences
  bound in `PROSE_NUMBERS` to `COVERAGE_LEVEL = 0.95`):
  > Because the range study tests a single mass and direction, we also check the
  > filter’s uncertainty intervals across the randomized population study
  > ([Reproducibility](../reproduce/reproducibility.qmd#sec-population-uncertainty)).
  > For each case, the final cloud gives a central 95% interval for distance and
  > one for mass. The figure plots the share of cases in each band covering the
  > truth; each vertical bar shows the sampling uncertainty (a 95% Wilson
  > interval) in that band’s share, not the filter’s own error bar.
- *Figure (`7.5 × 4.2` in, 420 px):* log x-axis `2.00`–`8.00` circumradii
  (stratum ticks/dividers, `NullLocator()` minor); y-axis `0.0`–`1.05`
  (`"cases inside 95% interval"`, `0%`–`100%`); dashed `0.95` line
  (`colors.threshold`, `gid="nominal-95"`, `"95% nominal"`). At each band's
  `mid = sqrt(lo * hi)`, offset `mid / 1.04` (distance: `colors.belief`, `"o"`,
  pointwise 95% Wilson bar, `gid="radial-rate-{i}"`/`radial-interval-{i}`) and
  `mid * 1.04` (mass: `colors.belief_alt`, `"D"`, `gid="mass-rate-{i}"`/
  `mass-interval-{i}`), offset noted in caption. Legend `loc="lower left"`.
- **Two short computed sentences:**
  1. `coverage_summary_sentence(diagnostic)` (no pooled Wilson interval;
     guards: equal band sizes `n`; Bands 0–1 all in `[0.90, 1.00]`; Bands 2–4
     all `< 0.90` and `< min(Bands 0–1)`; Band 5 exact `radial_covered == n`
     and `mass_covered == n`):
     > Across all 384 population cases, the 95% interval covered the true
     > distance in 341 cases (89%) and the true mass in 337 (88%). Coverage
     > stayed near 95% in the two closest bands (94% to 95%), dipped to 77% to
     > 83% in the middle three bands, and hit 100% (all 64 cases) in the
     > farthest band.
  2. `coverage_mass_split_sentence(diagnostic, manifest)` (guards: `m_mid =
     sqrt(lo * hi)` from manifest; both groups non-empty;
     `radial_rate_light < radial_rate_heavy`):
     > Splitting at 0.04, the median of the study’s mass distribution, shows
     > where the misses fall: the 95% distance interval covered the true
     > distance in 192 of 202 heavier-mass cases (95%), against 149 of 182
     > lighter-mass cases (82%).
- *Fixed explanation* (observed effect before statistical interpretation; both
  `"95%"` occurrences bound in `PROSE_NUMBERS`):
  > The study draws masses from a narrower, lighter population than the filter’s
  > wide search prior, so weak-signal intervals can lean outward away from
  > lighter truths while covering truths near the outer prior region. Under the
  > assumed model, exact Bayesian 95% intervals cover the truth 95% of the time
  > on average when the truths come from the filter’s own prior. That average
  > need not hold in each distance band or in this study’s different population.
  > A finite particle cloud adds another source of error.

**4. Mass-check paragraph:** `range_mass_sentence(study)` unchanged; shorten
`population_mass_sentence(population, manifest)` (guards: existing midpoint &
position-pass checks plus `prior_passed < filter_passed` using `ECHO_MASS_RANGE`):
> Guessing 0.05 — halfway between the study’s mass bounds of 0.02 and 0.08 —
> passes every case on mass, though the filter is never given those bounds.
> Guessing the middle of the filter’s own prior (0.0775) passes 212 of 384
> cases, against 278 for the filter. Even so, every case that passed on position
> also passed on mass.

**Removed in Section 3:** `"sets each run's errors against the spread..."`
(banned in `FORBIDDEN_CURRENT_CLAIMS`) and `lost_sentence` / 12-of-12 3 s.d.
claim on page 8.

### Section 4: "Verdict"

- Extend `BandErrors` with `wilson_lower`, `wilson_upper` from `stratum_summary`.
- *Updated `reach_verdict_sentence(population)`* (appends `"leaving it open..."`
  iff `wilson_lower <= 0.5 <= wilson_upper`):
  > In this sample, the farthest band where most cases passed was 3.17 to 4.00
  > head circumradii: 33 of 64 passed (52%; 95% Wilson interval 40% to 63%),
  > leaving it open whether the true rate beats half. The largest median
  > direction error was 6.7°.
- *New `uncertainty_verdict_sentence(study, diagnostic)`* (guards:
  `farthest["med_pos_std"] > closest["med_pos_std"]` and `spearman(ranges,
  med_pos_std) > 0`; negative position and mass error-vs-spread Spearman inside
  both `ranges[-2]` and `ranges[-1]`; overall radial and mass 95% coverage
  `< 0.95` and Bands 2–4 `< 0.90`):
  > The uncertainty checks add a caution: median position spread widens with
  > range, yet inside both far ranges larger errors tend to come with smaller
  > spreads. Across the population, the 95% intervals covered 89% of distances
  > and 88% of masses.

### Minor / Suggestion Page-8 dispositions (`track-c-verified.md`)

|#|Decision|Why|
|---|---|---|
|#4 (verdict Wilson interval)|**Include**|Prevents over-reading a 1-case majority (`33/64`, Wilson `40–63%`); computed from extended `BandErrors` at zero build cost.|
|#5 (stratified bootstrap)|**Exclude**|`_population_study.py` is frozen; omission is already disclosed and pinned.|
|#6 (signal `0.080` mass & 1-of-26 noise)|**Include**|Naming `M = 0.080`, 26 contrasts, and `"one contrast’s noise s.d."` removes scale ambiguity without matched-filter jargon.|
|#7 (range log x, units, Gaussian ratios)|**Partial**|Log x and `(model units)` match `reach_figure`; `paired_spread_figure` + saturation prose expose far-range bias; Gaussian `0.67/0.89` ratios move to Reproducibility to keep story prose plain.|
|#8 (prior `0.0775` vs oracle `0.05` baseline)|**Include**|Disclosing the filter lacks population bounds and beats its own prior midpoint (`278/384` vs `212/384`) makes the mass check fair.|
|#9 (`reach_figure` y-axes & pass line)|**Partial**|Log y on direction panel makes Bands 0–1 legible; signed distance stays linear across zero; no 1-D pass line because the 3-D pass sphere couples angle and distance.|
|#10 (`summarize` median tests)|**Include**|An asymmetric even-sized fixture for all four medians plus a committed-data `median-spread` check cheaply kills both surviving mutants.|
|#11 (rendered-page regex & `coda_table`)|**Exclude**|Low risk (no Quarto freeze; sentence functions unit-tested on committed data); site-wide `EXPECTED_PROSE` refactor is out of scope.|
|#12 (release SHA-256 & 11/12 IQRs)|**Include**|Pinning the release SHA-256 leaves the frozen file untouched, and pinning all 6 bands' direction and signed-distance IQRs closes the mutation gap.|
|#14 (shared block-400 seeds)|**Exclude**|`assets/echolocation_range_study.json` is a frozen block-400 record.|

## Reader-facing changes: Page 5 (`site/story/point-or-blob.qmd`)

- **Opening:** change `"The worlds this page compares are such profiles,
  Gaussian line densities of different widths, and the particle filter on top is
  the same one as before. Is it even a point?"` to `"The filter on this page
  searches only such profiles, Gaussian line densities of different widths,
  using the same particle filter as before. Is it even a point?"` (preserves
  `"Is it even a point?"`).
- **Spreading caption:** add `(0.02)` total mass (bound in `PROSE_NUMBERS`).
- `density_figure`, `twin_profiles_figure`, `twin_gap_sentence`, `ridge_figure`,
  `ridge_sentence`, closing hand-off: unchanged.

### New subsection: "Could a point mass pass for this blob?"

Placed after "Two widths, nearly the same rates" and before "## A ridge in the
final cloud". Setup cell calls `point_impostor = fit_point_impostor(replay)`
once for the figure and both sentences.

**1. Solver (`src/clocks/_blob_figures.py`):**

- Frozen dataclass `PointImpostor`: `position` (fitted `x`), `mass` (fitted
  `M`), `truth_position` (`mu` from `replay.arrays["true_params"]`),
  `truth_mass` (`A * sigma * sqrt(2 * pi)` from `replay.arrays["true_params"]`),
  `x_range` (`replay.meta["prior_ranges"][0]`, i.e., `(x_low, x_high)`, so
  `point_comparison_figure(impostor, colors)` takes one input matching
  `PRIVATE_FIGURE_INPUTS`), `clock_x` (`replay.arrays["clock_positions"][:, 0]`),
  `point_gaps` (`(point_rates - truth_rates) / noise_std`), `twin_gaps`
  (`(twin_rates - truth_rates) / noise_std`), `point_joint_gap`
  (`||point_gaps||_2`), `twin_joint_gap` (`||twin_gaps||_2`), and
  `n_observations` (`replay.meta["n_observations"]`).
- `fit_point_impostor(replay)`: reads `clocks = clock_array_of(replay)` and
  recomputes noise-free `(truth_rates, twin_rates) = _profile_rates(replay)` at
  `replay`'s own `clock_positions` (so shifted-clock fixtures recompute
  `truth_rates` via `clock_rates_density_gaussian(true_params, shifted_clocks)`
  rather than reusing unshifted rates, which on `+0.5` would give a wrong
  solution at `x = 1.998918`, joint gap `0.750282`). Minimizes normalized
  residuals `r(x0, M) = (clock_rates(MassConfig([[x0]], [M]), clocks) -
  truth_rates) / noise_std` from `(truth_position, truth_mass)` via
  `scipy.optimize.least_squares(..., jac=jac, bounds=([x_low, 0.0],
  [x_high, np.inf]), xtol=1e-14, ftol=1e-14, gtol=1e-14)` (`0.83 ms`, 6 evals
  measured on the archive).
- **Analytic Jacobian (checked against complex-step differentiation to
  `1.4e-14`):** with $d_i = \sqrt{(c_i - x_0)^2 + h^2}$, $\Phi_i = -M/d_i$,
  $y_i = \sqrt{1 + 2\Phi_i}$:
  $$\frac{\partial r_i}{\partial x_0} = \frac{-M (c_i - x_0)}{\sigma_{\text{obs}}\, d_i^3\, y_i}, \qquad \frac{\partial r_i}{\partial M} = \frac{-1}{\sigma_{\text{obs}}\, d_i\, y_i}.$$
- **Loud guards:** `result.success`; `||J^T r||_inf < 1e-6` and
  `result.optimality < 1e-5` (margins `>400×` on archive's `2.25e-9`/`1.46e-8`,
  `~71×` on `+0.5` fixture's `1.41e-8`/`1.39e-7`); `x_low < x < x_high` and
  `M > 0`; final `clock_rates` passes `|2Φ| <= 0.1`. Implementation acceptance
  requires passing these guards on both macOS arm64 and Linux CI (`ci.yml`,
  `ubuntu-latest`) with the archive, the `+0.5` shifted-clock fixture (with
  recomputed truth rates), and the `+1.5` `PhysicsDomainError` fixture.

**2. `point_comparison_figure(impostor, colors)` (`src/clocks/_blob_figures.py`):**

*(Settled: show both `±1` and `±1/√60` bands.)* `7.5 × 4.2` in (420 px), single
panel: x-axis `"position along the track"` (`x_range`, ticks `clock_x`); y-axis
`"rate minus truth (one-reading noise σ)"`, symmetric `[-lim, +lim]` with
`lim = max(1.15, 1.15 * max(|twin_gaps|, |point_gaps|))`. Elements: dashed zero
line (`colors.truth`, `gid="truth-zero"`), `"v"` truth-centre marker at
`truth_position` (`gid="truth-centre"`, `"blob centre"`), outer band `[-1, +1]`
(`colors.threshold`, `alpha=0.10`, `gid="one-reading-band"`), inner band
`[-1/sqrt(n_obs), +1/sqrt(n_obs)]` (`colors.ordered[0]`, `alpha=0.18`,
`gid="mean-reading-band"`), and offset stems at each clock `c`: twin at
`c - 0.22` (`colors.belief_alt`, dashed, open `"D"`, `gid="twin-stems"`/
`twin-gaps`) and fitted point at `c + 0.22` (`colors.belief`, solid, filled
`"o"`, `gid="point-stems"`/`point-gaps`). Caption/alt disclose the visual offset
without hardcoded counts. Legend `loc="lower left"`.

**3. Computed sentences + fixed note:**

- `point_impostor_sentence(impostor)` (guards: `point_joint_gap < twin_joint_gap`;
  appends `" — closer at every clock"` iff `all(|point_gaps| < |twin_gaps|)`;
  keeps a short computed blob-mass comparison on page 5 alongside the `0.02`
  spreading caption, while max 1-clock gaps move to Reproducibility):
  > An actual point mass comes even closer than the Gaussian twin. Fitted to
  > the blob’s noise-free predicted rates at these 5 clocks, it lands at
  > x = 1.50 with mass 0.0510 (versus the blob’s total mass of 0.0501 at
  > x = 1.5). Its joint gap is 0.75 noise units against 0.82 for the twin —
  > closer at every clock.
- `point_repeated_readings_sentence(impostor)` (guards: `point_joint_gap < 1.0`,
  `twin_joint_gap < 1.0`, `n_observations > 1`):
  > Across all 5 clocks, both gaps are smaller than one reading’s noise scale.
  > Averaging 60 readings reduces that scale by √60, putting the fitted point
  > 5.8 and the twin 6.3 average-reading noise units from the truth.
- *Fixed context note* (no inadmissible overhead prediction):
  > How close a point mass can come depends on clock placement: here the nearest
  > clocks lie to either side of the blob’s centre. Because the density filter
  > searches only Gaussian profiles, comparing a point mass against a blob takes
  > model comparison. Two pages later, we introduce model comparison by asking
  > how many point masses there are.

### Page-5 dispositions (`track-d-verified.md`)

- **Include:** #14 (owner-decided point-mass comparison), #16 (`±1/√60` band &
  60-reading gaps quantify repeated-reading power), #19 (`0.02` spreading
  caption + computed `0.0501` blob mass on page 5 + clock-placement note).
- **Exclude:** #15 (`A <= 0.030` cap unchanged; did not alter the 60-reading
  conclusion and `demo_density.npz` is frozen), #17 (constant-mass overlay on
  `ridge_figure` adds clutter outside the point-vs-blob scope), #18 (story and
  Reproducibility already state that the twin was fixed in advance, with its
  one-off fit recorded in `docs/plans/2026-11-30-story-rewrite-design.md`;
  detailing parameter selection is outside this point-vs-blob scope).

## The new diagnostic asset

### Freeze boundary, files, and case runner

Frozen and untouched (checked by `git diff` and SHA-256 pins):
`assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`,
`scripts/run_echolocation_population.py`, `src/clocks/_population_study.py`.

New files:
- `src/clocks/_uncertainty_diagnostic.py`: `COVERAGE_LEVEL = 0.95`,
  `run_diagnostic_case`, strict loaders/comparators, `band_coverage`,
  `coverage_figure` (lazy `matplotlib` import inside the function so `spawn`
  workers never import Matplotlib), `coverage_summary_sentence`,
  `coverage_mass_split_sentence`, `uncertainty_verdict_sentence`.
- `scripts/run_echolocation_uncertainty_diagnostic.py`: CLI (`record`,
  `reproduce`; `spawn` workers; no-replace publication: temp file -> fsync ->
  `os.link` -> unlink -> dir fsync).
- `assets/echolocation_population_uncertainty.json`: 384-case post-release
  diagnostic (`indent=2`, ~443 KB).

`run_diagnostic_case` validates seeds/truth via `clocks._scenarios`, runs
`_simulate_echolocation_observations` and `build_echolocation_filter`, and
extracts from `pf.estimate()` and `pf.state` (passing `pf.state.weights` to
`_weighted_quantile` as in `_scenarios.py`): `mean`, `std`, `pos_std =
hypot(*std[:3])`, `mass_std = std[3]`, `ess`, `distinct`, weighted 0.025/0.975
quantiles and inclusive coverage flags for particle radius `||p[:3]||` and all
4 marginals, and `covered_3sigma` (`all(|mean - truth| <= 3 * std)`).

### Schema (`assets/echolocation_population_uncertainty.json`, version 1)

Strict JSON rejecting duplicate keys, non-finite constants, extra/missing keys,
and wrong types (`int` never `bool`, finite `float` never `int`/`bool`). No
derived counts or Wilson intervals stored.

- **Top level (exact):** `schema_version` (`1`), `study`
  (`"echolocation_population_uncertainty_diagnostic"`), `study_version` (`1`),
  `status` (`"diagnostic"` or `"reproduction"`), `manifest_semantic_sha256`
  (exact match to `manifest["semantic_sha256"]` for both statuses, matching
  `src/clocks/_population_study.py:402–406` — **not** the raw file SHA-256),
  `release_sha256` (64 lowercase hex, verified during loading to equal
  `sha256(release_bytes).hexdigest()` of the frozen population release for both
  statuses), `generating_revision` (40 lowercase hex), `controls` (exact
  manifest match), `max_mean_diff_vs_release` (recomputed by loader; strictly
  `0.0` for `"diagnostic"`, finite `>= 0.0` for `"reproduction"`), `environment`
  (exact 6-key allowlist `{python, numpy, scipy, os, os_release, machine}`;
  non-empty strings; no paths, hostnames, or usernames), `cases` (384 in
  `case_index` order for `"diagnostic"`, non-empty sorted subset for
  `"reproduction"`).
- **Per case (exact):** `case_id`, `case_index`, `stratum_index`, `range_r`,
  `mass` (exact manifest match); `mean` (4 finite floats, `mean[3] > 0`); `std`
  (4 finite floats `>= 0`); `pos_std` (`>= 0`, `math.isclose` to
  `hypot(*std[:3])` with `rel_tol=1e-12, abs_tol=1e-15`); `mass_std`
  (`== std[3]`); `0 <= radial_95_lower <= radial_95_upper`; `radial_95_covered`
  (exact `lower <= ||truth_pos|| <= upper`); `marginal_95_lower <=
  marginal_95_upper` (4 floats each); `marginal_95_covered` (4 bools, exact);
  `covered_3sigma` (exact); `ess` (`0 < ess <= n_particles + 1e-9`); `distinct`
  (`int`, `1 <= distinct <= n_particles`).

### Recording, verification, reproduction, and pinning order

Matching published posterior means (`max_mean_diff_vs_release == 0.0`) is a
recording-machine consistency check, not proof of identical original clouds,
and `reproduce` requires a clean git tree (`git status --porcelain
--untracked-files=normal` empty) with the diagnostic tracked by git. Every
recording/reproduction command runs on the development Mac with single-threaded
BLAS (`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
VECLIB_MAXIMUM_THREADS=1`):

1. **Generating revision (`<GEN_SHA>`):** PR holds code, runner, and unit tests
   (including an analytical weighted-particle fixture separating weighted vs
   unweighted quantiles, radial vs coordinate quantiles, and hits vs misses
   including a 3 s.d.-pass / 95%-miss case). CI passes on `<GEN_SHA>` and
   review approves recording.
2. **Record (clean `HEAD == <GEN_SHA>`):** run
   `uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py record --revision <GEN_SHA> --workers 5`
   (~4–5 min). Checks clean tree, `HEAD == <GEN_SHA>`, tracked manifest/release,
   and absent target **both before workers start and right before no-replace
   publication**; refuses publish unless `max_mean_diff_vs_release == 0.0` and
   `load_uncertainty_diagnostic` passes. Writes untracked
   `assets/echolocation_population_uncertainty.json` recording
   `generating_revision = <GEN_SHA>`.
3. **Independent 384-case comparison (before committing asset):** compare all
   384 cases against `rerun_population.json`: require exact agreement on all
   `384 × 6` boolean flags, `max_mean_diff == 0.0`, and interval bounds within
   `1e-12` (expected `0.0`; `_weighted_quantile` picks discrete particle values,
   so weight rescaling leaves endpoints unchanged or jumps to another particle,
   and any jump `> 1e-12` fails loudly). Post summary on PR citing `<GEN_SHA>`
   (no commit made yet).
4. **Asset-only commit (`<ASSET_SHA>`):** commit only
   `assets/echolocation_population_uncertainty.json` (the file retains
   `generating_revision = <GEN_SHA>`), establishing a clean tree with the
   diagnostic tracked at `HEAD == <ASSET_SHA>`.
5. **Clean-tree reproductions (clean `HEAD == <ASSET_SHA>`):** run `reproduce`
   twice with `--output` paths **outside the git worktree** (e.g. a system temp
   directory; writing inside the worktree even outside `assets/` leaves an
   untracked file that blocks the second clean-tree check; the CLI also refuses
   any path inside `assets/`). Each run requires a clean tree and tracked
   diagnostic, writes `status: "reproduction"` with
   `generating_revision = <ASSET_SHA>`, reports `HEAD` alongside the
   diagnostic's `<GEN_SHA>`, prints diffs on `mean`, `std`, bounds, flags,
   `ess`, `distinct`, and exits `0`:
   - Default 6 cases (`DIAGNOSTIC_CASE_IDS`, `s00-c000`..`s05-c000`):
     `uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp-dir>/reproduce-default.json"`
   - Targeted miss cases:
     `uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce --output "<tmp-dir>/reproduce-misses.json" --cases echolocation-population-v1-release-s00-c027,echolocation-population-v1-release-s03-c005`
   Post both outputs on the PR.
6. **Reviewer acceptance:** reviewer inspects the Step-3 384-case summary and
   both Step-5 reproduction outputs, blocking pinning/merge if the Step-3
   independent 384-case check fails (`max_mean_diff != 0.0`, any interval
   endpoint diff `> 1e-12`, or any flag disagreement), if the Step-5 default
   6-case run is incomplete, if **either** `s00-c027` or `s03-c005` is missing
   from the targeted run, or if **either same-machine reproduction** reports any
   non-zero numeric diff (`!= 0.0`) or any boolean flag disagreement.
7. **Hash-pin & page-wiring commit (`<PIN_SHA>`):** pin `POPULATION_RELEASE_HASH`
   and `POPULATION_UNCERTAINTY_HASH` in `tests/test_generated_assets.py`, wire
   pages, Reproducibility disclosure, site checks, and regenerated
   `tests/data/reproducibility-render.html`; run final CI and review; merge with
   a merge commit (never squash/rebase) so `<GEN_SHA>`, `<ASSET_SHA>`, and
   `<PIN_SHA>` stay reachable.

Default CI (`pytest`, no inference rerun) verifies both SHA-256 pins,
`manifest_semantic_sha256 == manifest["semantic_sha256"]`,
`release_sha256 == sha256(release_bytes).hexdigest() == POPULATION_RELEASE_HASH`,
`status == "diagnostic"`, all 384 cases/flags/means, and pinned per-band and
mass-split counts.

### Disclosure on `site/reproduce/reproducibility.qmd`

- **CI `site.yml` bullet (`#ci`):** add `paired-spread` and
  `population-coverage` under committed data files, and `point-comparison` on
  Point or Blob? under committed replay archive + library. Update
  `DEPLOY_SOURCE_COUNTS`: `point-or-blob.html` `(1,1,1,1)->(1,1,2,1)`,
  `gravitational-echolocation.html` `(2,0,0,1)->(4,0,0,1)`, totals
  `(4,5,2,8)->(6,5,3,8)`.
- **`**Replay data.**` (`#sec-figures`):** document `point-comparison`
  (`fit_point_impostor` in `src/clocks/_blob_figures.py`, analytic-Jacobian
  least squares, no inference run) plus secondary numbers (`x = 1.4989`,
  `M = 0.05099` vs blob mass `0.05013`; max 1-clock gap `0.488` at `x = 6` vs
  `0.522`). Avoid repeating `"twin"` (`Claim("twin", "sec-figures", "p", 4,
  inside=3)`); add `Claim("point-comparison", "sec-figures", "p", 2, inside=1)`.
- **`**Echolocation range study.**` (`#sec-figures`):** keep existing block-400
  record (including 12/12 3 s.d.); note `paired-spread` uses the same records
  and state exact Spearman correlations (`+0.887`/`+0.664` overall;
  `−0.965`/`−0.986` at `6.1`; `−0.545`/`−0.965` at `8.0`) and centred Gaussian
  median-to-s.d. references (`0.6745` 1-D; `0.8881` 3-D isotropic).
- **New sibling `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}`**
  after `#sec-population-study` (leaving `#sec-population-study` and
  `POPULATION_DEPARTURES` untouched), pinned in `EXPECTED_CLAIMS`:
  - Frozen four-file population release is unchanged and stored no spreads,
    intervals, or clouds; `assets/echolocation_population_uncertainty.json` is a
    separate **post-release diagnostic** from the same 384-case manifest.
  - Zero mean difference on the recording machine is a consistency check, not
    proof of identical original clouds; CI checks SHA-256 pins, mean match,
    bounds, and flags without rerunning inference on Linux, where cross-platform
    drift is **unmeasured**.
  - Records Band 5 estimated-vs-true radius correlations (Pearson `+0.289`,
    Spearman `+0.249`), `reproduce` / `--cases` command, and PR link.

## Modules, site files, and tests checklist

- [ ] `src/clocks/_reach_figure.py` — signed `angle_and_distance_error`,
  `BandErrors.wilson_{lower,upper}`, updated `reach_figure` /
  `distance_sentence` / `population_mass_sentence` / `reach_verdict_sentence`,
  new `saturation_sentence`.
- [ ] `src/clocks/_echo_study.py` — upgraded `range_study_figure`,
  `range_spread_sentence` (retiring `lost_sentence`), new `paired_spread_figure`
  and `paired_spread_sentence`.
- [ ] `src/clocks/_uncertainty_diagnostic.py` *(new)* — runner, strict loaders,
  `band_coverage`, lazy-matplotlib `coverage_figure`, three sentence functions.
- [ ] `scripts/run_echolocation_uncertainty_diagnostic.py` *(new)* — `record`
  and `reproduce` subcommands.
- [ ] `src/clocks/_blob_figures.py` — `PointImpostor`, `fit_point_impostor`,
  `point_comparison_figure`, `point_impostor_sentence`,
  `point_repeated_readings_sentence`.
- [ ] `assets/echolocation_population_uncertainty.json` *(new, at `<ASSET_SHA>`)*
  and `.github/workflows/site-check.yml` (`on.pull_request.paths`).
- [ ] `site/story/gravitational-echolocation.qmd`,
  `site/story/point-or-blob.qmd`, `site/reproduce/reproducibility.qmd`.
- [ ] `scripts/check_site_figures.py` — `EXPECTED_FIGURES` (Page 5 `+420`;
  Page 8 `+540`, `+420`), `EXPECTED_ALT`, `EXPECTED_PROSE` (new/updated
  patterns replacing `_LOST` with `_RANGE_SPREAD`), `EXPECTED_CLAIMS`
  (`_DEPLOY_ITEM`, `_REPLAY_FIGURES`, `point-comparison`,
  `#sec-population-uncertainty` required claims).
- [ ] `scripts/check_site_links.py` — `CONTRACT` link to
  `#sec-population-uncertainty`; add `"sets each run's errors " + "against the
  spread"` and `"noise of one " + "observation"` (in pieces) to
  `FORBIDDEN_CURRENT_CLAIMS`.
- [ ] `tests/test_uncertainty_diagnostic.py` *(new)* — analytical
  weighted-particle quantile/coverage fixture, strict loader/flag/mean/provenance
  rejection (including mismatched `manifest_semantic_sha256` such as raw
  manifest digest, mismatched `release_sha256` vs release bytes, and invalid
  `environment` strings/paths/hostnames/usernames for both statuses),
  lazy-matplotlib fresh-interpreter check, pinned counts, `coverage_figure`
  artists (`nominal-95`, `radial-rate-{i}`/`radial-interval-{i}`,
  `mass-rate-{i}`/`mass-interval-{i}`), log x-scale/ticks/y-limits, visibility
  (`assert_drawn`/`assert_marks_drawn`), and palette compliance in both themes,
  guard mutations for all 3 sentences (63/64 Band 5 raises), `@pytest.mark.slow`
  non-release case test.
- [ ] `tests/test_run_echolocation_uncertainty_diagnostic.py` *(new)* — double
  clean-tree/HEAD checks, untracked diagnostic refusal on `reproduce`, output
  inside `assets/`, unknown/duplicate `--cases`, non-zero mean refusal,
  no-replace publication, diff output.
- [ ] `tests/test_reach_figure.py` — signed errors, log top y (`<= 0` guard)
  and negative-safe bottom panel, `saturation_sentence` mutations (including
  high Band 5 correlation and zero-variance edge), `population_mass_sentence`
  (`0.0775` guard), `reach_verdict_sentence` branches, all 6 band IQRs pinned.
- [ ] `tests/test_echo_study.py` — log x / units on `range_study_figure`;
  asymmetric even-sized fixture for **all four** `summarize` medians (killing
  both `median_low` and `mean`) plus independent committed-data `median-spread`
  assertion against `statistics.median` and approximate `math.isclose` on
  committed `pos_std` vs `hypot(*std[:3])` (`rel_tol=1e-12, abs_tol=1e-15`);
  `range_spread_sentence` (`1.4`/`1.6` + rising error); `paired_spread_figure`
  (`2 × 2`, log-log top, linear bottom with positive shared zoom limits,
  `equality`, `far-zoom-box`, 3 range groups, visibility and palette compliance
  in both themes, **direct check of plotted `(spread, error)` pairs per group
  killing independently sorted arrays**); `paired_spread_sentence` (408/409 swap
  at 6.1 + far-range sign guards).
- [ ] `tests/test_blob_figures.py` — Jacobian vs finite diff, independent
  `clock_rates` check, stationarity/optimality/box guards, `+0.5` valid fixture
  with recomputed truth rates (`x ≈ 1.83, M ≈ 0.0506, gap ≈ 0.93`), `+1.5`
  `PhysicsDomainError` (`match=...`), `point_comparison_figure` artists (both
  noise bands, `truth-zero`, `truth-centre`, 5 clocks × 2 offset stems/markers),
  visibility, and palette compliance in both themes, `point_impostor_sentence`
  branches (with the shifted `+0.5` fixture exercising omission of `" — closer
  at every clock"`), `point_repeated_readings_sentence` (`sqrt(n_obs)` scaling,
  the shifted `+0.5` fixture where `point_joint_gap < 1 <= twin_joint_gap`
  rejecting the one-reading claim, a companion `point_joint_gap >= 1 >
  twin_joint_gap` fixture so deleting either individual gap guard fails a test,
  10× smaller `noise_std`, and `n_observations == 1` raising `ValueError`).
- [ ] `tests/test_generated_assets.py` — `POPULATION_RELEASE_HASH` &
  `POPULATION_UNCERTAINTY_HASH` pins, `DEPLOY_SOURCE_COUNTS`, `_deploy_item`,
  `REPLAY_DATA_ENDING`, range-caption test.
- [ ] `tests/test_site_figure_style.py` — add `_uncertainty_diagnostic` and
  `_echo_study` to `PRIVATE_FIGURE_MODULES`, `_uncertainty_diagnostic.py` to
  `LIBRARY_DRAWING_MODULES`, new figures to `PRIVATE_FIGURE_HEIGHTS` /
  `PRIVATE_FIGURE_INPUTS`; update `PAGE_CELLS`, `PAGE_EXPRESSIONS`,
  `PAGE_SENTENCES`, `test_page_8_patterns_fit_the_sentences`,
  `test_range_spread_pattern_refuses_a_fractional_fold`; explicitly replace
  `test_population_mass_pattern_refuses_the_bare_tolerance` (`:4994–5001`) and
  `test_population_mass_pattern_takes_the_unit_s_number` (`:5072–5088`) with
  mutation tests against the rewritten `_POPULATION_MASS` pattern (refusing
  malformed prior midpoint or dropped count/qualification clauses); add
  `PROSE_NUMBERS` rows claiming every fixed literal occurrence (`0.080`, `26`,
  `0.001` in signal `fig-cap`/`fig-alt`; **four** body `95%` occurrences on
  page 8 — two in the coverage lead-in and two in the fixed explanation — plus
  each `95%` occurrence in `coverage_figure` `fig-cap`/`fig-alt`; `0.02` in
  page 5's spreading caption), splitting `test_page_8_bound_numbers_are_body_prose`
  into body (`_body_paragraphs`) vs caption/alt (`_option_entries`); move the
  subsection boundary to `"\n### Echolocation population uncertainty diagnostic"`
  in `_population_subsection` **and** in the mutation insertion sites of
  `test_population_prose_digit_guard` (`:3691`) and
  `test_a_repeated_population_passage_is_reported` (`:3768`) (and
  `_assert_population_order` `:3544,3580`), and update page-8 section tests.
- [ ] `tests/test_site_check_workflow.py`, `tests/test_check_site_figures.py`,
  `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py`,
  `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html` (fresh
  Quarto 1.11.9 render).

## Approaches considered

1. **Population 95% coverage:** *Chosen* separate post-release diagnostic asset
   (frozen files untouched, `< 0.4 s` build cost, all 384 bounds pinned).
   *Rejected:* build-time 384-case run (5–20 min, Linux BLAS drift), 48-case
   subsample (noisy: 79% vs 88.8%), or `study_version: 2` (disproportionate
   protocol overhead).
2. **Page 8 uncertainty figures:** *Chosen* three focused plots
   (`range_study_figure`, `2 × 2` `paired_spread_figure`, `coverage_figure`).
   *Alternative (Open Question 1):* drop `range_study_figure` from page 8.
   *Rejected:* `error / spread` ratios (hide shrinking spread) or unzoomed
   `1 × 2` log-log (compresses `8.0` to ~30 px).
3. **Page 5 point comparison:** *Chosen* dedicated subsection + residual plot
   from build-time `fit_point_impostor` (`0.83 ms`). *Rejected:* third marker on
   `twin_profiles_figure` (0.9–2.1 px collision) or SMC model comparison
   (premature before page 7).

## Risks and build-time budget

Site CI (`site-check.yml`, 15-min timeout) takes ~5 min; only
`fit_point_impostor` is benchmarked (remaining entries are budgets):

|Addition|Build-time work|Cost|
|---|---|---|
|Page 5 `fit_point_impostor`|2-param analytic-Jacobian `least_squares`|`0.83 ms` *(measured)*|
|Page 5 `point_comparison_figure`|2 renders (750×420)|~0.25 s *(budget)*|
|Page 8 `reach`/`range`/signal edits|Axis/label edits only|~0 s delta *(budget)*|
|Page 8 `paired_spread_figure` + sentence|Loaded JSON, 2 renders (750×540)|~0.35 s *(budget)*|
|Page 8 diagnostic + `coverage_figure` + sentences|Parse ~443 KB JSON, 2 renders (750×420)|~0.35 s *(budget)*|
|**Total CI build-time delta**|**Zero SMC runs at build time**|**< 2.0 s** *(budget)*|

Residual implementation risks:
- **Recording-environment BLAS drift:** record on macOS arm64 with all four
  thread vars set to `1` so `max_mean_diff_vs_release == 0.0` holds.
- **Visual legibility:** inspect rendered light/dark PNGs (750×540 and 750×420)
  at full and mobile widths before finalizing.
- **Zero-angle fixtures:** audit `tests/test_reach_figure.py` figure fixtures
  for strictly positive angles under the new log direction axis.
- **Rendered-claim lockstep:** regenerate `tests/data/reproducibility-render.html`
  with Quarto 1.11.9 and keep `Claim("twin", ..., 4, inside=3)` unbroken.

## Open question for the owner

*(Settled per review consensus: replace the 3 s.d. check on page 8 while keeping
the 12/12 record on Reproducibility; keep one `M = 0.080` signal curve with
clear labels; show both `±1` and `±1/√60` bands on page 5.)*

1. **Keep three uncertainty plots on page 8 (`range_study_figure`,
   `paired_spread_figure`, `coverage_figure`), or move `range_study_figure` off
   page 8?**
   - *Recommendation:* keep all three (five plots plus one clip on page 8),
     conditional on visual inspection of the `2 × 2` paired plot in both themes.
     Each answers a distinct question: across-range rise and pass limits,
     within-range inversion, and 384-case population coverage.
   - *Alternative:* move `range_study_figure` off page 8 (keeping it in
     `clocks.viz`) and keep only `paired_spread_figure` and `coverage_figure`,
     stating the 67-fold across-range rise in prose.
