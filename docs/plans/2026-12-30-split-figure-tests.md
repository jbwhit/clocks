# Split `tests/test_site_figure_style.py` Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace one 9,100-line test module with four test files and one shared helper module, changing no test.

**Architecture:** Every top-level statement of the old module moves, unedited and in its original order, to the one file the relocation map names. What two or more of the new files need, or another test module imports, goes to `tests/_site_source.py`. A checker written by someone other than the implementer compares the result with the original.

**Tech Stack:** Python 3 (`ast`, `tokenize`), pytest, ruff, uv.

**Spec:** `docs/plans/2026-12-29-site-follow-ups-design.md`, §4 (PR C).

**Base:** `aaa2611`. Line numbers below are the old module's lines there.

## Global Constraints

- No test is strengthened, weakened, renamed or deduplicated.
- Nothing outside `tests/` changes, except this plan.
- No new test file is much over 2,500 lines.
- `tests/_site_source.py` defines no `test_*` function.
- `uv run ruff format --check .` and `uv run ruff check .` are clean.
- Python runs through `uv run` only.
- The repository is public: no local paths, names or emails in files, commits or PR text.
- Older plan documents that name the old module are records and stay as they are.

## Review Focus

Failure modes a green suite would not show, most likely first. Task 2 checks each.

1. A name bound to a different object than before, such as `_visible_paragraphs` to `_body_paragraphs`: tests stay green while checking less.
2. A row dropped from a table a test loops over, such as `FORBIDDEN_PHRASES`.
3. A failed assert in a shared helper that no longer says what was wrong. pytest expands asserts only in test modules and in modules registered with it.
4. A monkeypatch that sets a name its reader no longer looks up.
5. A comment or docstring left pointing "below" or at the old file.

## The relocation map

**To `tests/_site_source.py`** (142 statements), by name:

`_SCRIPT`, `_SPEC`, `check_site_figures`, `REPO`, `BUILDER_NAMES`, `SITE`, `PLOT_PAGES`, `Embed`,
`REPLAY_EMBEDS`, `STRAY`, `_FENCE`, `_QUOTE_MARKER`, `_LINE`, `_LIST_ENTRY`, `Fence`,
`_fenced_blocks`, `_fences`, `_quote_depth`, `_unquoted`, `_expanded_prefix`, `_python_blocks`,
`_masked_cells`, `_masked_fences`, `_masked`, `_python_cells`, `_plot_cells`,
`_load_population_release`, `_load_uncertainty_diagnostic`, `_is_plot_cell`, `_dotted`,
`_is_show_call`, `_builder_calls`, `_facade_builders`, `_option_entries`, `_manifest_page`,
`_description_id`, `_embed_block`, `_DIV_CLOSE`, `_DIV_OPEN`, `_without`, `ARCHIVES`, `_listing`,
`COUNT`, `_page_8_section`, `BUILDER_CELL_PROGRAMS`, `_OPTION_LINES`, `_CAPTION_LINE`,
`_comment_lines`, `_page_cell_violations`, `_comment_line_violations`, `_CANONICAL_OPTIONS`,
`_ALT_BLOCK`, `_INLINE`, `REAL_PROSE`, `POPULATION_DEPARTURES`, `_demo_1d`, `_demo_density`,
`_demo_multi_mass`, `_visible_paragraphs`, `_body_paragraphs`, `_subset_source`, `_blocks`,
`_emptied_cell`, `_READ_WORD`, `_AUTOLINK`, `_READ_MARK`, `_READ_CLOSER`, `_read_items`,
`_read_words`, `_read_starts`, `_read_count`, `_PAGE_8`, `_population_manifest`,
`_PAGE_5_SPREADING`, `_page_8_sentences`, `BoundBy`, `External`, `Model`, `MODEL`, `ProseNumber`,
`BOTHWELL_DOI`, `_PAGE_8_BODY_PROSE_NUMBERS`, `_PAGE_8_OPTION_PROSE_NUMBERS`, `PROSE_NUMBERS`,
`_FRONT_MATTER`, `_CELL`, `_OPTION_LINE`, `_CAPTION_KEY`, `_PLAIN_OPTION`, `_OPTION_KEY`,
`_STRICT_ENTRY`, `_ONE_LINE_EXPRESSION`, `_EXPRESSION_MARK`, `_MARKED_EXPRESSION`,
`_MARKUP_CHARACTERS`, `_MARKUP`, `_LIST_MARKER`, `_TEXT_START`, `_TEXT_LINE`, `_HEADING_LINE`,
`_PLAIN_WORD`, `_PLAIN_TEXT`, `_DIV_FENCE_LINE`, `_BULLET_ITEM`, `_ITEM_CONTINUATION`, `_BACKTICKS`,
`_URL`, `_LINK`, `_MATH`, `_CLIP_DESCRIPTION_IDS`, `_EMBED_BODIES`, `_prose_number_violations`,
`_reader_prose`, `_cell_prose`, `_cell_problems`, `_OTHER_OPTION`, `_RAW_BLOCK`, `_entry_problems`,
`_without_clip_descriptions`, `_unsupported`, `_FRONT_MATTER_LINE`, `_front_matter_problems`,
`_shortcode_problems`, `_CONTROL_CATEGORIES`, `_control_problems`, `_numeral_problems`,
`_paragraphs`, `_marked`, `_inline_problems`, `_expressions`, `_overlaps`, `_code_spans`,
`_blanked`, `_without_code`, `_without_destinations`, `_claim`, `_is_whole`, `_word_at`,
`_source_violations`, `_test_function_names`, `_guarded_source`, `_U`

