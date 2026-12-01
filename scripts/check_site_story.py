"""Check the story pages on the rendered site, which is what readers get.

Run after ``quarto render``. It reads Quarto 1.11.9's markup in
``site/_output`` and checks structure and links: the landing list under its
heading, the Part 1 sidebar entries, each page's title, the previous and
next links between story pages, four hand-off links in named callouts or in
the closing paragraph, and the three redirect stubs for renamed pages.

Its limit: it parses the HTML text. It does not judge visibility through CSS
or scripts, and it does not run the redirect script; it reads the stub's
redirect map. The source tests in ``tests/test_story_structure.py`` are
only fast smoke checks of the ``.qmd`` files; this script is the authority.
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
    ("Into the Plane", "story/where-to-put-the-clocks.html"),
    ("Point or Blob?", "story/point-or-blob.html"),
    ("Two Hidden Masses", "story/two-hidden-masses.html"),
    ("How Many Masses?", "story/how-many-masses.html"),
    ("Gravitational Echolocation", "story/gravitational-echolocation.html"),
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


LAST_PARAGRAPH = "last paragraph"
HAND_OFFS: tuple[HandOff, ...] = (
    HandOff(
        "story/point-or-blob.html",
        "Where this could go",
        "two of them",
        "story/two-hidden-masses.html",
    ),
    HandOff(
        "story/where-to-put-the-clocks.html",
        "2D costs particles",
        "next page",
        "story/point-or-blob.html",
    ),
    HandOff(
        "story/two-hidden-masses.html",
        "The question behind the question",
        "next page",
        "story/how-many-masses.html",
    ),
    HandOff(
        "story/how-many-masses.html",
        LAST_PARAGRAPH,
        "last page",
        "story/gravitational-echolocation.html",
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


def _resolve(page: str, href: str) -> str:
    """The output path an href on ``page`` points to, without any fragment."""
    href = href.split("#")[0].split("?")[0]
    return posixpath.normpath(posixpath.join(posixpath.dirname(page), href))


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


def check_sidebar(root: Node, errors: list[str]) -> None:
    navs = root.find("nav", id_="quarto-sidebar")
    sections = [
        li
        for nav in navs[:1]
        for li in nav.find("li", cls="sidebar-item-section")
        if any(m.text() == SIDEBAR_SECTION for m in li.find(cls="menu-text")[:1])
    ]
    if not sections:
        errors.append(f"sidebar: no {SIDEBAR_SECTION!r} section in nav#quarto-sidebar")
        return
    inner = sections[0].find("ul")[0]
    got = [
        (a.text(), _resolve("index.html", a.attrs.get("href", "")))
        for a in inner.find("a", cls="sidebar-link")
    ]
    if got != list(STORY):
        errors.append(f"sidebar: Part 1 lists {got}, expected {list(STORY)}")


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
            c for c in main.find(cls="callout") if _callout_title(c) == hand_off.block
        ]
        if len(callouts) != 1:
            errors.append(
                f"{where}: {len(callouts)} callouts titled {hand_off.block!r}"
            )
            return
        scope = callouts[0]
    links = [
        a
        for a in scope.find("a")
        if a.text() == hand_off.link_text
        and _resolve(hand_off.page, a.attrs.get("href", "")) == hand_off.target
    ]
    if not links:
        errors.append(
            f"{where}: no link with that text to {hand_off.target} in "
            f"{hand_off.block!r}"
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
        check_sidebar(pages["index.html"], errors)
    for index, (_, path) in enumerate(STORY):
        if path in pages:
            check_page(index, pages[path], errors)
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
        f"{len(HAND_OFFS)} hand-offs, {len(REDIRECTS)} redirects."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
