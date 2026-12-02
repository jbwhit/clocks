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

    assert (
        "First, though, back to point masses, now "
        "[two of them](two-hidden-masses.qmd)." in blob
    )
    assert "one last question" not in blob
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


def test_page_8_makes_no_claim_about_every_earlier_page() -> None:
    """Page 8 once opened this paragraph with a claim about every earlier
    page, which a rewrite of any of them could make false; the paragraph now
    opens on its own claim."""
    echo = _prose("gravitational-echolocation.qmd")
    heading = "## What an exterior mass shows the head "
    assert "Every previous page" not in echo
    assert "every previous page" not in echo
    assert heading in echo
    after = echo.split(heading, 1)[1]
    assert after.startswith("An exterior mass is a harder target")