The assert at `:171` and the `exec_module` call at `:173` go with `_SPEC` and `check_site_figures`, in the same order.

**Everything else** goes by the line it starts on:

| Lines | Destination | Tests |
|---|---|---|
| 169-2960, 5685-5909 | `tests/test_site_figure_contract.py` | 58 |
| 2961-5684 | `tests/test_site_page_prose.py` | 96 |
| 5910-6869 | `tests/test_site_page_pins.py` | 8 |
| 6870-end | `tests/test_site_prose_numbers.py` | 10 |

With their imports and docstrings, a trial split gave files of about 1,820 (`_site_source.py`), 2,600, 2,680, 960 and 1,430 lines.

One exception: `REAL_ALT` (`:3141`) goes to `test_site_figure_contract.py`, its only user.

Why this shape:

- **The prose-number guard's functions are shared.** `_visible_paragraphs`, which other modules import, reads a page through `_subset_source`, which runs the guard. The guard's own tests stay in `test_site_prose_numbers.py`.
- **No test file imports from another.** The map was computed so that everything a file uses is either its own or in `_site_source.py`.
- **Both monkeypatch tests stay beside their readers,** so neither patch changes. `_page_figures`, `_cell_height`, `_private_builders` and `PRIVATE_FIGURE_HEIGHTS` are all in `test_site_figure_contract.py`. `REPLAY_EMBEDS` is imported there, and the patch replaces that module's binding, which is the one `_page_figures` reads.
- **`population_sentences` and its three users** are all in `test_site_page_prose.py`.

## Rules for the move

- **Statements** move as source text, decorators included, in their original relative order.
- **Comments:** a comment block directly before a statement moves with it. Every comment is kept.
- **Section markers** (`# --- … ---`) are the exception:
  - the contract file keeps the three at `:5685`, `:5729` and `:5781`;
  - the prose file keeps the nine at `:2961` to `:5136`;
  - the pins and numbers files hold one section each and keep none;
  - `_site_source.py` has these four:
    - `# --- pages, cells and fences ---` before `_SCRIPT`;
    - `# --- values more than one test file uses ---` before `_INLINE`;
    - `# --- a guarded page's blocks and phrases ---` before `_visible_paragraphs`;
    - `# --- numbers in prose, pages 5-8: one binder per number ---` before `BoundBy`.
