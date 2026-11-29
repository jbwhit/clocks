# "How Many Masses?": seed spread and a one-mass case (design)

Status: revised after Codex xhigh spec review rounds 1 (NOT YET at 6cf3123), 2 (NOT YET at 93ae6a0) 3 (NOT YET at 51fe7b7) and 4 (SOUND ENOUGH TO IMPLEMENT at 6c1aec0); trail on pull request #31. Track: the audit's C2 and S4 (`docs/audits/2026-11-17/README.md`), page 7 of the story.

## Intent

The page compares one-, two- and three-mass models by their SMC evidence. Today it reports one run's numbers as the result: the clip ends at 0.399 for two masses and 0.601 for three, and the live cell ends near 0.74 for two.

The audit (C2) showed both are draws from wide Monte Carlo noise. With the data fixed and only the inference seed varied over 30 seeds at 80 observations and 2,000 particles, P(K=2) spanned 0.18–0.84 in the audit's block (`docs/audits/2026-11-17/probes/smc/k80_2000.txt`) and 0.24–0.82 in this design's block (below).

The page also never shows Occam's razor doing its job. With a two-mass truth, K=1 loses by misfit, which is not the razor (story review, S4).

The owner's decision (2026-11-18), restated in this track's kickoff:
- keep the scenario in which two and three masses are a toss-up;
- show the spread over inference seeds;
- add a one-mass case in which the simplest model visibly wins.

The build approach (below) was chosen on 2026-11-28 ("dive in on your recommended").

**Success.** Every probability the page states is either a summary of many runs computed in the same build or an archive value labeled as one run; none is one run's draw presented as the result. The reader sees two things:
- **The razor cutting.** With one mass, the simplest model earns the highest estimated evidence in these runs, although the larger models can fit about as closely.
- **The runs not deciding.** With two masses, the ranking of two against three changes from run to run at both budgets. The exact posterior ranking is left open.

## Measurements behind this design

**How they were measured.** Every number here comes from `docs/plans/2026-11-28-how-many-masses-probe.py`, run on 2026-11-28 on macOS arm64 with Python 3.14.0, NumPy 2.4.2 and SciPy 1.17.1.
- The probe reuses the packaged demo's constants (`clocks._demos.demo_model_comparison`), so it shares the demo's:
  - five clocks, at -6, -3, 0, 3 and 6, with `track_offset` 1.0;
  - noise, 0.005;
  - prior, x in (-8, 8) and M in (0.005, 0.15);
  - candidates (1, 2, 3), with equal prior odds;
  - data seed, 42.
- It calls `simulate` and `infer` with the `InferenceConfig` defaults, which are the archive's controls: systematic resampling, `ess_target` 0.8, `rejuvenation_steps` 2 and `proposal_scale` 2.38.
- Only the inference seed varies.

| Case | Observations | Particles | Inference seeds | P(K=1) median (range) | P(K=2) median (range) | P(K=3) median (range) | Wall time |
|---|---|---|---|---|---|---|---|
| One mass, x=1.5, M=0.05 | 80 | 2000 | 0–29 | 0.868 (0.746–0.908) | 0.111 (0.059–0.244) | 0.017 (0.004–0.071) | 38 s |
| One mass | 80 | 20000 | 100–103 | 0.853 (0.813–0.867) | 0.131 (0.099–0.173) | 0.016 (0.014–0.034) | 35 s |
| Two masses, the demo's truth | 80 | 2000 | 0–29 | 0.000 | 0.644 (0.244–0.817) | 0.356 (0.183–0.756) | 42 s |
| Two masses | 80 | 20000 | 100–103 | 0.000 | 0.611 (0.336–0.665) | 0.389 (0.335–0.664) | 38 s |

- **The four two-mass runs at 20,000 particles** give P(K=2) of 0.665, 0.336, 0.600 and 0.622. A tenfold particle budget does not settle two against three in these runs.
  - The audit's four at seeds 2000–2003 (`k80_20000.txt`) gave 0.563, 0.415, 0.612 and 0.584, a different block, not used by this design.
  - The audit's `0.54 ± 0.04` is a standard error of a four-run mean. It does not bound the error against the exact posterior.
- **The four one-mass runs at 20,000 particles** stay within the 30-run range at 2,000.
- **The clip's own run** (inference seed 42, read from `assets/replays/demo_model_comparison.npz`) ends at P(K=2) = 0.3990 and P(K=3) = 0.6010. That is inside the 30-run range for both.
- **Run time.** A single comparison at 80 observations and 2,000 particles takes about 1.3 s; at 20,000 particles, about 10 s.

