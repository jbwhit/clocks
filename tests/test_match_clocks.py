# ruff: noqa: E501  (the pinned widget text is verbatim, one entry per line)
import copy
import json
import math
import re
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import pytest

from clocks._grid_posterior import clock_array_of
from clocks._match_clocks import (
    WIDGET_TEXT,
    classify,
    format_residual,
    m_of,
    match_clocks_block,
    match_clocks_payload,
    reference_outside,
    reference_residuals,
    reference_state,
    state_from_residuals,
    x_of,
)
from clocks._replay import Replay, load_replay
from clocks._style import palette
from clocks.physics import (
    WEAK_FIELD_LIMIT,
    MassConfig,
    PhysicsDomainError,
    clock_rates,
    clock_rates_batch,
)

nxt = math.nextafter
CENTRE_ONLY = (False, True, False)
CENTRE_RIGHT = (False, True, True)


@pytest.fixture(scope="module")
def replay() -> Replay:
    return load_replay(
        Path(__file__).resolve().parents[1] / "assets/replays/demo_1d.npz"
    )


@pytest.fixture(scope="module")
def p(replay: Replay) -> dict:
    return match_clocks_payload(replay)


def _with_box(replay: Replay, box: list[list[float]]) -> Replay:
    meta = copy.deepcopy(dict(replay.meta))
    meta["prior_ranges"] = box
    return Replay(meta=meta, arrays=replay.arrays)


def test_payload_matches_the_archive(replay):
    p = match_clocks_payload(replay)
    assert set(p) == {
        "clocks",
        "track_offset",
        "targets",
        "sigma",
        "weak_field_limit",
        "centre",
        "grid",
        "examples",
        "text",
    }
    assert p["clocks"] == [-5.0, 0.0, 5.0]
    assert p["track_offset"] == 1.0
    assert p["centre"] == 1
    assert p["sigma"] == replay.meta["noise_std"] == 0.005
    assert p["weak_field_limit"] == WEAK_FIELD_LIMIT
    assert p["grid"] == {
        "x": {"offset": -160, "scale": 20, "count": 321},
        "m": {"offset": 10, "scale": 2000, "count": 291},
    }
    assert p["text"] == WIDGET_TEXT
    truth = np.asarray(replay.arrays["true_params"], dtype=float)
    expected = clock_rates_batch(
        truth[:1].reshape(1, 1), truth[1:], clock_array_of(replay)
    )[0]
    assert p["targets"] == expected.tolist()
    assert json.loads(json.dumps(p)) == p


def test_grid_bounds_are_the_prior_box(p):
    assert x_of(0, p) == -8.0
    assert x_of(320, p) == 8.0
    assert m_of(0, p) == 0.005
    assert m_of(290, p) == 0.15


def test_box_edges_must_be_whole_grid_steps(replay):
    with pytest.raises(ValueError, match="-8.01"):
        match_clocks_payload(_with_box(replay, [[-8.01, 8], [0.005, 0.15]]))
    with pytest.raises(ValueError, match="0.0051"):
        match_clocks_payload(_with_box(replay, [[-8, 8], [0.0051, 0.15]]))


def test_grid_follows_another_aligned_box(replay):
    p = match_clocks_payload(_with_box(replay, [[-6, 6], [0.01, 0.12]]))
    assert p["grid"] == {
        "x": {"offset": -120, "scale": 20, "count": 241},
        "m": {"offset": 20, "scale": 2000, "count": 221},
    }
    assert p["examples"] == [
        {"i": 120, "j": 17},
        {"i": 120, "j": 54},
        {"i": 80, "j": 146},
    ]
    for axis in p["grid"].values():
        assert all(type(v) is int for v in axis.values())
    for example in p["examples"]:
        assert all(type(v) is int for v in example.values())


def test_canonical_conversion_is_exact_decimal(p):
    assert x_of(112, p) == -2.4
    assert m_of(250, p) == 0.13
    assert reference_outside(112, 250, p) is False
    assert reference_outside(112, 251, p) is True


