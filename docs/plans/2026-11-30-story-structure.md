# Story Structure (PR A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the eight story pages in the approved order under the
approved titles and file names. Every link, hand-off and check must
follow them, and the live site must stay coherent.

**Architecture:**
- **Renames:** three pages are renamed with `git mv`, and each gets a
  Quarto `aliases:` redirect from its old URL. The sidebar order in
  `site/_quarto.yml` defines the reading order.
- **References:** every reference to an old path or title is updated in
  the same commit as the move, including the check scripts and tests.
- **New test:** `tests/test_story_structure.py` pins the order, the
  titles, the aliases and the absence of old slugs at source level.
- **Rendered site:** one manual verification step covers the rendered
  redirect pages and the previous and next links.

**Tech Stack:** Quarto 1.11.9 (pinned), Python 3.14 via uv, pytest, ruff.

**Spec:** `docs/plans/2026-11-30-story-rewrite-design.md`, section
"Delivery: three pull requests", PR A. It was approved by Codex at
f954c7a.

## Global Constraints

- The three renames are:
  - `the-search-in-one-dimension` → `the-search`, titled "The Search";
  - `into-the-plane` → `where-to-put-the-clocks`, keeping the title
    **"Into the Plane"** until PR B;
  - `beyond-point-masses` → `point-or-blob`, titled "Point or Blob?".
- **Reading order:**
  1. Clocks as Gravimeters
  2. One Clock Is Not Enough
  3. The Search
  4. Into the Plane (file `where-to-put-the-clocks`)
  5. Point or Blob?
  6. Two Hidden Masses
  7. How Many Masses?
  8. Gravitational Echolocation
- **Unchanged in PR A:** no figure, cell, caption, alt text or clip
  description, and no `EXPECTED_ALT` or `EXPECTED_PROSE` entry. Prose
  changes are limited to the link targets and labels in Task 1 and the
  exact hand-off copy in Task 2.
- **The landing contents list:** only its order, links and titles
  change. Its one-line descriptions stay as they are.
- **No YAML library in tests.** The repo parses YAML-shaped files with
  small fail-loud parsers (see `tests/test_site_check_workflow.py`);
  `pyyaml` is only a transitive dev dependency.
- **The local gate** is `uv run ruff format --check .`,
  `uv run ruff check .` and `uv run pytest -q`. The site gate is to
  render the site, then run `uv run python scripts/check_site_links.py`
  and `uv run python scripts/check_site_figures.py`.
- **Git:**
  - Begin every git step with an explicit `cd` to the worktree.
  - Commit messages use a quoted heredoc and end with the session's
    attribution trailers.
  - Never verify and commit in one call.

## Review Focus

- **An old URL someone bookmarked.** Opening `story/beyond-point-masses.html`
  must land on `story/point-or-blob.html`. Task 2's rendered check
  covers this, and Task 1's aliases test pins the front matter.
- **A stale relative link inside a moved page.** All story pages share
  one directory, so moved pages keep their relative links. A link *to*
  a moved page from `method/` or `reproduce/` must change, and the
  old-slug test catches any that don't.
- **Previous/next links out of order.** Quarto derives them from the
  sidebar. Task 1's sidebar-order test pins the source, and Task 2's
  rendered check reads the next link on each page.
- **A hand-off that names the wrong next page.** Task 2 fixes the three
  that the new order makes false, and its rendered check confirms each
  link target.
- **A figure-check manifest keyed to an old path.** A stale key silently
  skips a page's figure checks. Task 1's old-slug test includes
  `scripts/`, so no stale key can remain.

---

### Task 1: Rename, reorder and relink

**Files:**
- Move (with `git mv`):
  - `site/story/the-search-in-one-dimension.qmd` → `site/story/the-search.qmd`
  - `site/story/into-the-plane.qmd` → `site/story/where-to-put-the-clocks.qmd`
  - `site/story/beyond-point-masses.qmd` → `site/story/point-or-blob.qmd`
