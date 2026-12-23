# Honesty on uncertainty and impostors (Pages 5 and 8) — design

Status: draft for owner review. Source: two independent reviews of page 8
(`site/story/gravitational-echolocation.qmd`) and page 5
(`site/story/point-or-blob.qmd`) at `main` `0c9cc79`, cross-checked by
independent verification reports and a full 384-case / 72-run rerun of the
shipped filter. Every number marked "measured" below was reproduced directly
from the committed assets and the verifier's full rerun using the package at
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
   overestimates (126 of 128 cases in the two farthest bands) as estimates pile
   up near a radius set by the search-box prior (~8.95 head circumradii, near
   the cube wall at 9.24). The farthest band's relative error falls only
   because the true mass moves closer to where the prior already puts the
   estimate.
2. **Claimed spreads track range across bands, but invert within far ranges.**
   The section "Does it know when it's lost?" says its figure "sets each run's
   errors against the spread the filter claims for itself." In fact, the figure
   plots individual run errors beside two separate per-range medians,
   discarding the run-level pairing. Across all six ranges, median spread rises
   67-fold alongside median error. Within the far ranges (6.1 and 8.0
   circumradii), however, error and claimed spread are strongly
   *anticorrelated* (Spearman −0.97 for position and −0.99 for mass at 6.1):
   runs whose estimates drift farthest outward have the largest errors and get
   squeezed against the prior boundaries, so they report the smallest spreads.
3. **The only coverage check shown cannot fail, while real 95% coverage dips on
   the population.** Page 8 reports that at 8 circumradii the truth lay within
   three posterior standard deviations in 12 of 12 range-study runs. That
   check passes even for a blind prior-only filter with no data at all (the
   prior's 3 s.d. half-widths exceed the whole search box), and at 8
   circumradii all 12 mass intervals extend past the prior's upper bound. When
   the filter's actual 95% credible intervals are evaluated across the 384
   population cases, overall coverage is 88.8% for distance (341/384) and 87.8%
   for mass (337/384), dipping to 77–83% in bands 2–4 before jumping to 100%
   (64/64) in band 5 because of the same prior saturation.

**On page 5 ("Point or Blob?")**, the page asks "Is it even a point?" and
compares the demo's Gaussian blob (`sigma = 2.0`) only against a narrower
Gaussian twin (`sigma = 1.0`, joint gap 0.82 in one-reading noise units). It
never tests an actual point mass on the demo's five clocks. When fitted to the
same five clocks, a real point mass is a *closer* impostor than the Gaussian
twin (joint gap 0.75 against 0.82, and closer at every single clock), though
repeated readings over the demo's 60 observations still separate both from the
blob.

The aim of this design is to tell general readers those exact truths in plain
words and clear figures, while keeping the frozen preregistered population
study untouched and keeping CI build time modest.

## Measured facts (baseline `0c9cc79`)

All values below were verified against `assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`, `assets/echolocation_range_study.json`,
`assets/replays/demo_density.npz`, and the full 384-case / 72-run filter rerun
(which reproduced every posterior mean in `assets/echolocation_population_study.json`
with maximum coordinate difference `0.0`).

### Page 8: population study and 384-case uncertainty diagnostic

Head circumradius `ECHO_R_HEAD = sqrt(3) ≈ 1.7321`; prior cube half-width
`ECHO_POSITION_HALFWIDTH = 16.0` (cube face at `16 / sqrt(3) ≈ 9.24` head
circumradii; cube corner at `16.0`); prior mass range `[0.005, 0.15]` (nominal
midpoint `0.0775`); population mass range `[0.02, 0.08]` (midpoint `0.05`).

| Band (head circumradii) | Pass count (Wilson 95%) | Signed dist. error med (IQR) | Overest. dist. | Med est. radius (head circ.) | Distance 95% cov (Wilson 95%) | Mass 95% cov (Wilson 95%) | Med pos err / spread |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 (2.00–2.52) | 64/64 (94–100%) | +1% (−1 to +3%) | 34/64 | 2.21 | 61/64 (95%, 87–98%) | 61/64 (95%, 87–98%) | 0.68 |
| 1 (2.52–3.17) | 58/64 (81–96%) | +2% (−2 to +6%) | 43/64 | 2.83 | 61/64 (95%, 87–98%) | 60/64 (94%, 85–98%) | 0.74 |
| 2 (3.17–4.00) | 33/64 (40–63%) | +16% (+3 to +50%) | 54/64 | 4.19 | 52/64 (81%, 70–89%) | 49/64 (77%, 65–85%) | 1.02 |
| 3 (4.00–5.04) | 17/64 (17–38%) | +23% (+11 to +64%) | 58/64 | 5.89 | 53/64 (83%, 72–90%) | 53/64 (83%, 72–90%) | 1.16 |
| 4 (5.04–6.35) | 2/64 (1–11%) | +44% (+27 to +64%) | 63/64 | 8.12 | 50/64 (78%, 67–86%) | 50/64 (78%, 67–86%) | 1.63 |
| 5 (6.35–8.00) | 0/64 (0–6%) | +28% (+16 to +39%) | 63/64 | 8.95 | 64/64 (100%, 94–100%) | 64/64 (100%, 94–100%) | 1.08 |
| **All 384** | **174/384 (45.3%)** | — | **315/384** | — | **341/384 (88.8%)** | **337/384 (87.8%)** | **1.06** |

- **Bands 4–5 combined:** distance overestimated in 126/128 cases (63/64 in
  each); mass overestimated in the same 126/128 cases.
- **Coverage split by true mass:** for `M < 0.04` (`n = 182`), radial 95%
  coverage is `149/182` (`81.9%`) and mass 95% coverage is `146/182` (`80.2%`).
  For `M >= 0.04` (`n = 202`), radial 95% coverage is `192/202` (`95.0%`) and
  mass 95% coverage is `191/202` (`94.6%`).
- **Direction error bounds:** strictly positive across all 384 cases, spanning
  `0.078°` to `23.17°`.
- **Signed distance error bounds:** `-19.9%` to `+120.9%`.
- **Mass baselines on the 384 population cases:** the oracle population
  midpoint (`0.05`) passes 384/384; the filter's own nominal prior midpoint
  (`0.0775`) passes 212/384; the filter itself passes mass in 278/384 (rejecting
  106/384).
- **Frozen asset SHA-256 digests:**
  - `assets/echolocation_population_study.json`:
    `3fd9836a84ad396ce4e4527c743ca52a14c5cc21375643227c80cc6d2468a87b`
  - `assets/echolocation_population_manifest.json`:
    `3ea0247f8dc1fa4e09b59e9d472d0c4ab005f4a4c4ed9ee07bb96bc189ae11e2`

### Page 8: range study (72 runs, `M = 0.080`, fixed off-axis direction)

- **Overall rank correlation** across all 72 runs: Spearman `(position_error,
  pos_std) = +0.887`, `(mass_error, mass_std) = +0.664`.
- **Within-range rank correlation** (`n = 12` per range):

| Range (circumradii) | Spearman(pos err, pos s.d.) | Spearman(mass err, mass s.d.) | Spearman(est. radius, pos s.d.) | Med est. radius (circ.) |
|---:|---:|---:|---:|---:|
| 2.0 | +0.007 | +0.154 | +0.902 | 2.00 |
| 2.6 | +0.112 | +0.077 | +0.902 | 2.61 |
| 3.5 | +0.413 | +0.476 | +0.979 | 3.58 |
| 4.6 | −0.657 | −0.154 | −0.476 | 5.04 |
| 6.1 | −0.965 | −0.986 | −0.993 | 6.96 |
| 8.0 | −0.545 | −0.965 | −0.958 | 8.97 |

- **Concrete inversion at 6.1 circumradii:** smallest position error is
  `0.286` model units with claimed spread `2.407` (seed 405, estimated radius
  `6.00`); largest position error is `2.657` model units with claimed spread
  `1.333` (seed 409, estimated radius `7.63`).
- **3 s.d. check at 8.0 circumradii:** passes 12/12, while all 12 mass
  3 s.d. intervals extend past the prior's upper bound (`0.15`) and 8 of 12
  span the entire population mass range (`[0.02, 0.08]`).

### Page 5: point-mass comparison on the density demo's five clocks

Demo truth (`assets/replays/demo_density.npz`): Gaussian line density with
`mu = 1.5`, `sigma = 2.0`, `A = 0.01` (total mass `M = A * sigma * sqrt(2*pi)
= 0.050133`), clocks at `x = -6, -3, 0, 3, 6`, `track_offset = 1.0`,
`noise_std = 0.005`, `n_observations = 60`.

| Candidate | Parameters | Largest 1-clock gap (1-obs σ) | Joint gap (1-obs σ) | Joint gap (60-obs SE) | Archived 60-obs Δ log-L |
|---|---|---:|---:|---:|---:|
| Gaussian twin (`TWIN_PROFILE`) | `mu=1.495, sigma=1.0, A=0.0191` (`M=0.047877`) | 0.5221 (at `x = 6`) | 0.8189 | 6.34 | −27.91 |
| Equal-mass point at truth centre | `x = 1.5, M = 0.050133` | 0.5253 (at `x = -3, 6`) | 0.7652 | 5.93 | −25.23 |
| **Best-fit point mass** (least squares on `clock_rates`) | **`x = 1.498918, M = 0.050992`** | **0.4881 (at `x = 6`)** | **0.7503** | **5.81** | **−24.18** |

- Signed per-clock residuals `(model_rate - truth_rate) / noise_std` at
  `x = (-6, -3, 0, 3, 6)`:
  - Twin: `(+0.154, +0.517, −0.241, −0.221, +0.522)`
  - Best-fit point: `(+0.094, +0.487, −0.201, −0.195, +0.488)`
  - The best-fit point sits strictly closer to the truth than the twin at
    **every single one** of the five clocks.
- Weak-field validity of the best-fit point at the five clocks: max `|2Φ| =
  0.0566 <= 0.1` (valid; directly above `x = 1.50` it would be `0.102`, so a
  dense track curve is intentionally not drawn for it).
- Pixel separation on `twin_profiles_figure`'s absolute-rate panel (220 px
  tall): `|point_rate - twin_rate|` is only `0.9–2.1` pixels across the five
  clocks, which is why the comparison needs a residual plot rather than a
  third marker on `twin_profiles_figure`.