def test_examples(p):
    assert p["examples"] == [
        {"i": 160, "j": 27},
        {"i": 160, "j": 64},
        {"i": 120, "j": 156},
    ]
    xs = [x_of(e["i"], p) for e in p["examples"]]
    ms = [m_of(e["j"], p) for e in p["examples"]]
    assert xs == [0, 0, -2]
    assert ms == [0.0185, 0.037, 0.083]
    states = [reference_state(e["i"], e["j"], CENTRE_ONLY, p) for e in p["examples"]]
    assert states == ["misses", "fits", "fits"]
    first = p["examples"][0]
    assert reference_residuals(first["i"], first["j"], p)[p["centre"]] > 2.0
    for e in p["examples"]:
        assert 0 <= e["i"] < 321 and 0 <= e["j"] < 291
        assert not reference_outside(e["i"], e["j"], p)


def test_reference_outside_agrees_with_physics(p, replay):
    clocks = clock_array_of(replay)
    pairs = [(i, j) for i in range(321) for j in range(291)][::7]
    for i, j in pairs:
        config = MassConfig(
            positions=np.array([[x_of(i, p)]]), masses=np.array([m_of(j, p)])
        )
        try:
            clock_rates(config, clocks)
            raised = False
        except PhysicsDomainError:
            raised = True
        assert reference_outside(i, j, p) is raised, (i, j)


def test_acceptance_points(p):
    assert x_of(208, p) == 2.4
    assert m_of(182, p) == 0.096
    assert reference_state(208, 182, CENTRE_ONLY, p) == "fits"
    assert reference_state(208, 182, CENTRE_RIGHT, p) == "fits"
    step3 = p["examples"][2]
    assert reference_state(step3["i"], step3["j"], CENTRE_RIGHT, p) == "misses"


def test_classify_and_format_at_the_cutoff():
    for z in (1.0, -1.0, nxt(1, 0), nxt(-1, 0)):
        assert classify(z) is True
    for z in (nxt(1, 2), nxt(-1, -2)):
        assert classify(z) is False
    expected = [
        (1.0, "+1.00"),
        (-1.0, "-1.00"),
        (nxt(1, 0), "+0.99"),
        (nxt(-1, 0), "-0.99"),
        (nxt(1, 2), "+1.01"),
        (nxt(-1, -2), "-1.01"),
        (-1.00116, "-1.01"),
        (0.0, "+0.00"),
        (-0.0, "+0.00"),
        (0.004, "+0.00"),
        (-0.004, "+0.00"),
        (-0.5, "-0.50"),
    ]
    for z, text in expected:
        assert format_residual(z) == text, z


def test_state_precedence(p):
    assert reference_state(112, 251, (False, False, False), p) == "outside"
    assert reference_state(160, 64, (False, False, False), p) == "none"
    assert state_from_residuals([1.0, -1.0, 0.0], (True, True, True)) == "fits"
    over = [nxt(1, 2), 0.0, 0.0]
    assert state_from_residuals(over, (True, False, False)) == "misses"
    assert state_from_residuals(over, (False, True, False)) == "fits"
    assert state_from_residuals(over, (False, False, False)) == "none"


def test_reachable_near_miss(p):
    assert x_of(109, p) == -2.55
    assert m_of(167, p) == 0.0885
    z = reference_residuals(109, 167, p)[p["centre"]]
    assert 1.001 < z < 1.002
    assert format_residual(z) == "+1.01"
    assert reference_state(109, 167, CENTRE_ONLY, p) == "misses"


def test_reference_follows_a_second_payload(p):
    other = copy.deepcopy(p)
    other["targets"] = [t + 0.01 for t in p["targets"]]
    assert reference_residuals(160, 64, other) != reference_residuals(160, 64, p)


