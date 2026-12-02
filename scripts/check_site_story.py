"""Check the story pages on the rendered site, which is what readers get.

Run after ``quarto render``. It reads Quarto 1.11.9's markup in
``site/_output`` and establishes:

- the order and destinations of the Part 1 sidebar (on the landing page and
  on all eight story pages: exactly eight direct ``li``, one link each, no
  nested ``ul`` or ``ol``), of the landing list and of the previous and next
  links between story pages; every checked destination is the page itself:
  an href or redirect value holding ``#`` or ``?`` fails before its path is
  normalized, and every checked href or redirect value must end in the
  page's ``.html`` file name, which refuses an empty href, a trailing ``/``,
  ``/.`` and ``/..``; the landing list must not start at a number other
  than 1; each landing entry's whitespace-folded text is its page's title,
  `` — `` and its question from ``QUESTIONS``, exactly;
- the page titles;
- each hand-off: some link whose text and target match sits in a
  ``callout-note`` of the named title (which must occur exactly once on its
  page) or in the page's last paragraph,
  is the only link with that text in its nearest ``p``, and lies inside the
  exact sentence, found in the paragraph's whitespace-folded text; other
  links with the same text and target elsewhere in the block are allowed;
- that each of the eight story pages opens on its landing question: the
  first block of body content after the title block, with at most one
  leading ``h2`` (which may be absent) before it, is a ``p`` whose
  whitespace-folded text holds the question, exact, as a whole sentence (at
  the start of the paragraph or after ``.``, ``?``, ``!`` or ``:`` and a
  space, and followed by a space or the paragraph's end); an ``img`` before
  the paragraph's first text fails; any other heading (``h1``, ``h3`` or
  deeper, a second ``h2``, a nested section's heading) or any other block
  before it fails, while the paragraph may sit above that ``h2`` or stand
  without it; a typographic apostrophe (U+2019) counts as ``'`` in the
  landing and opening comparisons, since Pandoc curls straight ones;
- that each redirect map holds only the plain-URL entry, pointing at the new
  page.

It does not establish: visibility through CSS or scripts, or native HTML
hiding (``details``, ``hidden``); inline formatting, such as ``code`` or
``del``, inside a hand-off sentence or an opening question; the
``<head><title>``; the text of pagination labels; extra lists elsewhere on the
landing page; or whether the redirect script runs, since it reads the map
and does not execute it. The last-paragraph check assumes nothing follows
the closing paragraph in the main content: a footnotes section or appendix
after it would make that check fail falsely, an assumption about this site.
The guarantee is about the markup Quarto 1.11.9 renders from these pages'
Markdown; markup written as raw HTML in a page (raw headings, sections, links
or lists) is outside it.
The source tests in ``tests/test_story_structure.py`` are only fast smoke
checks of the ``.qmd`` files; this script is the authority.
"""

import json
import posixpath
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple

OUTPUT = Path(__file__).resolve().parents[1] / "site" / "_output"

STORY: tuple[tuple[str, str], ...] = (
    ("Clocks as Gravimeters", "story/clocks-as-gravimeters.html"),
    ("One Clock Is Not Enough", "story/one-clock-is-not-enough.html"),
    ("The Search", "story/the-search.html"),
    ("Where to Put the Clocks", "story/where-to-put-the-clocks.html"),
    ("Point or Blob?", "story/point-or-blob.html"),
    ("Two Hidden Masses", "story/two-hidden-masses.html"),
    ("How Many Masses?", "story/how-many-masses.html"),
    ("Gravitational Echolocation", "story/gravitational-echolocation.html"),
)
# Each story page's question, parallel to STORY: the landing list ends each
# entry with it, and the page's opening paragraph states it.
QUESTIONS: tuple[str, ...] = (
    "Is this real?",
    "Near and light, or far and heavy?",
    "How does a machine do what the last page did by hand?",
    "Why not a neat row?",
    "Is it even a point?",
    "Which is which?",
    "Who told you there were two?",
    "How far does the sense reach?",
)
REDIRECTS: dict[str, str] = {
    "story/the-search-in-one-dimension.html": "story/the-search.html",
    "story/into-the-plane.html": "story/where-to-put-the-clocks.html",
    "story/beyond-point-masses.html": "story/point-or-blob.html",
}


