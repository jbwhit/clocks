"""The story pages keep their approved order, titles and old-URL redirects."""

import re
import subprocess
from pathlib import Path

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


def _sidebar_story_pairs() -> list[tuple[str, str]]:
    lines = (SITE / "_quarto.yml").read_text("utf-8").splitlines()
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
        text = re.fullmatch(r'- text: "(.*)"', lines[i].strip())
        href = re.fullmatch(r"href: (\S+)", lines[i + 1].strip())
        if text is None or href is None:
            raise AssertionError(f"unexpected sidebar entry at {lines[i : i + 2]!r}")
        pairs.append((text.group(1), href.group(1)))
        i += 2
    return pairs


def _front_matter(path: str) -> str:
    text = (SITE / path).read_text("utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if match is None:
        raise AssertionError(f"{path} has no front matter")
    return match.group(1)


def test_sidebar_lists_the_story_in_order() -> None:
    assert tuple(_sidebar_story_pairs()) == STORY


def test_each_story_page_title_matches_its_sidebar_entry() -> None:
    for title, path in STORY:
        match = re.search(r'^title: "(.*)"$', _front_matter(path), re.MULTILINE)
        assert match is not None, f"{path} has no quoted title"
        assert match.group(1) == title, path


def test_landing_contents_list_follows_the_story_order() -> None:
    text = (SITE / "index.qmd").read_text("utf-8")
    _, _, after = text.partition("## Read the idea in eight pages\n")
    assert after, "landing page lacks the 'Read the idea in eight pages' heading"
    items = re.findall(r"^(\d+)\. \[([^\]]+)\]\(([^)]+)\)", after, re.MULTILINE)
    assert [int(n) for n, _, _ in items] == list(range(1, 9))
    assert [(t, p) for _, t, p in items] == [(t, p) for t, p in STORY]


def test_renamed_pages_redirect_from_their_old_urls() -> None:
    for new, old in RENAMED.items():
        assert f"aliases:\n  - {old}" in _front_matter(new), new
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
    alias_lines = {
        (new, f"  - {old}")
        for new, old in ((f"site/{n}", o) for n, o in RENAMED.items())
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
                and (name, line) not in alias_lines
            ):
                offenders.append(f"{name}:{number}")
    assert not offenders, f"old story slugs remain (skipped non-UTF-8: {skipped})"