_EXPECTED_TEXT = {
    "heading": "First, an example",
    "step1": "A light mass right under the centre clock, at x = 0. The centre clock’s bar sits right of the band: the guess predicts a faster rate than the target, because a lighter mass slows a clock less.",
    "step2": "The same position, with the mass raised until the centre clock’s bar sits in the band. This guess fits the target within the noise.",
    "step3": "The mass moved to x = -2 and raised until the bar is back in the band. A heavier mass farther away also fits the centre clock’s target within the band: two very different worlds, and both fit the one clock. Worlds that give a clock exactly the same rate come next, under “Two worlds, one reading”.",
    "show_me": "Show me",
    "show_me_label": "Show me step {n}",
    "invite": "Now try guesses of your own with the centre clock alone, and watch the dots on the map. Then also put the clock at x = 5 in use.",
    "x_label": "Position x",
    "m_label": "Mass M",
    "x_value": "x = {x}",
    "m_value": "M = {m}",
    "rows_heading": "Predicted rate minus target rate, in noise standard deviations σ",
    "band_note": "The shaded band is ±1σ: a bar inside it is within the noise.",
    "clock_label": "Clock at x = {c}",
    "row_off": "{z}σ, not in use",
    "row_fits": "{z}σ, within the noise",
    "row_misses": "{z}σ, misses",
    "row_outside": "No rate: the guess is outside the model.",
    "map_heading": "Guesses that fitted every clock in use",
    "clear": "Clear dots",
    "cleared": "Dots cleared.",
    "state_outside": "Outside the model: this guess puts a clock past the weak-field limit.",
    "state_none": "No clock in use. Put a clock in use to compare.",
    "state_fits_one": "This guess fits the clock in use, within the noise.",
    "state_fits_many": "This guess fits every clock in use, within the noise.",
    "state_misses": "This guess misses at least one clock in use.",
    "example_announce": "Step {n}: x = {x}, M = {m}. {state} {surviving} {saved}",
    "saved_none": "No saved fits yet.",
    "saved_one": "One saved fit, at x = {x}, M = {m}.",
    "saved_many": "{count} saved fits, x from {x0} to {x1}, M from {m0} to {m1}.",
    "surviving_none_in_use": "No clock in use, so no saved fit is checked.",
    "surviving_zero": "None of the saved fits fits the clocks in use.",
    "surviving_one": "One saved fit still fits the clocks in use, at x = {x}, M = {m}.",
    "surviving_many": "{count} saved fits still fit the clocks in use, x from {x0} to {x1}, M from {m0} to {m1}.",
    "noscript": "The interactive needs JavaScript. The figure under “Which worlds survive”, further down, asks the same question of a noisy reading.",
}


def test_widget_text_is_pinned():
    assert WIDGET_TEXT == _EXPECTED_TEXT
    assert list(WIDGET_TEXT) == list(_EXPECTED_TEXT)


def test_invite_names_the_right_hand_clock(p):
    right = max(p["clocks"])
    assert right != p["clocks"][p["centre"]]
    whole_number = rf"x = {re.escape(f'{right:g}')}(?![\d.]\d|\d)"
    assert re.search(whole_number, WIDGET_TEXT["invite"])


def test_widget_text_avoids_banned_words():
    for key, value in WIDGET_TEXT.items():
        if key not in {"noscript", "step3"}:
            assert "reading" not in value, key
        if key != "step3":
            assert "exact" not in value, key
        # Typographic apostrophes, as the page prose renders them.
        assert "'" not in value, key
        for banned in ("%", "outer", "inner"):
            assert banned not in value, (key, banned)
    assert WIDGET_TEXT["step3"].count("reading") == 1
    assert "“Two worlds, one reading”" in WIDGET_TEXT["step3"]
    assert WIDGET_TEXT["step3"].count("exact") == 1


def test_widget_text_positions_match_the_examples(p):
    assert f"at x = {x_of(160, p):g}" in WIDGET_TEXT["step1"]
    assert f"to x = {x_of(120, p):g}" in WIDGET_TEXT["step3"]


def test_clock_on_the_guess_is_outside_not_a_crash(p):
    flat = copy.deepcopy(p)
    flat["track_offset"] = 0.0
    i = 160  # x = 0, exactly on the centre clock
    assert reference_outside(i, 64, flat) is True
    assert reference_state(i, 64, CENTRE_ONLY, flat) == "outside"
    # Singular only for positive mass: physics, and JavaScript's 0/0, agree.
    flat["grid"]["m"]["offset"] = 0
    assert m_of(0, flat) == 0.0
    assert reference_outside(i, 0, flat) is False


