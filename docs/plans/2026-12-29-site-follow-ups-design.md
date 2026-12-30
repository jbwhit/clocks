# Site follow-ups: page 7 verdict, marker overlaps, cleanup bundle, test split — design

**Status:** draft rev 1, for Codex review.
**Owner's decisions (2026-12-29), verbatim:** "1. change it; 2. 2 fix them; 3: split it; 4. bundle and fix; remove the untracked and merged branches."
Their answers map to four proposals:

1. Page 7 should stop presenting the two-mass case as an open contest, because the runs mostly favour two masses. Answer: "change it".
2. Fix the cosmetic marker overlaps parked at the end of PR #35. Answer: "fix them".
3. Split `tests/test_site_figure_style.py` (9,040 lines). Answer: "split it".
4. Bundle the small parked follow-ups into one PR. Answer: "bundle and fix".

The landing-visual question was asked alongside these but not answered, so it is out of scope. The local housekeeping (an untracked `scratch.bak` and a merged local branch) is already done and is not part of this design.

## Delivery

Three pull requests, in this order, each on its own branch from the then-current main. Each gets its own plan, reviewed by Codex, and its own merge gate:

| PR | Branch | Contents |
|---|---|---|
| A | `claude-page7-and-markers` | §1 page 7 verdict, §2 marker overlaps (what a reader sees) |
| B | `claude-follow-up-bundle` | §3 the cleanup bundle |
| C | `claude-split-figure-tests` | §4 the test-module split |

**Why this order:**
- A and B touch `tests/test_site_figure_style.py`, `scripts/check_site_figures.py` and the page tests.
- C moves most of `tests/test_site_figure_style.py` into new files.
- Doing C last means no later PR has to rebase onto a moved file.
- A goes first because it is the part readers see.

This design doc lands with PR A. The plans for B and C are written when each starts, against the main they branch from.

---

## §1 Page 7: say that two masses usually ranks first

**Measured on main at `83dad34`:** running `study(two_mass_case())` locally on macOS arm64 took about 80 s.
- Medians: 0.00 for one mass, 0.64 for two, 0.36 for three.
- Two masses led in 28 of 30 main runs and three masses in 2.
- At 20,000 particles, two masses led in 3 of 4 runs and three masses in 1.
- The two-mass probability ranges from 0.24 to 0.82 across the main runs.

**What the page says now:**
- `verdict_sentence` (`src/clocks/_model_study.py:256`) gives "The runs disagree on which count ranks first: two masses and three masses each led in at least one run."
- The section closes with the hand-typed line "These runs leave the exact posterior ranking of two masses against three open." (`site/story/how-many-masses.qmd:138`).

Both are true, but together they read as an even contest when 28 of 30 runs favour the true count.

**Change:** `verdict_sentence` gains a third outcome between "every run agrees" and "the runs disagree". The rule:

- **Unanimous:** if exactly one count led in any run at either budget, the sentence is unchanged: "Every run, at both budgets, ranked {count} first."
- **Majority:** otherwise, if one count led in a strict majority of the main runs and a strict majority of the tenfold runs, the sentence is: "Most runs at both budgets ranked {count} first, but not every run: {others} led in at least one, so these runs do not settle how strongly the evidence favours {count}."
  - {others} lists the remaining counts that led anywhere, joined like the existing list ("three masses"; "one mass and three masses").
- **Split:** otherwise, the existing "The runs disagree on which count ranks first: … each led in at least one run." stays.

**On the page:**
- Two masses at 28/30 and 3/4 is a strict majority at both budgets, so page 7 renders the majority form.
- The one-mass case stays unanimous.
- The hand-typed closing line at `how-many-masses.qmd:138` is deleted. The computed verdict now carries the claim, so no hand-typed prose can drift from the data.
- Line 138 has no digits and is not under the prose-number guard. That guard covers pages 5–8; its pins on page 7 must be checked for this paragraph.

**Guards that must move with the sentence:**
- The `_VERDICT` pattern in `scripts/check_site_figures.py:502` gains the majority alternative.
- In `tests/test_model_study.py:140-165`, the existing case `(0, 30, 0)` / `(0, 3, 1)` now expects the majority form; it is a strict majority at both budgets. The `(6, 3, 1)` / `(0, 2, 5)` case keeps the split form. The parametrisation also gains majority cases:
  - strict majority at both budgets;
  - majority at main only, which must stay in the split form;
  - an exact half, which is not a strict majority.
- `tests/_page_7_sentences.py` gains a fixture study whose verdict is the majority form, alongside the existing ones, so the rendered-check fixtures exercise every branch.
- Any page-7 source pin on the deleted line is removed. The plan lists each by name.

**Non-goals:** the study, its seeds and budgets, the clip and the clip sentence stay as they are. The animated run's prose already calls its end state "leaning toward the wrong answer" and "one run's estimate".

## §2 Marker overlaps

PR #35 parked "cosmetic marker overlaps on earlier figures" without a list. So I rendered main at `83dad34` locally with Quarto 1.11.9 and audited all 21 plotted figures in both themes.
- **Who looked:** a Claude subagent did the audit. I looked at findings 1–3 myself.
- **What "geometry" means here:** where the artists sit on the canvas. It is the same in both themes; the dark theme changes only contrast.
- **Line numbers** are from the audit. Each plan task re-reads them before editing.

