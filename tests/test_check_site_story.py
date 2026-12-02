"""Tests of the rendered-site story check, on a minimal fixture output tree.

The fixture copies the element shapes Quarto 1.11.9 renders: the sidebar
section, the landing heading and list, the callout with its title element,
the ``page-navigation`` wrapper and the redirect stub's script. Each failing
case breaks one thing in that tree and expects the check to name it.
"""

import importlib.util
import re
from collections.abc import Callable
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_story.py"
_SPEC = importlib.util.spec_from_file_location("check_site_story", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check)

# The landing list's questions and page 7's opening paragraph, written out
# rather than built from check.QUESTIONS, so that a weaker QUESTIONS would let
# the tail mutation pass.
_QUESTIONS = (
    "Is this real?",
    "Near and light, or far and heavy?",
    "How does a machine do what the last page did by hand?",
    "Why not a neat row?",
    "Is it even a point?",
    "Which is which?",
    "Who told you there were two?",
    "How far does the sense reach?",
)
_PAGE_7 = "story/how-many-masses.html"
_PAGE_7_OPENING = (
    "Who told you there were two? In the point-mass searches so far, the number "
    "of masses was fixed in advance."
)
OK_LINE = (
    "Story contract OK: 8 pages, 7 transitions, 4 hand-offs, 8 questions, 3 redirects."
)
STUB = """<html><head><title>Redirect</title><script type="text/javascript">
    var redirects = {redirects};
    window.location.replace(redirects[""]);
  </script></head><body></body></html>
"""


def _callout(title: str, body: str) -> str:
    return (
        '<div class="callout callout-style-default callout-note callout-titled">\n'
        '<div class="callout-header d-flex align-content-center">\n'
        '<div class="callout-icon-container"><i class="callout-icon"></i></div>\n'
        '<div class="callout-title-container flex-fill">\n'
        f'<span class="screen-reader-only">Note</span>{title}\n</div>\n</div>\n'
        f'<div class="callout-body-container callout-body">\n{body}\n</div>\n</div>\n'
    )


def _link(page: str, text: str) -> str:
    return f'<a href="../story/{page}.html">{text}</a>'


def _nav(previous: str | None, nxt: str | None) -> str:
    def side(kind: str, page: str | None, label: str) -> str:
        link = ""
        if page is not None:
            link = (
                f'<a href="../story/{page}.html" class="pagination-link">'
                f'<span class="nav-page-text">{label}</span></a>'
            )
        return f'<div class="nav-page nav-page-{kind}">\n{link}\n</div>\n'

    return (
        '<nav class="page-navigation" aria-label="Page">\n'
        + side("previous", previous, "Prev")
        + side("next", nxt, "Next")
        + "</nav>\n"
    )


def _page(index: int) -> str:
    title, path = check.STORY[index]
    slugs = [p.removeprefix("story/").removesuffix(".html") for _, p in check.STORY]
    previous = slugs[index - 1] if index > 0 else None
    nxt = slugs[index + 1] if index < 7 else None
    body = f"<p>Some prose. {_QUESTIONS[index]}</p>\n"
    if path == _PAGE_7:
        body = f"<h2>The question behind the question</h2>\n<p>{_PAGE_7_OPENING}</p>\n"
    for hand_off in check.HAND_OFFS:
        if hand_off.page != path:
            continue
        target = hand_off.target.removeprefix("story/").removesuffix(".html")
        anchor = _link(target, hand_off.link_text)
        sentence = hand_off.sentence.replace(hand_off.link_text, anchor, 1)
        paragraph = f"<p>Earlier prose. {sentence}</p>"
        if hand_off.block == "last paragraph":
            body += paragraph + "\n"
        else:
            body += _callout(hand_off.block, paragraph)
    return (
        f"<html><body>{_sidebar('../')}<div id='quarto-content'>\n"
        '<main class="content" id="quarto-document-content">\n'
        f'<header id="title-block-header"><h1 class="title">{title}</h1></header>\n'
        f"<section>\n{body}</section>\n</main>\n"
        f"{_nav(previous, nxt)}</div></body></html>\n"
    )