# --- The widget's HTML block and styles ---------------------------------------

_FORBIDDEN_CLASSES = {"light-content", "dark-content", "figure-light", "figure-dark"}
_DATA_OPEN = '<script type="application/json" id="match-clocks-data">'


class _Node:
    def __init__(self, tag: str, attrs: dict[str, str | None], parent):
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children: list["_Node | str"] = []

    def text(self) -> str:
        return "".join(c if isinstance(c, str) else c.text() for c in self.children)

    def shown_text(self) -> str:
        """The text a reader sees: script bodies (the JSON payload) left out."""
        return "".join(
            c if isinstance(c, str) else c.shown_text()
            for c in self.children
            if not (isinstance(c, _Node) and c.tag == "script")
        )

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, _Node):
                yield from child.walk()

    def inside(self, other: "_Node") -> bool:
        node = self.parent
        while node is not None:
            if node is other:
                return True
            node = node.parent
        return False


class _TreeBuilder(HTMLParser):
    _VOID = {"input", "br", "img", "hr", "meta", "link", "source"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {}, None)
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, dict(attrs), self.current)
        self.current.children.append(node)
        if tag not in self._VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(_Node(tag, dict(attrs), self.current))

    def handle_endtag(self, tag):
        node = self.current
        while node is not self.root and node.tag != tag:
            node = node.parent
        assert node is not self.root, f"stray </{tag}>"
        self.current = node.parent

    def handle_data(self, data):
        self.current.children.append(data)


def _tree(block: str) -> _Node:
    builder = _TreeBuilder()
    builder.feed(block)
    builder.close()
    assert builder.current is builder.root, "unclosed element"
    return builder.root


def _find(tree: _Node, **attrs) -> list[_Node]:
    tag = attrs.pop("tag", None)
    return [
        node
        for node in tree.walk()
        if (tag is None or node.tag == tag)
        and all(_attr(node, k) == v for k, v in attrs.items())
    ]


def _attr(node: _Node, name: str) -> str | None:
    """Keyword spelling of an attribute: for_ is "for", aria_label "aria-label"."""
    return node.attrs.get(name.rstrip("_").replace("_", "-"))


def _label_for(tree: _Node, control_id: str) -> str:
    labels = _find(tree, tag="label", for_=control_id)
    assert len(labels) == 1, control_id
    return labels[0].text()


def test_block_shape(replay, p):
    block = match_clocks_block(replay)
    lines = block.split("\n")
    assert lines[0] == "```{=html}"
    assert lines[-1] == "```"
    tree = _tree("\n".join(lines[1:-1]))

    roots = _find(tree, id="match-clocks")
    assert len(roots) == 1
    root = roots[0]
    assert root.tag == "div" and "hidden" in root.attrs

    data = _find(tree, tag="script", id="match-clocks-data")
    assert len(data) == 1
    assert data[0].attrs.get("type") == "application/json"
    assert data[0].inside(root)
    assert json.loads(data[0].text()) == p

    root_text = root.shown_text()
    shown = ("heading", "step1", "step2", "step3", "invite")
    for key in (*shown, "rows_heading", "band_note", "map_heading"):
        assert WIDGET_TEXT[key] in root_text, key
    headings = [node for node in root.walk() if node.tag in {"h3", "h4"}]
    assert len(headings) == 3
    for heading in headings:
        # Quarto gives a heading without it an AnchorJS link, a tab stop.
        assert "no-anchor" in heading.attrs.get("class", "").split(), heading.text()
    for n in (1, 2, 3):
        buttons = _find(root, tag="button", aria_label=f"Show me step {n}")
        assert len(buttons) == 1, n

    inputs = [node for node in root.walk() if node.tag == "input"]
    sliders = [node for node in inputs if node.attrs.get("type") == "range"]
    assert len(sliders) == 2
    x_slider, m_slider = sliders
    for slider, top in ((x_slider, "320"), (m_slider, "290")):
        assert (slider.attrs["min"], slider.attrs["max"], slider.attrs["step"]) == (
            "0",
            top,
            "1",
        )
        outputs = _find(root, tag="output", for_=slider.attrs["id"])
        assert len(outputs) == 1
        assert outputs[0].attrs.get("aria-live") == "off"
    assert _label_for(root, x_slider.attrs["id"]) == WIDGET_TEXT["x_label"]
    assert _label_for(root, m_slider.attrs["id"]) == WIDGET_TEXT["m_label"]

    boxes = [node for node in inputs if node.attrs.get("type") == "checkbox"]
    assert len(boxes) == 3
    for box, c in zip(boxes, p["clocks"], strict=True):
        assert _label_for(root, box.attrs["id"]) == WIDGET_TEXT["clock_label"].format(
            c=f"{c:g}"
        )

    clear = [b for b in _find(root, tag="button") if "aria-label" not in b.attrs]
    assert [b.text() for b in clear] == [WIDGET_TEXT["clear"]]
    status = _find(tree, role="status")
    assert len(status) == 1
    assert status[0].inside(root) and status[0].attrs.get("aria-live") == "polite"

    notes = _find(tree, tag="p", id="match-clocks-note")
    assert len(notes) == 1
    assert notes[0].text() == WIDGET_TEXT["noscript"]
    assert notes[0].parent.tag == "noscript"
    assert not notes[0].inside(root)

    scripts = _find(tree, tag="script", src="../match-clocks.js")
    assert len(scripts) == 1 and "defer" in scripts[0].attrs
    assert block.count("match-clocks.js") == 1

    for node in tree.walk():
        assert not set(node.attrs.get("class", "").split()) & _FORBIDDEN_CLASSES
        assert node.tag != "figure"