class HandOff(NamedTuple):
    page: str
    block: str  # a callout title, or "last paragraph"
    link_text: str
    target: str
    sentence: str  # the rendered text of the paragraph's sentence, folded


LAST_PARAGRAPH = "last paragraph"
HAND_OFFS: tuple[HandOff, ...] = (
    HandOff(
        "story/point-or-blob.html",
        "Where this could go",
        "two of them",
        "story/two-hidden-masses.html",
        "First, though, back to point masses, now two of them.",
    ),
    HandOff(
        "story/where-to-put-the-clocks.html",
        LAST_PARAGRAPH,
        "next page",
        "story/point-or-blob.html",
        "The next page asks whether the mass is a point at all.",
    ),
    HandOff(
        "story/two-hidden-masses.html",
        "The question behind the question",
        "next page",
        "story/how-many-masses.html",
        "The next page stops cheating.",
    ),
    HandOff(
        "story/how-many-masses.html",
        LAST_PARAGRAPH,
        "last page",
        "story/gravitational-echolocation.html",
        "The last page turns from counting masses to a stranger question: "
        "could a head full of clocks feel one?",
    ),
)

LANDING_HEADING = "Read the idea in eight pages"
SIDEBAR_SECTION = "Part 1 — The Story"
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta"}
_VOID |= {"param", "source", "track", "wbr"}


class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: "Node | None"):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Node | str] = []

    @property
    def classes(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    @property
    def elements(self) -> list["Node"]:
        return [c for c in self.children if isinstance(c, Node)]

    def text(self, skip_class: str | None = None) -> str:
        parts = []
        for child in self.children:
            if isinstance(child, str):
                parts.append(child)
            elif skip_class is None or skip_class not in child.classes:
                parts.append(child.text(skip_class))
        return re.sub(r"\s+", " ", "".join(parts)).strip()

    def text_and_span(self, marked: "Node") -> tuple[str, tuple[int, int]]:
        """Whitespace-folded text, and where ``marked``'s text lies in it."""
        raw: list[str] = []
        span = [0, 0]

        def collect(node: "Node") -> None:
            for child in node.children:
                if isinstance(child, str):
                    raw.append(child)
                    continue
                if child is marked:
                    span[0] = len("".join(raw))
                collect(child)
                if child is marked:
                    span[1] = len("".join(raw))

        collect(self)
        joined = "".join(raw)
        folded: list[str] = []
        position: list[int] = []
        previous_space = True  # drops leading whitespace
        for char in joined:
            position.append(len(folded))
            if char.isspace():
                if not previous_space:
                    folded.append(" ")
                previous_space = True
            else:
                folded.append(char)
                previous_space = False
        position.append(len(folded))
        return "".join(folded), (position[span[0]], position[span[1]])

    def walk(self):
        for child in self.elements:
            yield child
            yield from child.walk()

    def find(
        self, tag: str | None = None, cls: str | None = None, id_: str | None = None
    ):
        return [
            n
            for n in self.walk()
            if (tag is None or n.tag == tag)
            and (cls is None or cls in n.classes)
            and (id_ is None or n.attrs.get("id") == id_)
        ]

    def within(self, ancestor: "Node") -> bool:
        node: Node | None = self
        while node is not None:
            if node is ancestor:
                return True
            node = node.parent
        return False


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, None)
        self._open = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, self._open)
        self._open.children.append(node)
        if tag not in _VOID:
            self._open = node

    def handle_startendtag(self, tag, attrs):
        self._open.children.append(
            Node(tag, {k: v or "" for k, v in attrs}, self._open)
        )

    def handle_endtag(self, tag):
        node: Node | None = self._open
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self._open = node.parent

    def handle_data(self, data):
        self._open.children.append(data)


def parse(path: Path) -> Node:
    builder = _TreeBuilder()
    builder.feed(path.read_text("utf-8"))
    builder.close()
    return builder.root


def _has_query_or_fragment(href: str) -> bool:
    return "?" in href or "#" in href


def _lacks_html_file_name(href: str) -> bool:
    """True if the href's last path segment is not a ``.html`` file name.

    Checked on the raw href: ``x.html/``, ``x.html/.`` and ``x.html/..`` all
    end in a segment that is not a file name, though normalizing would fold
    some of them into ``x.html`` while the browser asks the server for a 404.
    """
    return not posixpath.basename(href).endswith(".html")