def _sidebar(prefix: str) -> str:
    side = "".join(
        f'<li class="sidebar-item"><div class="sidebar-item-container">'
        f'<a href="{prefix}{path}" class="sidebar-item-text sidebar-link">'
        f'<span class="menu-text">{title}</span></a></div></li>\n'
        for title, path in check.STORY
    )
    return (
        '<nav id="quarto-sidebar" class="sidebar">'
        '<ul class="list-unstyled mt-1">'
        '<li class="sidebar-item sidebar-item-section"><div>'
        '<button class="sidebar-item-toggle"><span class="menu-text" '
        'id="quarto-sidebar-section-1-label">Part 1 — The Story</span>'
        "</button></div>"
        f'<ul id="quarto-sidebar-section-1" class="sidebar-section">\n{side}</ul>'
        "</li>"
        '<li class="sidebar-item sidebar-item-section"><div>'
        '<span class="menu-text">Part 2 — Under the Hood</span></div>'
        '<ul class="sidebar-section"><li class="sidebar-item"><div>'
        f'<a href="{prefix}method/the-particle-filter.html" class="sidebar-link">'
        '<span class="menu-text">The Particle Filter</span></a></div></li></ul>'
        "</li></ul></nav>\n"
    )


def _index() -> str:
    items = "".join(
        f'<li><a href="./{path}">{title}</a> — {question}</li>\n'
        for (title, path), question in zip(check.STORY, _QUESTIONS, strict=True)
    )
    return (
        f"<html><body>{_sidebar('./')}"
        '<main class="content" id="quarto-document-content">\n'
        '<header><h1 class="title">GPS in Reverse</h1></header>\n'
        '<section id="read-the-idea-in-eight-pages" class="level2">\n'
        '<h2 class="anchored">Read the idea in eight pages</h2>\n'
        f'<ol type="1">\n{items}</ol>\n</section>\n</main></body></html>\n'
    )


@pytest.fixture
def out(tmp_path: Path) -> Path:
    (tmp_path / "story").mkdir()
    (tmp_path / "index.html").write_text(_index(), "utf-8")
    for i, (_, path) in enumerate(check.STORY):
        (tmp_path / path).write_text(_page(i), "utf-8")
    for old, new in check.REDIRECTS.items():
        name = new.removeprefix("story/")
        (tmp_path / old).write_text(
            STUB.replace("{redirects}", '{"":"' + name + '"}'), "utf-8"
        )
    return tmp_path


def _edit(path: str, old: str, new: str, after: str = "") -> Callable[[Path], None]:
    """Replace the first ``old`` that follows the marker ``after``."""

    def mutate(out: Path) -> None:
        file = out / path
        text = file.read_text("utf-8")
        start = text.index(after)
        assert old in text[start:], f"fixture lacks {old!r}"
        file.write_text(
            text[:start] + text[start:].replace(old, new, 1),
            "utf-8",
        )

    return mutate


def _landing_in_code(out: Path) -> None:
    file = out / "index.html"
    text = file.read_text("utf-8")
    start, end = text.index('<ol type="1">'), text.index("</ol>") + len("</ol>")
    file.write_text(
        text[:start] + "<pre><code>" + text[start:end] + "</code></pre>" + text[end:],
        "utf-8",
    )


def _swap_landing(out: Path) -> None:
    file = out / "index.html"
    lines = file.read_text("utf-8").splitlines(keepends=True)
    first = next(i for i, ln in enumerate(lines) if ln.startswith("<li><a"))
    lines[first], lines[first + 1] = lines[first + 1], lines[first]
    file.write_text("".join(lines), "utf-8")