def _shape(node: _Node) -> str:
    """Tag plus first class, e.g. "div.mc-rows", or the bare tag."""
    classes = (node.attrs.get("class") or "").split()
    return ".".join([node.tag, *classes[:1]])


def _elements(node: _Node) -> list[_Node]:
    return [child for child in node.children if isinstance(child, _Node)]


def test_block_groups(replay):
    tree = _tree("\n".join(match_clocks_block(replay).split("\n")[1:-1]))
    (root,) = _find(tree, id="match-clocks")
    assert [_shape(node) for node in _elements(root)] == [
        "script",
        "h3.mc-heading",
        "ol.mc-steps",
        "p.mc-invite",
        "svg.mc-strip",
        "div.mc-sliders",
        "div.mc-bar-group",
        "div.mc-map-group",
        "button.mc-clear",
        "p.mc-status",
    ]
    # The phone layout orders these groups by CSS; DOM order is reading order.
    expected = {
        "mc-bar-group": (
            ["h4.mc-subheading", "div.mc-rows", "p.mc-note"],
            "rows_heading",
        ),
        "mc-map-group": (
            ["h4.mc-subheading", "svg.mc-map", "div.mc-summary"],
            "map_heading",
        ),
    }
    for name, (shapes, heading) in expected.items():
        (group,) = _find(tree, class_=name)
        assert group.tag == "div"
        assert [_shape(node) for node in _elements(group)] == shapes, name
        assert _elements(group)[0].text() == WIDGET_TEXT[heading]


def test_block_escapes_script_end(replay, monkeypatch):
    monkeypatch.setitem(WIDGET_TEXT, "cleared", "</script><b>")
    block = match_clocks_block(replay)
    start = block.index(_DATA_OPEN) + len(_DATA_OPEN)
    body = block[start : block.index("</script>", start)]
    assert "\\u003c/script>\\u003cb>" in body
    assert "<" not in body
    assert json.loads(body)["text"]["cleared"] == "</script><b>"


_PALETTE_ROLES = (
    "background",
    "ink",
    "muted",
    "rule",
    "grid",
    "belief",
    "belief_alt",
    "threshold",
)