- Create: `tests/test_story_structure.py`
- Modify:
  - `site/_quarto.yml` (sidebar, lines 25-43)
  - `site/index.qmd:72-89` (the contents list)
  - `site/story/one-clock-is-not-enough.qmd:84`
  - `site/story/the-search.qmd`: its title, and the link at its old
    line 114
  - `site/story/point-or-blob.qmd`: its title
  - `site/method/notation-and-glossary.qmd:20,23,25,54,100`
  - `site/reproduce/reproducibility.qmd:61`
  - `scripts/check_site_figures.py:132-161` (`EXPECTED_FIGURES`)
  - `scripts/check_site_links.py`: rows at about lines 128-153 and
    210-245
  - `tests/test_generated_assets.py:109-118, 263, 278`
  - `tests/test_site_figure_style.py:103-114, 138, 148, 1145, 1589,
    1594, 1658, 1679`

**Interfaces:**
- Consumes: nothing.
- Produces: the new file paths and titles above, which Task 2 and
  PRs B and C use. It also produces `STORY` in
  `tests/test_story_structure.py`, a tuple of `(title, path)` pairs in
  reading order, with paths relative to `site/`.

- [ ] **Step 1: Write the failing structure tests**

`tests/test_story_structure.py`:

```python
STORY = (
    ("Clocks as Gravimeters", "story/clocks-as-gravimeters.qmd"),
    ("One Clock Is Not Enough", "story/one-clock-is-not-enough.qmd"),
    ("The Search", "story/the-search.qmd"),
    ("Into the Plane", "story/where-to-put-the-clocks.qmd"),
    ("Point or Blob?", "story/point-or-blob.qmd"),
    ("Two Hidden Masses", "story/two-hidden-masses.qmd"),
    ("How Many Masses?", "story/how-many-masses.qmd"),
    ("Gravitational Echolocation", "story/gravitational-echolocation.qmd"),
)
RENAMED = {  # new path -> old file name its alias must redirect from
    "story/the-search.qmd": "the-search-in-one-dimension.html",
    "story/where-to-put-the-clocks.qmd": "into-the-plane.html",
    "story/point-or-blob.qmd": "beyond-point-masses.html",
}
OLD_SLUGS = ("the-search-in-one-dimension", "into-the-plane", "beyond-point-masses")
```

- **`test_sidebar_lists_the_story_in_order`:**
  - Parse the `section: "Part 1 — The Story"` block of
    `site/_quarto.yml`, taking its `- text: "..."` / `href: ...` pairs
    in order. A small parser, as in `test_site_check_workflow.py`, that
    raises if the block's shape is not the expected one.
  - Assert the pairs equal `STORY`.
- **`test_each_story_page_title_matches_its_sidebar_entry`:** for each
  `(title, path)`, the page's front-matter `title:` value (the quoted
  string) equals `title`.
- **`test_landing_contents_list_follows_the_story_order`:** the numbered
  list under `## Read the idea in eight pages` in `site/index.qmd`.
  - Its link labels and targets equal
    `[(t, p) for t, p in STORY]`.
  - Its item numbers run 1-8.
- **`test_renamed_pages_redirect_from_their_old_urls`:** each page in
  `RENAMED` has front matter of exactly the form
  `aliases:\n  - <old>`.