def _resolve(page: str, href: str) -> str:
    """The output path an href on ``page`` points to.

    An href with a ``?query`` or ``#fragment`` is refused before normalizing,
    which could otherwise fold ``a.html?r=/../b.html`` into ``b.html``; the
    result names it and never equals a page path, since every checked
    destination must be the page itself. Every checked destination must end
    in the page's ``.html`` file name with no query or fragment; one that does
    not is refused the same way.
    """
    if _has_query_or_fragment(href):
        return f"{href!r} (has a query or fragment)"
    if _lacks_html_file_name(href):
        return f"{href!r} (does not end in a .html file name)"
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), href))


def _straight(text: str) -> str:
    """``text`` with Pandoc's curled apostrophe (U+2019) straightened."""
    return text.replace("\u2019", "'")


def states_question(text: str, question: str) -> bool:
    """True if folded ``text`` holds ``question``, exact, as a whole sentence.

    The question starts the text or follows ``.``, ``?``, ``!`` or ``:`` and
    a space, and ends the text or is followed by a space.
    """
    pattern = rf"(?:^|(?<=[.?!:]) ){re.escape(_straight(question))}(?= |$)"
    return re.search(pattern, _straight(text)) is not None


def _content(root: Node) -> Node | None:
    found = root.find("main", id_="quarto-document-content")
    return found[0] if found else None


def check_landing(root: Node, errors: list[str]) -> None:
    main = _content(root)
    headings = (
        [h for h in main.find("h2") if h.text() == LANDING_HEADING] if main else []
    )
    if not headings or headings[0].parent is None:
        errors.append(f"landing: no h2 {LANDING_HEADING!r} inside the main content")
        return
    siblings = headings[0].parent.elements
    after = siblings[siblings.index(headings[0]) + 1 :]
    lists = []
    for sibling in after:
        if sibling.tag in {"h1", "h2"}:
            break
        if sibling.tag == "ol":
            lists.append(sibling)
    if not lists:
        errors.append(f"landing: no list (ol) follows the {LANDING_HEADING!r} heading")
        return
    start = lists[0].attrs.get("start")
    if start is not None and start != "1":
        errors.append(f"landing: the list starts at {start}, not 1")
    entries = [li for li in lists[0].elements if li.tag == "li"]
    if len(entries) != len(STORY):
        errors.append(f"landing: {len(entries)} entries, expected {len(STORY)}")
    for i, (title, path) in enumerate(STORY[: len(entries)]):
        links = entries[i].find("a")
        got = (
            (links[0].text(), _resolve("index.html", links[0].attrs.get("href", "")))
            if links
            else None
        )
        if got != (title, path):
            errors.append(f"landing entry {i + 1} is {got}, expected {(title, path)}")
        text = entries[i].text()
        expected = f"{title} — {QUESTIONS[i]}"
        if _straight(text) != _straight(expected):
            errors.append(
                f"landing entry {i + 1} reads {text!r}, expected {expected!r}"
            )


def check_sidebar(page: str, root: Node, errors: list[str]) -> None:
    navs = root.find("nav", id_="quarto-sidebar")
    sections = [
        li
        for nav in navs[:1]
        for li in nav.find("li", cls="sidebar-item-section")
        if any(m.text() == SIDEBAR_SECTION for m in li.find(cls="menu-text")[:1])
    ]
    if not sections:
        errors.append(
            f"{page}: sidebar: no {SIDEBAR_SECTION!r} section in nav#quarto-sidebar"
        )
        return
    lists = sections[0].find("ul")
    if not lists:
        errors.append(f"{page}: sidebar: the {SIDEBAR_SECTION!r} section has no ul")
        return
    items = [c for c in lists[0].elements if c.tag == "li"]
    if len(lists[0].elements) != len(STORY) or len(items) != len(STORY):
        errors.append(
            f"{page}: sidebar: Part 1 has {len(lists[0].elements)} direct children "
            f"({len(items)} li), expected {len(STORY)} li"
        )
        return
    for number, item in enumerate(items, 1):
        if item.find("ul") or item.find("ol") or len(item.find("a")) != 1:
            errors.append(
                f"{page}: sidebar: item {number} must hold one link and no nested list"
            )
            return
    got = [
        (a.text(), _resolve(page, a.attrs.get("href", "")))
        for a in lists[0].find("a", cls="sidebar-link")
    ]
    if got != list(STORY):
        errors.append(f"{page}: sidebar: Part 1 lists {got}, expected {list(STORY)}")