def _css_blocks(css: str) -> dict[frozenset[str], dict[str, str]]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    blocks: dict[frozenset[str], dict[str, str]] = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        key = frozenset(" ".join(s.split()) for s in selectors.split(","))
        declarations = dict(
            (name.strip(), value.strip())
            for name, value in re.findall(r"([\w-]+)\s*:\s*([^;]+);", body)
        )
        blocks.setdefault(key, {}).update(declarations)
    return blocks


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_styles_pin_the_palette(theme):
    css = (Path(__file__).resolve().parents[1] / "site/styles.css").read_text()
    selectors = frozenset(
        {f".quarto-{theme} #match-clocks", f'[data-bs-theme="{theme}"] #match-clocks'}
    )
    blocks = _css_blocks(css)
    assert selectors in blocks, sorted(map(sorted, blocks))
    declared = blocks[selectors]
    colours = palette(theme)
    for role in _PALETTE_ROLES:
        name = f"--mc-{role.replace('_', '-')}"
        assert declared.get(name) == getattr(colours, role), (theme, role)


_PHONE_MEDIA = "@media (max-width: 600px)"


def _css_items(css: str) -> list[tuple[str, str]]:
    """(prelude, body) of each outermost block, matching braces."""
    items, depth, start, opened = [], 0, 0, 0
    for at, char in enumerate(css):
        if char == "{":
            if depth == 0:
                opened = at
            depth += 1
        elif char == "}":
            depth -= 1
            assert depth >= 0, "stray }"
            if depth == 0:
                prelude = " ".join(css[start:opened].split())
                items.append((prelude, css[opened + 1 : at]))
                start = at + 1
    assert depth == 0, "unclosed {"
    return items


def _css_rules(items: list[tuple[str, str]]) -> list[tuple[str, dict[str, str]]]:
    """(whole selector list, declarations) of each plain rule."""
    rules = []
    for prelude, body in items:
        assert "{" not in body, prelude
        declarations = {}
        for declaration in body.split(";"):
            if declaration.strip():
                name, value = declaration.split(":", 1)
                declarations[name.strip()] = value.strip()
        rules.append((prelude, declarations))
    return rules


def _split_rules() -> tuple[list, list]:
    """The stylesheet's rules inside the phone media block, and all the others."""
    css = (Path(__file__).resolve().parents[1] / "site/styles.css").read_text()
    items = _css_items(re.sub(r"/\*.*?\*/", "", css, flags=re.S))
    (phone,) = [body for prelude, body in items if prelude == _PHONE_MEDIA]
    outside = []
    for prelude, body in items:
        if prelude.startswith("@media"):
            if prelude != _PHONE_MEDIA:
                outside += _css_rules(_css_items(body))
        else:
            outside += _css_rules([(prelude, body)])
    return _css_rules(_css_items(phone)), outside


def _by_selector(rules: list) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for selectors, declarations in rules:
        for selector in selectors.split(","):
            merged.setdefault(selector.strip(), {}).update(declarations)
    return merged


def test_phone_order_rule():
    phone_rules, outside_rules = _split_rules()
    phone, outside = _by_selector(phone_rules), _by_selector(outside_rules)

    assert phone["#match-clocks"]["display"] == "flex"
    assert phone["#match-clocks"]["flex-direction"] == "column"
    assert {s: d["order"] for s, d in phone.items() if "order" in d} == {
        "#match-clocks .mc-map-group": "1",
        "#match-clocks .mc-bar-group": "2",
        "#match-clocks .mc-clear": "3",
        "#match-clocks .mc-status": "3",
    }
    assert phone["#match-clocks .mc-clear"]["align-self"] == "flex-start"

    # Wider screens keep the DOM order and normal block layout.
    assert [s for s, d in outside.items() if "order" in d] == []
    for selector, declarations in outside.items():
        if selector.split()[-1].startswith("#match-clocks"):
            assert "flex" not in declarations.get("display", ""), selector


def test_hidden_root_stays_hidden():
    phone_rules, outside_rules = _split_rules()
    assert _by_selector(outside_rules)["#match-clocks[hidden]"]["display"] == "none"
    # "#match-clocks" alone is less specific than "#match-clocks[hidden]", so
    # the phone layout cannot show the root before the script has built it.
    assert [
        selectors
        for selectors, declarations in phone_rules
        if "flex" in declarations.get("display", "")
    ] == ["#match-clocks"]
