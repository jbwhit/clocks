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

**Plan status:** approved, revision 4. Codex xhigh returned SOUND ENOUGH
TO IMPLEMENT on 7f0e6a3 in plan round 3, with two Minor findings applied
here (an explicit 1.11.9 binary; a HANDOFFS OK line). Revision 3: Revision 3 takes in plan round 2 (on
202b03b): no Critical, two Important and one Minor finding, all accepted
(a hand-off must be a real link; the redirect must cover the plain old
URL; the local render must be on Quarto 1.11.9). Revision 2: It takes in Codex xhigh plan round 1 on
f5557c5, which returned NOT YET SOUND with three Important and two Minor
findings, all accepted. The rendered check now reads Quarto 1.11.9's
JavaScript redirects and the scoped page-navigation links. The hand-off
copy is narrower. The hand-off tests read visible text in the intended
block. The slug scan has a defined scope and also checks that the old
files are gone. The README's description of the story's order follows
the new order.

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
  - `README.md:5`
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
  `aliases:\n  - <old>`. The old source file
  `site/story/<old stem>.qmd` does not exist. A rendered page at the old
  URL would block Quarto's alias there.
- **`test_no_current_file_names_an_old_story_slug`:**
  - **Files scanned:** the git-tracked files (`git ls-files`) under
    `site/`, `scripts/`, `tests/` and `src/`, plus `README.md`. The scan
    skips any file that does not decode as UTF-8, such as fonts and the
    favicon, and names those files in an assertion message so the skip
    is visible. Generated and ignored files are never tracked, so they
    are not scanned.
  - **Allowed occurrences:** each old slug in the alias line of its own
    renamed page, and any line of this test file, which holds the
    constants.
  - Assert that the list of offending `path:line` strings is empty.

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

- [ ] **Step 4: Reorder the sidebar, the landing list and the README blurb**

- **Sidebar:** reorder the `Part 1 — The Story` contents in
  `site/_quarto.yml` to `STORY`, with the new titles and hrefs.
- **Landing list:** in `site/index.qmd`, reorder the list so that items
  5-7 are Point or Blob?, Two Hidden Masses and How Many Masses?. Number
  the items 1-8, and update the labels and hrefs of the renamed pages.
- **Descriptions:** every item's description after the em dash stays
  word for word. Item 3 keeps its description, and item 5 (Point or
  Blob?) carries "inferring a continuous mass distribution."
- **README:** in `README.md:5`, change "from GPS corrections through
  model comparison, continuous densities, and 3D gravitational
  echolocation" to "from GPS corrections through continuous densities,
  model comparison, and 3D gravitational echolocation".

- [ ] **Step 5: Update every reference to a renamed path or title**

- **Link targets:** each link to a renamed page takes the new path. The
  references are listed in the Files block. Afterwards, the command
  below must print only the alias lines and lines of the new test:

  ```
  rg -n 'the-search-in-one-dimension|into-the-plane|beyond-point-masses' \
    site scripts tests src README.md -g '!site/_output/**' -g '!site/media/**'
  ```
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
- First set `QUARTO` to a Quarto 1.11.9 binary, the version CI
  installs. The machine's default `quarto` is 1.9.32. The coordinator
  passes the path in the dispatch: an unpacked 1.11.9 release outside
  the repository.
- Check that `"$QUARTO" --version` prints `1.11.9`.
- Render only through that binary, with the project's environment:
  `cd site && uv run --frozen "$QUARTO" render > "$TMPDIR/render.log" 2>&1; echo "render exit $?"`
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
  - `site/story/two-hidden-masses.qmd`: read only. Its hand-off is
    pinned, not changed.
- Test: `tests/test_story_structure.py`, which gains one test

**Interfaces:**
- Consumes: `STORY` from Task 1.
- Produces: nothing new.

- [ ] **Step 1: Write the failing hand-off test**

`test_each_hand_off_names_the_page_that_follows`.

The test first removes from the source what will not render as linked
prose:
- HTML comments (`<!-- ... -->`);
- fenced code blocks;
- inline code spans (backtick-delimited).