def _drop_sidebar_entry(out: Path) -> None:
    file = out / "index.html"
    text = file.read_text("utf-8")
    start = text.index('<li class="sidebar-item"><div class="sidebar-item-container">')
    end = text.index("</li>", start) + len("</li>\n")
    file.write_text(text[:start] + text[end:], "utf-8")


def _reorder_sidebar(out: Path) -> None:
    file = out / "index.html"
    text = file.read_text("utf-8")
    a = text.index('<li class="sidebar-item"><div class="sidebar-item-container">')
    b = text.index("</li>\n", a) + len("</li>\n")
    c = text.index("</li>\n", b) + len("</li>\n")
    file.write_text(text[:a] + text[b:c] + text[a:b] + text[c:], "utf-8")


def _landing_ninth(out: Path) -> None:
    _edit(
        "index.html", "</ol>", '<li><a href="./story/the-search.html">x</a></li></ol>'
    )(out)


def _remove_file(out: Path) -> None:
    (out / "story/how-many-masses.html").unlink()


def _stub_becomes_page(out: Path) -> None:
    (out / "story/into-the-plane.html").write_text(_page(3), "utf-8")


def _link_outside_callout(out: Path) -> None:
    anchor = '<a href="../story/two-hidden-masses.html">two of them</a>'
    _edit("story/point-or-blob.html", anchor, "two of them")(out)
    _edit("story/point-or-blob.html", "</section>", f"<p>{anchor}</p></section>")(out)


def _reorder_story_sidebar(out: Path) -> None:
    file = out / "story/the-search.html"
    text = file.read_text("utf-8")
    a = text.index('<li class="sidebar-item"><div class="sidebar-item-container">')
    b = text.index("</li>\n", a) + len("</li>\n")
    c = text.index("</li>\n", b) + len("</li>\n")
    file.write_text(text[:a] + text[b:c] + text[a:b] + text[c:], "utf-8")


def _no_story_sidebar(out: Path) -> None:
    _edit("story/the-search.html", 'id="quarto-sidebar"', 'id="other"')(out)


def _alter_sentence(out: Path) -> None:
    _edit("story/point-or-blob.html", "back to point masses", "back to blobs")(out)


def _opening_in_code(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f"<pre><code>{_PAGE_7_OPENING}</code></pre><p>x",
    )(out)


_PARAGRAPH = re.compile(r"<p>Earlier prose\..*?</p>", re.S)
_TARGET = '<a href="../story/two-hidden-masses.html">two of them</a>'
_REAL = "First, though, back to point masses, now two of them."


def _rewrite_paragraph(html: str) -> Callable[[Path], None]:
    def mutate(out: Path) -> None:
        file = out / "story/point-or-blob.html"
        text = file.read_text("utf-8")
        assert _PARAGRAPH.search(text)
        file.write_text(_PARAGRAPH.sub(lambda _: html, text), "utf-8")

    return mutate


def _link_in_neighbour(out: Path) -> None:
    _rewrite_paragraph(f"<p>{_REAL} See {_TARGET}.</p>")(out)


def _sentence_links_elsewhere(out: Path) -> None:
    other = '<a href="../story/the-search.html">two of them</a>'
    _rewrite_paragraph(
        f"<p>First, though, back to point masses, now {other}. Also {_TARGET}.</p>"
    )(out)


def _second_link(out: Path) -> None:
    _rewrite_paragraph(f"<p>{_REAL.replace('two of them', _TARGET)} Or {_TARGET}.</p>")(
        out
    )


def _real_sentence_in_code(out: Path) -> None:
    _rewrite_paragraph(f"<p>False, now {_TARGET}. <code>{_REAL}</code></p>")(out)


def _opening_after_list(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f"<ul><li>x</li></ul><p>{_PAGE_7_OPENING}",
    )(out)


def _opening_in_details(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f"<details><p>{_PAGE_7_OPENING}",
    )(out)
    _edit(_PAGE_7, "in advance.</p>", "in advance.</p></details>")(out)


