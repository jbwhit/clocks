# Site follow-ups: page 7 verdict, marker overlaps, cleanup bundle, test split — design

**Status:** approved: rev 4. Codex xhigh said SOUND ENOUGH TO PLAN in design round 3, on rev 3 (`1479128`). Rev 4 folds in its four Minors.
**Owner's decisions (2026-12-29), verbatim:** "1. change it; 2. 2 fix them; 3: split it; 4. bundle and fix; remove the untracked and merged branches."
Their answers map to four proposals:

1. Page 7 should stop presenting the two-mass case as an open contest, because the runs mostly favour two masses. Answer: "change it".
2. Fix the cosmetic marker overlaps parked at the end of PR #35. Answer: "fix them".
3. Split `tests/test_site_figure_style.py` (9,040 lines). Answer: "split it".
4. Bundle the small parked follow-ups into one PR. Answer: "bundle and fix".

The landing-visual question (audit V6) is still open with the owner. If they want it, it becomes a fourth PR with its own design, so it is out of scope here. The local housekeeping (an untracked `scratch.bak` and a merged local branch) is already done and is not part of this design.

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

**Change:** `verdict_sentence` gains a third outcome between "every run agrees" and "the runs disagree". The rule, checked in this order:

- **Unanimous:** if exactly one count led in any run at either budget, the sentence is unchanged: "Every run, at both budgets, ranked {count} first."
- **Majority:** otherwise, if one count meets the strict-majority test at each budget separately, the majority sentence is used.
  - The test is `2 * led > len(seeds)`, using the existing per-run `led` tallies and tie convention (`src/clocks/_model_study.py:125-129,144`).
  - Budgets are never pooled, and a plurality is not enough.
  - With one other count leading somewhere, the sentence reads: "Most runs at each budget ranked {count} first, but {other} also led in at least one run; these finite-particle estimates do not establish the exact ranking or the size of the gap."
  - With two other counts: "…, but {a} and {b} each also led in at least one run; …".
  - The sentence does not say the exact evidence favours {count}. Winning most finite-particle estimates establishes neither the exact ranking nor its margin (`site/method/the-particle-filter.qmd:105-110`).
- **Split:** otherwise, the existing "The runs disagree on which count ranks first: … each led in at least one run." stays.

**On the page:**
- Two masses at 28/30 and 3/4 passes the strict-majority test at both budgets, so page 7 renders the majority form.
- The one-mass case stays unanimous.
- The hand-typed closing line at `how-many-masses.qmd:138` is deleted, because the majority sentence now carries its caution ("exact ranking").
- The line has no digits, and the prose-number table has no row for it (`tests/test_site_figure_style.py:6999`). Page 7 is outside `PAGE_SENTENCES` (`:5877-5880`).

**Guards that move with the sentence:**
- **`_VERDICT`** in `scripts/check_site_figures.py:502` gains the majority alternative, with both its one-other and two-others forms. `EXPECTED_PROSE` keeps its eleven entries, with the verdict at positions 3 and 7.
- **Verdict tests in `tests/test_model_study.py:140-165`:**
  - The existing case (`(0, 30, 0)` main, `(0, 3, 1)` tenfold) now expects the majority form.
  - The `(6, 3, 1)` / `(0, 2, 5)` case stays split.
  - New cases cover:
    - an exact half at main only;
    - an exact half at tenfold only;
    - a majority at tenfold only;
    - a majority at main only;
    - a majority with two other counts leading;
    - a single dissenting run.
  - Together these separate a strict majority from a plurality, from pooled budgets, and from checking only one budget.