- **Imports:** each file imports what it uses, from where the old module did, plus names from `_site_source`. Function-local imports stay where they are.

**Wording that changes, and nothing else does:**

| Where | From | To |
|---|---|---|
| comment before `PROSE_NUMBER_PAGES` (`:6906`) | `each has its table below, and none is skipped.` | `each has its table in ``PROSE_NUMBERS``, and none is skipped.` (rewrap to 88 columns) |
| `tests/test_generated_assets.py:35`, comment | `tests/test_site_figure_style.py` | `tests/_site_source.py` |
| `tests/test_generated_assets.py:498`, docstring | `tests/test_site_figure_style.py` | `tests/test_site_page_pins.py` |
| `tests/test_story_structure.py:329`, docstring | `test_site_figure_style` | `_site_source` |

**Importers.** Each of these imports the same names from `_site_source` instead, at the same place in the file unless ruff's import order moves a top-level one:

- `tests/test_check_site_claims.py:64`
- `tests/test_story_structure.py:330,339,421`
- `tests/test_generated_assets.py:934`
- `tests/test_palette_roles.py:39` (added after the design was approved)

## Module docstrings

Line breaks are free; the words are not.

**`tests/_site_source.py`:**

```text
What several test modules need to read the site's source pages.

It holds the plot pages and the clip table, the fence-aware scan that finds a
page's cells, the readers that turn a guarded page into its blocks, the
prose-number guard those readers rely on, the pinned values more than one test
file uses, and the one copy of ``scripts/check_site_figures.py`` they share.

It defines no test. ``tests/conftest.py`` registers it with pytest, so that a
failed assert here says what was wrong, as one in a test file does.
```

**`tests/test_site_figure_contract.py`:** the old docstring without its paragraph on rewritten pages. The builder paragraph now says that a builder cell's program is pinned exactly and its options by form, which is what `_page_cell_violations` checks, and the last paragraph is new.

```text
Source contract for the site's build-time plots.

Every plot cell on a page (a page may hold several) draws its figure once per
theme through the shared style and gives one identical caption per rendering.
A cell that calls a figure builder from ``clocks.viz`` must have one canonical
form. The page source is also checked against the figure manifest of
``scripts/check_site_figures.py``, and no page or the README may mention a
retired image file. Library modules that draw figures get the same colour check
as the cells. These are checks on source: the header and loop checks match
text, and the colour and display check reads the cell's syntax tree. They stop
a plot from bypassing the conventions, but they do not prove that a plot looks
right, nor, for a cell that calls no ``clocks.viz`` builder, that its style
block encloses the drawing (a builder cell does get that check).

For the two cells that draw committed data through a ``clocks.viz`` builder,
this module holds the cell's program to an exact pin
(``BUILDER_CELL_PROGRAMS``) and its option block to an exact form, with two
identical captions and, where there is alt text, two identical entries. It
requires any cell in which a builder call is found to be one of them. A builder
call is found when it is resolved from a ``clocks.viz`` import in the cell (any
of the four import forms, with aliases) or when the called name itself is a
builder's name; a builder imported from a private module under another name is
not found. It checks page source, so it does not try to prove that a figure is
visible on the rendered page: a surrounding block that hides its contents, a
stylesheet, or a script could still hide one. The rendered-site check
(``scripts/check_site_figures.py``) covers the rendered structure, and the
contact sheets and the phone-width measurements cover what a visitor sees.

Clip embeds are pinned whole: each is the text ``_embed_block`` builds from
``REPLAY_EMBEDS``, present exactly once and in the table's order, followed by
its description, and video markup anywhere else on a page is a violation. This
catches an embed's markup changed by mistake. It does not check what surrounds
a block, so it does not catch a canonical block inside a code fence or an HTML
comment, which Markdown does not render, or inside a wrapper that hides it. The
rendered-site check (``scripts/check_site_figures.py``) catches the first, and
part of the second: a block that was not rendered leaves no video, and the
count of themed elements against the manifest fails; a wrapper carrying one of
the markers that script names (``HIDING_CLASSES``, ``hidden``, ``aria-hidden``,
two inline styles, ``template``, ``noscript``, a closed ``details``) fails its
hidden-ancestor rule. A wrapper that hides by any other means, an opacity of
zero or a ``clip-path`` for two, passes both. Actual visibility, keyboard reach
and playback are browser checks, made by hand for each pull request that
changes a clip or its page.

Each clip's description and caption is also checked against its archive, and
each page's alt text against the manifest. The readers in ``_site_source`` that
find fences, cells and builder calls are tested here too.
```

