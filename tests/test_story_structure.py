"""The story pages keep their approved order, titles and old-URL redirects."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SITE = ROOT / "site"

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


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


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
    entry_indent = _indent(lines[i]) + 2
    i += 1
    while i < len(lines) and lines[i].strip().startswith("- text:"):
        if i + 1 >= len(lines):
            raise AssertionError(f"sidebar entry {lines[i]!r} has no href line")
        if _indent(lines[i]) != entry_indent or _indent(lines[i + 1]) != (
            entry_indent + 2
        ):
            raise AssertionError(f"misindented sidebar entry at {lines[i : i + 2]!r}")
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
            len(closer) - len(closer.lstrip()) == indent
        )
        if not closes:
            raise AssertionError(f"story block does not close cleanly at {closer!r}")
    return pairs


def _alias_entry_line(path: str, old: str) -> int:
    """1-based line of the sole alias entry, inside a real `aliases:` block."""
    lines = (SITE / path).read_text("utf-8").splitlines()
    assert lines[0] == "---", f"{path} has no front matter"
    end = lines.index("---", 1)
    front = lines[:end]
    assert front.count("aliases:") == 1, f"{path} lacks a top-level 'aliases:'"
    start = front.index("aliases:")
    block = []
    for line in front[start + 1 :]:
        if line and not line.startswith(" "):
            break
        block.append(line)
    assert block == [f"  - {old}"], f"{path} aliases block is {block!r}"
    return start + 2


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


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
        _FIXTURE + '      - text: "X"\n      href: story/x.qmd\n' + _CLOSER,
    ],
    ids=[
        "bare-entry",
        "href-first",
        "nested-section",
        "trailing-text",
        "dedented-href",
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


def test_landing_contents_list_follows_the_story_order() -> None:
    text = _strip_comments((SITE / "index.qmd").read_text("utf-8"))
    _, _, after = text.partition("## Read the idea in eight pages\n")
    assert after, "landing page lacks the 'Read the idea in eight pages' heading"
    items = []
    seen_item = False
    for line in after.lstrip("\n").splitlines():
        match = re.fullmatch(r"(\d+)\. \[([^\]]+)\]\(([^)]+)\)(.*)", line)
        if match:
            items.append(match.groups()[:3])
            seen_item = True
        elif not seen_item:
            raise AssertionError(f"list must follow the heading, got {line!r}")
        elif line.strip() and not line.startswith("   "):
            break  # first column-0 non-item line ends the list
    assert [int(n) for n, _, _ in items] == list(range(1, 9))
    assert [(t, p) for _, t, p in items] == [(t, p) for t, p in STORY]


def test_renamed_pages_redirect_from_their_old_urls() -> None:
    for new, old in RENAMED.items():
        _alias_entry_line(new, old)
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
        (f"site/{new}", _alias_entry_line(new, old)) for new, old in RENAMED.items()
    }
    skipped: list[str] = []
    offenders: list[str] = []
    for name in tracked:
        path = ROOT / name
        if not path.is_file() or name == "tests/test_story_structure.py":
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
    assert not offenders, f"old story slugs remain (skipped non-UTF-8: {skipped})"


def _rendered_prose(name: str) -> str:
    """Source text minus what renders without linked prose, whitespace folded."""
    text = (SITE / "story" / name).read_text("utf-8")
    text = _strip_comments(text)
    text = re.sub(r"^(`{3,}|~{3,}).*?^\1[ \t]*$", "", text, flags=re.M | re.DOTALL)
    text = re.sub(r"(`+).+?\1", "", text, flags=re.DOTALL)
    return re.sub(r"\s+", " ", text).strip()


def _callout(prose: str, title: str) -> str:
    start = prose.index(f'::: {{.callout-note title="{title}"}}')
    body = prose[start:]
    return body[: body.index(" :::", 1)]


def test_each_hand_off_names_the_page_that_follows() -> None:
    blob = _rendered_prose("point-or-blob.qmd")
    clocks = _rendered_prose("where-to-put-the-clocks.qmd")
    hidden = _rendered_prose("two-hidden-masses.qmd")
    many = _rendered_prose("how-many-masses.qmd")

    blob_note = _callout(blob, "Where this could go")
    assert (
        "First, though, back to point masses, now "
        "[two of them](two-hidden-masses.qmd)." in blob_note
    )
    assert "one last question" not in blob

    plane_note = _callout(clocks, "2D costs particles")
    assert (
        "Before that, the [next page](point-or-blob.qmd) asks whether the mass "
        "is a point at all." in plane_note
    )
    assert "two masses on a plane, with six parameters," in plane_note
    assert "multi-mass pages" not in plane_note

    hidden_note = _callout(hidden, "The question behind the question")
    assert "The [next page](how-many-masses.qmd) stops cheating." in hidden_note

    _, _, first = many.partition("## The question behind the question ")
    assert first.startswith(
        "In the point-mass searches so far, we supplied the number of masses in advance"
    )
    closing = (
        "The [last page](gravitational-echolocation.qmd) turns from counting "
        "masses to a stranger question: could a head full of clocks *feel* one?"
    )
    assert many.endswith(closing)
    raw = _strip_comments((SITE / "story" / "how-many-masses.qmd").read_text("utf-8"))
    _, blank, last_paragraph = raw.rstrip().rpartition("\n\n")
    assert blank, "closing sentence is not a paragraph of its own"
    assert last_paragraph == closing, (
        "closing hand-off must start at column 0 after a blank line, "
        f"got {last_paragraph!r}"
    )