- **Fixture studies.** Under the new rule, all three of the existing split fixtures in `tests/_page_7_sentences.py:63-79` become majorities: `split_one` at 29/30 and 4/4, `three_way_one` at 28/30 and 4/4, `split_two` at 20/30 and 3/4.
  - The fixtures are rebuilt so the set contains, at minimum:
    - one unanimous study;
    - one majority study with one other count;
    - one majority study with two other counts;
    - a genuine two-leader split;
    - a genuine three-leader split, with no strict majority at one or both budgets.
  - Codex design round 2 enumerated feasible tallies at 30 and 4 runs. Examples:
    - majority with one other: `(29,1,0)` / `(4,0,0)`;
    - majority with two others: `(28,1,1)` / `(4,0,0)`;
    - two-leader split: `(0,20,10)` / `(0,2,2)`, which fails strict majority at tenfold;
    - three-leader split: `(14,9,7)` / `(3,1,0)`, which fails it at main despite a plurality.
  - The rebuilt fixtures keep the dependencies other tests read from them:
    - the two-mass study's 0.64 median (`tests/test_check_site_figures.py:1699-1704`);
    - the rounded-one and faster/slower checks (`tests/test_site_figure_style.py:3414-3422`).
  - Dissenting counts are collected from both budgets, the winner excluded, in `MODEL_KS` order.
  - Both fixture consumers exercise all three forms:
    - the source pins at `tests/test_site_figure_style.py:3389-3422` (and `SENTENCE_LISTS`, which unpacks exactly three lists);
    - the rendered-check tests at `tests/test_check_site_figures.py:1542-1547,1599-1616`, which currently expect the disagreement form.
- **`CLOSING_SENTENCE`** (`tests/test_site_figure_style.py:2998-3000`) and `test_page_7_new_prose_makes_no_exact_claim` (`:3126-3137`) change:
  - The deleted sentence must occur zero times.
  - "exact posterior" must occur zero times on the page.
  - The rendered verdict's "exact ranking" caution is pinned instead.
  - The arithmetic line and the `FORBIDDEN_PHRASES` loop stay as they are.

**Non-goals:** the study, its seeds and budgets, the clip and the clip sentence stay as they are. The animated run's prose already calls its end state "leaning toward the wrong answer" and "one run's estimate".

## §2 Marker overlaps

PR #35 parked "cosmetic marker overlaps on earlier figures" without a list.
- **What was audited:** I rendered main at `83dad34` locally with Quarto 1.11.9. The manifest (`scripts/check_site_figures.py:280-322`) lists 22 plots, which rendered as 44 PNGs, one per theme.
- **Who looked:** a Claude subagent audited 21 of the 22 plots in both themes; I looked at the 22nd, the Reproducibility success-rate plot, and found it clean. I also looked at findings 1-3 myself.
- **What differs between themes:** only contrast. Where the artists sit on the canvas is the same in both.
- **Line numbers** below are from the audit plus Codex's design round 1. Each plan task re-reads them before editing.

| # | Figure (page, cell) | What is hidden | Fix |
|---|---|---|---|
| 1 | Range study (page 8 *Gravitational Echolocation*, cell 5; `range_study_figure`, `src/clocks/_echo_study.py:376-389`) | **Reader loses information.** In the mass panel at 6.1 circumradii the two medians nearly coincide (0.0273 and 0.0276), so the blue s.d. square covers the black median-error circle. At 8 the circle is half covered, along with one run dot. | Set the two median series slightly apart on x, in both panels, by the coverage figure's factor (`_uncertainty_diagnostic.py:763-764`): **median spread at `mid / 1.04`, median error at `mid * 1.04`**. The direction matters. These are connected lines, and the error median lies below the spread median at every range, so the other way round makes the lines appear to cross four times per panel (Codex design round 2 measured 4 and 4; this way, 0 and 0). The run dots, ticks, pass counts and direct-label anchors (`_echo_study.py:426,435`) stay centred. |
| 2 | ESS trace (method page *The Particle Filter*, cell 2; inline at `site/method/the-particle-filter.qmd:185-188`) | **Reader loses some information.** The dashed target line is drawn over the ESS marker at observation 4 (about 322, against a target of 320), so the reader cannot tell whether it fell below the target. It is worse in dark. | Draw the target line beneath the trace (`zorder=1.5`). |
| 3 | Density profile (page 5 *Point or Blob?*, cell 2; `_draw_profile`, `src/clocks/_figures.py:115-123`) | Cosmetic. The x-axis spine runs through every clock square, and the curve tails run into the squares at -6 and -3. | Draw the clock squares above the spine (`zorder=3`), as `twin_profiles_figure` already does (`_blob_figures.py:454`). |
| 4 | Impersonator (page 7 *How Many Masses?*, cell 7; `_draw_worlds`, `src/clocks/_impersonator.py:256-297`) | Cosmetic. The spine runs through the clock squares, including the hollow sixth clock the right panel is about. Near x = 3, the impersonator's dashed stem (at 3.0114) lies over the truth's solid stem. | In the **left** panel only: draw the clock squares above the spine, give the hollow sixth clock an opaque `background` face, and draw the truth stems beneath and wider than the dashed stems. The clock markers stay below the truth dots (`tests/test_impersonator.py:547`). The right panel's transparent sixth-clock face is kept (`:575-580,626-629,645-646`). |
| 6 | Convergence (page 3 *The Search*, cell 4; `convergence_figure`, `src/clocks/_worlds_figures.py:293-300`) | Cosmetic. The right-aligned "truth" label is anchored at the axes boundary but extends left over readings 48-50 and, in the mass panel, over the end of the mean line and band. | Left-align the label just past the axes' right edge, unclipped, and widen the right margin if the figure would otherwise cut it. |
| 7 | Twin profiles (page 5, cell 5; `twin_profiles_figure`, `_blob_figures.py:462-492`) | Cosmetic. The noise bars are already drawn beneath the diamonds, but the diamonds are hollow (`markerfacecolor="none"`), so the bars show through them. | Give the diamonds an opaque `background` face and keep their coloured outline. Drawing order becomes noise bars, then diamonds, then the truth dot. The legend order pinned at `tests/test_blob_figures.py:204-208` stays. |