_FIRST_LINK = (
    '<a href="./story/clocks-as-gravimeters.html" '
    'class="sidebar-item-text sidebar-link">'
)
_ITEM = (
    '<li class="sidebar-item"><div class="sidebar-item-container">'
    '<a href="./story/point-or-blob.html"'
)


def _opening_after_subheading(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f"<section><h3>An aside</h3>\n<p>{_PAGE_7_OPENING}",
    )(out)
    _edit(_PAGE_7, "in advance.</p>", "in advance.</p></section>")(out)


def _question_in_second_paragraph(out: Path) -> None:
    _edit(
        "story/two-hidden-masses.html",
        "<p>Some prose. Which is which?</p>",
        "<p>Some prose.</p>\n<p>Which is which?</p>",
    )(out)


def _unlinked_sidebar_item(out: Path) -> None:
    _edit("index.html", _FIRST_LINK, "<span>")(out)
    _edit("index.html", "</a>", "</span>")(out)


def _nested_sidebar_list(tag: str) -> Callable[[Path], None]:
    """Item 5 keeps its one link and gains a nested list; still 8 direct li."""
    end = '<span class="menu-text">Point or Blob?</span></a></div>'
    return _edit(
        "index.html", end, f"{end}<{tag}><li>An aside</li></{tag}>", after=_ITEM
    )


_NESTED = "index.html: sidebar: item 5 must hold one link and no nested list"