It then folds whitespace. Each sentence below must then appear in the named
block, exactly as written. The link target is the one in the sentence.

| Page | Block | Sentence (exact) |
|---|---|---|
| `point-or-blob.qmd` | the `::: {.callout-note title="Where this could go"}` ... `:::` block | `First, though, back to point masses, now [two of them](two-hidden-masses.qmd).` |
| `where-to-put-the-clocks.qmd` | the `::: {.callout-note title="2D costs particles"}` ... `:::` block | `Before that, the [next page](point-or-blob.qmd) asks whether the mass is a point at all.` |
| `two-hidden-masses.qmd` | the `::: {.callout-note title="The question behind the question"}` ... `:::` block | `The [next page](how-many-masses.qmd) stops cheating.` |
| `how-many-masses.qmd` | the file's last paragraph | `The [last page](gravitational-echolocation.qmd) turns from counting masses to a stranger question: could a head full of clocks *feel* one?` |

The `two-hidden-masses.qmd` sentence is unchanged. It is pinned here
because the spec asks for that hand-off to be checked.

The same test also asserts, after comments are removed:
- `point-or-blob.qmd` no longer contains `one last question`.
- The first paragraph of `how-many-masses.qmd` begins with
  `In the point-mass searches so far, we supplied the number of masses
  in advance`.
- The callout on `where-to-put-the-clocks.qmd` contains
  `two masses on a plane, with six parameters,` and no longer contains
  `multi-mass pages`.

Run: `uv run pytest tests/test_story_structure.py -q`
Expected: 1 failed (the hand-off test), 5 passed.

After Step 2, confirm the test is not fooled by text that renders
without a link. Run each mutation, check that the test fails, then undo
it:
1. Wrap the `how-many-masses.qmd` closing sentence in `<!-- -->`.
2. Wrap the same sentence in single backticks. Quarto renders that as
   `<p><code>…</code></p>`, which has no anchor.

- [ ] **Step 2: Make the edits**

- **`point-or-blob.qmd`:** replace `First, though, one last question:
  [could you *feel* gravity?](gravitational-echolocation.qmd)` with the
  table's sentence. The rest of the callout stays.
- **`where-to-put-the-clocks.qmd`:**
  - The callout's last sentence becomes exactly: `But this is the curse
    of dimensionality, and two masses on a plane, with six parameters,
    will feel it properly on [Two Hidden Masses](two-hidden-masses.qmd).`
  - The table's sentence follows it.
  - Why the change: six parameters belong to the planar two-mass search.
    The same page starts with four on a line, so the copy names the
    planar case.
- **`how-many-masses.qmd`:**
  - In line 7, `Every page so far fixed the number of masses in advance`
    becomes `In the point-mass searches so far, we supplied the number
    of masses in advance`. The rest of the sentence stays.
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

Then, from the repo root, run a verification script, saved in
`$TMPDIR` and not in the repo. It uses `html.parser.HTMLParser`, not a
regular expression over the whole page. It prints one line per check
and exits non-zero on any mismatch.

**Reading order.** On each of the eight story pages:
- Find the `nav` element whose class list contains `page-navigation`.
- Inside it, read the `href` of the first `a` under the element whose
  class list contains `nav-page-previous`, and likewise for
  `nav-page-next`.
- Resolve each href against the page's own output path with
  `posixpath.normpath(posixpath.join(posixpath.dirname(page), href))`.
  Quarto 1.11.9 writes them as `../story/<next>.html`.
- Assert, for all seven transitions, that page k's next link resolves to
  `story/<page k+1>.html` and that page k+1's previous link resolves to
  `story/<page k>.html`.
- Anchors are required only where a story transition needs one. Page
  1's previous wrapper is empty in 1.11.9, and page 8's next link leads
  out of the story; neither is asserted.

**Hand-off anchors.** In the rendered HTML of each of the four pages in
Task 2's table, inside `main#quarto-document-content`:
- an `a` element exists whose text is the link text from the table
  ("two of them", "next page", "next page", "last page");