| # | Figure (page, cell) | What is hidden | Fix |
|---|---|---|---|
| 1 | Range study (page 8 *Gravitational Echolocation*, cell 5; `range_study_figure`, `src/clocks/_echo_study.py:376-389`) | **Reader loses information.** In the mass panel at 6.1 circumradii the two medians are equal (about 0.027), so the blue s.d. square covers the black median-error circle completely. At 8 the circle is half covered, along with one run dot. | Set the two median series slightly apart on x, as `coverage_figure` already does (left at `mid / 1.04`, right at `mid * 1.04`, the same factor), in both panels so the panels stay aligned. The run dots stay at the band centre. |
| 2 | ESS trace (method page *The Particle Filter*, cell 2; inline at `site/method/the-particle-filter.qmd:185-188`) | **Reader loses some information.** The dashed target line is drawn over the ESS marker at observation 4 (about 322, against a target of 320), so the reader cannot tell whether it fell below the target. It is worse in dark. | Draw the target line beneath the trace (`zorder=1.5`). |
| 3 | Density profile (page 5 *Point or Blob?*, cell 2; `_draw_profile`, `src/clocks/_figures.py:115-123`) | Cosmetic. The x-axis spine runs through every clock square, and the curve tails run into the squares at −6 and −3. | Draw the clock squares above the spine (`zorder=3`), as `twin_profiles_figure` already does (`_blob_figures.py:454`). |
| 4 | Impersonator (page 7 *How Many Masses?*, cell 7; `_draw_worlds`, `src/clocks/_impersonator.py:256-297`) | Cosmetic. The spine runs through the clock squares, including the hollow sixth clock that the right panel is about. At x = 3 the dashed impersonator stem lies on the solid truth stem. | Draw the clock squares above the spine and fill the hollow square with the background. Draw the truth stems beneath and wider than the dashed stems so both read. |
| 5 | Paired spread (page 8, cell 6; `_zoom_bounds`, `_echo_study.py:493`) | Cosmetic. In the bottom-right zoom panel, two squares near zero touch the bottom spine. | On the linear zoom panels only, pad the lower limit by 5% of the span. The log-scale panel keeps its positive bound. |
| 6 | Convergence (page 3 *The Search*, cell 4; `convergence_figure`, `src/clocks/_worlds_figures.py:293`) | Cosmetic. The right-aligned "truth" label sits over readings 48-50 and, in the mass panel, over the end of the mean line and band. | Move the label just past the right edge of the axes (left-aligned, not clipped), with the axes' right margin widened if the figure would otherwise cut it off. |
| 7 | Twin profiles (page 5, cell 5; `twin_profiles_figure`, `_blob_figures.py:462-490`) | Cosmetic. The dashed noise bars run through the hollow twin diamonds. | Draw the noise bars beneath the diamonds and the truth dot above both. |

**Audited and left as is, because the overlap is deliberate:**
- the median line under the dot strip on page 7, cells 3 and 5 (`zorder=1.5`, commented at `_model_study.py:189`);
- the coverage markers at 95.2% drawn over the 95% line;
- the summary markers over the run clouds on page 8, cell 3;
- the blob-centre triangle drawn as an axis tick on page 5, cell 7;
- the truth markers on contours and at circle intersections on pages 3 and 4.

**Guards:**
- **One test per fix, at the artist level,** using the existing `tests/_figure_artists.py` conventions:
  - Fix 1: the two median series' x positions differ at every band, by the coverage figure's factor, and the panels share them.
  - Fixes 2, 3, 4, 7: the z-order relation each fix sets up holds.
  - Fix 5: the lower limit of each linear zoom panel sits below every point plotted on it.
  - Fix 6: the label's anchor lies outside the data area, and its window extent lies inside the figure.
- **Each test must go red** when its fix is reverted, run against the whole suite.
- **Existing pins:** captions, alt text and the rendered-figure manifest (`scripts/check_site_figures.py`) are checked for anything a fix makes untrue. For example, if any caption describes where the range-study markers sit, it is updated with fix 1. The figure heights do not change.
- **Visual check:** the seven figures are re-rendered and looked at in both themes, before and after. That before/after comparison is the evidence the overlaps are gone; the tests only stop a regression.

**Non-goals:**
- no change to any figure's data, colours, size, caption meaning or layout beyond the fixes above;
- no general overlap detector.

## §3 Cleanup bundle (PR B)

Each item is small. The plan gives each its own task with a test that fails without the fix, where a test applies.