CASES: list[tuple[str, Callable[[Path], None], str]] = [
    ("landing-list-in-code-fence", _landing_in_code, "no list"),
    ("landing-ninth-entry", _landing_ninth, "9 entries"),
    ("landing-entries-swapped", _swap_landing, "landing entry 1"),
    ("sidebar-entry-missing", _drop_sidebar_entry, "index.html: sidebar"),
    ("sidebar-entries-reordered", _reorder_sidebar, "index.html: sidebar"),
    (
        "story-page-sidebar-reordered",
        _reorder_story_sidebar,
        "the-search.html: sidebar",
    ),
    ("story-page-has-no-sidebar", _no_story_sidebar, "the-search.html: sidebar: no"),
    ("hand-off-sentence-altered", _alter_sentence, "lacks the sentence"),
    (
        "hand-off-callout-is-a-tip",
        _edit("story/point-or-blob.html", "callout-note", "callout-tip"),
        "callout-note callouts",
    ),
    ("opening-in-code-block", _opening_in_code, "first block"),
    ("opening-after-a-bullet-list", _opening_after_list, "first block"),
    ("opening-inside-details", _opening_in_details, "first block"),
    ("link-in-a-neighbouring-sentence", _link_in_neighbour, "not inside the sentence"),
    ("sentence-links-elsewhere", _sentence_links_elsewhere, "2 links"),
    ("second-link-with-same-text", _second_link, "2 links"),
    ("false-linked-sentence-real-one-in-code", _real_sentence_in_code, "not inside"),
    (
        "sidebar-link-with-fragment",
        _edit(
            "index.html", 'clocks-as-gravimeters.html"', 'clocks-as-gravimeters.html#x"'
        ),
        "index.html: sidebar",
    ),
    (
        "landing-link-with-fragment",
        _edit(
            "index.html",
            'clocks-as-gravimeters.html"',
            'clocks-as-gravimeters.html#x"',
            after="<ol",
        ),
        "landing entry 1",
    ),
    (
        "hand-off-link-with-fragment",
        _edit(
            "story/point-or-blob.html",
            'two-hidden-masses.html"',
            'two-hidden-masses.html#x"',
            after="<main",
        ),
        "no link with that text to story/two-hidden-masses.html in "
        "'Where this could go'; '../story/two-hidden-masses.html#x' has a "
        "fragment or query",
    ),
    (
        "redirect-value-with-fragment",
        _edit(
            "story/beyond-point-masses.html",
            'point-or-blob.html"',
            'point-or-blob.html#x"',
        ),
        "redirect goes to",
    ),
    (
        "sidebar-item-without-link",
        _unlinked_sidebar_item,
        "index.html: sidebar: item 1 must hold one link",
    ),
    ("sidebar-nested-ul", _nested_sidebar_list("ul"), _NESTED),
    ("sidebar-nested-ol", _nested_sidebar_list("ol"), _NESTED),
    (
        "sidebar-link-with-query",
        _edit(
            "index.html", 'clocks-as-gravimeters.html"', 'clocks-as-gravimeters.html?x"'
        ),
        "index.html: sidebar",
    ),
    (
        "sidebar-query-normalizes-to-target",
        _edit(
            "index.html",
            'clocks-as-gravimeters.html"',
            'clocks-as-gravimeters.html?r=/../clocks-as-gravimeters.html"',
        ),
        "index.html: sidebar",
    ),
    (
        "landing-link-with-trailing-slash",
        _edit(
            "index.html",
            'clocks-as-gravimeters.html"',
            'clocks-as-gravimeters.html/"',
            after="<ol",
        ),
        "does not end in a .html file name",
    ),
    (
        "hand-off-link-with-trailing-slash",
        _edit(
            "story/point-or-blob.html",
            'two-hidden-masses.html"',
            'two-hidden-masses.html/"',
            after="<main",
        ),
        "does not end in a .html file name",
    ),
    (
        "hand-off-link-with-slash-dot",
        _edit(
            "story/point-or-blob.html",
            'two-hidden-masses.html"',
            'two-hidden-masses.html/."',
            after="<main",
        ),
        "does not end in a .html file name",
    ),
    (
        "sidebar-link-with-slash-dot-dot",
        _edit(
            "index.html",
            'clocks-as-gravimeters.html"',
            'clocks-as-gravimeters.html/.."',
        ),
        "does not end in a .html file name",
    ),
    (
        "sidebar-link-empty",
        _edit(
            "index.html",
            _FIRST_LINK,
            _FIRST_LINK.replace("./story/clocks-as-gravimeters.html", ""),
        ),
        "does not end in a .html file name",
    ),
    (
        "landing-list-start-not-one",
        _edit("index.html", '<ol type="1">', '<ol type="1" start="2">'),
        "landing: the list starts at 2, not 1",
    ),
    (
        "opening-with-an-image-before-the-sentence",
        _edit(
            _PAGE_7,
            f"<p>{_PAGE_7_OPENING}",
            f'<p><img src="x.png" alt="x">{_PAGE_7_OPENING}',
        ),
        "first block",
    ),
    (
        "landing-link-with-query",
        _edit(
            "index.html",
            'clocks-as-gravimeters.html"',
            'clocks-as-gravimeters.html?x"',
            after="<ol",
        ),
        "landing entry 1",
    ),
    (
        "next-link-with-query",
        _edit(
            "story/the-search.html",
            'where-to-put-the-clocks.html"',
            'where-to-put-the-clocks.html?x"',
            after='<nav class="page-navigation"',
        ),
        "next link",
    ),
    (
        "hand-off-link-with-query",
        _edit(
            "story/point-or-blob.html",
            'two-hidden-masses.html"',
            'two-hidden-masses.html?x"',
            after="<main",
        ),
        "fragment or query",
    ),
    (
        "hand-off-query-normalizes-to-target",
        _edit(
            "story/point-or-blob.html",
            'href="../story/two-hidden-masses.html"',
            'href="../story/point-or-blob.html?r=/../two-hidden-masses.html"',
            after="<main",
        ),
        "fragment or query",
    ),
    (
        "hand-off-link-in-wrong-directory",
        _edit(
            "story/point-or-blob.html",
            'href="../story/two-hidden-masses.html"',
            'href="../method/two-hidden-masses.html"',
            after="<main",
        ),
        "no link with that text to story/two-hidden-masses.html",
    ),
    (
        "redirect-value-with-query",
        _edit(
            "story/beyond-point-masses.html",
            'point-or-blob.html"',
            'point-or-blob.html?x"',
        ),
        "redirect goes to",
    ),
    (
        "redirect-query-normalizes-to-target",
        _edit(
            "story/beyond-point-masses.html",
            'point-or-blob.html"',
            'point-or-blob.html?r=/../point-or-blob.html"',
        ),
        "redirect goes to",
    ),
    ("opening-after-a-nested-subheading", _opening_after_subheading, "first block"),
    (
        "opening-under-a-leading-h3",
        _edit(
            _PAGE_7,
            "<h2>The question behind the question</h2>",
            "<h3>The question behind the question</h3>",
        ),
        "first block",
    ),
    (
        "landing-description-changed",
        _edit("index.html", "— Which is which?", "— Who is who?"),
        "landing entry 6 reads",
    ),
    (
        "question-missing",
        _edit(
            "story/point-or-blob.html",
            "<p>Some prose. Is it even a point?</p>",
            "<p>Some prose.</p>",
        ),
        "story/point-or-blob.html: the first block",
    ),
    (
        "question-only-in-second-paragraph",
        _question_in_second_paragraph,
        "story/two-hidden-masses.html: the first block",
    ),
    (
        "question-after-a-comma",
        _edit(
            "story/point-or-blob.html",
            "Some prose. Is it even a point?",
            "Some prose, Is it even a point?",
        ),
        "story/point-or-blob.html: the first block",
    ),
    (
        "question-tail-changed",
        _edit(
            _PAGE_7, "Who told you there were two?", "Who told you there were three?"
        ),
        "story/how-many-masses.html: the first block",
    ),
    (
        "page-title-changed",
        _edit(
            "story/the-search.html",
            '<h1 class="title">The Search',
            '<h1 class="title">The Hunt',
        ),
        "title",
    ),
    (
        "next-link-wrong",
        _edit(
            "story/the-search.html",
            'href="../story/where-to-put-the-clocks.html"',
            'href="../story/point-or-blob.html"',
            after='<nav class="page-navigation"',
        ),
        "next link",
    ),
    (
        "previous-link-missing",
        _edit(
            "story/one-clock-is-not-enough.html",
            'href="../story/clocks-as-gravimeters.html"',
            'data-x="1"',
            after='<nav class="page-navigation"',
        ),
        "previous link",
    ),
    (
        "hand-off-as-code-text",
        _edit(
            "story/point-or-blob.html",
            '<a href="../story/two-hidden-masses.html">two of them</a>',
            "<code>two of them</code>",
        ),
        "no link with that text",
    ),
    (
        "hand-off-link-outside-callout",
        _link_outside_callout,
        "no link with that text",
    ),
    (
        "last-paragraph-followed-by-another",
        _edit(
            "story/how-many-masses.html", "</section>", "<p>Afterword.</p></section>"
        ),
        "last paragraph",
    ),
    (
        "page-4-last-paragraph-followed-by-another",
        _edit(
            "story/where-to-put-the-clocks.html",
            "</section>",
            "<p>Afterword.</p></section>",
        ),
        "last paragraph",
    ),
    (
        "stub-with-fragment-key-only",
        _edit("story/beyond-point-masses.html", '{"":', '{"#x":'),
        "expected a '' key only",
    ),
    ("stub-replaced-by-page", _stub_becomes_page, "rendered page"),
    ("output-file-missing", _remove_file, "missing"),
]