**Dropped: the audit's fix 5** (page 8 *Gravitational Echolocation*, cell 6, paired spread, bottom-right zoom).
- **The finding:** two squares sit about 5 px above the bottom spine.
- **Why no change is needed:** no information is lost. The lower limit, 0.00058, sits below the smallest error, 0.00116, so every point's centre lies inside the shared bounds. At 200 dpi, Codex measured the lowest square's path reaching about 0.9 px past the boundary, which changes a single raster row.
- **Why a change would hurt:** the panel's limits are shared exactly with the dotted box on the log-scale panel and must stay positive. That contract was deliberate (`docs/plans/2026-12-23-uncertainty-pages-design.md:266-271`; `tests/test_echo_study.py:944-969,994-1010`).
- **Ruling:** the cosmetic gain does not pay for breaking it.

**Audited and left as is, because the overlap is deliberate:**
- the median line under the dot strip on page 7, cells 3 and 5 (`zorder=1.5`, commented at `_model_study.py:189`);
- the coverage markers at 95.2% drawn over the 95% line;
- the summary markers over the run clouds on page 8, cell 3;
- the blob-centre triangle drawn as an axis tick on page 5, cell 7;
- the truth markers on contours and at circle intersections on pages 3 and 4.

**Guards:**

One test per fix at the artist level, using the existing `tests/_figure_artists.py` conventions, each able to fail:

| Fix | Test asserts |
|---|---|
| 1 | The spread median's x is `mid / 1.04` and the error median's x is `mid * 1.04` at every band, the same in both panels. The assignment is pinned by series, so swapping it fails. Run dots, ticks and counts stay at `mid`. The existing pins on the unshifted coordinates (`tests/test_echo_study.py:610,767,769`) are updated to that split, and nothing else moves. The render check looks at the line-against-marker overlap left at 6.1. Plan A evaluates drawing both connecting lines first and the markers last, and picks the drawing order from that before-and-after render. |
| 2, 3 | The z-order relation each fix sets up holds. |
| 4 | Left panel only: the clock z-order sits above the spine and below the truth dots; the sixth clock's face is opaque; truth stems are wider than, and beneath, the dashed stems. Right panel: the sixth clock's face is still transparent. |
| 6 | After a draw, the label's window extent starts at or right of the axes' right edge and lies wholly inside the figure. |
| 7 | The diamonds have an opaque face, and the drawing order is noise bars, then diamonds, then the truth dot. |