1. **Match-the-clocks runner hardening** (Codex PR #42 round 2, both Minor). `tests/js/match_clocks_core_runner.js`:
   - The runner validates that each transition result has the fields its kind must return, before it applies any default. A `slide` that omits `state`, for example, fails.
   - `spoken()` rejects a missing message outright, rather than passing the `"<missing>"` sentinel on to the assertions.
   - Each change is mutation-checked: a core transition that omits the field must make a test go red.
2. **Page 8's mass-check paragraph** (`site/story/gravitational-echolocation.qmd:314-317`, with the sentences in `range_mass_sentence` and `population_mass_sentence`). It currently:
   - opens "Two facts bear on the mass check" and then gives four;
   - names the 0.0775 guess twice with two descriptions ("halfway across the prior's nominal mass range", "the middle of the filter's own prior");
   - joins its last fact with "Even so", where the logic is "and".

   The rewrite keeps every number and its binding, and changes only the framing:
   - The lead-in drops the count, for example "The pass rule's mass check is a weak test."
   - The second mention of the guess refers back to the first ("the same guess, 0.0775, …").
   - "Even so" becomes a plain conjunction.

   The exact sentences, and every pin and rendered pattern that moves with them, are fixed in plan B.
3. **Stale quote** in `docs/plans/2026-12-23-uncertainty-pages.md:783`. It still quotes page 8's old opening, "In the farthest band, the correlations …". Add a dated note after it, in the form the design doc uses, saying what the page says now. Plan docs are records, so the quote itself stays.
4. **Palette collisions** (open since PR #25's review). There are two:
   - `ordered[1]` is the same hex as `belief`, in both themes.
   - On the light theme, `ink` (#282828) and `ordered[2]` (#0d456b) are both near-black.

   A collision only matters where both colours are drawn on one axes. Plan B starts by measuring this for every figure builder and plotting cell, from each axes' visible colours with the existing `tests/_figure_artists.py` helpers. Known so far: point-or-blob's point-comparison cell draws the point mass in `ink` and one Gaussian in `ordered[2]`.
   - **The fix is per figure, not to the palette.** The `ordered` family is a deliberate lightness ramp in the `belief` hue, and the other figures are fine.
   - **A guard test is added:** no axes in any figure shows both colours of a colliding pair.
   - The palette's own hexes stay unchanged.
5. **Out of scope.** These stay parked:
   - The frozen echolocation-uncertainty runner items (skip-worktree blob check, D4 environment check, `reproduce` HEAD recheck, the `0.90` literal). They are frozen by the recording rule from PR #40.
   - The Semibold weight and the `annotate` helper. Both are new features, not fixes.

## §4 Split `tests/test_site_figure_style.py` (PR C)

**Goal:** make the module reviewable and stop other test modules depending on a 9,040-line test file. Behaviour does not change.

**Today:**
- Three test modules import private readers from it:
  - `test_check_site_claims.py` imports `POPULATION_DEPARTURES`.
  - `test_story_structure.py` imports `_body_paragraphs`, `_visible_paragraphs` and `_read_count`.
  - `test_generated_assets.py` imports `_facade_builders`, `_option_entries` and `_plot_cells`.
- The file holds 171 test functions in sections marked `# --- …`: general figure contract, clip embeds, pages 1–8, Reproducibility, alt text, the fence-aware cell scan, rewritten-page pins, and the prose-number guard.

**Change:**
- **Shared readers move.** Everything another module imports, plus the source readers those depend on, moves into a non-test helper module `tests/_site_source.py`. That covers the page and paragraph readers, the fence-aware cell scan, option and cell readers, the facade-builder resolver and `_read_count`. The three importing modules import from there.
- **Tests split by subject.** The tests are divided into a few files along the existing section markers, for example:
  - `test_site_figure_contract.py`: the general contract, clip embeds and alt text;
  - `test_site_page_prose.py`: the per-page sentence sections, pages 1–8 and Reproducibility;
  - `test_site_page_pins.py`: the rewritten-page cell and expression pins;
  - `test_site_prose_numbers.py`: the prose-number guard.

  The exact file list and boundaries are fixed in plan C, after reading the dependencies between sections. No resulting file should be much over 2,500 lines.
- **The module docstring is split** so each new file's docstring describes only what that file checks. Every claim must still be true of its new file, so the plan rechecks each one.

**Invariants, each checked mechanically in plan C:**
- The multiset of collected test node names is unchanged:
  - Each test is identified by its function name plus parameter id; the module prefix is ignored.
  - Compare `pytest --collect-only -q` before and after.
- The whole suite's pass, skip and deselect counts are unchanged.
- No test body changes, except for import lines and module-qualified references.
  - Check this by extracting each test function's source before and after, normalising imports, and diffing.
- `ruff format --check` and `ruff check` are clean.
- Nothing outside `tests/` changes. The single exception: any path in `scripts/` or docs that names `test_site_figure_style.py` is updated, and the plan lists every such reference.

**Non-goals:** no test is strengthened, weakened, renamed or deduplicated in this PR.

## Process

- **Review:** for each PR, Codex xhigh reviews the plan and the merge, rounds continuing until it gives a verdict line. Its findings are triaged.
- **Implementation:** subagents do it. The reviewer of each task is from a different family than its implementer.
- **Mutation checks:** any new or changed guard is mutation-checked against the whole suite.
- **Merging:** each PR merges with `gh pr merge --merge` once CI, Site check and Replay report succeed on the full head SHA.
- **Rendering:** PR A and B change rendered pages, so each is checked against a local render of its head, looking at the changed figures and paragraphs in both themes.
