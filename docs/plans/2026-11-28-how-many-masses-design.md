# "How Many Masses?": seed spread and a one-mass case (design)

Status: draft for review. Track: the audit's C2 and S4 (`docs/audits/2026-11-17/README.md`), page 7 of the story.

## Intent

The page compares one-, two- and three-mass models by their SMC evidence. Today it reports one run's numbers as the result: the clip ends at about 40% for two masses and 60% for three, and the live cell ends near 74% for two. The audit (C2) showed both are draws from wide Monte Carlo noise. With the data fixed and only the inference seed varied, P(K=2) ranges from 0.11 to 0.84 over 30 seeds; 20,000-particle reference runs put it at 0.54 ± 0.04 at 80 observations.

The page also never shows Occam's razor doing its job. With a two-mass truth, K=1 loses by misfit, which is not the razor (story review, S4).

The owner's decision (2026-11-18), restated in this track's kickoff:
- keep the scenario in which two and three masses are a toss-up;
- show the spread over inference seeds;
- add a one-mass case in which the simplest model visibly wins.

The build approach (below) was chosen on 2026-11-28 ("dive in on your recommended").

**Success.** Every probability the page states is a median or a range over many seeds computed in the same build, or a high-particle reference, never one run's draw. The reader sees two things: the razor cutting (one mass), and the razor dull (two masses, where the data leave two and three near even odds and single runs scatter widely).

## Measurements behind this design

These were measured on 2026-11-28 by a throwaway probe, which is not committed. The setup was this page's clocks (five, at -6, -3, 0, 3 and 6, with `track_offset` 1.0), noise 0.005, prior x in (-8, 8) and M in (0.005, 0.15), and controls `ess_target` 0.8, `rejuvenation_steps` 2 and `proposal_scale` 2.38. The data seed was 42.

| Case | Observations | Particles | Inference seeds | P(K=1) median (range) | P(K=2) median (range) | P(K=3) median (range) | Wall time |
|---|---|---|---|---|---|---|---|
| One mass, x=1.5, M=0.05 | 80 | 2000 | 0–29 | 0.868 (0.746–0.908) | 0.111 (0.059–0.244) | 0.017 (0.004–0.071) | 38 s |
| One mass | 80 | 20000 | 100–103 | 0.853 (0.813–0.867) | 0.131 (0.099–0.173) | 0.016 (0.014–0.034) | 35 s |
| One mass | 25 | 400 | 0–29 | 0.743 (0.461–0.868) | 0.200 (0.087–0.528) | 0.052 (0.007–0.163) | 10 s |
| Two masses, the demo's truth | 80 | 2000 | 0–29 | 0.000 | 0.644 (0.244–0.817) | 0.356 (0.183–0.756) | 43 s |

- The audit's 20,000-particle references for two masses (`docs/audits/2026-11-17/probes/smc/k80_20000.txt`) give P(K=2) of 0.56, 0.42, 0.61 and 0.58 at seeds 2000–2003.
- The clip's own run (inference seed 42, from the committed archive) ends at P(K=2) = 0.399, which lies inside the 30-seed range.
- A single comparison at 80 observations and 2,000 particles takes about 1 s. At 20,000 particles it takes about 10–14 s.

## Approaches

- **A. Compute at site build time (chosen).**
  - The page's cells run the seeds and draw the figures, and the prose quotes numbers computed in the same build.
  - The site renders with `execute: cache: false` (`site/_quarto.yml`), so every build recomputes, and no stated number can go stale against the code.
  - It matches the page's existing "Run it live" cell.
  - Cost: about three more minutes per site build, well within `site-check.yml`'s 15-minute limit (render is about 5.5 min today) and the deploy jobs' limits.
- **B. A study script writing committed data**, like the echolocation range study (`scripts/scan_echolocation_range.py`, `assets/echolocation_range_study.json`), with tests pinning the prose to the file.
  - Bit-for-bit evidence, but a data file, a schema, a reproduction check and staleness tests, all for runs this cheap.
  - Rejected for simplicity.
- **C. A new one-mass demo with its own clip and archive.**
  - Adds a command, a replay and media to show what a static spread figure shows better: the claim is about many runs, and a clip shows one.
  - Rejected.

## Design

### Scenarios (fixed by this design)

- **Two masses.** Exactly the packaged demo's scenario (`clocks._demos.demo_model_comparison`): truth x = (-2.0, 3.0), M = (0.045, 0.030); 80 observations; data seed 42; 2,000 particles per candidate; the demo's controls and prior. The figure then shows the distribution that the clip's run is one draw from.
- **One mass.** The same clocks, noise, prior, controls, observation count, particle count and data seed, with truth x = 1.5, M = 0.05.
- **Candidates:** K = 1, 2, 3 in both cases.

### Seeds

- **Spread.** Inference seeds 0–29 (30 runs) per case, with the data fixed by data seed 42. The spread is the evidence estimator's Monte Carlo noise for this one dataset.
- **Reference.** Four runs at 20,000 particles per case, with inference seeds 100–103. They stand for what these data say, up to small residual noise. The figure and prose present them as a reference, not as truth.
- **Not varied:** the data seed. How often fresh data would mislead the comparison is a different question; see the non-goals.

### Code