## Approaches

- **A. Compute at site build time (chosen).**
  - The page's cells run the seeds and draw the figures, and the prose quotes numbers computed in the same build.
  - The site renders with `execute: cache: false` (`site/_quarto.yml`), so every build recomputes, and no stated summary can go stale against the code.
  - It matches the page's existing "Run it live" cell.
  - Cost: the table's wall times sum to about 2.5 minutes, plus render overhead, per site build. The site's two render jobs allow 15 minutes (`site-check.yml`, `site.yml`), and render takes about 5.5 min today.
- **B. A study script writing committed data**, like the echolocation range study (`scripts/scan_echolocation_range.py`, `assets/echolocation_range_study.json`), with tests pinning the prose to the file.
  - Bit-for-bit evidence, but a data file, a schema, a reproduction check and staleness tests, all for runs this cheap.
  - Rejected for simplicity.
- **C. A new one-mass demo with its own clip and archive.**
  - Adds a command, a replay and media to show one run, when the claim is about many runs.
  - Rejected.

## Design

### Scenarios (fixed by this design)

- **Two masses.** Exactly the packaged demo's scenario: truth x = (-2.0, 3.0), M = (0.045, 0.030), 80 observations, data seed 42, and the demo's prior and controls. The figure then shows the distribution that the clip's run is one draw from.
- **One mass.** The same clocks, noise, prior, controls, observation count and data seed, with truth x = 1.5, M = 0.05.
- **Built from the demo's constants.** Both scenarios read the demo's constants and `scenario()`, never copies of them, as the probe does.
- **Candidates:** K = 1, 2, 3 in both cases, with equal prior odds.

### Runs and what they show