def _nav_link(root: Node, side: str) -> str | None:
    wrappers = [
        n
        for n in root.find("nav", cls="page-navigation")[:1]
        for n in n.find("div", cls=f"nav-page-{side}")
    ]
    if not wrappers:
        return None
    links = wrappers[0].find("a")
    return links[0].attrs.get("href") if links else None


def check_page(index: int, root: Node, errors: list[str]) -> None:
    title, path = STORY[index]
    titles = root.find("h1", cls="title")
    if [t.text() for t in titles] != [title]:
        errors.append(f"{path}: title is {[t.text() for t in titles]}, want {title!r}")
    if not root.find("nav", cls="page-navigation"):
        errors.append(f"{path}: no nav.page-navigation")
    wants = {
        "previous": STORY[index - 1][1] if index > 0 else None,
        "next": STORY[index + 1][1] if index < len(STORY) - 1 else None,
    }
    required = {"previous": index > 0, "next": index < len(STORY) - 1}
    for side, want in wants.items():
        if not required[side]:
            continue  # page 1 has no previous page; page 8 leaves the story
        href = _nav_link(root, side)
        got = _resolve(path, href) if href else None
        if got != want:
            errors.append(f"{path}: {side} link goes to {got}, expected {want}")


def _callout_title(callout: Node) -> str:
    holders = callout.find(cls="callout-title-container")
    return holders[0].text(skip_class="screen-reader-only") if holders else ""


def _last_paragraph(main: Node) -> Node | None:
    # In Quarto 1.11.9 the content is `main > section(s) > blocks`; the last
    # block of the last nested section is the closing paragraph.
    node = main
    while node.elements:
        node = node.elements[-1]
        if node.tag != "section":
            return node
    return None


def check_hand_off(hand_off: HandOff, root: Node, errors: list[str]) -> None:
    where = f"{hand_off.page}: hand-off {hand_off.link_text!r}"
    main = _content(root)
    if main is None:
        errors.append(f"{where}: no main#quarto-document-content")
        return
    if hand_off.block == LAST_PARAGRAPH:
        block = _last_paragraph(main)
        if block is None or block.tag != "p":
            errors.append(f"{where}: the last block of the page is not a paragraph")
            return
        scope = block
    else:
        callouts = [
            c
            for c in main.find(cls="callout")
            if "callout-note" in c.classes and _callout_title(c) == hand_off.block
        ]
        if len(callouts) != 1:
            errors.append(
                f"{where}: {len(callouts)} callout-note callouts titled "
                f"{hand_off.block!r}"
            )
            return
        scope = callouts[0]
    anchors = [a for a in scope.find("a") if a.text() == hand_off.link_text]
    links = [
        a
        for a in anchors
        if _resolve(hand_off.page, a.attrs.get("href", "")) == hand_off.target
    ]
    if not links:
        message = (
            f"{where}: no link with that text to {hand_off.target} "
            f"in {hand_off.block!r}"
        )
        tagged = [
            a.attrs["href"]
            for a in anchors
            if _has_query_or_fragment(a.attrs.get("href", ""))
        ]
        if tagged:
            hrefs = ", ".join(repr(h) for h in tagged)
            message += f"; {hrefs} has a fragment or query"
        unnamed = [
            a.attrs["href"]
            for a in anchors
            if "href" in a.attrs
            and not _has_query_or_fragment(a.attrs["href"])
            and _lacks_html_file_name(a.attrs["href"])
        ]
        if unnamed:
            hrefs = ", ".join(repr(h) for h in unnamed)
            message += f"; {hrefs} does not end in a .html file name"
        errors.append(message)
        return
    # Any one candidate whose own paragraph meets the rules is the hand-off.
    problems = [_hand_off_problem(hand_off, a, scope) for a in links]
    if all(problems):
        if len(problems) > 1:
            errors.append(
                f"{where}: none of {len(problems)} matching links is the hand-off: "
                + "; ".join(str(p) for p in problems)
            )
        else:
            errors.append(f"{where}: {problems[0]}")