## Goals, non-goals, and anti-goals

### Goals

- Tell the unified uncertainty and saturation story on page 8 with tested
  figures and computed sentences: signed distance error and prior-wall
  saturation, paired run-level error vs claimed spread, and empirical 95%
  credible-interval coverage by range band across the 384 population cases.
- Produce, validate, content-pin, and disclose a separate post-release
  diagnostic asset (`assets/echolocation_population_uncertainty.json`) from
  the frozen population manifest without touching any of the four frozen
  population-study files.
- Add the actual point-mass comparison on page 5, showing that a point mass is
  a closer impostor for the demo's blob than the Gaussian twin at all five
  clocks (joint gap 0.75 against 0.82 in one-reading noise units) and showing
  how 60 repeated readings separate both from the truth.
- Close the selected Minor page-8 items cleanly where they fit: verdict-band
  Wilson interval, signal-figure mass and noise reference, range-figure log
  x-axis and model-unit labels, nominal-prior mass baseline context, log y-axis
  on direction errors, even-sample median tests, and a SHA-256 pin on the
  frozen population release file.
- Keep CI build-time overhead under 2 seconds, keep all prose in plain words
  for general readers, and keep provenance vocabulary strictly on
  `site/reproduce/reproducibility.qmd`.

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
- Reparameterizing `demo_density`'s prior from `(mu, sigma, A)` to
  `(mu, sigma, M)` or running an SMC model comparison of point vs blob on
  page 5 (page 5 precedes model comparison on page 7).
- Separating prior-vs-population mismatch from finite-particle Monte Carlo
  error in the 95% coverage shortfall (we state both candidly rather than
  running a separate prior-drawn SBC study).
- Overhauling `scripts/check_site_figures.py`'s `EXPECTED_PROSE` architecture
  site-wide or adding a rendered-HTML parser for `coda_table`.
- Changing the public API surface in `clocks/__init__.py` or `clocks.viz.__all__`.

### Anti-goals

- Never assert any run-dependent number in fixed prose on a story page; every
  number comes from a tested sentence or figure function reading committed data
  or running a checked deterministic solve.
- Never present the 384 stratified population cases as a single homogeneous
  binomial sample (no pooled binomial Wilson interval on the overall 341/384 or
  337/384 coverage; use per-band pointwise 95% Wilson intervals where each band
  is an i.i.d. stratum draw, and equal-weighted stratified summaries overall).
- Never claim the filter is broken because 95% intervals undercover on the
  population: Bayesian posterior intervals are guaranteed to hit 95% only when
  truths are drawn from the filter's own prior, and this population is not.
- Never present the post-release uncertainty diagnostic as a preregistered
  primary endpoint or let provenance terminology (`certif`, `one-shot`,
  `seed-block 400`, `400–411`, `population reliability`, `committed replay`,
  etc.) appear on story pages.
- Never write the phrase "exactly once" into any current-facing `.md` or `.qmd`
  file (pinned by `test_only_historical_records_still_say_exactly_once`).

## Reader-facing changes: Page 8 (`site/story/gravitational-echolocation.qmd`)

### Section 1: "How far does the sense reach?"

**Changed figure — `reach_figure(population, colors)` (`src/clocks/_reach_figure.py`):**

- Size stays `7.5 × 5.4` inches (height 540 CSS px), two stacked panels sharing
  the logarithmic range x-axis (`2.00` to `8.00` head circumradii, ticks at the
  seven `RELIABILITY_RANGE_STRATUM_EDGES`, vertical band rules in `colors.grid`).