- **Main runs.** 30 runs per case at 2,000 particles (the clip's budget), with inference seeds 0–29 on the fixed data.
  - With the observations, prior and controls fixed, the 30 dots show how the *estimated* model probabilities vary with SMC randomness at this budget.
  - Their median and range describe those 30 runs. They are not a confidence interval, and not a recovery rate on fresh data.
- **Tenfold runs.** 4 runs per case at 20,000 particles, inference seeds 100–103.
  - They are finite-particle estimates too, and the page says so. They are shown as four separate points, all visible, never as one value, and never called the answer or the truth.
  - What they can show:
    - for one mass, that the staircase holds at ten times the particles;
    - for two masses, that the scatter persists at ten times the particles, as the four values above do;
    - in both cases, comparable or ordered support under these priors.
- **Not varied:** the data seed. How often fresh data would mislead the comparison is a different question; see the non-goals.

### Code

- **A private module** (proposed name `clocks._model_study`) holds:
  - the two scenario definitions;
  - a function that runs one case over a list of seeds at a particle count and returns the posterior over K, one row per seed in `MODEL_KS` order;
  - a summary function (median, minimum and maximum per K, the count of runs each K led, and the rows themselves) whose result is the single source for both the figure and the prose;
  - sentence functions that write the prose's numerical and ranking sentences from a summary, so no wording that depends on the runs is fixed in the page;
  - a figure builder, a uniquely named `*_figure` function (proposed `model_spread_figure`), that draws one case's summary in the house style (`clocks._style`).
- **No public API change.** `clocks.__all__` and `clocks.viz.__all__` stay as 0.2.0 shipped them: the upgrade note is pinned exactly (`tests/test_api.py`, `UPGRADE_NOTE`). The page imports the private module, as `gravitational-echolocation.qmd` already imports `clocks._scenarios`.
  - Because the builder's name ends in `_figure`, its module joins `LIBRARY_DRAWING_MODULES` in `tests/test_site_figure_style.py`.
  - It keeps out of the `clocks.viz`-specific cell pins there.
- **Each case's runs are computed once,** in a cell before the theme loop, into one summary object per case. The theme loop draws that object inside `style(theme)` and calls `show`, and the prose's inline expressions call the sentence functions on that same object.
- Whether the runs use a process pool is the builder's call, against the measured wall time.

### Figure, one per case

- The x axis is the candidate count (K = 1, 2, 3). The y axis is the posterior probability, from 0 to 1.
- Each of the 30 main runs is a dot, laid out sideways in rank order so that no two runs share a position. Close or equal values can still overlap, and equal values form a visible strip rather than one dot; the caption and alt text say so (the plan fixes the layout). A short bar marks the median.
- The four tenfold runs are a distinct marker per K, all four drawn, and labeled in a legend or the caption as runs with ten times the particles.
- The true K is named on its axis label.
- Light and dark renderings use the existing `renderings: [light, dark]` cell pattern, with the same `fig-cap` and the same `fig-alt` for both renderings.
- The site has no alt text yet. Adding it here is cheap and starts that site-wide choice, and a check confirms that both rendered images carry it, since the figure checker does not assert alt text today.
- **Order on the page:** plot, clip, plot (the one-mass figure, the clip, the two-mass figure), at the default 750 × 420 size.
  - `scripts/check_site_figures.py`'s `EXPECTED_FIGURES` for this page changes to that order.
  - The summary count rises from 18 to 19: the live cell's figure goes and two figures come.

### Page structure

The text is rewritten where its numbers or claims change.

1. **"The question behind the question":** kept.
2. **New, the one-mass case.**
   - **Why the larger models can fit too:** splitting the 0.05 mass among two or three nearby, strictly ordered positions gives predicted readings arbitrarily close to one mass's, while each piece stays above the prior's mass floor.
   - **Why the simplest can still win:** evidence averages the likelihood over each model's prior, on its ordered, weak-field-valid support (`src/clocks/_support.py`). A model that can fit closely somewhere in that support can still earn lower evidence on average.
   - The measured ordering is the example: the staircase is what these runs estimated. The prose claims no prior-volume fraction, since the probe computed none.
   - The figure shows the staircase, and the prose states the medians and ranges of the 30 runs, computed in the build.
   - "Occam's razor, automatic" follows, rewritten to the same qualification.
     - It keeps its point that the candidate models are not nested, because the mass floor is strictly positive and positions are bounded.
     - It explains how averaging over a larger prior *can* lower evidence, and uses the measured staircase as the illustration.
     - Its present causal claim, that extra parameters spread the average "across vast regions of configuration space the data reject", goes, since the runs do not measure it.
     - "Complexity isn't punished by rule; it is punished by arithmetic" may stay as the section's closing line, with "can be" if it reads as a measured fact.
3. **The two-mass case.**
   - K=1 is ruled out by misfit, not by the razor.
   - Between two and three, the claim is about the SMC estimates for this fixed dataset. Both counts led in sampled runs at each budget, so the ranking changed across runs: the page states how many of the 30 and how many of the 4 each count led, computed in the build. The exact posterior ranking is left open, and the page does not say the complexity penalty vanished.
   - The clip stays and is framed as one run. Its final values (0.3990, 0.6010) come from the archive, labeled as that run's, as the Reproducibility page's pinned sentence already does.
   - **The clip and the spread are compared in the prose.** The clip's inference seed, 42, belongs to neither plotted block. So the prose compares its archive endpoint with the same build's 30-run range, and the run stays out of every summary and off the figure.
   - Then the spread figure follows.
   - The conclusion is in plain words: "not one; between two and three, the runs disagree". It claims no range beyond the observed minimum and maximum.
4. **Removed:**
   - the "Run it live" cell: the spread cells are the live runs now, code-folded as today;
   - the "Two runs, two answers" callout, which the spread replaces.
5. **The geometric note** (the second mass sits atop a clock at x = 3.0) is kept beside the two-mass case.

### Prose numbers and guards

- **Inline prose.** Every sentence whose numbers or ranking depend on the runs is an inline expression calling a sentence function on that case's summary object (for example `` `{python} spread_sentence(two_mass)` ``), after the cell that defines it. The sentence functions round probabilities to two decimals. No such number or ranking word is a literal.
  - Quarto's Jupyter engine substitutes these, which is checked locally on 1.9.32, and `cache: false` satisfies its cache restriction.
  - The plan's first step confirms the substitution in the rendered HTML on the pinned 1.11.9.
- **Source guards.** A test reads the `.qmd` and asserts each new sentence's whole form, inline expressions included (decision C14's lesson from pull request 4: pin whole forms, not rule lists).
  - That fails if an expression is replaced by a literal.
  - It also fails if an inline expression or a figure call names another case's object: the guard pins that the figure and the prose of each case take the same summary object.