def _hand_off_problem(hand_off: HandOff, anchor: Node, scope: Node) -> str | None:
    """Why ``anchor``'s paragraph does not carry the hand-off, or None."""
    paragraph: Node | None = anchor.parent
    while paragraph is not None and paragraph.tag != "p":
        paragraph = paragraph.parent
    if paragraph is None or not paragraph.within(scope):
        return "the link is not inside a paragraph of the block"
    same = [a for a in paragraph.find("a") if a.text() == hand_off.link_text]
    if len(same) != 1:
        return f"{len(same)} links with that text in its paragraph, expected 1"
    text, (start, end) = paragraph.text_and_span(anchor)
    sentence = hand_off.sentence
    if sentence not in text:
        return f"its paragraph lacks the sentence {sentence!r}; it reads {text!r}"
    at = text.find(sentence)
    while at != -1:
        if at <= start and end <= at + len(sentence):
            return None
        at = text.find(sentence, at + 1)
    return f"the link is not inside the sentence {sentence!r}"


def _opening_block(main: Node) -> Node | None:
    """The first block of body content after the title block.

    At most one leading ``h2`` is skipped; any other heading, such as an
    ``h3`` or a nested section's, is returned as the first block.
    """
    kids = [k for k in main.elements if k.attrs.get("id") != "title-block-header"]
    heading_skipped = False
    while kids:
        node = kids[0]
        if node.tag != "section":
            return node
        kids = node.elements
        if not heading_skipped and kids and kids[0].tag == "h2":
            kids = kids[1:]
            heading_skipped = True
    return None


def _image_before_text(block: Node) -> bool:
    """True if an ``img`` comes, in document order, before any visible text."""
    for child in block.children:
        if isinstance(child, str):
            if child.strip():
                return False
        elif child.tag == "img" or _image_before_text(child):
            return True
        elif child.text():
            return False
    return False


def check_opening(index: int, root: Node, errors: list[str]) -> None:
    path, question = STORY[index][1], QUESTIONS[index]
    main = _content(root)
    block = _opening_block(main) if main is not None else None
    text = block.text() if block is not None else ""
    has_image = block is not None and _image_before_text(block)
    opens = states_question(text, question) and not has_image
    if block is None or block.tag != "p" or not opens:
        found = (
            f"<{block.tag}> reading {text[:120]!r}"
            + (" and containing an img" if has_image else "")
            if block is not None
            else "nothing"
        )
        errors.append(
            f"{path}: the first block after the title block (and an optional "
            f"h2) is {found}, not a paragraph stating the question "
            f"{question!r} as a sentence"
        )


def check_redirect(old: str, new: str, root: Node, errors: list[str]) -> None:
    if root.find("nav", cls="page-navigation") or _content(root) is not None:
        errors.append(f"{old}: redirect stub is a rendered page, not a stub")
        return
    scripts = " ".join(s.text() for s in root.find("script"))
    match = re.search(r"var redirects = (\{.*?\});", scripts)
    try:
        mapping = json.loads(match.group(1)) if match else None
    except json.JSONDecodeError:
        mapping = None
    if not isinstance(mapping, dict) or set(mapping) != {""}:
        errors.append(f"{old}: redirect map is {mapping}, expected a '' key only")
        return
    got = _resolve(old, str(mapping[""]))
    if got != new:
        errors.append(f"{old}: redirect goes to {got}, expected {new}")


def main(output: Path = OUTPUT) -> int:
    errors: list[str] = []
    pages: dict[str, Node] = {}
    wanted = ["index.html", *(p for _, p in STORY), *REDIRECTS]
    for name in wanted:
        if not (output / name).is_file():
            errors.append(f"missing output file {name}")
        else:
            pages[name] = parse(output / name)
    if "index.html" in pages:
        check_landing(pages["index.html"], errors)
        check_sidebar("index.html", pages["index.html"], errors)
    for index, (_, path) in enumerate(STORY):
        if path in pages:
            check_page(index, pages[path], errors)
            check_sidebar(path, pages[path], errors)
            check_opening(index, pages[path], errors)
    for hand_off in HAND_OFFS:
        if hand_off.page in pages:
            check_hand_off(hand_off, pages[hand_off.page], errors)
    for old, new in REDIRECTS.items():
        if old in pages:
            check_redirect(old, new, pages[old], errors)
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    print(
        f"Story contract OK: {len(STORY)} pages, {len(STORY) - 1} transitions, "
        f"{len(HAND_OFFS)} hand-offs, {len(QUESTIONS)} questions, "
        f"{len(REDIRECTS)} redirects."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