def test_check_passes_on_the_fixture(out: Path, capsys: pytest.CaptureFixture) -> None:
    assert check.main(out) == 0
    assert OK_LINE in capsys.readouterr().out


@pytest.mark.parametrize(
    ("mutate", "message"),
    [(m, msg) for _, m, msg in CASES],
    ids=[name for name, _, _ in CASES],
)
def test_check_fails_when_the_rendered_structure_breaks(
    out: Path,
    capsys: pytest.CaptureFixture,
    mutate: Callable[[Path], None],
    message: str,
) -> None:
    mutate(out)
    assert check.main(out) == 1
    captured = capsys.readouterr()
    assert message in captured.err
    assert "Story contract OK" not in captured.out


ACCEPTED: list[tuple[str, Callable[[Path], None]]] = [
    (
        "landing-list-start-one-is-fine",
        _edit("index.html", '<ol type="1">', '<ol type="1" start="1">'),
    ),
]


@pytest.mark.parametrize(
    ("mutate",),
    [(m,) for _, m in ACCEPTED],
    ids=[name for name, _ in ACCEPTED],
)
def test_check_passes_when_the_rendered_structure_stays_valid(
    out: Path, capsys: pytest.CaptureFixture, mutate: Callable[[Path], None]
) -> None:
    mutate(out)
    assert check.main(out) == 0
    assert OK_LINE in capsys.readouterr().out