- **Sentence-function tests.** Fixed, hand-made rows go through the summary and sentence functions, and the tests assert the exact sentences, including rows in which K=2 always leads, so the ranking wording follows the rows. That covers the wrong case, candidate or statistic.
- **Figure tests.** A fixture summary goes through the figure builder, and the test reads the plotted values back from the artists. In the fixture, every candidate and budget has a distinct value, and every statistic (median, minimum, maximum, each run's value) differs from the others. The test checks:
  - that each median bar sits at that K's median;
  - that the dots are exactly the main runs' values, and the tenfold markers exactly the four runs' values, at their K;
  - that no point is drawn from another K, another budget or another statistic.
- **Why no rendered-value comparison.** The rendered prose and the figure in one build read one object. They can diverge only through the page source, which the guard pins, or through the functions, which the tests cover. So the rendered check confirms substitution and format, and nothing needs exporting from the build for a value comparison.
- **A rendered check.** `check_site_figures.py`, or a sibling check in `site-check.yml`, reads the rendered page and asserts:
  - each new sentence appears in visible text (not in hidden, `aria-hidden` or folded-code elements), with no unsubstituted `{python}` left;
  - its numbers are in the stated format.
- **A numerical test** (marked `slow` if it needs to be) runs each case at a small fixed seed subset and checks:
  - the shape of the rows;
  - that each row sums to 1;
  - the full claimed ordering of the one-mass medians, P(K=1) > P(K=2) > P(K=3);
  - that the summary, which feeds both the figure and the prose, computes its median, minimum and maximum from those rows.
- **Existing guards on this page** are updated, not deleted:
  - the clip's embed, caption and adjacent description stay pinned (`tests/test_site_figure_style.py`);
  - the clip description's archive-backed check (`tests/test_site_figure_style.py`, about lines 1503 and 1557) keeps checking the archive values in the text, adapted if the wording changes.

### Provenance

- **The Reproducibility page** describes the removed 25-observation, 400-particle cell (`site/reproduce/reproducibility.qmd`, about line 90). That sentence and its explanation are replaced with the two fixed-data studies:
  - for each case, its observation count, data seed, particle budgets and seed blocks (0–29 at 2,000; 100–103 at 20,000);
  - a statement that they are computed at each build.
- **`tests/test_generated_assets.py`**, which pins that sentence, is updated to the new one.
- **The archive sentence** about the clip's run (0.3990 and 0.6010) stays, and so does its check.

### Adjacent fix (audit T3)

Both copies of the single-seed assertion change; Getting Started already frames `best_model` as one run's answer, so its code stays.
- **`test_infer_model_comparison_returns_model_probabilities`** (`tests/test_api.py`) asserts `best_model == 2` at one seed, a draw that 5 of 20 other seeds fail. It changes to:
  - P(K=1) < 1e-3;
  - the probabilities summing to 1;
  - `best_model` equal to the argmax of the posterior.
- **The serialization test** (`tests/test_api.py`, about line 394) repeats `best_model == 2` with the same inputs. It changes to compare the payload with `result.best_model`.

## Goals, non-goals, anti-goals

- **Goals:**
  - the one-mass staircase;
  - the two-mass spread, with the tenfold runs;
  - every stated summary computed in the build;
  - the provenance updates;
  - both T3 fixes.
- **Non-goals:**
  - varying the data seed;
  - the distinct-particle diagnostic (audit C3), and with it any explanation of why the two-mass scatter persists at 20,000 particles; the page states that it persists, not why;
  - adapting rejuvenation to a target of accepted moves;
  - the story rewrite (page order, question titles, voice), which is its own track;
  - a new demo or clip;
  - any change to the inference code.
- **Anti-goals:**
  - a single run's probability presented as the result;
  - a claim about the exact posterior ranking of two against three, or a range beyond the observed minimum and maximum;
  - a summary number that is a literal rather than computed;
  - any budget's runs, the tenfold ones included, presented as the exact posterior or as truth;
  - a range over runs presented as a confidence interval or a recovery rate;
  - comparable two-versus-three support presented as the complexity penalty disappearing.

## Constraints

- **House figure style**, light and dark renderings, and the figure contract (`scripts/check_site_figures.py`, `tests/test_site_figure_style.py`).
- **The public API is frozen at 0.2.0** (see Code).
- **Site build time** stays within the workflow time limits. The builder measures the page's render time locally, and the full site render's time on the CI runner from the first ready run, and states both in the pull request. A full build also redraws the clips (`src/clocks/_site_media.py`).
- **Cross-platform floating-point differences** (Mac arm64 against Linux x86-64; see the replay track's lesson) can move the last digits. The prose rounds to two decimals and claims nothing that depends on a third. No guard compares rendered numbers against values measured on another platform.
- **Public repo:** no local paths in committed files.

## Left to the builder (the plan settles each)

- The module and function names, and whether the runs use a process pool.
- The jitter or beeswarm choice, marker shapes and colors within the palette.
- The exact prose. It is held to the structure above and to the anti-goals.
- Where the rendered-prose check lives: in `check_site_figures.py` or a sibling script run by `site-check.yml`.
