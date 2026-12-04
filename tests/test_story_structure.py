"""Source-level smoke checks of the story pages, for fast feedback.

These read the ``.qmd`` and ``_quarto.yml`` text. They do not model Markdown
or YAML, so a source can pass them and still render a broken page, or fail
them and render correctly. ``scripts/check_site_story.py`` checks the
rendered site and is the authority; it runs in CI after every render.
"""

import importlib.util
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SITE = ROOT / "site"

_SCRIPT = ROOT / "scripts" / "check_site_story.py"
_SPEC = importlib.util.spec_from_file_location("check_site_story", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
_CHECK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_CHECK)
STORY = tuple(
    (title, path.removesuffix(".html") + ".qmd") for title, path in _CHECK.STORY
)
RENAMED = {  # new path -> old file name its alias must redirect from
    "story/the-search.qmd": "the-search-in-one-dimension.html",
    "story/where-to-put-the-clocks.qmd": "into-the-plane.html",
    "story/point-or-blob.qmd": "beyond-point-masses.html",
}
# These name the old slugs on purpose: they assert the redirects.
OLD_SLUG_FILES = {
    "tests/test_story_structure.py",
    "tests/test_check_site_story.py",
    "scripts/check_site_story.py",
}
OLD_SLUGS = ("the-search-in-one-dimension", "into-the-plane", "beyond-point-masses")


def _sidebar_story_pairs(
    quarto_yml: str | None = None,
) -> list[tuple[str, str]]:
    if quarto_yml is None:
        quarto_yml = (SITE / "_quarto.yml").read_text("utf-8")
    lines = quarto_yml.splitlines()
    start = next(
        (
            i
            for i, ln in enumerate(lines)
            if ln.strip() == '- section: "Part 1 — The Story"'
        ),
        None,
    )
    if start is None:
        raise AssertionError("no 'Part 1 — The Story' section in _quarto.yml")
    pairs: list[tuple[str, str]] = []
    i = start + 1
    if lines[i].strip() != "contents:":
        raise AssertionError(
            f"expected 'contents:' after the section, got {lines[i]!r}"
        )
    i += 1
    while i < len(lines) and lines[i].strip().startswith("- text:"):
        if i + 1 >= len(lines):
            raise AssertionError(f"sidebar entry {lines[i]!r} has no href line")
        text = re.fullmatch(r'- text: "(.*)"', lines[i].strip())
        href = re.fullmatch(r"href: (\S+)", lines[i + 1].strip())
        if text is None or href is None:
            raise AssertionError(f"unexpected sidebar entry at {lines[i : i + 2]!r}")
        pairs.append((text.group(1), href.group(1)))
        i += 2
    if i < len(lines):
        indent = len(lines[start]) - len(lines[start].lstrip())
        closer = lines[i]
        closes = closer.strip().startswith("- section:") and (
            len(closer) - len(closer.lstrip()) <= indent
        )
        if not closes:
            raise AssertionError(f"story block does not close cleanly at {closer!r}")
    return pairs


def _alias_lines(path: str, old: str) -> list[int]:
    """1-based lines of the front matter that name ``old``, under ``aliases``."""
    front = _front_matter(path)
    assert re.search(r"^aliases:", front, re.M), f"{path} lacks an 'aliases' key"
    lines = [n for n, ln in enumerate(front.splitlines(), 2) if old in ln]
    assert lines, f"{path} aliases do not list {old}"
    return lines


_FENCE = re.compile(r"^(`{3,}|~{3,}).*?^\1[ \t]*$", re.M | re.DOTALL)


def _strip_comments(text: str) -> str:
    """Drop HTML comments, but leave fenced code blocks alone."""
    out = []
    last = 0
    for fence in _FENCE.finditer(text):
        out.append(re.sub(r"<!--.*?-->", "", text[last : fence.start()], flags=re.S))
        out.append(fence.group(0))
        last = fence.end()
    out.append(re.sub(r"<!--.*?-->", "", text[last:], flags=re.S))
    return "".join(out)