def test_check_accepts_an_emphasised_link(out: Path) -> None:
    _edit("story/point-or-blob.html", _TARGET, f"<em>{_TARGET}</em>")(out)
    assert check.main(out) == 0


def test_check_accepts_an_earlier_paragraph_with_the_same_link(out: Path) -> None:
    earlier = (
        '<p>For the comparison, see the <a href="../story/how-many-masses.html">'
        "next page</a>.</p>\n"
    )
    _edit(
        "story/two-hidden-masses.html",
        "<p>Earlier prose.",
        earlier + "<p>Earlier prose.",
        after="The question behind the question",
    )(out)
    assert check.main(out) == 0


def test_check_accepts_an_image_after_the_opening_sentence(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f'<p>{_PAGE_7_OPENING}<img src="x.png" alt="x">',
    )(out)
    assert check.main(out) == 0


def test_check_accepts_an_opening_with_no_heading(out: Path) -> None:
    _edit(_PAGE_7, "<h2>The question behind the question</h2>", "")(out)
    assert check.main(out) == 0


def test_check_accepts_an_opening_above_the_heading(out: Path) -> None:
    paragraph = f"<p>{_PAGE_7_OPENING}</p>\n"
    _edit(_PAGE_7, paragraph, "")(out)
    _edit(_PAGE_7, "<section>", paragraph + "<section>")(out)
    assert check.main(out) == 0


def test_check_accepts_a_subtitle_in_the_title_block(out: Path) -> None:
    _edit(_PAGE_7, "</h1>", '</h1><p class="subtitle lead">A subtitle</p>')(out)
    assert check.main(out) == 0


def test_check_accepts_an_emphasised_opening(out: Path) -> None:
    _edit(
        _PAGE_7,
        f"<p>{_PAGE_7_OPENING}",
        f"<p><em>Who told you</em>{_PAGE_7_OPENING[len('Who told you') :]}",
    )(out)
    assert check.main(out) == 0


def test_check_accepts_an_opening_wrapped_across_lines(out: Path) -> None:
    question = "Who told you there were two?"
    wrapped = _PAGE_7_OPENING.replace(question, "Who told you\n  there were\n two?")
    assert wrapped != _PAGE_7_OPENING
    _edit(_PAGE_7, _PAGE_7_OPENING, wrapped)(out)
    assert check.main(out) == 0


def test_questions_are_the_landing_questions() -> None:
    assert check.QUESTIONS == _QUESTIONS
    assert len(_QUESTIONS) == len(check.STORY)


def test_check_reads_a_curled_apostrophe_as_a_straight_one(
    out: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Pandoc renders ``'`` as ``’``; a question with one must still match."""
    questions = list(check.QUESTIONS)
    questions[5] = "Which isn't which?"
    monkeypatch.setattr(check, "QUESTIONS", tuple(questions))
    curled = "Which isn’t which?"
    _edit("index.html", "— Which is which?", f"— {curled}")(out)
    _edit("story/two-hidden-masses.html", "Which is which?", curled)(out)
    assert check.main(out) == 0
    _edit("story/two-hidden-masses.html", curled, "Which is which?")(out)
    assert check.main(out) == 1
