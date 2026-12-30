# Cleanup bundle: implementation plan (PR B)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** close the small parked follow-ups in one PR:
- the match-the-clocks test runner refuses an incomplete transition result;
- page 8's mass-check paragraph reads as one argument;
- a stale quote in an old plan gets a dated note;
- page 5's spreading figure can be read in the light theme, and a guard finds the same defect in any plot.

**Architecture:** four independent tasks. Two change what a reader sees (page 8's paragraph and page 5's spreading figure). The others change tests and one old plan document.

**Tech stack:** Python 3.12 through uv, Matplotlib, Node 18 or later for the runner, pytest, ruff, Quarto 1.11.9 (local render only).

**Status:** approved. Codex xhigh said SOUND ENOUGH TO IMPLEMENT in plan round 4, on `c236a6a`; its one Minor is folded in.

**Spec:** `docs/plans/2026-12-29-site-follow-ups-design.md`, §3. §4 belongs to PR C.

## Global Constraints

- **Toolchain:** uv only (`uv run …`), never bare `python` or `pip`.
- **Local gate before every commit**, as separate tool calls from the commit itself:
  1. `uv run ruff format --check .`
  2. `uv run ruff check .`
  3. `CLOCKS_REQUIRE_NODE=1 uv run pytest -q`
- **Order at the end of each task:** run the gate, commit, then run the focused mutation check on the committed tree. If a mutant survives that should not, strengthen the test and commit again after a fresh gate.
- **Commits:** quoted heredoc (`<<'MSG'`). Trailer: `Co-Authored-By: <the model that wrote it> <noreply@anthropic.com>`. Do not push; the controller pushes.
- **Public repo:** no absolute local paths, names or e-mails in committed files.
- **Scope:** `site/match-clocks.js` does not change. The palette hexes in `src/clocks/_style.py` do not change. No number on any page changes. No recorded asset changes, and neither does any runner that recorded one.
- **Exact copy:** Copy 1 and Copy 2 below are used verbatim. No other reader-facing text changes.

**Copy 1: page 8's lead-in**, replacing "Two facts bear on the mass check.":
> The pass rule's mass check is a weak test.