- **Mutation check:** each test goes red when its fix is reverted, against the whole suite.
- **Captions, alt text and rendered patterns:**
  - Fix 1 adds a clause to the range-study captions and alt text, both theme entries of each (`site/story/gravitational-echolocation.qmd:237-242`). The clause says the two medians are set slightly apart for readability and that both refer to the same range.
    - The `EXPECTED_ALT` entry (`scripts/check_site_figures.py:451-457`) is updated to match.
    - The source-caption guard (`tests/test_generated_assets.py:921-951`) is extended to require the clause.
    - The rendered caption check (`check_site_figures.py:1807-1817`) compares the two themes and needs no change.
  - For every other fix, captions and alt text are checked for anything the fix makes untrue.
  - Figure heights do not change.
- **Visual check:** the six figures are re-rendered and looked at in both themes, before and after. That comparison is the evidence the overlaps are gone; the tests only stop a regression.

**Non-goals:**
- no change to any figure's data, colours, size or caption meaning, or to its layout beyond the fixes above;
- no general overlap detector.

## §3 Cleanup bundle (PR B)

Each item is small. The plan gives each its own task with a test that fails without the fix, where a test applies.

1. **Match-the-clocks runner hardening** (Codex PR #42 round 2, both Minor). `tests/js/match_clocks_core_runner.js`:
   - **Required fields:** the runner checks each transition result's actual return shape before it applies any default (`:48-75`). A `slide` that omits `state`, for example, fails.
   - **Null versus missing:** a legitimate `null` message stays allowed; a missing one does not.
   - **`spoken()`** rejects a missing message outright, rather than passing the `"<missing>"` sentinel on to the assertions.
   - **Mutation checks:** each change must make a test go red under both of Codex's mutants:
     - a `dragMove` that omits `drag` on an already-sideways move;
     - a `clearDots` that omits `message` when two clocks are selected (`tests/test_match_clocks_js.py:677`).
2. **Page 8's mass-check paragraph** (`site/story/gravitational-echolocation.qmd:314-317`, with the sentences in `range_mass_sentence` and `population_mass_sentence`). It currently:
   - opens "Two facts bear on the mass check" and then gives four;
   - names the 0.0775 guess twice with two descriptions ("halfway across the prior's nominal mass range", "the middle of the filter's own prior");
   - joins its last fact with "Even so", where the logic is "and".

   The rewrite keeps every number and its binding, and changes only the framing:
   - The lead-in drops the count, for example "The pass rule's mass check is a weak test."
   - The second mention of the guess refers back to the first ("the same guess, 0.0775, …").
   - "Even so" becomes a plain conjunction.
   - The population study's midpoint (0.05, between its own bounds) stays distinct from the prior's midpoint (0.0775).

   The exact sentences are fixed in plan B, along with everything that moves with them:
   - the paragraph pin (`tests/test_site_figure_style.py:5470-5490`);
   - the malformed-midpoint test (`:5107-5114`);
   - the sentence tests and rendered patterns.
3. **Stale quote** in `docs/plans/2026-12-23-uncertainty-pages.md:783`.
   - It still quotes the old opening of a **Reproducibility** paragraph, "In the farthest band, the correlations …". The current text is at `site/reproduce/reproducibility.qmd:315-317`, pinned at `tests/test_generated_assets.py:722-746`.
   - The fix adds a dated note after the quote, in the form the design doc uses, saying what the page says now.
   - Plan docs are records, so the quote itself stays.
4. **Palette collisions** (open since PR #25's review). There are two:
   - `ordered[1]` is the same hex as `belief`, in both themes.
   - On the light theme, `ink` (#282828) and `ordered[2]` (#0d456b) are both near-black.

   - **When a collision is a defect.** Both roles mark data series of the same kind on one axes (both lines, or both markers), and the reader has to tell them apart by colour alone. Series that already differ by form (a square marker against a ring, a solid line against a dashed one) are not a defect.
   - **Known cases:**
     - Page 5's spreading cell (`site/story/point-or-blob.qmd:80-94`, pinned at `tests/test_site_figure_style.py:6052-6066`) draws the point mass in `ink` and the σ = 2 Gaussian in `ordered[2]`. Both are plain lines, so the light theme has two near-black curves.
     - `_circles.py:94-123,150-159` draws all three `ordered` colours alongside `ink` clocks. Its loci already differ by line style and ring size, and the clocks are markers, so by the rule above it is likely not a defect. Plan B confirms this on the render.
     - `point_comparison_figure` uses `ordered[0]` (`_blob_figures.py:388`), which collides with nothing.
   - **Measuring the rest.** Comparing hexes cannot find `ordered[1]` against `belief`, because they are equal. So plan B measures with a diagnostic palette: every role gets a distinct sentinel colour, and each figure builder and plotting cell is drawn with it. The roles of each axes' **data artists** are then read; text and legend handles are excluded.
   - **The fix is per figure, not to the palette.** The `ordered` family is a deliberate lightness ramp in the `belief` hue, and its hexes stay unchanged.
   - **A guard test is added.** Each figure is drawn with the sentinel palette, and its data artists are compared within each axes.
     - **What it compares:** each data artist's rendered form, meaning its line style, marker shape and marker fill. That covers lines, marker-only `Line2D` objects and scatter collections.
     - **What fails:** an axes in which the two roles of a colliding pair appear on artists of identical form. A direct label does not exempt such a pair, which is why the spreading cell counts.
     - **Where it applies:** the `ink`/`ordered[2]` pair is checked on the light theme only; the `ordered[1]`/`belief` pair on both themes.
     - **Passing controls:**
       - either role alone;
       - both roles, one solid and one dashed;
       - both roles, one a square marker and one a ring;
       - both roles on separate axes.
     - **Failing controls:**
       - both roles on solid lines with no markers, on one axes;
       - identical filled squares, one drawn as a marker-only `Line2D` and one as a scatter;
       - identical hollow scatter rings, whose role comes from the edge colour;
       - identical `belief` and `ordered[1]` lines, in either theme.
     - **More passing controls:**
       - the same marker shape, filled against open;
       - identical `ink` and `ordered[2]` lines on the dark theme.
     - **What else counts as a data artist:** circle patches, such as the loci at `src/clocks/_circles.py:101-111`.
5. **Out of scope.** These stay parked:
   - **The three echolocation-uncertainty runner items:** the skip-worktree blob check, the D4 environment check and the `reproduce` HEAD recheck (`scripts/run_echolocation_uncertainty_diagnostic.py:140-158,181-202,319-340,493`). PR #40's recording rule froze that runner.
   - **The `0.90` thresholds:** these sit in sentence functions (`_uncertainty_diagnostic.py:850,862,994,999`). They are **not** frozen, because `docs/plans/2026-12-23-uncertainty-pages.md:815-819` permits sentence changes. They are deferred anyway: the parked note does not say what change was wanted, and naming a constant changes no output.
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
  - The helper module defines no `test_*` function. `_test_function_names` (`:7664-7672`) scans every Python file under `tests/`, helpers included.
- **Module-owned state stays with its readers.** Two tests patch a global of their own module that a helper reads:
  - `test_page_figures_merges_cells_and_embeds_in_source_order` (`:1699-1715`) patches `REPLAY_EMBEDS`, read by `_page_figures` at `:1436`;
  - `test_cell_height_resolves_private_builders` (`:5692-5699`) patches `PRIVATE_FIGURE_HEIGHTS`, read by `_cell_height` and `_private_builders` at `:765,775`.

  Each test either stays in the module that owns the lookup or patches that module by name. Plan C picks one per test.
- **Other dependencies to keep intact:**
  - the module-scoped `population_sentences` fixture and its three consumers (`:3816-3856`) stay in one file;
  - the dynamically loaded checker module (`:167-171`) and its `REAL_PROSE` alias, whose object identity `:5157` checks, are loaded once, and every user sees the same object;
  - `SENTENCE_LISTS` and `_EMBED_BODIES` (`:3389-3399,7145-7149`) are still built at import time.
- **Tests split by subject.** The tests are divided into a few files along the existing section markers, for example:
  - `test_site_figure_contract.py`: the general contract, clip embeds and alt text;
  - `test_site_page_prose.py`: the per-page sentence sections, pages 1–8 and Reproducibility;
  - `test_site_page_pins.py`: the rewritten-page cell and expression pins;
  - `test_site_prose_numbers.py`: the prose-number guard.

  The exact file list and boundaries are fixed in plan C, after reading the dependencies between sections. No resulting file should be much over 2,500 lines.
- **The module docstring is split** so each new file's docstring describes only what that file checks. Every claim must still be true of its new file, so the plan rechecks each one.

**Invariants, each checked mechanically in plan C:**
- **Collection is unchanged.** The multiset of full parametrised node names is the same before and after, with only the relocated module prefix removed. It is compared under three selections: the default, `-m slow` (the two CI selections, `.github/workflows/ci.yml:46-58`), and `-m ''`.
- **Every top-level statement is accounted for, one to one, through an explicit relocation map.**
  - **What is compared:** the original module, every replacement module, and the three existing importers (`test_check_site_claims.py`, `test_story_structure.py`, `test_generated_assets.py`).
  - **The relocation map:** plan C writes it down, mapping each original top-level binding to its destination module.
  - **What is matched:** each top-level statement of the original module (definitions, decorators, assignments, fixtures, parametrisation data, and executable statements such as the checker loader and assertion at `:167-171`) is matched one to one, keeping multiplicity and initialisation order.
  - **What may differ:** only three things.
    - An import line, or a module-qualified reference, may change, but only when it resolves to the same original binding through the map. An import that binds `_visible_paragraphs` to `_body_paragraphs`, for example, fails.
    - The two named monkeypatch targets may change, and only to point at the module that owns the lookup.
    - The module docstring changes as specified above.
    - In two function docstrings, an exact path substitution of the old module name is allowed: `tests/test_story_structure.py:329` and `tests/test_generated_assets.py:498`.
  - **Imports:** a destination may need its own copy of an import, such as `import pytest`, which four destinations need. Extra imports are allowed only when each resolves to its verified original binding, and imports are resolved in their actual scopes, including the function-local imports in the importers.
  - **Everything else matches one to one:** non-import statements are matched one to one, in both directions, as occurrences rather than by name. So the augmented assignments on `_NUMBER_WORDS` (`tests/test_generated_assets.py:916-918`) are each counted.
  - **Proof it works:** plan C demonstrates the check rejecting both counterexamples:
    - removing `"confidence interval"` from `FORBIDDEN_PHRASES` (`:3001-3007`);
    - binding `_visible_paragraphs` to `_body_paragraphs` in `test_story_structure.py`. That swap keeps all 14 of that file's phrase assertions green while losing ten caption and alt-text blocks (`:4669-4694,4981-5000` show the two readers differ).
- **The whole suite's counts are unchanged:** pass, skip and deselect, under both CI selections.
- **Lint is clean:** `ruff format --check` and `ruff check`.
- **Nothing outside `tests/` changes,** except live references to the old path.
  - None are in `scripts/`.
  - Historical plan documents name it many times (151 lines in 21 documents at `bca2ec2`). Those are records and stay as they are.
  - Plan C lists any live reference that is updated, such as the README or a contributor doc.

**Non-goals:** no test is strengthened, weakened, renamed or deduplicated in this PR.

## Process

- **Review:** for each PR, Codex xhigh reviews the plan and the merge, rounds continuing until it gives a verdict line. Its findings are triaged.
- **Implementation:** subagents do it. The reviewer of each task is from a different family than its implementer.
- **Mutation checks:** any new or changed guard is mutation-checked against the whole suite.
- **Merging:** each PR merges with `gh pr merge --merge` once every workflow its change triggers has succeeded, not skipped, on the full head SHA.
  - CI is mandatory for all three PRs.
  - PR A and PR B also trigger Site check, and Replay report where their paths match.
  - PR C changes only tests, which triggers neither Site check nor Replay report (`.github/workflows/site-check.yml:9-25`, `replay-report.yml:16-25`). Its gate is CI plus the invariants above.
- **Rendering:** PR A and B change rendered pages, so each is checked against a local render of its head, looking at the changed figures and paragraphs in both themes.