def _front_matter(path: str) -> str:
    text = (SITE / path).read_text("utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if match is None:
        raise AssertionError(f"{path} has no front matter")
    return match.group(1)


def test_sidebar_lists_the_story_in_order() -> None:
    assert tuple(_sidebar_story_pairs()) == STORY


_FIXTURE = """\
  - section: "Part 1 — The Story"
    contents:
      - text: "A"
        href: story/a.qmd
      - text: "B"
        href: story/b.qmd
"""
_CLOSER = '  - section: "Part 2 — Under the Hood"\n'


@pytest.mark.parametrize(
    "text",
    [
        _FIXTURE + "      - story/extra.qmd\n" + _CLOSER,
        _FIXTURE + '      - href: story/extra.qmd\n        text: "X"\n' + _CLOSER,
        _FIXTURE + '      - section: "Nested"\n' + _CLOSER,
        _FIXTURE + '      - text: "X"',
    ],
    ids=[
        "bare-entry",
        "href-first",
        "nested-section",
        "trailing-text",
    ],
)
def test_sidebar_parser_rejects_a_malformed_story_block(text: str) -> None:
    with pytest.raises(AssertionError):
        _sidebar_story_pairs(text)


def test_sidebar_parser_accepts_a_well_formed_block() -> None:
    expected = [("A", "story/a.qmd"), ("B", "story/b.qmd")]
    assert _sidebar_story_pairs(_FIXTURE + _CLOSER) == expected
    assert _sidebar_story_pairs(_FIXTURE) == expected


def test_each_story_page_title_matches_its_sidebar_entry() -> None:
    for title, path in STORY:
        match = re.search(r'^title: "(.*)"$', _front_matter(path), re.MULTILINE)
        assert match is not None, f"{path} has no quoted title"
        assert match.group(1) == title, path


def test_renamed_pages_redirect_from_their_old_urls() -> None:
    for new, old in RENAMED.items():
        _alias_lines(new, old)
        old_source = SITE / "story" / (old.removesuffix(".html") + ".qmd")
        assert not old_source.exists(), f"{old_source} would block the alias"


def test_no_current_file_names_an_old_story_slug() -> None:
    tracked = subprocess.run(
        ["git", "ls-files", "site", "scripts", "tests", "src", "README.md"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    required = {
        "site/index.qmd",
        "site/_quarto.yml",
        "README.md",
        "scripts/check_site_links.py",
    }
    assert required <= set(tracked), f"scan misses {required - set(tracked)}"
    assert len(tracked) > 50, f"scan saw only {len(tracked)} files"
    alias_lines = {
        (f"site/{new}", number)
        for new, old in RENAMED.items()
        for number in _alias_lines(new, old)
    }
    skipped: list[str] = []
    offenders: list[str] = []
    for name in tracked:
        path = ROOT / name
        if not path.is_file() or name in OLD_SLUG_FILES:
            continue
        try:
            lines = path.read_text("utf-8").splitlines()
        except UnicodeDecodeError:
            skipped.append(name)
            continue
        for number, line in enumerate(lines, 1):
            if (
                any(slug in line for slug in OLD_SLUGS)
                and (name, number) not in alias_lines
            ):
                offenders.append(f"{name}:{number}")
    assert not offenders, (
        f"old story slugs remain in {offenders} (skipped non-UTF-8: {skipped})"
    )


def _prose(name: str) -> str:
    """Source text minus comments, whitespace folded."""
    text = _strip_comments((SITE / "story" / name).read_text("utf-8"))
    return re.sub(r"\s+", " ", text).strip()


def test_each_hand_off_sentence_is_present() -> None:
    blob = _prose("point-or-blob.qmd")
    clocks = _prose("where-to-put-the-clocks.qmd")
    hidden = _prose("two-hidden-masses.qmd")
    many = _prose("how-many-masses.qmd")

    # Page 5 ends on its hand-off, and its old callout and its link are gone.
    assert blob.endswith(
        "The [next page](two-hidden-masses.qmd) goes back to point masses, "
        "two of them, and asks which is which."
    )
    assert "one last question" not in blob
    assert "someday-maybe" not in blob
    # The page ends on its hand-off, so the sentence is in its last paragraph.
    assert clocks.endswith(
        "The [next page](point-or-blob.qmd) asks whether the mass is a point at all."
    )
    assert "The [next page](how-many-masses.qmd) stops cheating." in hidden
    assert (
        "In the point-mass searches so far, we supplied the number of masses "
        "in advance" in many
    )
    assert many.endswith(
        "The [last page](gravitational-echolocation.qmd) turns from counting "
        "masses to a stranger question: could a head full of clocks *feel* one?"
    )


def _landing_entries() -> dict[str, str]:
    """Each landing-list entry, keyed by the page it links, whitespace folded.

    An entry is a ``N. [Title](path)`` line plus its indented continuation
    lines, up to the blank line that ends the list.
    """
    lines = (SITE / "index.qmd").read_text("utf-8").splitlines()
    start = lines.index("## Read the idea in eight pages") + 1
    entries: list[str] = []
    for line in lines[start:]:
        if re.match(r"\d+\. ", line):
            entries.append(line)
        elif entries and line.strip():
            entries[-1] += " " + line
        elif entries:
            break
    keyed: dict[str, str] = {}
    for entry in entries:
        link = re.search(r"\]\((story/[^)]+\.qmd)\)", entry)
        assert link is not None, f"landing entry without a story link: {entry!r}"
        keyed[link.group(1)] = re.sub(r"\s+", " ", entry).strip()
    return keyed


def _first_paragraph(path: str) -> str:
    """The page's first paragraph in the source, whitespace folded.

    It starts after the front matter and at most one ``## `` heading line,
    skipping the blank lines after each, and runs to the next blank line.
    """
    text = (SITE / path).read_text("utf-8")
    match = re.match(r"---\n.*?\n---\n", text, re.DOTALL)
    assert match is not None, f"{path} has no front matter"
    lines = text[match.end() :].splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].startswith("## "):
        i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
    paragraph: list[str] = []
    while i < len(lines) and lines[i].strip():
        paragraph.append(lines[i])
        i += 1
    return re.sub(r"\s+", " ", " ".join(paragraph)).strip()


def test_each_page_states_its_landing_question() -> None:
    entries = _landing_entries()
    assert len(_CHECK.QUESTIONS) == len(STORY)
    for (_, path), question in zip(STORY, _CHECK.QUESTIONS, strict=True):
        assert path in entries, f"no landing entry links {path}"
        assert entries[path].endswith(f"— {question}"), entries[path]
        paragraph = _first_paragraph(path)
        assert _CHECK.states_question(paragraph, question), (
            f"{path}: first paragraph does not state {question!r} as a sentence: "
            f"{paragraph!r}"
        )


def test_page_8_makes_no_claim_about_every_earlier_page() -> None:
    """Page 8 once opened this paragraph with a claim about every earlier
    page, which a rewrite of any of them could make false; the paragraph now
    opens on its own claim, and says what the target is harder than: the
    same mass read against a distant reference, which would keep the shared
    offset the contrasts discard."""
    echo = _prose("gravitational-echolocation.qmd")
    heading = "## What an exterior mass shows the head "
    assert "Every previous page" not in echo
    assert "every previous page" not in echo
    assert heading in echo
    after = echo.split(heading, 1)[1]
    assert after.startswith(
        "An exterior mass is a harder target without a distant reference than "
        "with one: it shifts all"
    )


def _page_8_reading():
    """Page 8 read as the prose-number guard reads it: its body paragraphs, and
    its visible blocks with captions and alt text (``test_site_figure_style``)."""
    from test_site_figure_style import _body_paragraphs, _visible_paragraphs

    page = SITE / "story" / "gravitational-echolocation.qmd"
    return _body_paragraphs(page), _visible_paragraphs(page)


def test_page_8_leaves_commands_to_getting_started() -> None:
    """The Reproduce callout is gone, and with it every command: Getting
    Started says what ``demo-echolocation-3d`` writes."""
    from test_site_figure_style import _read_count

    _, everything = _page_8_reading()
    for gone in ("uv run", "demo-echolocation-3d", "scan_echolocation_range"):
        assert _read_count(everything, gone) == 0, gone
    text = (SITE / "story" / "gravitational-echolocation.qmd").read_text("utf-8")
    assert 'title="Reproduce"' not in text
    assert ".callout" not in text


# The coda's assumptions paragraph: the first under its heading, directly
# before the table.
CODA_ASSUMPTIONS = (
    "The simulation runs in units where $G = c = 1$, but nothing stops us from "
    "asking the question in SI. `{python} assumptions_sentence()` These are "
    "assumptions for an estimate, not measured properties of any head. Sitting "
    "long and still enough, could she feel the Sun? Jupiter?"
)
# The coda's paragraphs after the table, whole, in page order: each generated
# sentence with the fixed prose that bounds it to the assumed instrument.
CODA_PARAGRAPHS = (
    (
        "`{python} earth_sentence()` A laboratory has resolved a gradient of that "
        "size: [Bothwell et al., Nature 2022]"
        "(https://doi.org/10.1038/s41586-021-04349-7) measured a fractional "
        "frequency gradient of −9.8(2.3) × 10⁻²⁰ per millimeter, in their "
        "apparatus's coordinates, within a millimeter-scale sample of ultracold "
        "strontium, and report it consistent with the predicted redshift."
    ),
    (
        "The Sun is stranger, because the Earth falls freely around it. "
        "Subtracting the mean across the head removes only a spatial constant, "
        "the common-mode offset; it leaves the gradient alone. Free fall does "
        "not: in the Earth's freely falling frame the leading solar gradient "
        "cancels, the equivalence principle enforcing itself, and what survives "
        "inside the head is a tidal differential. `{python} sun_sentence()` "
        "Averaging longer lowers only the statistical noise: with these clocks, "
        "this baseline and this floor, the assumed systematic floor stays above "
        "the static solar signal however long she sits, and no amount of focus "
        "recovers the term that free fall has removed."
    ),
    (
        "Jupiter, from Earth, is further out of reach. `{python} jupiter_sentence()` "
        "For the assumed clocks, baseline and floor, the arithmetic shows two "
        "things: from a chair on Earth the tide falls far beneath the floor, and a "
        "head that *holds station* at that distance from Jupiter, engines burning, "
        "would clear it. It does not show that hovering is the only way to feel "
        "Jupiter; it shows why the example hovers rather than orbits: an orbit is "
        "free fall, which removes the leading $1/R^2$ gradient and leaves only a "
        "tidal differential."
    ),
    (
        "There is a familiar shape in all this. `{python} horizon_sentence()` That "
        "horizon is an instrument estimate, from the assumed floor and the static "
        "solar gradient, not a physical limit, and the Sun sitting beyond it shows "
        "how quickly a differential signal loses to an instrument floor. For these "
        "clocks, this baseline and this floor, the caveat about range becomes "
        "absolute for a Sun-sized mass: held static within the horizon, where the "
        "leading signal clears the floor, she could feel direction and pull, but, "
        "not knowing how massive it is, never distance anywhere outside the Sun "
        "itself, a presence, not a place. Which may be the most meditative "
        "conclusion physics has on offer."
    ),
)


def test_the_coda_is_bounded() -> None:
    """The coda's qualified claims are fixed prose around its generated
    numbers: the assumptions are called assumptions, directly before the
    table; averaging lowers only the statistical noise, and the assumed floor
    stays above the static Sun; the freely falling Earth keeps only a tidal
    term, and subtracting the mean removes only a spatial constant; the
    Jupiter arithmetic shows what it shows and no more; the horizon is an
    instrument estimate, and "direction and pull" holds within it while
    "never distance" and "absolute" hold for a Sun-sized mass whose mass she
    does not know ("not knowing how massive it is") and the assumed clocks,
    baseline and floor: the curvature term that separates mass from range
    stays beneath the floor outside the Sun, while with the mass known the
    gradient alone would give the range. The coda's body after its heading is exactly
    these paragraphs, in order, so none can move or gain a neighbour; the last
    ends the page; the cut claims are gone; and the millimeter measurement is
    cited, not stated flatly."""
    from test_site_figure_style import _read_count

    text = (SITE / "story" / "gravitational-echolocation.qmd").read_text("utf-8")
    heading = "## Coda: could she feel the Sun?\n"
    assert text.count(heading) == 1
    before_table, table = text.split(heading, 1)[1].split("```{python}\n", 1)
    assert " ".join(before_table.split()) == CODA_ASSUMPTIONS
    assert table.startswith(
        "#| code-fold: true\nfrom IPython.display import Markdown\n"
        "from clocks._coda import coda_table\n\nMarkdown(coda_table())\n```\n"
    )
    body, everything = _page_8_reading()
    coda = body[body.index("## Coda: could she feel the Sun?") + 1 :]
    assert coda == [CODA_ASSUMPTIONS, *CODA_PARAGRAPHS]
    for phrase in (
        "never distance",
        "becomes absolute",
        "direction and pull",
        "not knowing how massive it is",
    ):
        assert _read_count(everything, phrase) == 1, phrase
    for gone in (
        "centering erases",
        "cloud tops",
        "clock networks",
        "beyond hopeless",
        "no future clock",
        "even inside the horizon",
        "she would have to go",
    ):
        assert _read_count(everything, gone) == 0, gone