**Copy 2: `population_mass_sentence`** (the values are today's, computed as today):
> In the population study, guessing 0.05 — halfway between its mass bounds of 0.02 and 0.08 — passes every case on mass, though the filter is never given those bounds. The same guess as in the range study, 0.0775, passes 212 of 384 cases on mass, against 278 for the filter, and every case the filter passed on position also passed on mass.

- "The same guess as in the range study" refers to `range_mass_sentence`, which comes just before it and does not change. That sentence says where the guess comes from.
- "on mass" and "the filter passed" were added after the whole-branch review: the page gives position-and-mass counts higher up, so the sentence says which check and whose passes it means.
- "In the population study" is added because the sentence before it is about the range study, so "the study's mass bounds" could be read as the wrong study.

## Review Focus

1. **A `null` message is legitimate.** After a drag's first update, an update that does not move the guess says nothing. The runner must accept `null` and refuse a missing or `undefined` message. Tested in Task 1.
2. **A default must not hide an omission.** The runner fills `state`, `drag`, `apply` and `message` with quiet values. An omitted field must fail before that happens. Tested in Task 1.
3. **The guard must see markers as well as lines.** The same square can be a marker-only `Line2D` or a scatter, and a ring takes its colour from its edge. Tested in Task 4's controls.
4. **`ordered[1]` and `belief` have the same hex,** so no comparison of real colours can tell them apart. The guard draws with a palette in which every role is a different colour. Tested in Task 4.
5. **A plot added later must be covered without anyone remembering to add it.** The guard runs every page in `PLOT_PAGES` and checks that each plotting cell showed its figures. Tested in Task 4.

---

### Task 1: The runner refuses incomplete results

**Files:**
- Modify: `tests/js/match_clocks_core_runner.js`
- Test: `tests/test_match_clocks_js.py`

**Interfaces:**
- The runner takes an optional second argument: the path of the core to load. Without it, it loads `../../site/match-clocks.js`, as today.
- `run_node(tmp_path, payloads, **cases)` keeps its signature and behaviour.

**What each transition must return, exactly:**

| Action | Fields |
|---|---|
| `show`, `slide`, `toggle`, `clear` | `state`, `message` |
| `dragStart` | `id`, `x0`, `y0`, `sideways`, `updates` |
| `dragMove` | `drag`, `apply` |
| `dragUpdate` | `state`, `drag`, `message` |

- [ ] **Step 1: Write the failing test** `test_the_runner_refuses_an_incomplete_result`, parametrised over the broken cores below.
  - Each case makes one text replacement in the source of `site/match-clocks.js`, after asserting that the old text occurs exactly once. It writes the result to `tmp_path` and runs the runner on it with the named action list.
  - It asserts a non-zero exit, and that stderr contains the runner's message, `<action>: <problem> field "<field>"`, where the problem is `missing`, `undefined` or `unexpected`. The field is quoted, so `drag` cannot match inside `dragMove`.

  | Case | Broken core | Actions |
  |---|---|---|
  | `show-message` | `show` returns only `state` | `SHOW_SEQUENCE` |
  | `toggle-message` | `toggleClock` returns only `state` | `CLEAR_WITH_TWO_CLOCKS` |
  | `slide-extra` | `slide` also returns `extra: 1` | `MISS_THEN_FIT` |
  | `slide-state` | `slide` returns only `message` | `MISS_THEN_FIT` |
  | `slide-message-undefined` | `slide` returns `message: undefined` | `MISS_THEN_FIT` |
  | `clear-message` | `clearDots` returns only `state` when two clocks are in use | `CLEAR_WITH_TWO_CLOCKS` |
  | `move-drag` | `dragMove` returns only `apply` when the drag is already sideways | `INTERLEAVED_DRAG` |
  | `update-drag` | `dragUpdate` returns no `drag` | `MOUSE_DRAG` |
  | `start-updates` | `dragStart` returns no `updates` | `MOUSE_DRAG` |

  - Also write `test_the_runner_accepts_a_null_message`: `MOUSE_DRAG` on the real core, passed by path, exits 0, and `results[4]["message"]` is `None`: the second drag update, which does not move the guess. (The `dragStart` result also has a null message, but the runner supplies that one.)

- [ ] **Step 2: Run them.** `uv run pytest -q tests/test_match_clocks_js.py -k "runner_refuses or runner_accepts"`.
  - The broken cores are not loaded until the runner takes a core path. Add only that argument, then run again.
  - Every refusal case must now fail: the runner either exits 0, or stops with an error that does not name the action and the field. `move-drag` and `clear-message` must exit 0, because those are the two silent omissions the review found.

- [ ] **Step 3: Implement.**
  - Add `checked(action, result)` to the runner. It throws an `Error` with the message Step 1 gives when the result's own keys differ from the table's, or when any value is `undefined`. It returns the result.
  - Every branch of `act` passes the core's return value through `checked` before it merges the quiet defaults, `dragStart` included.
  - Delete `spoken()` and the `"<missing>"` sentinel, which `checked` replaces. Move the reason given in its comment to `checked`.

- [ ] **Step 4: Run** `uv run pytest -q tests/test_match_clocks_js.py` until it passes.

- [ ] **Step 5: Gate, then commit** with the subject "Make the match-the-clocks runner refuse incomplete results".

- [ ] **Step 6: Focused mutation check** on `tests/test_match_clocks_js.py`. Each must fail:
  1. `checked` returns its argument without checking;
  2. `checked` compares keys but ignores `undefined` values;
  3. `checked` refuses `null` as well;
  4. each branch of `act` in turn skips `checked` (seven mutants);
  5. `checked` ignores unexpected keys.

---

### Task 2: Page 8's mass-check paragraph

**Files:**
- Modify:
  - `site/story/gravitational-echolocation.qmd` (about line 314)
  - `src/clocks/_reach_figure.py` (`population_mass_sentence`'s returned text, about lines 449-456)
  - `scripts/check_site_figures.py` (`_POPULATION_MASS`, about lines 629-635)
- Test:
  - `tests/test_reach_figure.py` (`test_population_mass_sentence`)
  - `tests/test_site_figure_style.py` (`test_page_8_mass_check_is_qualified`, and the three `_POPULATION_MASS` pattern tests at about line 5144)

**Interfaces:** `population_mass_sentence(study, manifest)` keeps its signature and every check it makes before returning. `range_mass_sentence` does not change.

- [ ] **Step 1: Update the tests first.**
  - `test_population_mass_sentence` expects Copy 2 whole.
  - The malformed-midpoint test replaces `"range study, 0.0775,"` with the same text around `0.077`, `0.08` and `0.07750`. It keeps its assertion that the edit changed the sentence.
  - The clause-removal test below it keeps both of its clauses, and gains a third: `", and every case the filter passed on position also passed on mass"`.
  - `test_page_8_mass_check_is_qualified`: the pinned paragraph starts with Copy 1. The count of "two facts bear on the mass check" becomes 0, by adding it to the `gone` list. The new lead-in is counted once.

- [ ] **Step 2: Run them and confirm they fail** on the old text: `uv run pytest -q tests/test_reach_figure.py tests/test_site_figure_style.py -k "mass"`.

- [ ] **Step 3: Implement.** Copy 1 in the page, Copy 2 in the function, and the matching pattern in `_POPULATION_MASS`. The pattern keeps two decimals for the study's guess and bounds, and four for the prior guess.

- [ ] **Step 4: Run** `uv run pytest -q tests/test_reach_figure.py tests/test_echo_study.py tests/test_check_site_figures.py tests/test_site_figure_style.py` until it passes. If another pin holds the old text, update it only if it quotes these exact sentences, and list it in the report.

- [ ] **Step 5: Gate, then commit** with the subject "Say plainly that page 8's mass check is a weak test".

- [ ] **Step 6: Focused mutation check** on Step 4's files. Each must fail:
  1. "The same guess as in the range study, 0.0775," back to "Guessing the middle of the filter's own prior ({prior_mid:.4f})";
  2. the pattern accepts a prior guess with any number of decimals;
  3. the last clause made optional in the pattern;
  4. the page's old lead-in restored.

---

### Task 3: A dated note on the stale quote

**Files:**
- Modify: `docs/plans/2026-12-23-uncertainty-pages.md` (item 4.2, about line 783)

- [ ] **Step 1: Add the note** at the end of that list item, after "Add `test_far_band_correlations_are_the_releases`.":

  > *(Note, 2026-12-30: the page's sentence now opens "From the release's posterior means, in the farthest band the correlations between estimated and true distance …"; the quote above is the plan's original text.)*

  The quote itself does not change.

- [ ] **Step 2: Gate, then commit** with the subject "Note that a plan's quoted sentence has since changed".

No test: this is a dated record, and no test reads it.

---

### Task 4: The spreading figure, and a guard on palette roles

**Measured on main at `7edf4f0`:** every plotting cell on the site was run with a palette in which each role has its own colour.
- **`ink` with `ordered[2]`** shares an axes in two figures:
  - page 5's spreading cell: two solid lines, which is the defect;
  - page 4's circles: filled clocks against dotted rings and circles, which differ by form, so it is not a defect.
- **`ordered[1]` with `belief`** never shares an axes.

**The fix:** the σ = 2.0 curve is drawn dash-dot (`"-."`). Four versions were drawn in both themes:
- **Two lighter blues** leave the two Gaussians hard to tell apart.
- **`belief_alt`** would call one Gaussian a rival candidate.
- **Dash-dot** separates the curves in both themes and keeps the palette. Page 4's circles already pair the `ordered` colours with line styles, and dash-dot is not the plain dashed style kept for thresholds.

**Files:**
- Modify:
  - `site/story/point-or-blob.qmd` (the spreading cell, about lines 91-94)
  - `tests/test_site_figure_style.py` (the same lines of `_PAGE_5_SPREADING`, about lines 6108-6111)
- Create: `tests/test_palette_roles.py`

**Interfaces:** `tests/test_palette_roles.py` imports `PLOT_PAGES`, `SITE`, `_python_cells` and `_is_plot_cell` from `tests/test_site_figure_style.py`, as other test modules already import from it. PR C will repoint these imports.

- [ ] **Step 1: Write the guard** in `tests/test_palette_roles.py`:
  - **`SENTINEL`:** a `Palette` in which every role, and each of the three `ordered` colours, is a different colour. A test asserts that they are all different.
  - **`sentinel_palette`:** a fixture that replaces both entries of `clocks._style._PALETTES` with `SENTINEL`. The page test and every control use it.
  - **`data_marks(ax)`:** returns `(role, form)` for each data artist of an axes. It reads `ax.lines`, `ax.collections` and `ax.patches`. Text and legends are not in those lists, so they are left out.
    - A `form` is `(line, shape, outline)`, and it describes the whole artist.
      - `line` is the dash pattern of the drawn line before scaling by line width, `"solid"`, or `None` when no line is drawn.
      - `shape` is the marker's path after its own transform with its size normalised, or `None` when there is no marker. A square from `plot` equals a square from `scatter`.
      - `outline` is `"filled"` for a filled marker. For an open marker it is the outline's dash pattern in the same terms as `line`; a `Line2D` marker's outline is always `"solid"`. It is `None` when there is no marker.
      - A marker is open when its face is `"none"`, transparent or the background colour. Its role then comes from its edge.
    - A `Line2D` whose line and markers have the same role gives one mark with the combined form, so two solid lines with different markers do not collide. When the roles differ, it gives one mark for each.
    - Each line of a `LineCollection`, each unfilled contour of a `QuadContourSet`, and each circle patch or other unfilled outline counts as a line without a marker.
    - A scatter's `line` is always `None`.
    - A filled band, filled patch or filled contour has the form `(None, "area", "filled")`.
    - A role is looked up by RGB alone, for any alpha above zero: page 6's clouds are translucent.
    - An artist whose colours are not sentinel colours, such as a colour-mapped mesh, gives no mark. An artist that uses a sentinel colour but whose type is not handled raises an `AssertionError` naming the type.
  - **`collisions(fig, theme)`:** returns the axes index, the pair and the form wherever both roles of a colliding pair appear with the same form in one axes. The pairs are `ink`/`ordered[2]` on the light theme only, and `ordered[1]`/`belief` on both.
  - **`test_no_plot_uses_two_look_alike_roles_in_one_form`**, parametrised over `PLOT_PAGES`:
    - `run_page(cells, monkeypatch)` does the running, so that a control can give it cells of its own. It replaces `clocks.viz.show` with a recorder, which also keeps the namespace's `theme` at each call. The page test changes into the page's directory with `monkeypatch.chdir`.
    - It runs the page's Python cells in order in one namespace, as Quarto does.
    - Page 7 only: `clocks._model_study.study` returns the `unanimous_one` or `split_two` fixture from `tests/_page_7_sentences.py`, by case name, because the real study takes over a minute.
    - After each plotting cell, `run_page` itself asserts that exactly two figures were recorded, with `theme` equal to each of `THEMES` in order, and that `collisions` is empty for each. Both sentinel palettes are the same, so the colours cannot show the order.
    - Every figure is closed in a `finally` block.
  - **Controls**, each a small figure drawn inside `style(theme)`:

    Must give no collision:
    - either role alone;
    - both roles, one solid and one dashed;
    - both roles, a filled square and an open ring;
    - both roles, an open square and an open ring;
    - both roles, the same marker shape, one filled and one open;
    - both roles on solid lines, with different markers;
    - both roles with the same marker, one line solid and one dashed;
    - both roles with open circles, one a dashed line through solid-edged markers and one a scatter with dashed edges;
    - both roles as open rings from `scatter`, one with a solid edge and one with a dashed edge;
    - both roles on separate axes;
    - `ink` and `ordered[2]` solid lines, on the dark theme.

    Must be reported:
    - `ink` and `ordered[2]` solid lines on one axes, on the light theme;
    - identical filled squares, one from `plot` with `linestyle="none"` and one from `scatter`;
    - identical open scatter rings;
    - identical filled scatter circles, one of them translucent;
    - an `ink` solid line and an unfilled `ordered[2]` circle patch with a solid outline;
    - `belief` and `ordered[1]` solid lines, in each theme.

    Two more controls give `run_page` a cell with `#| renderings: [light, dark]`:
    - one that shows nothing must raise the figure-count `AssertionError`;
    - one that draws solid `belief` and `ordered[1]` lines on its dark figure only must raise the collision `AssertionError`, naming the dark theme.

- [ ] **Step 2: Run it and confirm the result.** `uv run pytest -q tests/test_palette_roles.py`. Every control passes. The page test fails for `story/point-or-blob.qmd` alone, naming `ink`/`ordered[2]` and a solid line on the light theme. If any other page fails, stop and report it.

- [ ] **Step 3: Fix the cell**, and mirror it in `_PAGE_5_SPREADING`:

  ```python
        for sigma, rates, color, line in zip(
            sigmas, gaussian_rates, (colors.ordered[0], colors.ordered[2]), ("-", "-.")
        ):
            ax.plot(
                xs[:, 0],
                rates,
                label=f"Gaussian, σ = {sigma}",
                color=color,
                linestyle=line,
            )
  ```

  The caption and alt text do not change: they describe the curves by their labels and widths, which stay true.

- [ ] **Step 4: Run** `uv run pytest -q tests/test_palette_roles.py tests/test_site_figure_style.py` until it passes.

- [ ] **Step 5: Gate, then commit** with the subject "Tell the spreading figure's curves apart in the light theme".

- [ ] **Step 6: Focused mutation check** on Step 4's files. Each must fail:
  1. the σ = 2.0 curve solid again, in both the page and its pin;
  2. `collisions` checks the light theme's figure only (the `belief`/`ordered[1]` dark control catches it);
  3. `collisions` checks `ink`/`ordered[2]` on both themes;
  4. `data_marks` ignores scatter collections;
  5. `data_marks` takes a ring's role from its face;
  6. `data_marks` reports an open marker's outline as `"filled"`, after taking its role from the edge;
  7. `data_marks` ignores patches;
  8. `data_marks` ignores the marker's shape;
  9. `data_marks` splits a marked line into a line mark and a marker mark;
  10. `run_page` accepts a plotting cell that shows no figure;
  11. `run_page` checks collisions on the light figure only;
  12. `line` and `outline` are merged into one field (whichever is dashed);
  13. `data_marks` reports every open marker's outline as `"solid"`;
  14. the role lookup compares alpha as well.

---

### Task 5 (controller): render, look, mutation campaign, merge gate

- [ ] **Step 1: Render** the branch head with Quarto 1.11.9, then run the link, figure and story checkers. All three must pass.
- [ ] **Step 2: Compare with a render of `7edf4f0`.** Exactly two of the 44 images may differ: the spreading figure in each theme. Look at both, and at page 4's circles in both themes, to confirm that the clocks and the dotted circles differ by form. Read page 8's paragraph on the rendered page.
- [ ] **Step 3: Run the whole-suite mutation campaign** with `-m "slow or not slow"`, in clean worktrees, over every mutant in Tasks 1, 2 and 4.
- [ ] **Step 4: Run the whole-branch review, then Codex xhigh on the PR**, until "VERDICT: READY TO MERGE".
- [ ] **Step 5: Check CI before merging.** CI, Site check and Replay report must succeed, not be skipped, on the full head SHA after `gh pr ready`.