**`tests/test_site_page_prose.py`:**

```text
The pages' sentences and the numbers in them.

A sentence the library builds must match its ``EXPECTED_PROSE`` pattern in
``scripts/check_site_figures.py``, and many patterns are also shown a malformed
sentence they must refuse. Numbers, names and figure descriptions that a page
states in its own text are checked against the constants, archives, studies and
figures they come from. The pages covered are 1 to 8, the particle-filter
method page and Reproducibility; a marker heads each section. Page 4's one test
is in page 2's section, and the glossary's is in page 6's.

Page 7 is not among the pages ``test_site_page_pins`` pins whole, because its
sentences would run the build-time study; its own pins are here.
```

**`tests/test_site_page_pins.py`:** the first line `The rewritten pages' cells and inline expressions, pinned whole.`, a blank line, then the old docstring's paragraph that begins "The pages the story rewrite rewrote", unchanged.

**`tests/test_site_prose_numbers.py`:**

```text
The prose-number guard on pages 5 to 8.

Every number written in digits, in the prose the guard reads, must be claimed
by a row of ``PROSE_NUMBERS``, which names what binds it: a value the row
computes, a dedicated test, a cited source, or the model's own notation. A
number spelled out in words is not looked for. The guard reads a small subset
of Markdown and reports anything outside it, so that text it cannot read is
refused, not skipped.

The guard and its tables are in ``_site_source``, because other tests read
pages through the guard. The list of guarded pages and the guard's tests are
here.
```

---

### Task 1: Make the split

**Files:**
- Create: `tests/_site_source.py`, `tests/test_site_figure_contract.py`, `tests/test_site_page_prose.py`, `tests/test_site_page_pins.py`, `tests/test_site_prose_numbers.py`, `tests/conftest.py`
- Delete: `tests/test_site_figure_style.py`
- Modify: the four importers above

**Interfaces:**
- Produces: `_site_source`, exporting every name in the map's first list.

- [ ] **Step 1: Record the baseline.** For each of the selections `not slow`, `slow` and the empty string, save `uv run pytest --collect-only -q -m "<selection>"` outside the repository.

- [ ] **Step 2: Write the split as a script, outside the repository,** that reads `git show aaa2611:tests/test_site_figure_style.py` and writes the five files from the map and the rules. Copy source text by line range; do not regenerate it with `ast.unparse`. Give each file the old module's whole import block, then let `uv run ruff check --fix` and `uv run ruff format` remove and order imports. Run ruff on the new files only, and confirm that it changed nothing but imports and blank lines.

- [ ] **Step 3: Add `tests/conftest.py`,** exactly:

```python
"""Let a failed assert in the shared page readers say what was wrong.

pytest expands asserts in test files on its own, and in a helper module only
if the module is registered before it is first imported.
"""

import pytest

pytest.register_assert_rewrite("_site_source")
```

- [ ] **Step 4: Update the importers and the four wordings, and delete the old module.** Then run `uv run ruff check --fix --select I` on the four importers: the new module name sorts differently in `test_check_site_claims.py` and `test_palette_roles.py`.

- [ ] **Step 5: Run the gate.**