- its href resolves to the table's target page as `.html`.

This catches a hand-off that renders as plain text.

**Redirects.** Quarto 1.11.9 writes each alias as a page with a
JavaScript redirect map, not a meta refresh. For each old name:
- Read `site/_output/story/<old>.html`.
- Extract the redirect map, the object literal assigned in the redirect
  script. Its 1.11.9 form is `{"":"point-or-blob.html"}`. Parse it with
  `json.loads`.
- Assert that it has an empty-string key: that key is the entry that
  sends the plain old URL, with no fragment. Resolve its value against
  `story/<old>.html` and assert it equals `story/<new>.html`.
- A map that names the destination only under a fragment key fails.
  The script must not instead look for the destination file name
  anywhere in the page.
- Also assert that the alias page has no `page-navigation` element,
  which shows it is a redirect stub and not a rendered page.

The script prints `ORDER OK: 7 transitions`, `HANDOFFS OK: 4` and
`REDIRECTS OK: 3`.
Paste its output into the task report.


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

---

### Task 3: Check the story structure on the rendered site (added after merge-gate round 2)

**Why this task exists.** Two Codex merge-gate rounds found the same
kind of gap. A source-text rule that stands in for Markdown or YAML
semantics either accepts a source that renders a broken page or rejects
one that renders correctly. Round 1 hid the hand-off with indentation,
the list with a comment, and the alias by renaming its key. Round 2 hid
the list in a code fence, and also found valid reformatting the tests
rejected.

Each new rule drew one more counterexample, the pattern recorded in #28
and #30. The rendered HTML is what readers get, so it becomes the
authority, checked in CI after every render. The source tests go back to
being fast smoke checks, with their limit stated.

**Files:**
- Create:
  - `scripts/check_site_story.py`
  - `tests/test_check_site_story.py`
- Modify:
  - `.github/workflows/site-check.yml`: in the "Check rendered site"
    step, add `uv run --frozen python scripts/check_site_story.py`
    after the two existing scripts.
  - `tests/test_story_structure.py`: simplify it, as Step 4 describes.

**Interfaces:**
- Produces: `scripts/check_site_story.py` with these module constants.
  - `STORY: tuple[tuple[str, str], ...]`: the `(title, output path)`
    pairs in reading order. The output paths are relative to
    `site/_output`, e.g. `("The Search", "story/the-search.html")`.
  - `REDIRECTS: dict[str, str]`: old output path → new output path, e.g.
    `"story/beyond-point-masses.html": "story/point-or-blob.html"`.
  - `HAND_OFFS: tuple[HandOff, ...]`, where
    `HandOff(page, block, link_text, target)` is a `NamedTuple`.
    `block` is either a callout title (str) or the literal
    `"last paragraph"`.
  - `main(output: Path = OUTPUT) -> int`, returning 0 on success and 1
    with messages on stderr otherwise. On success it prints
    `Story contract OK: 8 pages, 7 transitions, 4 hand-offs, 3 redirects.`
- `tests/test_story_structure.py` builds its `STORY` from the script's
  `STORY`, loaded with `importlib.util` as
  `tests/test_check_site_figures.py` loads its script, mapping `.html`
  to `.qmd`. That keeps a single source of truth.

- [ ] **Step 1: Write failing tests of the checker on HTML fixtures**

**The fixtures.** In `tests/test_check_site_story.py`, build a minimal
fixture output tree in `tmp_path`:
- `index.html` with a `nav#quarto-sidebar`, whose Part 1 section lists
  the eight story links, and a `main#quarto-document-content` holding an
  `h2` "Read the idea in eight pages" followed by an `ol` of eight `li`,
  each with one `a`;
- eight story pages, each with an `h1.title`, a
  `nav.page-navigation` holding `div.nav-page-previous` and
  `div.nav-page-next` links, and the hand-off markup inside callouts or
  as a last `p`;
- three alias stubs carrying the redirect script.