- **Top panel (`direction`):**
  - What is plotted: angle between estimated and true direction in degrees for
    all 384 cases, with per-band median dots and IQR bars.
  - **Change:** switch y-axis from linear to **logarithmic** (`ax.set_yscale("log")`),
    with automatic decade ticks (e.g. `0.1, 1, 10`) and limits padded cleanly
    below `min(direction_deg)` (`0.078°`) and above `max(direction_deg)`
    (`23.17°`). Guard: if any case has `direction_deg <= 0`, raise `ValueError`
    naming its `case_id` (or clip/check — every release case is `>= 0.078°`; an
    explicit `<= 0` check fails loudly on synthetic zero-angle fixtures unless
    the builder uses a tiny positive floor or checks strictly positive; check in
    implementation plan: because unit tests may test exact parallel vectors in
    `angle_and_distance_error`, keep `angle_and_distance_error` returning `0.0`
    and in `reach_figure` only require `values.min() > 0`, raising `ValueError`
    if a plotted case has zero angle).
  - Why: stops Bands 0–1 from being crushed into the bottom 2–4% of the panel
    (Minor #9).
- **Bottom panel (`distance`):**
  - **Change:** switch from unsigned `|est_r - true_r| / true_r` to **signed
    relative distance error**, `(est_r - true_r) / true_r`, plotted on a
    **linear** y-axis (it crosses zero, spanning `−0.20` to `+1.21`).
  - Add a horizontal dashed zero reference line (`ax.axhline(0.0, color=colors.threshold,
    linestyle="--", gid="zero-distance")`) so the reader sees immediately where
    estimates are unbiased versus pushed too far out.
  - Label: `"signed distance error ((est − true) / true)"` or
    `"distance error, signed (fraction of true distance)"` (plain English; e.g.,
    `"signed distance error (fraction of true)"`).
  - Per-band median dots and IQR vertical bars now summarize the signed errors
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
  - Data: `band_errors(population)` (extended with signed quartiles
    `signed_distance: tuple[float, float, float]` alongside or replacing unsigned
    `distance`).
  - Sentence shape (with signed `%` using explicit `+` and Unicode minus `−`,
    and `0%` unsigned):
    > Median signed error in the estimated distance, as a share of the true
    > distance (positive means too far), nearest band first, with the middle
    > half of cases in brackets: +1% (−1 to +3%); +2% (−2 to +6%); +16% (+3 to
    > +50%); +23% (+11 to +64%); +44% (+27 to +64%); +28% (+16 to +39%).
- **New sentence — `saturation_sentence(population)`:** placed immediately
  after `distance_sentence(population)`. Explains the Band 5 drop from +44% to
  +28% directly from `population` (plus `ECHO_R_HEAD` and
  `ECHO_POSITION_HALFWIDTH`).
  - Guard checks: verifies that in the two farthest bands (`stratum_index` 4
    and 5) more than half of cases overestimate distance, and that the farthest
    band's median relative distance error is smaller than the previous band's
    while its median estimated radius is larger (raising `ValueError` if a
    synthetic fixture violates the story the sentence tells).
  - Sentence shape:
    > The drop in the farthest band is not an improvement. In the two farthest
    > bands, the filter placed the mass farther out than its true distance in
    > 126 of the 128 cases, with median estimated distances of 8.12 and 8.95
    > head circumradii, close to the search box’s walls at 9.24 head
    > circumradii along each axis. Once the weak range signal fades and
    > estimates pile up near that prior-set radius, a mass in the farthest band
    > looks closer in relative terms simply because it starts nearer to where
    > the estimates already sit.

**Removed content in this section:** the unsigned wording of `distance_sentence`
and the unsigned bottom panel of `reach_figure`.

### Section 2: "What an exterior mass shows the head" (Minor #6)

- Keep the existing inline signal plot cell (`7.5 × 4.2`, height 420 CSS px)
  plotting `np.max(np.abs(q @ rates))` on a log y-axis against linear range
  `2.0` to `10.0` head circumradii.
- **Changes to the cell and its caption/alt:**
  - Curve annotation: `"differential signal (M = 0.080)"` (formatted from
    `ECHO_M_TRUE`, imported in the cell).
  - Horizontal dashed line annotation: `"one contrast’s noise s.d."` (replacing
    `"noise of one observation"`).
  - Caption and alt text explicitly state:
    - the fixed mass `M = 0.080` (the heaviest mass in the population) along
      one fixed off-axis direction;
    - that the curve is the largest absolute component across 26 orthonormal
      contrasts, while the dashed line marks a single contrast component's
      noise standard deviation (`0.001`), not the maximum noise across all 26
      contrasts — a one-reading scale reference rather than a detection limit.
  - Bind the caption's `0.080`, `26`, and `0.001` literals in `PROSE_NUMBERS`
    (`tests/test_site_figure_style.py`) via `ECHO_M_TRUE`,
    `len(build_head_lattice().positions) - 1`, and `ECHO_NOISE_STD` (and update
    `test_page_8_figure_words_are_the_data`).
- **Removed content:** the misleading label `"noise of one observation"` on the
  dashed line and in the caption/alt.

### Section 3: "Does it know when it's lost?"

This section is rewritten around three clear, sequential figures and computed
sentences that answer the heading honestly.

**1. Lead-in prose + upgraded `range_study_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- Lead-in paragraph fixes the misdescription (Issue #2) and adds the
  median-vs-s.d. caveat (Minor #7):
  - Explains that the first figure shows the 72 range-study runs (fixed mass
    and direction, repeated across random seeds at six ranges, linking to
    `../reproduce/reproducibility.qmd#sec-figures`) and compares how the
    *median* error and the *median* claimed spread grow across ranges.
  - Notes plainly that for an unbiased error bar, the median absolute error
    sits below one standard deviation (roughly two-thirds to nine-tenths of
    it), and that comparing medians across ranges does not show whether a
    single run's spread tracks its own error.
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
- **Changed sentence right below `range_study_figure` — `range_spread_sentence(study)`**
  (replacing `lost_sentence(study)` on page 8; `lost_sentence` can be retired
  or replaced once tests are updated — see Open Question 1 on the 3 s.d. check):
  - Data: `study` (`assets/echolocation_range_study.json`).
  - Guard: refuses ratio `< 2` (same guard as `lost_sentence`), and verifies
    each run's `pos_std` against `math.hypot(*run["std"][:3])` (within `1e-12`).
  - Sentence shape (recommended option — 3 s.d. check replaced by population
    95% coverage below):
    > Across the six ranges, the filter’s median position spread grows about
    > 67-fold as the signal weakens, tracking the broad rise in median error.
  - *(If the owner chooses to keep the 3 s.d. check alongside its weakness in
    Open Question 1, append one computed sentence noting the 12 of 12 3 s.d.
    passes at 8 circumradii and stating that all 12 mass intervals extend past
    the prior's upper bound of 0.15, making the check too loose to fail.)*

**2. New figure — `paired_spread_figure(study, colors)` (`src/clocks/_echo_study.py`):**

- Directly answers Astra's Important #1 ("each run's error paired with its own
  claimed spread").
- Size: `7.5 × 4.2` inches (height 420 CSS px), two panels side by side
  (`1 × 2`):
  - **Left panel (`gid="paired-position"`):**
    - x-axis: `"claimed position spread (model units)"` (`pos_std`), **log scale**.
    - y-axis: `"position error (model units)"` (`position_error`), **log scale**.
  - **Right panel (`gid="paired-mass"`):**
    - x-axis: `"claimed mass spread (model units)"` (`mass_std`), **log scale**.
    - y-axis: `"mass error (model units)"` (`mass_error`), **log scale**.
- **Reference line in both panels:** dashed diagonal `y = x`
  (`colors.threshold`, `linestyle="--"`, `gid="equality"`), spanning the shared
  visible data range, labeled `"error = spread"`.
- **Series encoding (strictly `Palette` colours + distinct marker shapes for
  colourblind safety in both themes):**
  - Ranges below the two farthest (`2.0, 2.6, 3.5, 4.6` circumradii, 48 runs):
    circles (`"o"`), `colors.belief`, `alpha=0.45`, `gid="near-runs"`, legend
    `"2.0–4.6 circumradii"`.
  - Second-farthest range (`6.1` circumradii, 12 runs): squares (`"s"`),
    `colors.belief_alt`, `alpha=0.9`, `zorder=3`, `gid="far-near-runs"`, legend
    `"6.1 circumradii"`.
  - Farthest range (`8.0` circumradii, 12 runs): diamonds (`"D"`),
    `colors.truth`, `alpha=0.9`, `zorder=4`, `gid="farthest-runs"`, legend
    `"8.0 circumradii"`.
  - Legend placed in the open upper-left of the left panel (`loc="upper left"`).
- **What the reader sees:** moving from bottom-left to centre, the blue circles
  climb along the diagonal (farther ranges bring both larger error and larger
  spread). At the upper right, the magenta squares (`6.1`) and orange diamonds
  (`8.0`) slope *downward* to the right: inside a far range, the runs with the
  largest errors report the *smallest* claimed spreads.
- **New sentence right below `paired_spread_figure` — `paired_spread_sentence(study)`:**
  - Data: `study` (`assets/echolocation_range_study.json`).
  - Computes Spearman rank correlations of `(position_error, pos_std)` and
    `(mass_error, mass_std)` across all runs and within the second-farthest
    range (`6.1`), plus the smallest-error and largest-error runs at `6.1`
    circumradii.
  - Guards: asserts overall position correlation `> 0`, second-farthest range
    correlations `< 0`, and that the largest-error run at that range has
    strictly smaller `pos_std` than the smallest-error run (raising `ValueError`
    otherwise).
  - Sentence shape:
    > Pairing each run’s error with its own claimed spread reverses the picture
    > inside the far ranges. Across all 72 runs, error and spread rise together,
    > but at 6.1 circumradii their rank correlation turns negative (−0.97 for
    > position and −0.99 for mass): the run with the largest position error
    > (2.66 model units) claimed the smallest spread (1.33), while the run with
    > the smallest error (0.29) claimed the largest spread (2.41).
  - Followed by one fixed plain-language explanatory sentence tying back to
    prior saturation: runs whose estimates drift farthest outward are pressed
    against the walls of the search box and the prior's mass ceiling, which
    squeezes their posterior cloud narrower just as their error grows.

**3. New figure — `coverage_figure(diagnostic, colors)` (`src/clocks/_uncertainty_diagnostic.py`):**

- Directly answers Neon's Important #1 ("real coverage of the filter's 95%
  intervals by range band on the population study").
- Brief lead-in paragraph introduces the check in story voice (zero provenance
  jargon), linking to `../reproduce/reproducibility.qmd#sec-population-uncertainty`:
  because the range study fixes one heavy mass (`0.080`) and one direction, we
  check how often the filter's own 95% intervals actually contain the true
  distance and true mass across all 384 randomized population cases.
- Size: `7.5 × 4.2` inches (height 420 CSS px), single panel mirroring
  `population_study_figure` on Reproducibility:
  - x-axis: `"range (head circumradii)"`, **logarithmic scale** from `2.00` to
    `8.00`, ticks at `RELIABILITY_RANGE_STRATUM_EDGES`, vertical band dividers
    in `colors.grid`, minor locator `NullLocator()`.
  - y-axis: `"cases inside 95% interval"`, linear scale from `0.0` to `1.05`,
    ticks at `[0.0, 0.25, 0.5, 0.75, 1.0]` formatted as percentages
    `["0%", "25%", "50%", "75%", "100%"]`.
  - Horizontal dashed reference line at `0.95` (`colors.threshold`,
    `linestyle="--"`, `gid="nominal-95"`), directly annotated `"95% nominal"`
    above the line at the left edge.
  - Per range band `i` (`0..5`), at geometric centre `mid = sqrt(lo * hi)` with
    log-symmetric offsets `mid / 1.04` (distance) and `mid * 1.04` (mass):
    - **Distance 95% interval:** `colors.belief`, circle marker `"o"`, vertical
      nominal 95% pointwise Wilson score bar (`gid="radial-rate-{i}"`,
      `gid="radial-interval-{i}"`).
    - **Mass 95% interval:** `colors.belief_alt`, diamond marker `"D"`,
      vertical nominal 95% pointwise Wilson score bar (`gid="mass-rate-{i}"`,
      `gid="mass-interval-{i}"`).
  - Legend in `loc="lower left"` (completely open space below 60%):
    `"distance 95% interval"` and `"mass 95% interval"`.
- **New computed sentences right below `coverage_figure` (`src/clocks/_uncertainty_diagnostic.py`):**
  1. `coverage_overall_sentence(diagnostic)`:
     - Data: all 384 cases in `diagnostic` (equal-weighted stratified counts
       and percentages — no pooled binomial Wilson interval).
     - Sentence shape:
       > Across all 384 cases of the population study, the filter’s 95%
       > distance interval contained the true distance in 341 cases (89%) and
       > its 95% mass interval contained the true mass in 337 cases (88%).
  2. `coverage_bands_sentence(diagnostic)`:
     - Data: per-band counts, percentages, and pointwise 95% Wilson intervals
       for radial and mass 95% coverage.
     - Guard: verifies bands 0–1 are at least 90%, bands 2–4 dip below 85%, and
       band 5 reaches at least 95% (raising `ValueError` if a synthetic fixture
       invalidates the qualitative clauses).
     - Sentence shape:
       > By range band, nearest first, the 95% distance interval covered 61,
       > 61, 52, 53, 50 and 64 of the 64 cases (95%, 95%, 81%, 83%, 78% and
       > 100%), and the 95% mass interval covered 61, 60, 49, 53, 50 and 64
       > (95%, 94%, 77%, 83%, 78% and 100%).
  3. `coverage_mass_split_sentence(diagnostic, manifest)`:
     - Data: split of `diagnostic.cases` at the geometric midpoint of
       `manifest["population"]["mass"]["bounds"]` (`sqrt(0.02 * 0.08) = 0.04`).
     - Guard: verifies coverage for lighter masses (`M < 0.04`) is strictly
       below coverage for heavier masses (`M >= 0.04`).
     - Sentence shape:
       > Splitting the cases at the population’s middle mass of 0.04 shows who
       > is missed: the 95% distance interval covered 192 of 202 heavier masses
       > (95%), against 149 of 182 lighter masses (82%).
  - Followed by a short fixed explanatory paragraph in plain words:
    - Band 5 jumps to 100% for the same reason its distance error dropped to
      28%: once the true mass sits near the prior-saturated wall, the wide
      posterior interval easily spans it.
    - The dip to 77–83% in the middle bands is not a bug in the math. A
      Bayesian 95% interval is guaranteed to catch 95% of truths only when
      truths are drawn from the filter's own prior. Here the hidden masses come
      from a narrower, lighter population than the filter's wide search box, so
      the prior pulls weak-signal estimates outward (and finite-particle
      approximation error may also contribute; the two are not separated here).

**4. Mass-check paragraph (`range_mass_sentence` + updated `population_mass_sentence`, Minor #8):**

- `range_mass_sentence(study)`: **unchanged.**
- `population_mass_sentence(population, manifest)` (`src/clocks/_reach_figure.py`):
  **extended** to disclose that the population midpoint (`0.05`) uses population
  bounds the filter is not given, and to contrast it against the filter's own
  nominal prior midpoint (`0.0775`, read from `ECHO_MASS_RANGE`):
  - Data: `population`, `manifest`, `ECHO_MASS_RANGE`.
  - Guard: keeps all existing checks (midpoint passes bounds, no position-pass
    fails mass), plus verifies the filter passes strictly more cases on mass
    than the nominal prior midpoint (`filter_passed > prior_passed`, 278 > 212).
  - Sentence shape:
    > In the population study, a fixed guess of 0.05, halfway between the
    > population’s mass bounds of 0.02 and 0.08, would pass the mass check for
    > every mass between them — though that guess uses population bounds the
    > filter is not given. Guessing the midpoint of the filter’s own prior
    > instead (0.0775) would pass 212 of the 384 cases on mass, against 278
    > for the filter (106 rejected), yet every case that placed the mass within
    > 1 model unit of its true position also passed on mass, so in this study a
    > case passed exactly when it passed on position.

**Removed content in this section:**
- The sentence `"The figure sets each run's errors against the spread the filter claims for itself, which shows whether the two grow together, not by itself whether the filter is calibrated."` (added to `FORBIDDEN_CURRENT_CLAIMS` in `scripts/check_site_links.py` so it cannot return).
- `lost_sentence(study)`'s 12-of-12 three-standard-deviation claim on page 8 (unless kept with its weakness stated per Open Question 1).

### Section 4: "Verdict" (Minor #4)

- `reach_verdict_sentence(population)` (`src/clocks/_reach_figure.py`):
  **changed** to include the verdict band's nominal 95% Wilson interval (from
  `stratum_summary(population)`).
- Guard logic: checks whether `farthest.wilson_lower <= 0.5 <= farthest.wilson_upper`.
  - When the interval straddles 50% (as in the release: 33/64 = 52%, Wilson
    40% to 63%), appends `", leaving it open whether the true rate there is above half"`.
  - When `farthest.wilson_lower > 0.5` (possible in a synthetic test fixture),
    omits that clause so the prose never contradicts its interval.
- Sentence shape (on the committed release):
  > In this sample, the farthest band in which most cases passed was 3.17 to
  > 4.00 head circumradii, where 33 of 64 passed (52%, 95% Wilson interval 40%
  > to 63%), leaving it open whether the true rate there is above half; the
  > largest median direction error in any band was 6.7°.
- The surrounding fixed prose in Verdict stays concise and adds one short
  clause summarizing the uncertainty lesson (that claimed spreads widen across
  range but shrink against the prior boundary at far range, and 95% intervals
  under-cover in the middle bands on this population).

### Explicit disposition of all Minor and Suggestion page-8 items from `track-c-verified.md`

| Verified report # | Issue | Decision | Why |
|---|---|---|---|
| #4 (Minor) | Verdict band is a majority by 1 case (33/64, Wilson 40–63%); no interval on page 8 | **Include** | Directly prevents over-reading a 1-case majority; computed from existing `stratum_summary`, costs zero build time. |
| #5 (Suggestion) | Preregistered stratified-bootstrap interval omitted on Reproducibility | **Exclude** | Hard constraint: `src/clocks/_population_study.py` is frozen and must not change; omission is already disclosed and pinned. |
| #6 (Minor) | Signal figure omits mass (`0.080`) and direction; compares max of 26 contrasts against 1-contrast `1σ` | **Include** | Clarifying `"differential signal (M = 0.080)"`, `"one contrast’s noise s.d."`, and the caption fixes the ambiguity cleanly without introducing matched-filter / $\sqrt{26}\sigma$ jargon. |
| #7 (Minor) | Range figure: no y units, linear x on geometric grid, median-vs-s.d. 0.67–0.89 calibration ratio, far-range bias | **Include** | Log x-axis and `(model units)` y-labels eliminate unit confusion and match `reach_figure`; lead-in prose notes the 0.67–0.89 median-to-s.d. ratio; paired figure + saturation prose expose the bias. |
| #8 (Suggestion) | Mass baseline (`0.05`) uses population bounds the filter lacks (`0.0775` passes 212/384 vs filter 278/384) | **Include** | One extra clause in `population_mass_sentence` makes the comparison fair and shows the filter does beat its own prior midpoint on mass. |
| #9 (Minor) | `reach_figure` linear y-axes flatten near bands; pass rule not shown | **Partial** | Switch top panel (`direction error`) to log y-axis so bands 0–1 are readable. Keep bottom panel linear because it now shows signed error crossing zero. Do not draw a 1-D pass line because the 3-D pass sphere couples angle and distance. |
| #10 (Minor) | `summarize` median test gap (`median_low` and `mean` mutants survive) | **Include** | Small, targeted addition to `tests/test_echo_study.py` (even-sized asymmetric fixture + direct check of `median-spread` on committed data). |
| #11 (Minor) | Rendered-page regex checks match shape only; `coda_table` unchecked | **Exclude** | Verified report rates risk low (no Quarto freeze; sentence functions unit-tested on committed data); refactoring `EXPECTED_PROSE` site-wide is a separate track. |
| #12 (Minor) | `assets/echolocation_population_study.json` has no content pin; 11/12 IQRs unpinned | **Include** | Pinning the release's SHA-256 in `tests/test_generated_assets.py` does not touch the frozen file, and pinning all 6 bands' direction and signed-distance IQRs in `tests/test_reach_figure.py` is cheap and tight. |
| #14 (Suggestion) | Range study shares observation/inference seed and reuses 400–411 across ranges | **Exclude** | `assets/echolocation_range_study.json` is a frozen block-400 record; changing seeds would require a new reserved-block run. |

## Reader-facing changes: Page 5 (`site/story/point-or-blob.qmd`)

### What stays unchanged

- Opening paragraph ("Is it even a point?") and `density_figure` (checked by
  `check_site_story.py` and `test_the_cloud_size_in_the_prose_is_the_archives`).
- "What spreading the mass does to clocks" and its equal-mass spreading plot.
- "Two widths, nearly the same rates", `twin_profiles_figure`, and
  `twin_gap_sentence` (kept intact so existing readers see the two Gaussian
  bell curves and absolute tick rates clearly without 1-pixel marker collisions).
- "A ridge in the final cloud", `ridge_figure`, `ridge_sentence`, and the
  closing hand-off paragraph to page 6 (checked by `check_site_story.py`).

### New subsection: "Could a point mass pass for this blob?"

Placed immediately after the closing paragraph of "Two widths, nearly the same
rates" ("The twin is one Gaussian against another, which is all this model can
draw...") and before "## A ridge in the final cloud".

**1. Build-time computation (`src/clocks/_blob_figures.py`):**

- New frozen dataclass `PointImpostor`:
  - `position: float` (solved `x`)
  - `mass: float` (solved `M`)
  - `truth_position: float` (`mu` from `replay.arrays["true_params"]`)
  - `truth_mass: float` (`A * sigma * sqrt(2 * pi)` from `replay.arrays["true_params"]`)
  - `x_range: tuple[float, float]` (`replay.meta["prior_ranges"][0]`, so
    `point_comparison_figure(impostor, colors)` needs only one data argument,
    matching `PRIVATE_FIGURE_INPUTS`)
  - `clock_x: NDArray[np.float64]`
  - `point_gaps: NDArray[np.float64]` (`(point_rates - truth_rates) / noise_std`)
  - `twin_gaps: NDArray[np.float64]` (`(twin_rates - truth_rates) / noise_std`)
  - `point_joint_gap: float` (`||point_gaps||_2`)
  - `twin_joint_gap: float` (`||twin_gaps||_2`)
  - `n_observations: int`
- New function `best_fit_point(replay: Replay) -> PointImpostor`:
  - Starts from `(true_mu, truth_mass)` and minimizes
    `(clock_rates(MassConfig([[x]], [M]), clocks) - truth_rates) / noise_std`
    in least squares using `scipy.optimize.least_squares` with tight
    tolerances (`xtol=1e-14, ftol=1e-14, gtol=1e-14`) and bounds
    `x in [x_low, x_high]`, `M > 0`. (Measured runtime: ~3 ms; deterministic,
    no RNG.)
  - Loud guards (every one fails with `ValueError` and a clear message):
    - `result.success` is `True`;
    - optimality norm (`result.optimality`) `< 1e-10`;
    - solved `x` lies strictly inside the replay's `prior_ranges[0]` and `M > 0`;
    - solved point passes `clock_rates(point, clocks)` without raising
      `PhysicsDomainError` (strict weak-field validity at all five clocks).
- Page 5's setup cell builds `point_impostor = best_fit_point(replay)` **once**
  and passes that single object to the new figure and sentence functions
  (matching page 7's one-shared-object pattern in `_impersonator.py`).

**2. New figure — `point_comparison_figure(impostor: PointImpostor, colors: Palette)` (`src/clocks/_blob_figures.py`):**

- Size: `7.5 × 4.2` inches (height 420 CSS px), single panel:
  - x-axis: `"position along the track"`, limits matching `replay.meta["prior_ranges"][0]`
    (`[-8, 8]`), ticks at the five clocks `[-6, -3, 0, 3, 6]`.
  - y-axis: `"rate minus truth (one-reading noise σ)"`, linear scale spanning
    roughly `[-1.15, +1.15]` (computed symmetrically from
    `max(1.15, 1.15 * max(|twin_gaps|, |point_gaps|))`).
  - Horizontal dashed zero line (`colors.truth`, `linestyle="--"`,
    `gid="truth-zero"`), marking exact agreement with the true Gaussian blob.
  - Outer shaded band from `-1` to `+1` (`colors.threshold`, `alpha=0.10`,
    `linewidth=0`, `zorder=0`, `gid="one-reading-band"`), labeled
    `"±1 single-reading noise"`.
  - Inner shaded band from `-1/sqrt(n_obs)` to `+1/sqrt(n_obs)` (`±0.129` for
    60 readings; `colors.ordered[0]`, `alpha=0.18`, `linewidth=0`, `zorder=1`,
    `gid="mean-reading-band"`), labeled `"±1 s.e. of 60 readings"` (formatted
    from `impostor.n_observations`).
  - At each clock position `c` in `clock_x`, two slightly offset vertical stems
    from `0` to the signed residual (offset `±0.22` along the track so markers
    never overlap):
    - Left (`c - 0.22`): **Gaussian twin (`σ = 1`)**, `colors.belief_alt`,
      dashed stem (`gid="twin-stems"`) topped with open diamond `"D"`
      (`gid="twin-gaps"`, matching `twin_profiles_figure`).
    - Right (`c + 0.22`): **best-fit point mass**, `colors.belief`, solid stem
      (`gid="point-stems"`) topped with filled circle `"o"` (`gid="point-gaps"`).
  - A small marker on the x-axis (`y = 0`, `x = true_mu = 1.5`, `colors.truth`,
    marker `"v"` or thin tick + label `"blob centre"`, `gid="truth-centre"`) so
    the reader also sees that the blob sits halfway between the clocks at `0`
    and `3`.
  - Legend in `loc="lower left"` or `"upper left"` (clear of the stems).
- **What the reader sees:** at all five clocks, both impostors stay well inside
  the `±1` single-reading noise band, and at *every single clock* the actual
  point mass has a shorter stem than the Gaussian twin. Against the narrower
  60-reading band, however, four of the five clocks sit clearly outside, showing
  how 60 repeated readings tell both apart from the blob.

**3. New computed sentences (`src/clocks/_blob_figures.py`):**

- `point_impostor_sentence(impostor: PointImpostor) -> str`:
  - Guards: asserts `impostor.point_joint_gap < impostor.twin_joint_gap` and
    checks whether `np.all(np.abs(impostor.point_gaps) < np.abs(impostor.twin_gaps))`
    (printing `"at every one of the 5 clocks"` only when true; otherwise omits
    that clause).
  - Sentence shape:
    > An actual point mass comes even closer than the Gaussian twin. The
    > closest point mass to the truth’s rates at these five clocks sits at
    > x = 1.50 with mass 0.0510 (against the blob’s centre of 1.5 and total
    > mass of 0.0501): its largest one-clock gap is 0.49 noise standard
    > deviations, at x = 6, and its distance across all 5 clocks is 0.75 noise
    > standard deviations, against 0.52 and 0.82 for the twin — closer at every
    > one of the 5 clocks.
- `point_repeated_readings_sentence(impostor: PointImpostor) -> str`:
  - Computes `point_mean_sep = impostor.point_joint_gap * sqrt(n_obs)` (`5.8`)
    and `twin_mean_sep = impostor.twin_joint_gap * sqrt(n_obs)` (`6.3`).
  - Sentence shape:
    > On one reading, neither the point mass nor the twin stands out from the
    > noise; averaged over the demo’s 60 independent readings, their predicted
    > rate vectors sit 5.8 and 6.3 standard errors apart from the truth.
- Followed by one fixed plain-language scope sentence:
  > The density demo above searches only Gaussian profiles inside its prior
  > box, so it never pits a point mass against a blob; comparing models of
  > different shapes takes model comparison, which comes two pages later.

**Removed content on page 5:** none (only the transition sentence at the end of
"Two widths, nearly the same rates" is checked so it flows smoothly into the
new subsection).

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
  diagnostic asset (~180 KB).
- `src/clocks/_uncertainty_diagnostic.py` — private library module: case runner,
  strict JSON reader/validator, release-mean cross-check, per-band coverage
  summaries, `coverage_figure`, and the three coverage sentence functions.
  Imports `matplotlib` lazily inside `coverage_figure` (never at module import
  time), so `spawn` workers never start Matplotlib.
- `scripts/run_echolocation_uncertainty_diagnostic.py` — thin CLI with two
  subcommands: `record` and `reproduce`.

### Production (`record`)

`run_diagnostic_case(truth_position, truth_mass, observation_seed, inference_seed,
controls)` in `src/clocks/_uncertainty_diagnostic.py`:

1. Validates seeds and geometry with `clocks._scenarios`'s existing helpers
   (`_nonnegative_seed`, `_validate_echolocation_truth`).
2. Runs the exact same observation simulation and particle filter update loop
   as the population study (`_simulate_echolocation_observations`,
   `build_echolocation_filter`, `for obs in contrasts: pf.update(obs)`).
3. Extracts from `pf.estimate()` and `pf.state`:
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
matching the release environment, after Stage 1 code + tests pass review and CI):

```sh
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py record \
  --revision <SHA> --workers 5
```

Preconditions checked before any worker starts:
- Clean git tree (`git status --porcelain --untracked-files=normal` empty);
- `HEAD == <SHA>` (40 lowercase hex characters);
- `assets/echolocation_population_manifest.json` and
  `assets/echolocation_population_study.json` tracked by git and valid;
- `assets/echolocation_population_uncertainty.json` does not exist (published
  via no-replace publication: temp file -> fsync -> `os.link` -> unlink ->
  dir fsync).

Post-run cross-check before writing:
- Computes `max_mean_diff_vs_release` across all `384 × 4` posterior mean
  coordinates against the loaded frozen `assets/echolocation_population_study.json`.
- Refuses to publish if `max_mean_diff_vs_release > 1e-12` (measured on the
  release platform: `0.0`).
- Validates the serialized JSON bytes with `load_uncertainty_diagnostic(...)`
  before linking into `assets/echolocation_population_uncertainty.json`.
- Expected runtime: ~4–5 minutes on 5 workers (matching the 268 s release).

### Schema (`assets/echolocation_population_uncertainty.json`, schema version 1)

Strict JSON: duplicate keys and non-finite constants (`NaN`, `Infinity`) are
rejected; missing or unknown keys are rejected at every level; strict types
(`int` never `bool`, `float` finite never `int`/`bool`). Nothing derived (no
band counts, percentages, or Wilson intervals) is stored.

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
  - `max_mean_diff_vs_release`: finite float `>= 0.0` (verified by loader to
    equal the actual max coordinate difference between stored `mean`s and
    `release.cases[i].mean`, and `<= 1e-12` for `status == "diagnostic"`)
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

### Verification, reproduce check, and content pins

1. **Reproduce subcommand:**
   ```sh
   OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
     uv run --locked scripts/run_echolocation_uncertainty_diagnostic.py reproduce \
     --output "<path>"
   ```
   - Runs on the same six `DIAGNOSTIC_CASE_IDS` (`s00-c000` through `s05-c000`)
     by default, or `--cases <id,...>`, with the same clean-tree and
     outside-`assets/` output preconditions as `run_echolocation_population.py`.
   - Writes a `status: "reproduction"` JSON via no-replace publication, prints
     per-case differences against `assets/echolocation_population_uncertainty.json`
     (`mean`, `std`, `radial_95_lower/upper`, `marginal_95_lower/upper`,
     coverage flags, `ess`, `distinct`), reports completeness, and exits `0`.
   - Takes ~6 seconds on the recording machine; its output is posted on the
     pull request (matching PR #32's record).
2. **Content pins (`tests/test_generated_assets.py`):**
   - `POPULATION_RELEASE_HASH`: pins raw SHA-256 of
     `assets/echolocation_population_study.json` (closing verified report
     Minor #12 without touching the frozen file).
   - `POPULATION_UNCERTAINTY_HASH`: pins raw SHA-256 of
     `assets/echolocation_population_uncertainty.json` and verifies its
     `release_sha256 == POPULATION_RELEASE_HASH`, `status == "diagnostic"`,
     `len(cases) == 384`, and `max_mean_diff_vs_release == 0.0`.
3. **CI load and summary verification (`tests/test_uncertainty_diagnostic.py`):**
   - Runs in default `uv run --frozen pytest` (<50 ms, no inference rerun):
     loads all 384 cases via `read_uncertainty_diagnostic`, confirms every
     interval bound, coverage flag, and mean match against the frozen release,
     and pins the per-band radial and mass 95% counts and mass-split totals.
   - Adds `"assets/echolocation_population_uncertainty.json"` to
     `.github/workflows/site-check.yml` (`on.pull_request.paths`) and
     `tests/test_site_check_workflow.py`.

### Disclosure on `site/reproduce/reproducibility.qmd`

All provenance and protocol language lives on `reproducibility.qmd` (never on
story pages, which are guarded by `PROVENANCE_VOCABULARY` in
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
     computed at the `demo_density` archive's five clocks by nonlinear least
     squares on `clock_rates` (`best_fit_point` in `src/clocks/_blob_figures.py`),
     with no inference run.
   - *Watch `EXPECTED_CLAIMS` word counts:* `Claim("twin", "sec-figures", "p",
     4, inside=3)` counts every occurrence of the word `"twin"` on the page;
     either avoid repeating `"twin"` in the new sentence (e.g., refer to "the
     two profiles above") or update `Claim.inside`/`Claim.shown` and the
     rendered fixture deliberately.
3. **`**Echolocation range study.**` subsection** (`#sec-figures`):
   - Leave the existing block-400 protocol and summary sentences untouched.
   - Add one sentence noting that the paired error-against-spread figure on
     Gravitational Echolocation is drawn from the same certified block-400
     records in `assets/echolocation_range_study.json`.
4. **New sibling subsection `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}`**
   placed immediately after `### Echolocation population study {#sec-population-study}`
   and before `## Locked Python dependencies`:
   - Keeps `#sec-population-study` and its pinned `POPULATION_DEPARTURES`
     paragraph completely intact.
   - Discloses clearly:
     - The preregistered population release (`assets/echolocation_population_manifest.json`,
       `assets/echolocation_population_study.json`, `scripts/run_echolocation_population.py`,
       `src/clocks/_population_study.py`) is frozen and unchanged; it did not
       store posterior spreads or credible intervals.
     - `assets/echolocation_population_uncertainty.json` is a separate,
       **post-release diagnostic** computed from the same frozen 384-case
       manifest and controls after the release was inspected; it is not a
       preregistered endpoint and does not replace the release.
     - Records that all 384 posterior means reproduced the frozen release on
       the recording machine (`max_mean_diff_vs_release = 0`), linking the
       stored intervals to the same posterior clouds, and states the same
       cross-platform floating-point drift limit as the population study.
     - Gives the `reproduce` command on the six diagnostic cases, its runtime,
       and the PR record; notes that both the frozen release and the diagnostic
       asset are pinned by SHA-256 in CI.
   - Never uses the phrase `"exactly once"` (respecting
     `test_only_historical_records_still_say_exactly_once`).

## Modules, site files, and tests that change

### Library and scripts

| File | Change |
|---|---|
| `src/clocks/_reach_figure.py` | Switch `reach_figure` top panel to log y-axis and bottom panel to signed relative distance error + dashed zero line; add `signed_distance` quartiles to `BandErrors`; update `distance_sentence`; add `saturation_sentence`; update `population_mass_sentence` (nominal prior midpoint `0.0775` vs oracle `0.05`); update `reach_verdict_sentence` (nominal 95% Wilson interval with straddling-50% logic). |
| `src/clocks/_echo_study.py` | Upgrade `range_study_figure` (log x-axis with range ticks, `(model units)` y-axis labels); add `paired_spread_figure`, `paired_spread_sentence`, and `range_spread_sentence` (replacing `lost_sentence` on page 8, or updating `lost_sentence` per Open Question 1). |
| `src/clocks/_uncertainty_diagnostic.py` *(new)* | `DiagnosticCaseOutcome`, `DiagnosticCaseRecord`, `UncertaintyDiagnostic`, `BandCoverage`, `run_diagnostic_case`, `load_uncertainty_diagnostic`, `read_uncertainty_diagnostic`, `load_diagnostic_reproduction`, `compare_diagnostic_reproduction`, `band_coverage`, `coverage_figure` (lazy matplotlib import), `coverage_overall_sentence`, `coverage_bands_sentence`, `coverage_mass_split_sentence`. |
| `scripts/run_echolocation_uncertainty_diagnostic.py` *(new)* | CLI with `record --revision <SHA>` and `reproduce --output <path> [--cases ...]`, clean-tree guard, spawn pool, release-mean cross-check, no-replace publication. |
| `src/clocks/_blob_figures.py` | Add `PointImpostor`, `best_fit_point`, `point_comparison_figure`, `point_impostor_sentence`, `point_repeated_readings_sentence`. |
| `assets/echolocation_population_uncertainty.json` *(new)* | Committed 384-case post-release uncertainty diagnostic recorded once by the runner. |

*(Unchanged: `src/clocks/__init__.py`, `src/clocks/viz.py`,
`src/clocks/_population_study.py`, `scripts/run_echolocation_population.py`,
`assets/echolocation_population_manifest.json`,
`assets/echolocation_population_study.json`,
`assets/echolocation_range_study.json`, `assets/replays/demo_density.npz`,
`site/reproduce/architecture.qmd`, `README.md`.)*

### Site pages and workflows

| File | Change |
|---|---|
| `site/story/gravitational-echolocation.qmd` | Load `diagnostic` in setup cell; update `reach_figure` caption/alt and add `saturation_sentence(population)`; update signal cell labels/caption/alt (mass `0.080`, one-contrast noise s.d.); rewrite "Does it know when it's lost?" with upgraded `range_study_figure`, new `paired_spread_figure` + `paired_spread_sentence`, new `coverage_figure` + coverage sentences + link to `#sec-population-uncertainty`, and updated mass-check prose; update Verdict prose around `reach_verdict_sentence(population)`. |
| `site/story/point-or-blob.qmd` | Compute `point_impostor = best_fit_point(replay)` once in setup cell; add subsection "Could a point mass pass for this blob?" with `point_comparison_figure`, `point_impostor_sentence`, `point_repeated_readings_sentence`, and scope note. |
| `site/reproduce/reproducibility.qmd` | Update `site.yml` deploy bullet, `**Replay data.**` paragraph, and `**Echolocation range study.**`; add `### Echolocation population uncertainty diagnostic {#sec-population-uncertainty}`. |
| `.github/workflows/site-check.yml` | Add `"assets/echolocation_population_uncertainty.json"` to `on.pull_request.paths`. |

### Site checks and test suite

| File | Change |
|---|---|
| `scripts/check_site_figures.py` | Update `EXPECTED_FIGURES` (Page 5: add `Fig("plot", 420)`; Page 8: add two `Fig("plot", 420)` entries); update `EXPECTED_ALT` for changed and new plots; update `EXPECTED_PROSE` patterns (`_DISTANCE`, new `_SATURATION`, `_RANGE_SPREAD`, `_PAIRED_SPREAD`, `_COVERAGE_OVERALL`, `_COVERAGE_BANDS`, `_COVERAGE_MASS_SPLIT`, `_POPULATION_MASS`, `_REACH_VERDICT`, `_POINT_IMPOSTOR`, `_POINT_REPEATED`); update `EXPECTED_CLAIMS` (`_DEPLOY_ITEM`, `_REPLAY_FIGURES`, plus new claim for `#sec-population-uncertainty` if desired). |
| `scripts/check_site_links.py` | Add `CONTRACT` row `("content", "story/gravitational-echolocation.html", "reproduce/reproducibility.html", "sec-population-uncertainty")`; add `"sets each run's errors against the spread"` (and `"noise of one observation"`) to `FORBIDDEN_CURRENT_CLAIMS`. |
| `tests/test_uncertainty_diagnostic.py` *(new)* | Unit tests killing named mutants: strict JSON/type/bound validation, flipped `radial_95_covered`/`marginal_95_covered`/`covered_3sigma` flags rejected, `max_mean_diff_vs_release` mismatch rejected, release-mean mismatch rejected, lazy `matplotlib` import check in fresh interpreter, coverage band counts & mass-split exact checks on committed file, figure artists/scales/palette in both themes, sentence guards on synthetic fixtures, `@pytest.mark.slow` test running `run_diagnostic_case` on a non-release truth. |
| `tests/test_run_echolocation_uncertainty_diagnostic.py` *(new)* | CLI precondition tests (dirty tree, wrong HEAD, missing release, existing target, `--output` inside `assets/`, unknown/duplicate `--cases`), release-mean divergence refusal, no-replace publication, reproduction comparison output. |
| `tests/test_reach_figure.py` | Update for log top y-axis, signed bottom panel + zero line, signed `distance_sentence`, `saturation_sentence` + guard tests, updated `population_mass_sentence` (nominal midpoint `0.0775` and guard tests), updated `reach_verdict_sentence` (Wilson interval and both straddling/non-straddling branches); pin all 6 bands' direction and signed-distance IQRs independently (closing Minor #12). |
| `tests/test_echo_study.py` | Update `range_study_figure` tests for log x-axis and `(model units)` y-labels; add even-sized asymmetric fixture for all four `summarize` medians and direct check of `median-spread` on committed study (closing Minor #10); add tests for `range_spread_sentence`, `paired_spread_figure` (both panels, log-log scales, diagonal line, 3 range groups, palette compliance in both themes), and `paired_spread_sentence` (correlation values, 6.1 min/max pair, sign guards). |
| `tests/test_blob_figures.py` | Add unit tests for `best_fit_point` (independent residual check against `clock_rates`, optimality check, shifted-clock synthetic replay killing hardcoded constants, loud failure guards for weak-field violation and out-of-box solution), `point_comparison_figure` (both bands, 5 clocks × 2 offset stems, truth centre mark, palette in both themes), `point_impostor_sentence` (exact copy on archive + branch when point isn't closer at every clock), and `point_repeated_readings_sentence` (scales with `sqrt(n_observations)` when `n_observations` changes, killing hardcoded `5.8`/`6.3`). |
| `tests/test_generated_assets.py` | Add `POPULATION_RELEASE_HASH` and `POPULATION_UNCERTAINTY_HASH` pins + tests; update `DEPLOY_SOURCE_COUNTS`, `_deploy_item`, `REPLAY_DATA_ENDING`, and `test_the_range_caption_counts_the_studys_runs_and_ranges` (caption wording for log axis / medians). |
| `tests/test_site_figure_style.py` | Register `clocks._uncertainty_diagnostic` and `clocks._echo_study` in `PRIVATE_FIGURE_MODULES` (the latter so `paired_spread_figure` resolves alongside `clocks.viz.range_study_figure`) and register `src/clocks/_uncertainty_diagnostic.py` in `LIBRARY_DRAWING_MODULES`; register `paired_spread_figure`, `coverage_figure`, and `point_comparison_figure` in `PRIVATE_FIGURE_HEIGHTS` and `PRIVATE_FIGURE_INPUTS`; update `PAGE_CELLS`, `PAGE_EXPRESSIONS`, `PAGE_SENTENCES`, `PROSE_NUMBERS` (for signal caption literals), `_population_subsection` boundary (`### Echolocation population uncertainty diagnostic`), and page-8 section tests (`test_page_8_figure_words_are_the_data`, `test_page_8_mass_check_is_qualified`, `test_page_8_range_study_paragraph_is_the_studys`, `test_page_8_verdict_is_a_sample_result`). |
| `tests/test_site_check_workflow.py` | Add `"assets/echolocation_population_uncertainty.json"` to `test_site_check_runs_when_the_figure_data_change`. |
| `tests/test_check_site_figures.py`, `tests/test_check_site_claims.py`, `tests/test_check_site_copies.py`, `tests/_rendered_claims.py`, `tests/data/reproducibility-render.html` | Update Page 8 sentence fixture (`_LOST` → `_RANGE_SPREAD`), update `reproducibility-render.html` and claim fixtures to match the updated `reproducibility.qmd` render. |

## Approaches considered

### 1. Sourcing the population 95% coverage numbers

- **Approach A (chosen): Separate committed post-release diagnostic asset
  (`assets/echolocation_population_uncertainty.json`)** generated once from the
  frozen manifest by a dedicated runner, cross-checked against the frozen
  release's posterior means, content-pinned, with a 6-case `reproduce` command
  and Reproducibility disclosure.
  - Keeps all four frozen population-study files strictly untouched, adds
    `< 20 ms` to site builds, and proves via `max_mean_diff_vs_release == 0`
    that the intervals belong to the exact same 384 posterior clouds as the
    published pass rates.
- **Approach B (rejected): Compute coverage at site build time (full 384 cases
  or a 48-case subset).**
  - All 384 cases would add 5–20 minutes to every CI site render (threatening
    the 15-minute job timeout) and expose published numbers to Linux BLAS
    drift. A 48-case subset is too noisy (in the original review it gave 79%
    against the true 88.8%).
- **Approach C (rejected): Run a new `study_version: 2` population study
  replacing v1.**
  - Disproportionate protocol overhead for adding uncertainty diagnostics of
    the same frozen run, and would force duplicating or superseding the
    already-published v1 figures and provenance record.

### 2. Showing paired error-vs-spread and coverage on page 8

- **Approach A (chosen): Three focused figures in "Does it know when it's
  lost?"** — upgraded `range_study_figure` (across-range medians and pass
  limits), new `paired_spread_figure` (run-level error vs claimed spread,
  highlighting ranges 6.1 and 8.0), and new `coverage_figure` (population 95%
  radial and mass coverage by band against the 95% line).
  - Each plot answers one question from one dataset; preserves the public
    `clocks.viz.range_study_figure` contract; makes the far-range negative
    slope visually unmistakable without crowding two unrelated studies into one
    figure.
- **Approach B (rejected): Replace `range_study_figure` on page 8 with a paired
  scatter plot.**
  - Removes the across-range pass-count and tolerance view that links to
    Reproducibility's block-400 record, and obscures the contrast between
    across-range spread growth (67-fold) and within-range inversion.
- **Approach C (rejected): Plot `error / spread` ratio against range inside
  `range_study_figure`.**
  - Hides the mechanism: a high `error / spread` ratio does not distinguish a
    large error at typical spread from a large error whose claimed spread
    actually *shrank* against the prior wall. Plotting `error` directly against
    `claimed spread` makes the negative slope immediately visible.

### 3. Adding the point-mass comparison on page 5

- **Approach A (chosen): Dedicated subsection and residual plot
  (`point_comparison_figure`) solved at build time (~3 ms) with
  `best_fit_point(replay)`, keeping `twin_profiles_figure` intact.**
  - Avoids the measured 0.9–2.1 px collision between twin and point mass on
    `twin_profiles_figure`'s absolute-rate panel and avoids plotting a Dirac
    delta on a continuous mass-density axis; shows at a glance that the point
    mass is closer at every clock (0.75 vs 0.82) while also displaying both
    the 1-reading and 60-reading noise bands.
- **Approach B (rejected): Overlay a third marker and vertical stem directly on
  `twin_profiles_figure`.**
  - Unreadable marker overlap at 750×540 and conceptually awkward y-axis mixing
    a point mass with finite line densities.
- **Approach C (rejected): Add an SMC Bayes-factor comparison of point mass vs
  Gaussian blob on page 5.**
  - Out of scope, introduces model comparison two pages before page 7 develops
    evidence, and would require either slow build-time SMC runs or a new
    committed study archive.

## Risks and build-time budget

### Build-time budget (Quarto 1.11.9 CI render)

Current CI site render (`site-check.yml`, 15-minute timeout) takes ~5 minutes,
dominated by clip rendering.

| Addition | Computation at build time | Measured / estimated cost |
|---|---|---|
| Page 5 `best_fit_point(replay)` | 2-parameter `least_squares` on 5 clocks (`clock_rates`) | ~3 ms (measured) |
| Page 5 `point_comparison_figure` (light + dark) | 2 Matplotlib renders (750×420) | ~0.25 s |
| Page 8 `reach_figure` + `range_study_figure` + signal updates | Same data, axis/label changes only | 0 s delta |
| Page 8 `paired_spread_figure` (light + dark) + sentence | Reads already-loaded 72-run JSON, 2 renders (750×420) | ~0.25 s |
| Page 8 `read_uncertainty_diagnostic` + `coverage_figure` (light + dark) + 3 sentences | Parses + validates ~180 KB JSON (384 cases), 2 renders (750×420) | ~0.30 s |
| **Total added CI site-build time** | **Zero SMC runs at build time** | **< 1.5 s** |

Offline one-time developer cost before committing the diagnostic asset: ~4–5
minutes for `record` (5 workers) and ~6 seconds for the 6-case `reproduce` check.

### Technical and maintenance risks

1. **Cross-platform BLAS drift during `record`.** If `record` were run on a
   different architecture or BLAS build than the original macOS arm64 release,
   particle resampling paths could diverge and fail the `max_mean_diff_vs_release
   <= 1e-12` gate. *Mitigation:* record on the same macOS arm64 environment
   with single-threaded BLAS variables (`OMP_NUM_THREADS=1`, etc.), matching
   the verifier's rerun which achieved `0.0` difference across all 384 cases;
   CI validates the committed JSON without rerunning inference.
2. **Stale rendered-claim fixtures (`tests/data/reproducibility-render.html` and
   `tests/test_check_site_claims.py` / `test_check_site_copies.py`).** Editing
   `reproducibility.qmd`'s deploy bullet or `**Replay data.**` paragraph will
   fail `test_check_site_claims.py` and `test_check_site_copies.py` unless the
   cut HTML fixture and `EXPECTED_CLAIMS` are regenerated/updated in lockstep,
   and adding the word `"twin"` anywhere else on `reproducibility.qmd` breaks
   `Claim("twin", ..., 4, inside=3)`. *Mitigation:* update `reproducibility-render.html`
   from a real Quarto 1.11.9 render of the edited page and run the full test
   suite plus all three site-check scripts before merge.
3. **Stale source pins in `tests/test_site_figure_style.py` and
   `tests/test_generated_assets.py`.** Both files pin exact cell ASTs
   (`PAGE_CELLS`), inline expression lists (`PAGE_EXPRESSIONS`), prose literals
   (`PROSE_NUMBERS`), caption substrings, `DEPLOY_SOURCE_COUNTS`, and
   `PROVENANCE_VOCABULARY`. *Mitigation:* the table above enumerates every pin
   so the implementation plan updates each explicitly rather than loosening
   guards.
4. **Visual legibility in light and dark themes.** `paired_spread_figure` has
   72 dots across three range groups on log-log axes, and `point_comparison_figure`
   has two nested shaded bands plus paired offset stems. *Mitigation:* inspect
   both light and dark rendered PNGs before finalizing label placement and
   legend anchors, and run `off_palette` and artist-visibility checks in unit
   tests.
5. **Log y-axis on `reach_figure`'s direction panel with synthetic zero-angle
   tests.** Existing tests in `tests/test_reach_figure.py` pass synthetic
   studies where `mean[:3]` could equal `truth_position` (angle `0.0`).
   *Mitigation:* audit existing fixtures in `tests/test_reach_figure.py` and
   `_population_fixtures.py` so figure-drawing fixtures use strictly positive
   angles, while `reach_figure` fails loudly with a clear `ValueError` if any
   plotted angle is `<= 0`.

## Open questions for the owner

1. **The 3 s.d. check on page 8 — replace it, or keep it alongside its
   weakness?**
   - *Recommendation:* replace it on page 8 with the 384-case population 95%
     coverage check (leaving the frozen 12/12 block-400 record on
     Reproducibility), so general readers see one clear coverage definition
     instead of two.
   - *Alternative:* keep one computed sentence right after `range_study_figure`
     stating the 12/12 3 s.d. pass at 8 circumradii and immediately explaining
     why it cannot fail (all 12 mass intervals exceed the prior's 0.15 cap, and
     a data-free prior-only guess also scores 12/12).
2. **Three plots in "Does it know when it's lost?" (`range_study_figure` +
   `paired_spread_figure` + `coverage_figure`), or two?**
   - *Recommendation:* keep all three plots (five plots plus one clip on page 8
     total): `range_study_figure` shows the across-range 67-fold rise and pass
     limits, `paired_spread_figure` exposes the within-range inversion, and
     `coverage_figure` shows real population 95% coverage.
   - *Alternative:* move `range_study_figure` off page 8 (keeping it in
     `clocks.viz` / `scan_echolocation_range.py`) and show only
     `paired_spread_figure` and `coverage_figure` on page 8, stating the
     67-fold across-range rise in prose.
3. **Signal figure (page 8, Minor #6) — keep one curve (`M = 0.080`) or add a
   second curve for the lightest population mass (`M = 0.020`)?**
   - *Recommendation:* keep the single `M = 0.080` curve with clear labels
     (`"differential signal (M = 0.080)"`, `"one contrast’s noise s.d."`) and
     an explicit caption stating mass, direction, and the 1-of-26 noise
     reference.
   - *Alternative:* draw a second curve for `M = 0.020` (`colors.ordered[0]`),
     making the 4× signal span across the population's mass range directly
     visible (crossing the dashed line at 3.7 vs 7.0 circumradii).
4. **Page 5 `point_comparison_figure` — include the inner `±1/√60` 60-reading
   band on the plot, or keep only the `±1` single-reading band and state the
   60-reading separation in prose?**
   - *Recommendation:* show both bands (`±1` single-reading noise and `±1/√60`
     60-reading standard error), so the reader sees in one glance both why one
     reading cannot tell point from blob (0.75 vs 0.82) and why 60 readings
     separate them (5.8 and 6.3 standard errors).