Run: `uv run ruff format --check .`, `uv run ruff check .`, then `CLOCKS_REQUIRE_NODE=1 uv run pytest -q`
Expected: clean, clean, and `4513 passed, 14 deselected`

- [ ] **Step 6: Compare collection with Step 1.** Remove the file name of the old module and of the four new test files from each node id; the sorted lists must be identical under all three selections.

- [ ] **Step 7: Commit** everything as one commit, so that no commit has the tests twice or not at all.

### Task 2: Check the split independently

The controller does this, not Task 1's implementer. The scripts stay outside the repository; the PR shows the statement checker in full and its results.

- [ ] **Step 1: Statement check.** The checker takes the map from this document's list and line table, not from Task 1's script. It parses the old module and importers at `aaa2611` and the new files, and requires:
  - each file's non-import top-level statements equal, in order, the original statements the map gives it, both by `ast.dump` and as source text; the module docstrings equal the text above;
  - each importer's non-import statements equal its original's, apart from the two listed docstring changes and the imports from the old module. An import may change place only within its own run of imports. The whole file equals the original with the listed replacements and its imports sorted by ruff;
  - every import in every scope of these files means the same object as the original binding of that name, and the moved names are imported only from `_site_source`: no file here imports from one of the four new test files;
  - every name a moved statement uses resolves in its new module;
  - each comment keeps its text, its order and its place: inside, or directly before, the same statement as in the original. The two listed comment changes are the only differences;
  - each new file has exactly the section markers listed above, each before its named statement, and the importers keep theirs;
  - `tests/conftest.py` is exactly the text in Task 1;
  - `git diff --name-status aaa2611` lists exactly this plan, the six new files, the four importers as modified, and the old module as deleted, whether or not git reports the last as a rename.

- [ ] **Step 2: Show that the checker can pass and can fail.** It must accept a correct split first; until it does, a refusal means nothing. Then each of these, made in a copy, must be refused, with a message that names the mistake:
  - removing `"confidence interval"` from `FORBIDDEN_PHRASES`;
  - binding `_visible_paragraphs` to `_body_paragraphs` in `test_story_structure.py`;
  - swapping two statements in `_site_source.py`;
  - dropping one decorator;
  - deleting one comment;
  - moving the comment at `:1503`, which refers to "the test above", to another statement;
  - importing `POPULATION_DEPARTURES` from `test_site_page_prose` in `test_check_site_claims.py`;
  - importing `FORBIDDEN_PHRASES` from `test_site_page_prose` in `test_site_page_pins.py`;
  - dropping the import of `COUNT` from a file that uses it;
  - moving `test_palette_roles.py`'s changed import to the end of the file;
  - moving the section marker at `:5685` inside the function after it;
  - moving a comment from one line of a class to another;
  - deleting an assert in `tests/test_replays.py`, a file outside this change;
  - defining `COUNT` a second time in a test file, which would hide the shared one.

- [ ] **Step 3: Collection and counts.** Repeat Task 1's Step 6 from the committed trees, and compare pass, skip and deselect counts under both CI selections with `aaa2611`.

- [ ] **Step 4: Same mutants, same failures.** Apply each of these to both trees, run the old module and its importers on one and the new files and importers on the other, and compare the failing node ids with file names removed. They must be equal, and not empty:
  - page 8's `band_passes_sentence` loses a word;
  - page 5's spreading curve loses its dash-dot style, on the page only;
  - one clip height in the page source changes;
  - an unbound number is added to page 6's prose;
  - an HTML comment on a line of its own is added to page 8's prose;
  - one `EXPECTED_PROSE` pattern stops matching.

- [ ] **Step 5: Failure messages.** For the HTML-comment mutant, the output for a test that reaches `_subset_source` names the offending line in both trees, and without `tests/conftest.py` it does not. Use a fresh process for each run and pass pytest only test files: naming `_site_source.py` on the command line would itself switch the expansion on.