- **A private module** (proposed name `clocks._model_study`) holds:
  - the two scenario definitions, built from the demo's constants, not copies of them;
  - a function that runs one case over a list of seeds at a particle count and returns the posterior over K, one row per seed;
  - a figure builder (proposed `model_spread_figure(...)`) that draws one case in the house style (`clocks._style`).
- **No public API change.** `clocks.__all__` and `clocks.viz.__all__` stay as 0.2.0 shipped them: the upgrade note is pinned exactly (`tests/test_api.py`, `UPGRADE_NOTE`). The page imports the private module, as `gravitational-echolocation.qmd` already imports `clocks._scenarios`. The builder confirms that the figure-style guards accept a builder outside `clocks.viz`. If they do not, the plan says how the guard changes.
- Whether the runs use a process pool is the builder's call, against the measured wall time.

### Figure, one per case

- The x axis is the candidate count (K = 1, 2, 3). The y axis is the posterior probability, from 0 to 1.
- Each seed's run is a dot; dots are spread sideways (jitter or beeswarm) so they do not overlap. A short bar marks the median.
- The four reference runs are a distinct marker per K, explained in the caption or a legend.
- The true K is named on its axis label.
- Light and dark renderings use the existing `renderings: [light, dark]` cell pattern, with `fig-cap` per rendering.
- Each figure gets `fig-alt` text naming what it shows (the site has none yet; adding it here is cheap and starts that site-wide choice).
- Both figures are added to `scripts/check_site_figures.py`'s `EXPECTED_FIGURES`, and the summary line's count changes accordingly.

### Page structure

The sections are kept in spirit, but the text is rewritten where its numbers change.

1. **"The question behind the question":** kept.
2. **New, the one-mass case.** All three models can fit one mass, since a spare mass can be parked somewhere faint.
   - The figure shows the staircase.
   - The prose states the medians and ranges over the 30 seeds, and the reference values, all computed in the build.
   - Then "Occam's razor, automatic" explains why, with its existing argument kept.
3. **The two-mass case.** K=1 is ruled out by misfit, not by the razor; between two and three, the razor is dull.
   - The clip stays and is framed as one run. Its final numbers come from the archive, as the Reproducibility page's pinned sentence already does.
   - Then the spread figure follows, showing where that run sits: the 30 seeds' range, and the reference near even odds.
   - The conclusion is in plain words: these data say "not one; two or three, about even", and one run can land anywhere in that range.
4. **Removed:**
   - the "Run it live" cell: the spread cells are the live runs now, code-folded as today;
   - the "Two runs, two answers" callout, which the spread replaces.
5. **The geometric note** (the second mass sits atop a clock at x = 3.0) is kept beside the two-mass case.

### Prose numbers and guards

- **Inline numbers.** Every probability in the new prose is an inline Python expression evaluated in the build (`` `{python} …` ``), rounded to two decimals. None is a literal.
- **The guards pin the source sentences, not rendered numbers.** A test reads the `.qmd` and asserts each new sentence's whole form, inline expressions included (decision C14's lesson from pull request 4: pin whole forms, not rule lists). Running the 30-seed study in the unit suite is not needed for that.
- **A slow test** runs one case at a small seed count, to check the module's shape and that the staircase holds (P(K=1) the largest for the one-mass case).
- **Existing prose guards on this page** (`tests/test_generated_assets.py`, `tests/test_site_figure_style.py`) are updated, not deleted. The clip's embed and caption stay pinned.

### Adjacent fix (audit T3)

- `tests/test_api.py::test_infer_model_comparison_returns_model_probabilities` asserts `best_model == 2` at one seed, a draw that 5 of 20 other seeds fail.
- It changes to what the method reliably delivers: P(K=1) < 1e-3, `best_model` in {2, 3}, and the probabilities summing to 1.
- Getting Started already says to read `best_model` as one run's answer (`site/reproduce/getting-started.qmd`), so its code stays.

## Goals, non-goals, anti-goals

- **Goals:**
  - the one-mass staircase;
  - the two-mass spread with a reference;
  - every stated probability computed in the build;
  - the T3 test fix.
- **Non-goals:**
  - varying the data seed;
  - the distinct-particle diagnostic (audit C3);
  - adapting rejuvenation to a target of accepted moves;
  - the story rewrite (page order, question titles, voice), which is its own track;
  - a new demo or clip;
  - any change to the inference code.
- **Anti-goals:**
  - a single seed's probability presented as the result;
  - a prose number that is a literal rather than computed;
  - the reference presented as truth;
  - the 2,000-particle median presented as the answer when the reference differs from it. At 80 observations the measured median, 0.64, sits above the references, 0.42–0.61, so the prose must say which is which.

## Constraints

- **House figure style**, light and dark renderings, and the figure contract (`scripts/check_site_figures.py`, `tests/test_site_figure_style.py`).
- **The public API is frozen at 0.2.0** (see Code).
- **Site build time** stays within the workflow time limits. The builder measures the page's render time locally and states it in the plan.
- **Cross-platform floating-point differences** (Mac arm64 against Linux x86-64; see the replay track's lesson) can move the last digits. The prose rounds to two decimals and claims nothing that depends on a third.
- **Public repo:** no local paths in committed files.

## Left to the builder (the plan settles each)

- The module and function names, and whether the runs use a process pool.
- The jitter or beeswarm choice, marker shapes and colors within the palette.
- The exact prose. It is held to the structure above and to the anti-goals.
- How the figure-style guard admits a private builder, if it needs to change.