- **`test_no_current_file_names_an_old_story_slug`:**
  - Scan every file under `site/` (excluding `site/_output/` and
    `site/media/`), `scripts/`, `tests/`, `src/` and `README.md`.
  - Find every occurrence of an `OLD_SLUGS` entry. The allowed ones are
    the alias lines and this test file's own constants.
  - Assert the list of offending `path:line` strings is empty.

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_story_structure.py -q`
Expected: FAIL. Every test fails on the old order and titles, the
missing aliases, or the old slugs.

- [ ] **Step 3: Move the files, set titles and aliases**

- `git mv` the three files.
- **Front matter:** `the-search.qmd` takes the title `"The Search"`,
  and `point-or-blob.qmd` takes `"Point or Blob?"`.
  `where-to-put-the-clocks.qmd` keeps `"Into the Plane"`.
- **Aliases:** each renamed page gains
  `aliases:\n  - <old file>.html`, with the old name from `RENAMED`.

- [ ] **Step 4: Reorder the sidebar and the landing list**

- **Sidebar:** reorder the `Part 1 — The Story` contents in
  `site/_quarto.yml` to `STORY`, with the new titles and hrefs.
- **Landing list:** in `site/index.qmd`, reorder the list so that items
  5-7 are Point or Blob?, Two Hidden Masses and How Many Masses?. Number
  the items 1-8, and update the labels and hrefs of the renamed pages.
- **Descriptions:** every item's description after the em dash stays
  word for word. Item 3 keeps its description, and item 5 (Point or
  Blob?) carries "inferring a continuous mass distribution."

- [ ] **Step 5: Update every reference to a renamed path or title**

- **Link targets:** each link to a renamed page takes the new path. The
  references are listed in the Files block, and
  `rg -n 'the-search-in-one-dimension|into-the-plane|beyond-point-masses'`
  must then print only the alias lines and the new test's constants.
- **Link labels:** a label naming a retitled page takes the new title:
  - `[The Search in One Dimension]` becomes `[The Search]`;
  - `[Beyond Point Masses]` becomes `[Point or Blob?]`;
  - `[Into the Plane]` labels stay.
- **Wrapped sentences:** where a relabelled link sits in a wrapped
  sentence, rewrap only that paragraph.
- **The pinned Reproducibility passage:** `test_generated_assets.py:263`
  pins the sentence at `reproducibility.qmd:61` verbatim. Both change
  together, to `[Point or Blob?](../story/point-or-blob.qmd), is drawn
  when the …`, with the rest of the sentence unchanged.
- **`EXPECTED_FIGURES`:**
  - Rename the three keys to `story/the-search.html`,
    `story/where-to-put-the-clocks.html` and `story/point-or-blob.html`.
    The values do not change.
  - Order the story keys by reading order.
- **`PLOT_PAGES`:** keep it alphabetical with the new paths.
- **`REPLAY_EMBEDS`:** its keys take the new paths, and its captions and
  labels do not change. "Animation: the search in one dimension" stays,
  because it describes the clip, not the page.

- [ ] **Step 6: Run the structure tests and the local gate**

Run: `uv run pytest tests/test_story_structure.py -q`
Expected: 5 passed.

Run: `uv run ruff format --check . && uv run ruff check . && uv run pytest -q`
Expected: all pass, with no test skipped that passed before the change.

- [ ] **Step 7: Render and run the site checks**

Run:
- `cd site && uv run --frozen quarto render > "$TMPDIR/render.log" 2>&1; echo "render exit $?"`
- then, from the repo root, `uv run python scripts/check_site_links.py`
- then `uv run python scripts/check_site_figures.py`

Expected:
- render exit 0;
- `Current-prose contract OK`, `Link contract OK: 35 rows checked.`;
- `Figure contract OK: 11 pages, 20 figures checked.`

The row and figure counts must not change in PR A.

- [ ] **Step 8: Commit**

Stage every moved and modified file, check `git status --porcelain`,
then commit in a separate call. Commit message: "Move the story pages
into the approved order".

---

### Task 2: Fix the hand-offs the new order makes false, and verify the rendered order

**Files:**
- Modify:
  - `site/story/point-or-blob.qmd` (the "Where this could go" callout,
    last sentence)
  - `site/story/where-to-put-the-clocks.qmd` (the "2D costs particles"
    callout)
  - `site/story/how-many-masses.qmd`: its opening sentence (line 7) and
    a new closing hand-off after its last line
- Test: `tests/test_story_structure.py`, which gains one test

**Interfaces:**
- Consumes: `STORY` from Task 1.
- Produces: nothing new.

- [ ] **Step 1: Write the failing hand-off test**

`test_each_hand_off_names_the_page_that_follows`. In each listed page's
source, the exact sentence below is present, whitespace-folded, and its
link target is the path given:

| Page | Sentence (exact) | Target |
|---|---|---|
| `point-or-blob.qmd` | `First, though, back to point masses, and a harder count: [two of them](two-hidden-masses.qmd).` | `two-hidden-masses.qmd` |
| `where-to-put-the-clocks.qmd` | `Before that, the [next page](point-or-blob.qmd) asks whether the mass is a point at all.` | `point-or-blob.qmd` |
| `how-many-masses.qmd` | `The [last page](gravitational-echolocation.qmd) turns from counting masses to a stranger question: could a head full of clocks *feel* one?` | `gravitational-echolocation.qmd` |

The same test asserts two things about the text that goes:
- `point-or-blob.qmd` no longer contains `one last question`;
- `how-many-masses.qmd` begins its first paragraph with
  `Every point-mass page so far fixed the number of masses in advance`.

Run: `uv run pytest tests/test_story_structure.py -q`
Expected: 1 failed, 5 passed.

- [ ] **Step 2: Make the edits**

- **`point-or-blob.qmd`:** replace `First, though, one last question:
  [could you *feel* gravity?](gravitational-echolocation.qmd)` with the
  table's sentence. The rest of the callout stays.
- **`where-to-put-the-clocks.qmd`:** in the callout, end the existing
  sentence at "will feel it properly." Change `— six parameters —` to
  `, with six parameters,` and add the table's sentence after it.
- **`how-many-masses.qmd`:**
  - In line 7, replace `Every page so far fixed` with
    `Every point-mass page so far fixed`.
  - After the page's last line, add a blank line and then the table's
    sentence as its own paragraph.

- [ ] **Step 3: Run the local gate**

Run: `uv run ruff format --check . && uv run ruff check . && uv run pytest -q`
Expected: all pass. If an existing pinned-prose test on
`how-many-masses.qmd` fails, stop and report rather than editing that
test.

- [ ] **Step 4: Render, run the site checks, and verify the order and redirects**

Render and run both checks as in Task 1 Step 7. Expected: the same OK
lines and counts.

Then, from the repo root, run this verification script, saved in
`$TMPDIR`, not in the repo:

```python
import re
from pathlib import Path
out = Path("site/_output/story")
order = ["clocks-as-gravimeters", "one-clock-is-not-enough", "the-search",
         "where-to-put-the-clocks", "point-or-blob", "two-hidden-masses",
         "how-many-masses", "gravitational-echolocation"]
for here, nxt in zip(order, order[1:]):
    html = (out / f"{here}.html").read_text()
    m = re.search(r'nav-page-next.*?href="([^"]+)"', html, re.S)
    print(here, "->", m and m.group(1))
for old, new in [("the-search-in-one-dimension", "the-search"),
                 ("into-the-plane", "where-to-put-the-clocks"),
                 ("beyond-point-masses", "point-or-blob")]:
    html = (out / f"{old}.html").read_text()
    print(old, "redirects:", f"{new}.html" in html and "refresh" in html)
```

Expected:
- each `here -> ./<next>.html`, in the order above;
- all three `redirects: True`.

Paste the output into the task report.

- [ ] **Step 5: Commit**

Stage the three pages and the test file, then commit in a separate
call. Commit message: "Fix the hand-offs the new page order made
false".

---

## After the tasks

- **Whole-branch review.**
- **Codex xhigh review of PR #33's head.** The design and this plan
  were written by Claude, and Task 1 and Task 2 are implemented by
  Claude subagents, so Codex can review all of it.
- **The PR body** records the rendered verification output.
- **Merge:** mark the PR ready, then merge with `--merge` once CI is
  green on the full head SHA. Then confirm CI on main.