Copy the markup's shape from the real `site/_output` produced by Quarto
1.11.9: render first, then copy the minimal element structure. Include
real class names, such as Quarto's callout markup with its title element,
and the redirect script's map form `{"":"point-or-blob.html"}`.

**The tests.** `test_check_passes_on_the_fixture` asserts `main(out)
== 0` and the OK line. Then come parametrized failing cases, one per
mutation, each asserting `main(out) == 1` and a message naming the
problem:
- (a) The landing list wrapped in `<pre><code>`, i.e. no `ol` after the
  heading.
- (b) A ninth `li` in the landing `ol`.
- (c) Two landing entries swapped.
- (d) A sidebar entry missing, or reordered.
- (e) A page's `h1.title` text changed.
- (f) A next link pointing to the wrong page.
- (g) A previous link missing on page 2.
- (h) A hand-off rendered as `<code>` text with no `a`.
- (i) A hand-off `a` with the right text outside its callout.
- (j) The last-paragraph hand-off followed by another `p`.
- (k) An alias stub whose map has only a fragment key, e.g.
  `{"#x":"point-or-blob.html"}`.
- (l) An alias stub replaced by a rendered page with `page-navigation`.
- (m) A missing output file.

Run: `uv run pytest tests/test_check_site_story.py -q`. Expected: it
fails at collection, because the script does not exist yet.

- [ ] **Step 2: Implement `scripts/check_site_story.py`**

- **Parsing:** use `html.parser.HTMLParser`, as the other check scripts
  do, with no new dependency. Resolve each href against its page's
  output path with `posixpath`.
- **Scope:** every check is confined to its element. The landing list
  is the first `ol` that is a following sibling of the `h2` whose text
  is "Read the idea in eight pages", inside
  `main#quarto-document-content`. Each `li`'s first `a` gives the title
  text and href.
- **The sidebar:** the links of the Part 1 section in
  `nav#quarto-sidebar` of `index.html`.
- **Hand-offs:** a callout is the element Quarto renders for
  `.callout-note`, identified by its title text. "last paragraph" means
  the last block-level child of `main#quarto-document-content`'s body
  content before Quarto's page footer or navigation. The implementer
  takes the exact element from the real render and states it in a
  comment.
- **The module docstring** states the check's limit in the style of
  `tests/test_check_site_figures.py`. It reads Quarto 1.11.9's markup
  and checks structure and links. It does not judge visibility through
  CSS or scripts.

Run: `uv run pytest tests/test_check_site_story.py -q`. Expected: all
pass.

- [ ] **Step 3: Run it on the real render**

Render with the 1.11.9 binary into an emptied `site/_output`, as in
Task 2 Step 4. Then run
`uv run python scripts/check_site_story.py`. Expected output:
`Story contract OK: 8 pages, 7 transitions, 4 hand-offs, 3 redirects.`

- [ ] **Step 4: Simplify `tests/test_story_structure.py` to smoke checks**

**The module docstring:** say these are source-level smoke checks for
fast feedback. They do not model Markdown or YAML, and
`scripts/check_site_story.py` checks the rendered site and is the
authority.

**What stays:**
- the sidebar order: the existing parser, minus the indentation-equality
  rules that rejected valid YAML;
- the page titles;
- each renamed page's front matter has an `aliases` key listing its old
  `.html` file, and the old `.qmd` is absent;
- the old-slug scan, with its coverage floor;
- each hand-off sentence present in its page after comment stripping
  and whitespace folding;
- the parametrized sidebar-parser test, keeping its cases (a)-(d).

**What goes:** the column-0, blank-line, exact-alias-block and
indented-href rules, which only a renderer can judge.

**The comment stripper:** it must no longer delete text inside fenced
code. Strip comments only outside fences.

Run: `uv run pytest tests/test_story_structure.py tests/test_check_site_story.py -q`, then the full local gate.

- [ ] **Step 5: Commit**

Commit in a separate call from the verification. Subject: "Check the
story structure on the rendered site".
