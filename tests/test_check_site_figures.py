"""Tests of the rendered-site figure check.

The limit of the clip checks, as decision D39 states it: the check refuses a
clip or a description whose own start tag, or an ancestor's, carries one of the
markers D39 names (a class in ``HIDING_CLASSES``, the ``hidden`` attribute,
``aria-hidden="true"``, an inline ``display:none`` or ``visibility:hidden``, a
``<template>``, a ``<noscript>`` or a closed ``<details>``), a description
whose only text lies inside such a marked element, a clip file anywhere but
``media/``, a poster that does not decode and a stream that does not decode
to the expected frames. It does not compute visibility: a stylesheet rule, a
script, an ancestor's opacity, an ancestor that clips it (``clip-path``, or
``overflow: hidden`` on a box too small to hold it) or any marker outside that
list can still hide a clip, and only the browser check of Task 13 finds those.
It establishes that a clip page links a ``replay.css`` holding exactly the
canonical rule, not that the rule takes effect: another stylesheet or a script
can override it, and the 390-pixel browser check shows a clip shrinking with
its column. And it establishes that a clip has its archive's frame count, not
that its frames show that archive; the full render ties the published files to
their inputs (decision D27).

Fixture clips are made with the real encoder through ``clip_media``, which only
clip tests request, so the plot-only cases run without FFmpeg; a test that
needs the encoder fails without it, never skips.
"""

import html
import importlib.util
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path

import numpy as np
import pytest
from _page_7_sentences import (
    clip_replay,
    majority_one,
    majority_two,
    majority_two_others_one,
    sentences,
    shipped_impersonator,
    slower_impersonator,
    split_two,
    three_way_split_one,
    unanimous_one,
    unanimous_two,
)
from matplotlib import image as mpimg
from PIL import Image

from clocks._demos import demo_2d
from clocks._match_clocks import match_clocks_block
from clocks._replay import load_replay, save_replay
from clocks._style import palette
from clocks._video import EncoderNotFound, find_encoder

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_site_figures.py"
_SPEC = importlib.util.spec_from_file_location("check_site_figures", _SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
check_site_figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_site_figures)

Fig = check_site_figures.Fig
# Captured before ``one_expected_page`` patches the module, so the page-7
# fixtures below run against the real patterns.
PAGE_7 = "story/how-many-masses.html"
REAL_PROSE = check_site_figures.EXPECTED_PROSE[PAGE_7]
# The real manifests, for the alt-coverage tests at the end of the file.
REAL_FIGURES = check_site_figures.EXPECTED_FIGURES
REAL_ALT_MAP = check_site_figures.EXPECTED_ALT

PAGE = "story/demo.html"
CAPTION = "Rate of <code>x</code> versus distance."


def _wrapper(
    theme: str,
    images: list[tuple[str, int]],
    captions: list[str],
    height: int,
    tag: str = "div",
    extra_class: str = "",
    before_figure: str = "",
    alt: str | None = None,
) -> str:
    """One plot wrapper; ``alt`` is each image's alt text, or None for none."""
    alt_attribute = "" if alt is None else f' alt="{html.escape(alt)}"'
    imgs = "".join(
        f'<p><img src="{src}" width="{width}" height="{height}" '
        f'class="figure-img"{alt_attribute}></p>\n'
        for src, width in images
    )
    caps = "".join(f"<figcaption>{c}</figcaption>\n" for c in captions)
    classes = f"cell-output cell-output-display {theme}-content{extra_class}"
    return (
        f'<{tag} class="{classes}">\n{before_figure}'
        '<div class="quarto-figure quarto-figure-center">\n'
        f'<figure class="figure">\n{imgs}{caps}</figure>\n</div>\n</{tag}>\n'
    )


def _build(
    tmp_path: Path,
    *,
    light: list[tuple[str, int]] | None = None,
    dark: list[tuple[str, int]] | None = None,
    light_captions: list[str] | None = None,
    dark_captions: list[str] | None = None,
    light_height: int = 420,
    dark_height: int = 420,
    dark_extra_class: str = "",
    tag: str = "div",
    before_figure: str = "",
    nest_dark: bool = False,
    extra: str = "",
) -> Path:
    for name in ("light.png", "dark.png", "plot.png"):
        (tmp_path / "story" / "demo_files").mkdir(parents=True, exist_ok=True)
        (tmp_path / "story" / "demo_files" / name).write_bytes(name.encode())
    light = light if light is not None else [("demo_files/light.png", 750)]
    dark = dark if dark is not None else [("demo_files/dark.png", 750)]
    lc = light_captions if light_captions is not None else [CAPTION]
    dc = dark_captions if dark_captions is not None else [CAPTION]
    light_html = _wrapper("light", light, lc, light_height, tag, "", before_figure)
    dark_html = _wrapper(
        "dark", dark, dc, dark_height, tag, dark_extra_class, before_figure
    )
    if nest_dark:
        closing = f"</{tag}>\n"
        light_html = light_html.removesuffix(closing) + dark_html + closing
        dark_html = ""
    body = (
        '<p><img src="demo_files/light.png" width="1" height="1"></p>\n'  # ignored
        + light_html
        + dark_html
        + extra
    )
    (tmp_path / "story" / "demo.html").write_text(
        f"<html><body>{body}</body></html>", encoding="utf-8"
    )
    return tmp_path


@pytest.fixture(autouse=True)
def one_expected_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_FIGURES", {PAGE: (Fig("plot", 420),)}
    )
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {})
    monkeypatch.setattr(check_site_figures, "EXPECTED_PROSE", {})
    monkeypatch.setattr(check_site_figures, "EXPECTED_CLAIMS", {})


def _pair(n: int, height: int) -> tuple[str, str]:
    """The light and dark wrappers of figure ``n``."""
    return (
        _wrapper("light", [(f"demo_files/light{n}.png", 750)], [CAPTION], height),
        _wrapper("dark", [(f"demo_files/dark{n}.png", 750)], [CAPTION], height),
    )


def _page(
    tmp_path: Path, wrappers: Sequence[str], page: str = PAGE, head: str = ""
) -> Path:
    """Write the image files and a page holding ``wrappers`` in the order given."""
    files = tmp_path / Path(page).parent / "demo_files"
    files.mkdir(parents=True, exist_ok=True)
    for n in range(1, 4):
        for theme in ("light", "dark"):
            (files / f"{theme}{n}.png").write_bytes(f"{theme}{n}.png".encode())
    (tmp_path / page).write_text(
        f"<html><head>{head}</head><body>{''.join(wrappers)}</body></html>",
        encoding="utf-8",
    )
    return tmp_path


def _single_failure(tmp_path: Path, reason: str, page: str = PAGE) -> None:
    failures = check_site_figures.figure_failures(tmp_path)
    assert len(failures) == 1, failures
    assert page in failures[0]
    assert reason in failures[0]


def test_a_well_formed_page_passes(tmp_path: Path) -> None:
    assert check_site_figures.figure_failures(_build(tmp_path)) == []


def test_missing_dark_image(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark=[]), "dark-content: expected 1 image, found 0"
    )


def test_two_light_images(tmp_path: Path) -> None:
    light = [("demo_files/light.png", 750), ("demo_files/plot.png", 750)]
    _single_failure(
        _build(tmp_path, light=light), "light-content: expected 1 image, found 2"
    )


def test_wrong_width(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, light=[("demo_files/light.png", 597)]),
        "light-content: width 597, expected 750",
    )


def test_wrong_height(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark_height=540), "dark-content: height 540, expected 420"
    )


def test_same_file_in_both_wrappers(tmp_path: Path) -> None:
    _single_failure(
        _build(
            tmp_path,
            light=[("demo_files/plot.png", 750)],
            dark=[("./demo_files/plot.png", 750)],
        ),
        "same image file",
    )


def test_src_that_does_not_exist(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark=[("demo_files/gone.png", 750)]),
        "image 'demo_files/gone.png' does not exist",
    )


def test_no_figcaption_in_dark_wrapper(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark_captions=[]),
        "dark-content: expected 1 figcaption, found 0",
    )


def test_two_figcaptions_in_one_wrapper(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, light_captions=[CAPTION, CAPTION]),
        "light-content: expected 1 figcaption, found 2",
    )


def test_captions_differing_only_inside_nested_code(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark_captions=["Rate of <code>y</code> versus distance."]),
        "captions differ",
    )


def test_empty_caption_in_dark_wrapper(tmp_path: Path) -> None:
    _single_failure(_build(tmp_path, dark_captions=[""]), "dark-content: empty caption")


def test_a_well_formed_page_with_section_wrappers_passes(tmp_path: Path) -> None:
    # The committed image after the wrappers is ignored only if each wrapper's
    # end is found at its own </section>, not at the last </div> inside it.
    later = '<div><p><img src="demo_files/plot.png" width="1" height="1"></p></div>\n'
    site = _build(tmp_path, tag="section", extra=later)
    assert check_site_figures.figure_failures(site) == []


def test_a_dark_caption_in_a_second_dark_wrapper(tmp_path: Path) -> None:
    second = _wrapper("dark", [], [CAPTION], 420)
    _single_failure(
        _build(tmp_path, dark_captions=[], extra=second),
        "expected 1 figure(s), 2 theme wrappers; found 3",
    )


def test_a_wrapper_with_both_theme_classes(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark_extra_class=" light-content"),
        "wrapper has both theme classes",
    )


def test_an_absolute_image_path_is_outside_the_site(tmp_path: Path) -> None:
    site = tmp_path / "site"
    target = site / "story" / "demo_files" / "dark.png"
    _single_failure(
        _build(site, dark=[(str(target), 750)]), "image is outside the site"
    )
    assert target.is_file()


def test_a_percent_encoded_absolute_path_is_outside_the_site(tmp_path: Path) -> None:
    site = tmp_path / "site"
    target = site / "story" / "demo_files" / "dark.png"
    encoded = "%2F" + target.as_posix().removeprefix("/")
    _single_failure(_build(site, dark=[(encoded, 750)]), "image is outside the site")
    assert target.is_file()


def test_a_malformed_image_url_is_a_failure(tmp_path: Path) -> None:
    _single_failure(_build(tmp_path, dark=[("//[bad", 750)]), "image URL is malformed")


def test_an_image_path_escaping_the_site_is_outside_it(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (tmp_path / "outside.png").write_bytes(b"outside")
    _single_failure(
        _build(site, dark=[("../../outside.png", 750)]), "image is outside the site"
    )


def test_a_well_formed_tall_page_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = _build(tmp_path, light_height=540, dark_height=540)
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_FIGURES", {PAGE: (Fig("plot", 540),)}
    )
    assert check_site_figures.figure_failures(site) == []
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_FIGURES", {PAGE: (Fig("plot", 420),)}
    )
    failures = check_site_figures.figure_failures(site)
    assert len(failures) == 2, failures
    for theme, failure in zip(("light", "dark"), failures, strict=True):
        assert f"{PAGE}: figure 1 {theme}-content: height 540, expected 420" == failure


def test_section_wrappers_with_a_div_before_the_image_pass(tmp_path: Path) -> None:
    # A wrapper that closed at the first </div> inside it would lose its image.
    site = _build(
        tmp_path, tag="section", before_figure='<div class="cell-output"></div>\n'
    )
    assert check_site_figures.figure_failures(site) == []


def test_a_dark_wrapper_nested_inside_the_light_one(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, nest_dark=True), "theme wrapper nested inside another"
    )


def test_a_query_string_on_the_image_urls_passes(tmp_path: Path) -> None:
    site = _build(
        tmp_path,
        light=[("demo_files/light.png?v=2", 750)],
        dark=[("demo_files/dark.png?v=2", 750)],
    )
    assert check_site_figures.figure_failures(site) == []


def test_a_percent_escaped_image_url_names_its_file(tmp_path: Path) -> None:
    site = _build(tmp_path, dark=[("demo_files/dark%20plot.png", 750)])
    (site / "story" / "demo_files" / "dark plot.png").write_bytes(b"dark plot")
    assert check_site_figures.figure_failures(site) == []


def test_urls_differing_only_in_query_are_the_same_file(tmp_path: Path) -> None:
    _single_failure(
        _build(
            tmp_path,
            light=[("demo_files/plot.png?v=1", 750)],
            dark=[("demo_files/plot.png?v=2", 750)],
        ),
        "same image file",
    )


def test_a_missing_page_is_a_failure(tmp_path: Path) -> None:
    _single_failure(tmp_path, "page is missing")


TWO_PLOTS = (Fig("plot", 540), Fig("plot", 420))


def _set_manifest(monkeypatch: pytest.MonkeyPatch, figures: tuple[object, ...]) -> None:
    monkeypatch.setattr(check_site_figures, "EXPECTED_FIGURES", {PAGE: figures})


def test_a_page_with_two_plots_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, TWO_PLOTS)
    site = _page(tmp_path, [*_pair(1, 540), *_pair(2, 420)])
    assert check_site_figures.figure_failures(site) == []


def test_two_plots_with_their_heights_swapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, TWO_PLOTS)
    site = _page(tmp_path, [*_pair(1, 420), *_pair(2, 540)])
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE}: figure 1 light-content: height 420, expected 540",
        f"{PAGE}: figure 1 dark-content: height 420, expected 540",
        f"{PAGE}: figure 2 light-content: height 540, expected 420",
        f"{PAGE}: figure 2 dark-content: height 540, expected 420",
    ]


def test_wrappers_out_of_order(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _set_manifest(monkeypatch, TWO_PLOTS)
    (light1, dark1), (light2, dark2) = _pair(1, 540), _pair(2, 420)
    site = _page(tmp_path, [light1, light2, dark1, dark2])
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE}: figure 1: expected light-content then dark-content, "
        "found light-content then light-content",
        f"{PAGE}: figure 2: expected light-content then dark-content, "
        "found dark-content then dark-content",
    ]


def test_a_missing_second_figure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, TWO_PLOTS)
    site = _page(tmp_path, _pair(1, 540))
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE}: expected 2 figure(s), 4 theme wrappers; found 2"
    ]


def test_identical_light_and_dark_content(tmp_path: Path) -> None:
    site = _build(tmp_path)
    (site / "story/demo_files/dark.png").write_bytes(b"light.png")
    _single_failure(site, "figure 1: light and dark images have the same content")


def test_an_encoded_nul_is_a_failure(tmp_path: Path) -> None:
    _single_failure(
        _build(tmp_path, dark=[("demo_files/dark%00.png", 750)]),
        "image path contains a NUL",
    )


def test_a_wrapper_on_an_unlisted_page(tmp_path: Path) -> None:
    site = _build(tmp_path)
    _page(site, [_pair(1, 420)[0]], page="story/other.html")
    assert check_site_figures.figure_failures(site) == [
        "story/other.html: not in the figure manifest, but has 1 theme wrapper(s)"
    ]


def test_a_listed_page_with_no_figures_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, ())
    site = _page(tmp_path, [])
    assert check_site_figures.figure_failures(site) == []


def test_a_listed_page_with_no_figures_must_have_no_wrappers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, ())
    site = _page(tmp_path, _pair(1, 420))
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE}: expected 0 figure(s), 0 theme wrappers; found 2"
    ]


# --- clips -------------------------------------------------------------------

CANONICAL = b"figure.replay video { max-width: 100%; height: auto; }\n"
CLIP = Fig("clip", 450, "demo_2d")
FRAME_WIDTH, FRAME_HEIGHT = 1500, 900
FRAMES = 92  # sum(dwell_frames(2)): 24 + 18 + 50
MEDIA_FILES = tuple(
    f"demo_2d.{theme}.{suffix}"
    for theme in ("light", "dark")
    for suffix in ("mp4", "png")
)
OK: list[str] = []


def _encode(
    path: Path,
    frames: Iterable[bytes],
    *,
    width: int = FRAME_WIDTH,
    height: int = FRAME_HEIGHT,
    rate: int = 20,
) -> None:
    """Pipe raw RGBA frames to the encoder with Task 2's command, spelt out here."""
    command = [
        find_encoder(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{width}x{height}",
        "-r", str(rate), "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "20", "-preset", "slow", "-movflags", "+faststart", "-f", "mp4",
        str(path),
    ]  # fmt: skip
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=errors)
        assert process.stdin is not None
        try:
            for frame in frames:
                process.stdin.write(frame)
        finally:
            process.stdin.close()
            status = process.wait()
        errors.seek(0)
        assert status == 0, errors.read().decode(errors="replace")


def _transcode(path: Path, *options: str) -> None:
    """Replace the clip at ``path`` with the encoder's output for ``options``."""
    temporary = path.parent.parent / f"transcoded{path.suffix}"
    subprocess.run(
        [find_encoder(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
        + ["-i", str(path), *options, str(temporary)],
        check=True,
        capture_output=True,
    )
    temporary.replace(path)


def _background(theme: str) -> tuple[int, int, int]:
    colour = palette(theme).background
    return int(colour[1:3], 16), int(colour[3:5], 16), int(colour[5:7], 16)


def _frames(
    theme: str, *, height: int = FRAME_HEIGHT, count: int = FRAMES
) -> Iterator[bytes]:
    """Solid frames in the theme's background with a block of fresh seeded noise
    that moves ten pixels a frame, so that no two frames are alike."""
    rng = np.random.default_rng(7)
    base = np.empty((height, FRAME_WIDTH, 4), dtype=np.uint8)
    base[...] = (*_background(theme), 255)
    for k in range(count):
        frame = base.copy()
        frame[100:164, 10 * k : 10 * k + 64, :3] = rng.integers(0, 256, (64, 64, 3))
        yield frame.tobytes()


def _write_poster(
    path: Path, theme: str, height: int = FRAME_HEIGHT, width: int = FRAME_WIDTH
) -> None:
    mpimg.imsave(path, np.full((height, width, 3), _background(theme), np.uint8))


@pytest.fixture(scope="module")
def clip_media(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """An archive of two observations, and the clips and posters drawn for it."""
    root = tmp_path_factory.mktemp("clip_media")
    (root / "archives").mkdir()
    save_replay(
        root / "archives" / "demo_2d.npz",
        demo_2d.record(n_observations=2, n_particles=16),
    )
    for theme in ("light", "dark"):
        _encode(root / f"demo_2d.{theme}.mp4", _frames(theme))
        _write_poster(root / f"demo_2d.{theme}.png", theme)
    return root


def _video(theme: str, overrides: Mapping[str, object]) -> str:
    """One ``<video>`` as Quarto 1.11.9 writes the design's embed (decision D22).

    A value of None removes an attribute; ``flags`` replaces the boolean
    attributes written ``name=""``, and ``bare_flags`` writes names bare.
    """
    overrides = dict(overrides)
    flags = overrides.pop("flags", ("controls", "playsinline"))
    bare = overrides.pop("bare_flags", ())
    assert isinstance(flags, tuple) and isinstance(bare, tuple)
    values = {
        "class": f"{theme}-content",
        "aria-label": "Animation: the 2D search",
        "aria-describedby": "demo-2d-text",
        "src": f"../media/demo_2d.{theme}.mp4",
        "poster": f"../media/demo_2d.{theme}.png",
        "width": "750",
        "height": "450",
        "preload": "none",
        **overrides,
    }
    pending = [
        f'{name}=""' for name in flags if name not in values and name not in bare
    ]
    pending += list(bare)
    parts: list[str] = []
    for name, value in values.items():
        if name == "preload":
            parts += pending
            pending = []
        if value is not None:
            parts.append(f'{name}="{value}"')
    return f"<video {' '.join(parts + pending)}></video>"


def _clip_figure(
    light: Mapping[str, object],
    dark: Mapping[str, object],
    caption: str | None,
    figure_class: str,
) -> str:
    figcaption = "" if caption is None else f"<figcaption>{caption}</figcaption>\n"
    return (
        f'<figure class="{figure_class}">\n{_video("light", light)}\n'
        f"{_video('dark', dark)}\n{figcaption}</figure>\n"
    )


QUARTO_FIGURE = """\
<figure class="replay figure">
<video class="light-content" aria-label="Animation: the 2D search" \
aria-describedby="demo-2d-text" src="../media/demo_2d.light.mp4" \
poster="../media/demo_2d.light.png" width="750" height="450" controls="" \
playsinline="" preload="none"></video>
<video class="dark-content" aria-label="Animation: the 2D search" \
aria-describedby="demo-2d-text" src="../media/demo_2d.dark.mp4" \
poster="../media/demo_2d.dark.png" width="750" height="450" controls="" \
playsinline="" preload="none"></video>
<figcaption>A caption.</figcaption>
</figure>
"""


def _clip_page(
    site: Path,
    media_source: Path,
    *,
    light: Mapping[str, object] | None = None,
    dark: Mapping[str, object] | None = None,
    caption: str | None = "A caption.",
    description: str | None = "Words.",
    page: str = PAGE,
    around: tuple[str, str] = ("", ""),
    before: Sequence[str] = (),
    after: Sequence[str] = (),
    replay_css: bytes | None = CANONICAL,
    link: str | None = "../replay.css",
    link_rel: str = "stylesheet",
    media: bool = True,
    figure: bool = True,
    figure_class: str = "replay figure",
) -> Path:
    """Write a clip page, through ``_page``, and the site files it needs.

    ``before`` and ``after`` are plot wrappers placed around the clip figure and
    its description, whose image files ``_page`` writes.
    """
    if media:
        (site / "media").mkdir(exist_ok=True)
        for name in MEDIA_FILES:
            shutil.copyfile(media_source / name, site / "media" / name)
    if replay_css is not None:
        (site / "replay.css").write_bytes(replay_css)
    head = "" if link is None else f'<link rel="{link_rel}" href="{link}">'
    clip = _clip_figure(light or {}, dark or {}, caption, figure_class)
    text = (
        ""
        if description is None
        else f'<div id="demo-2d-text">\n<p>{description}</p>\n</div>\n'
    )
    parts = [*before, around[0], clip if figure else "", around[1], text, *after]
    return _page(site, parts, page=page, head=head)


@pytest.fixture
def clip_site(
    tmp_path: Path, clip_media: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., Path]:
    """A builder of clip pages in ``tmp_path``; the manifest lists one clip."""
    monkeypatch.setattr(check_site_figures, "ARCHIVES", clip_media / "archives")
    _set_manifest(monkeypatch, (CLIP,))

    def build(**options: object) -> Path:
        return _clip_page(tmp_path, clip_media, **options)  # type: ignore[arg-type]

    return build


def _edit(site: Path, old: str, new: str, page: str = PAGE) -> None:
    path = site / page
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new), encoding="utf-8")


def _failures(site: Path, *reasons: str) -> None:
    """Assert one failure per reason, in order, each containing its reason."""
    failures = check_site_figures.figure_failures(site)
    assert len(failures) == len(reasons), failures
    for failure, reason in zip(failures, reasons, strict=True):
        assert reason in failure, failures


def test_the_fixture_writes_the_embed_as_quarto_does() -> None:
    assert _clip_figure({}, {}, "A caption.", "replay figure") == QUARTO_FIGURE
    bare = _video("light", {"bare_flags": ("controls", "playsinline")})
    assert bare.endswith(
        ' height="450" controls playsinline preload="none"></video>'
    ), bare


def test_a_well_formed_clip_passes(clip_site: Callable[..., Path]) -> None:
    assert check_site_figures.figure_failures(clip_site()) == OK


def test_a_clip_and_two_plots_in_order_pass(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, (Fig("plot", 540), CLIP, Fig("plot", 420)))
    site = clip_site(before=_pair(1, 540), after=_pair(2, 420))
    assert check_site_figures.figure_failures(site) == OK


def test_a_clip_in_a_plain_div_passes(clip_site: Callable[..., Path]) -> None:
    site = clip_site(around=('<div class="column-page">', "</div>"))
    assert check_site_figures.figure_failures(site) == OK


def test_a_missing_dark_video(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _edit(site, _video("dark", {}) + "\n", "")
    _single_failure(site, "expected 1 figure(s), 2 theme wrappers; found 1")


def test_a_clip_missing_from_the_page(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(figure=False), "expected 1 figure(s), 2 theme wrappers; found 0"
    )


def test_an_embed_escaped_as_text(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _edit(site, QUARTO_FIGURE, f"<pre><code>{html.escape(QUARTO_FIGURE)}</code></pre>")
    _single_failure(site, "expected 1 figure(s), 2 theme wrappers; found 0")


def test_a_plot_where_a_clip_is_listed(clip_site: Callable[..., Path]) -> None:
    site = clip_site(figure=False, before=_pair(1, 450))
    _single_failure(site, "figure 1: expected a clip, found a plot wrapper")


def test_a_clip_where_a_plot_is_listed(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    site = clip_site(media=False)
    _set_manifest(monkeypatch, (Fig("plot", 420),))
    _single_failure(site, "figure 1: expected a plot, found a clip video")


def test_a_themed_video_outside_a_replay_figure(
    clip_site: Callable[..., Path],
) -> None:
    site = clip_site()
    _edit(site, '<figure class="replay figure">', "<div>")
    _edit(site, "</figure>", "</div>")
    _single_failure(site, "figure 1: expected a clip, found a plot wrapper")


def test_dark_video_before_light(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    light, dark = _video("light", {}), _video("dark", {})
    _edit(site, f"{light}\n{dark}", f"{dark}\n{light}")
    _single_failure(
        site,
        "figure 1: expected light-content then dark-content, "
        "found dark-content then light-content",
    )


def test_videos_in_two_replay_figures(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    dark = _video("dark", {})
    _edit(site, dark, f'</figure>\n<figure class="replay figure">\n{dark}')
    _single_failure(site, 'the two videos are not in one <figure class="replay">')


def test_a_clip_out_of_order(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_manifest(monkeypatch, (CLIP, Fig("plot", 420)))
    site = clip_site(before=_pair(1, 420))
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE}: figure 1: expected a clip, found a plot wrapper",
        f"{PAGE}: figure 2: expected a plot, found a clip video",
    ]


def test_a_clip_on_an_unlisted_page(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    clip_site(page="story/other.html")
    _single_failure(
        site,
        "not in the figure manifest, but has 2 theme wrapper(s)",
        page="story/other.html",
    )


HIDING_WRAPPERS = {
    "d_none": ('<div class="d-none">', "</div>"),
    "hidden_attribute": ("<div hidden>", "</div>"),
    "aria_hidden": ('<section aria-hidden="true">', "</section>"),
    "inline_style": ('<div style="display : none">', "</div>"),
    "visibility": ('<div style="VISIBILITY:hidden">', "</div>"),
    "template": ("<template>", "</template>"),
    "noscript": ("<noscript>", "</noscript>"),
    "closed_details": ("<details><summary>The clip</summary>", "</details>"),
    "after_a_closed_sibling": (
        '<div class="collapse"><div class="row"></div>',
        "</div>",
    ),
}


@pytest.mark.parametrize(
    "around", list(HIDING_WRAPPERS.values()), ids=list(HIDING_WRAPPERS)
)
def test_a_clip_in_a_hidden_element(
    clip_site: Callable[..., Path], around: tuple[str, str]
) -> None:
    _single_failure(
        clip_site(around=around), "figure 1: the clip is inside a hidden element: <"
    )


def test_a_hidden_video(clip_site: Callable[..., Path]) -> None:
    site = clip_site(light={"class": "light-content d-none"})
    _single_failure(site, "figure 1: the clip is inside a hidden element: <")


@pytest.mark.parametrize(
    "opening",
    ["<details open>", '<details open="false">'],
    ids=["bare_open", "open_false"],
)
def test_a_clip_in_an_open_disclosure_passes(
    clip_site: Callable[..., Path], opening: str
) -> None:
    site = clip_site(around=(f"{opening}<summary>The clip</summary>", "</details>"))
    assert check_site_figures.figure_failures(site) == OK


def test_a_hidden_description(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _edit(
        site,
        '<div id="demo-2d-text">',
        '<div id="demo-2d-text" class="visually-hidden">',
    )
    reason = "the description 'demo-2d-text' is inside a hidden element"
    _failures(site, reason, reason)


NESTED_HIDDEN_DESCRIPTION = """\
<div id="demo-2d-text">
<div class="d-none">
<p>Words.</p>
</div>
</div>
"""


def test_a_description_whose_text_is_all_inside_a_hidden_element(
    clip_site: Callable[..., Path],
) -> None:
    """The visible id wrapper does not lend its hidden paragraph's text.

    ``NESTED_HIDDEN_DESCRIPTION`` is what Quarto's Pandoc writes for a nested
    ``::: {.d-none}`` inside the description div.
    """
    site = clip_site()
    _edit(site, '<div id="demo-2d-text">\n<p>Words.</p>\n</div>\n', "")
    _edit(site, "</figure>\n", "</figure>\n" + NESTED_HIDDEN_DESCRIPTION)
    reason = (
        "the description 'demo-2d-text' has text only inside a hidden element: "
        '<div class="d-none">'
    )
    _failures(site, reason, reason)


@pytest.mark.parametrize(
    "raw",
    ["<style>.x { color: red; }</style>", "<script>var x = 1;</script>"],
    ids=["style", "script"],
)
def test_style_and_script_contents_are_not_description_text(
    clip_site: Callable[..., Path], raw: str
) -> None:
    """All the prose hidden, a visible style or script beside it: still none."""
    site = clip_site()
    _edit(site, '<div id="demo-2d-text">\n<p>Words.</p>\n</div>\n', "")
    described = NESTED_HIDDEN_DESCRIPTION.replace(
        '<div id="demo-2d-text">\n', f'<div id="demo-2d-text">\n{raw}\n'
    )
    _edit(site, "</figure>\n", "</figure>\n" + described)
    reason = (
        "the description 'demo-2d-text' has text only inside a hidden element: "
        '<div class="d-none">'
    )
    _failures(site, reason, reason)


def test_a_description_with_visible_text_beside_hidden_text_passes(
    clip_site: Callable[..., Path],
) -> None:
    site = clip_site()
    _edit(site, "<p>Words.</p>", '<p>Words.</p>\n<p class="d-none">More.</p>')
    assert check_site_figures.figure_failures(site) == OK


def test_wrong_clip_height(clip_site: Callable[..., Path]) -> None:
    site = clip_site(light={"height": "500"}, dark={"height": "500"})
    _failures(
        site,
        f"{PAGE}: figure 1 light-content: height 500, expected 450",
        f"{PAGE}: figure 1 dark-content: height 500, expected 450",
    )


def test_wrong_clip_width(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(dark={"width": "700"}),
        "figure 1 dark-content: width 700, expected 750",
    )


@pytest.mark.parametrize(
    "light",
    [
        {"flags": ("controls", "playsinline", "autoplay")},
        {"bare_flags": ("autoplay",)},
        {"autoplay": "true"},
    ],
    ids=["empty_value", "bare", "valued"],
)
def test_autoplay(clip_site: Callable[..., Path], light: dict[str, object]) -> None:
    _single_failure(clip_site(light=light), "figure 1 light-content: autoplay is set")


@pytest.mark.parametrize(
    "light",
    [
        {"flags": ("controls", "playsinline", "loop")},
        {"bare_flags": ("loop",)},
        {"loop": "false"},
    ],
    ids=["empty_value", "bare", "valued"],
)
def test_loop(clip_site: Callable[..., Path], light: dict[str, object]) -> None:
    _single_failure(clip_site(light=light), "figure 1 light-content: loop is set")


def test_no_controls(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(light={"flags": ("playsinline",)}),
        "figure 1 light-content: no controls attribute",
    )


def test_no_playsinline(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(light={"flags": ("controls",)}),
        "figure 1 light-content: no playsinline attribute",
    )


def test_preload_auto(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(dark={"preload": "auto"}),
        "figure 1 dark-content: preload 'auto', expected 'none'",
    )


def test_missing_aria_label(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(light={"aria-label": None}),
        "figure 1 light-content: empty aria-label",
    )


def test_blank_aria_label(clip_site: Callable[..., Path]) -> None:
    _single_failure(
        clip_site(light={"aria-label": "  "}),
        "figure 1 light-content: empty aria-label",
    )


def test_no_aria_describedby(clip_site: Callable[..., Path]) -> None:
    _failures(
        clip_site(dark={"aria-describedby": None}),
        "figure 1 dark-content: no aria-describedby",
        "figure 1: aria-describedby differs between themes: 'demo-2d-text' vs None",
    )


def test_missing_description(clip_site: Callable[..., Path]) -> None:
    reason = "aria-describedby 'demo-2d-text' names no element on the page"
    _failures(clip_site(description=None), reason, reason)


def test_empty_description(clip_site: Callable[..., Path]) -> None:
    reason = "the description 'demo-2d-text' is empty"
    _failures(clip_site(description="  "), reason, reason)


def test_description_differs_between_themes(clip_site: Callable[..., Path]) -> None:
    site = clip_site(
        dark={"aria-describedby": "other-text"},
        around=("", '<p id="other-text">Other words.</p>\n'),
    )
    _single_failure(
        site, "aria-describedby differs between themes: 'demo-2d-text' vs 'other-text'"
    )


def test_two_elements_share_the_description_id(clip_site: Callable[..., Path]) -> None:
    site = clip_site(around=("", '<p id="demo-2d-text">More words.</p>\n'))
    _failures(site, "names 2 elements", "names 2 elements")


@pytest.mark.parametrize(
    ("figure_class", "expected"),
    [
        ("replay figure", OK),
        (
            "replay",
            [
                f"{PAGE}: figure 1: the replay figure's classes are ['replay'], "
                "expected ['figure', 'replay']"
            ],
        ),
        (
            "replay figure wide",
            [
                f"{PAGE}: figure 1: the replay figure's classes are "
                "['figure', 'replay', 'wide'], expected ['figure', 'replay']"
            ],
        ),
        ("figure replay", OK),
    ],
    ids=["as_quarto_writes_it", "as_in_the_source", "an_extra_class", "reversed_order"],
)
def test_the_replay_figure_classes(
    clip_site: Callable[..., Path], figure_class: str, expected: list[str]
) -> None:
    site = clip_site(figure_class=figure_class)
    assert check_site_figures.figure_failures(site) == expected


@pytest.mark.parametrize(
    "flags",
    [
        {},
        {"bare_flags": ("controls", "playsinline")},
        {"controls": "false", "playsinline": "false"},
    ],
    ids=["as_quarto_writes_them", "bare", "valued"],
)
def test_boolean_attributes_in_either_form(
    clip_site: Callable[..., Path], flags: dict[str, object]
) -> None:
    site = clip_site(light=flags, dark=flags)
    assert check_site_figures.figure_failures(site) == OK


def test_no_caption(clip_site: Callable[..., Path]) -> None:
    _single_failure(clip_site(caption=None), "figure 1: expected 1 figcaption, found 0")


def test_empty_clip_caption(clip_site: Callable[..., Path]) -> None:
    _single_failure(clip_site(caption=" "), "figure 1: empty caption")


def test_missing_poster(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    (site / "media" / "demo_2d.dark.png").unlink()
    _single_failure(
        site, "figure 1 dark-content: poster '../media/demo_2d.dark.png' does not exist"
    )


def test_wrong_clip_name(clip_site: Callable[..., Path]) -> None:
    light, dark = (
        {
            "src": f"../media/demo_1d.{theme}.mp4",
            "poster": f"../media/demo_1d.{theme}.png",
        }
        for theme in ("light", "dark")
    )
    site = clip_site(light=light, dark=dark)
    for name in MEDIA_FILES:
        shutil.copyfile(
            site / "media" / name, site / "media" / name.replace("demo_2d", "demo_1d")
        )
    _failures(
        site,
        "video is 'media/demo_1d.light.mp4', expected media/demo_2d.light.mp4",
        "poster is 'media/demo_1d.light.png', expected media/demo_2d.light.png",
        "video is 'media/demo_1d.dark.mp4', expected media/demo_2d.dark.mp4",
        "poster is 'media/demo_1d.dark.png', expected media/demo_2d.dark.png",
        "media/demo_1d.dark.mp4: not one of the site's clips and posters",
        "media/demo_1d.dark.png: not one of the site's clips and posters",
        "media/demo_1d.light.mp4: not one of the site's clips and posters",
        "media/demo_1d.light.png: not one of the site's clips and posters",
    )


def test_a_same_named_clip_outside_media(clip_site: Callable[..., Path]) -> None:
    site = clip_site(light={"src": "../story/demo_2d.light.mp4"})
    shutil.copyfile(
        site / "media" / "demo_2d.light.mp4", site / "story" / "demo_2d.light.mp4"
    )
    _single_failure(
        site, "video is 'story/demo_2d.light.mp4', expected media/demo_2d.light.mp4"
    )


def test_wrong_theme_file(clip_site: Callable[..., Path]) -> None:
    _failures(
        clip_site(light={"src": "../media/demo_2d.dark.mp4"}),
        "video is 'media/demo_2d.dark.mp4', expected media/demo_2d.light.mp4",
        "light and dark use the same video file",
    )


def test_identical_light_and_dark_videos(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    media = site / "media"
    shutil.copyfile(media / "demo_2d.light.mp4", media / "demo_2d.dark.mp4")
    _single_failure(site, "figure 1: light and dark videos have the same content")


def test_identical_light_and_dark_posters(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    media = site / "media"
    shutil.copyfile(media / "demo_2d.light.png", media / "demo_2d.dark.png")
    _single_failure(site, "figure 1: light and dark posters have the same content")


def test_poster_of_the_wrong_size(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _write_poster(site / "media" / "demo_2d.light.png", "light", 450, 750)
    _single_failure(
        site, "light-content: poster is 750 by 450 pixels, expected 1500 by 900"
    )


def _jpeg(path: Path, size: tuple[int, int]) -> None:
    Image.new("RGB", size, (200, 100, 50)).save(path, format="JPEG")


@pytest.mark.parametrize("kind", ["text", "a_real_jpeg"])
def test_poster_that_is_not_a_png(clip_site: Callable[..., Path], kind: str) -> None:
    site = clip_site()
    poster = site / "media" / "demo_2d.light.png"
    if kind == "text":
        poster.write_bytes(b"JPEG")
    else:
        _jpeg(poster, (FRAME_WIDTH, FRAME_HEIGHT))
    _single_failure(site, "figure 1 light-content: poster cannot be opened as a PNG")


def _png(
    width: int, height: int, *, filter_byte: int = 0, data: bytes | None = None
) -> bytes:
    """An 8-bit RGB PNG, every chunk's checksum right, built with struct and zlib."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + body))
        return struct.pack(">I", len(body)) + kind + body + crc

    if data is None:
        row = bytes([filter_byte]) + bytes(3 * width)
        data = row * height
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(data))
        + chunk(b"IEND", b"")
    )


def _flip_idat_byte(data: bytes) -> bytes:
    """Change one byte of the first ``IDAT`` chunk's data, leaving its checksum."""
    changed = bytearray(data)
    changed[data.index(b"IDAT") + 4 + 2] ^= 0xFF
    return bytes(changed)


def test_a_poster_cut_after_its_header(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    poster = site / "media" / "demo_2d.light.png"
    poster.write_bytes(poster.read_bytes()[:33])
    _single_failure(site, "figure 1 light-content: poster cannot be opened as a PNG")


def _damage_light_poster(
    clip_site: Callable[..., Path], damage: Callable[[bytes], bytes]
) -> Path:
    site = clip_site()
    poster = site / "media" / "demo_2d.light.png"
    poster.write_bytes(damage(poster.read_bytes()))
    return site


DOES_NOT_DECODE = "figure 1 light-content: poster does not decode"


def test_a_poster_cut_in_its_image_data(clip_site: Callable[..., Path]) -> None:
    site = _damage_light_poster(clip_site, lambda data: data[: len(data) // 2])
    _single_failure(site, DOES_NOT_DECODE)


def test_a_poster_with_a_damaged_chunk(clip_site: Callable[..., Path]) -> None:
    _single_failure(_damage_light_poster(clip_site, _flip_idat_byte), DOES_NOT_DECODE)


def test_a_poster_with_invalid_filter_bytes(clip_site: Callable[..., Path]) -> None:
    """Only the pixel load catches this: verify() passes it (Q15)."""
    site = _damage_light_poster(
        clip_site, lambda _: _png(FRAME_WIDTH, FRAME_HEIGHT, filter_byte=9)
    )
    _single_failure(site, DOES_NOT_DECODE)


def test_a_poster_without_its_end_chunk(clip_site: Callable[..., Path]) -> None:
    """Only verify() catches this: the pixel load passes it (Q15)."""
    _single_failure(
        _damage_light_poster(clip_site, lambda data: data[:-12]), DOES_NOT_DECODE
    )


def test_a_truncated_video(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    video = site / "media" / "demo_2d.dark.mp4"
    video.write_bytes(video.read_bytes()[: video.stat().st_size // 2])
    failures = check_site_figures.figure_failures(site)
    assert len(failures) == 1, failures
    match = re.fullmatch(
        rf"{PAGE}: figure 1 dark-content: video "
        r"(cannot be decoded: .*|decodes to (\d+) frames, expected 92)",
        failures[0],
        flags=re.DOTALL,
    )
    assert match, failures
    if match.group(2) is not None:
        assert 1 <= int(match.group(2)) <= 91


def test_a_video_of_the_wrong_frame_count(
    clip_site: Callable[..., Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = clip_site()
    archives = tmp_path / "other_archives"
    archives.mkdir()
    one = demo_2d.record(n_observations=1, n_particles=16)
    save_replay(archives / "demo_2d.npz", one)
    monkeypatch.setattr(check_site_figures, "ARCHIVES", archives)
    reason = "video decodes to 92 frames, expected 74"
    _failures(site, f"light-content: {reason}", f"dark-content: {reason}")


def test_a_video_in_another_codec(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    video = site / "media" / "demo_2d.light.mp4"
    _transcode(video, "-c:v", "mpeg4", "-movflags", "+faststart")
    _single_failure(site, "light-content: video codec mpeg4, expected h264")


def test_a_video_in_another_pixel_format(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    video = site / "media" / "demo_2d.light.mp4"
    _transcode(
        video, "-c:v", "libx264", "-pix_fmt", "yuv444p", "-movflags", "+faststart"
    )
    _single_failure(site, "light-content: video pixel format yuv444p, expected yuv420p")


def test_a_video_at_another_rate(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _encode(site / "media" / "demo_2d.light.mp4", _frames("light"), rate=25)
    _single_failure(
        site, "light-content: video runs at 25 frames per second, expected 20"
    )


def test_a_video_of_another_pixel_size(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _encode(
        site / "media" / "demo_2d.light.mp4",
        _frames("light", height=840),
        height=840,
    )
    _single_failure(
        site, "light-content: video is 1500 by 840 pixels, expected 1500 by 900"
    )


def test_a_video_without_faststart(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    _transcode(site / "media" / "demo_2d.light.mp4", "-c", "copy")
    _single_failure(site, "light-content: video has mdat before moov")


def test_a_file_that_is_not_a_video(clip_site: Callable[..., Path]) -> None:
    site = clip_site()
    (site / "media" / "demo_2d.light.mp4").write_bytes(b"not a video")
    _single_failure(site, "figure 1 light-content: video cannot be decoded:")


def test_an_encoded_nul_in_a_video_path(clip_site: Callable[..., Path]) -> None:
    site = clip_site(dark={"src": "../media/demo_2d.dark%00.mp4"})
    _single_failure(site, "dark-content: video path contains a NUL")


def test_a_video_outside_the_site(clip_site: Callable[..., Path]) -> None:
    site = clip_site(light={"src": "/media/demo_2d.light.mp4"})
    _single_failure(site, "light-content: video is outside the site")


def test_no_archive_for_the_clip(
    clip_site: Callable[..., Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = clip_site()
    empty = tmp_path / "no_archives"
    empty.mkdir()
    monkeypatch.setattr(check_site_figures, "ARCHIVES", empty)
    _single_failure(site, "figure 1: no readable archive for clip 'demo_2d'")


def test_the_archive_is_read_once_per_clip(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    site = clip_site()
    calls: list[Path] = []

    def spy(path: Path) -> object:
        calls.append(path)
        return load_replay(path)

    monkeypatch.setattr(check_site_figures, "load_replay", spy)
    assert check_site_figures.figure_failures(site) == OK
    assert calls == [check_site_figures.ARCHIVES / "demo_2d.npz"]


def test_no_encoder(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    site = clip_site()

    def missing() -> str:
        raise EncoderNotFound("none")

    monkeypatch.setattr(check_site_figures, "find_encoder", missing)
    assert check_site_figures.figure_failures(site) == ["clips cannot be decoded: none"]


@pytest.mark.parametrize(
    "name",
    ["old.mp4", "demo_1d.light.png", "sub"],
    ids=["old_clip", "other_demo", "a_directory"],
)
def test_an_extra_file_in_media(clip_site: Callable[..., Path], name: str) -> None:
    site = clip_site()
    if name == "sub":
        (site / "media" / "sub").mkdir()
    else:
        (site / "media" / name).write_bytes(b"stale")
    assert check_site_figures.figure_failures(site) == [
        f"media/{name}: not one of the site's clips and posters"
    ]


def test_media_without_any_listed_clip(tmp_path: Path) -> None:
    site = _build(tmp_path)
    (site / "media").mkdir()
    (site / "media" / "demo_2d.light.mp4").write_bytes(b"stale")
    assert check_site_figures.figure_failures(site) == [
        "media/demo_2d.light.mp4: not one of the site's clips and posters"
    ]


def _root_page(build: Callable[..., Path], monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(check_site_figures, "EXPECTED_FIGURES", {"index.html": (CLIP,)})
    light, dark = (
        {"src": f"media/demo_2d.{theme}.mp4", "poster": f"media/demo_2d.{theme}.png"}
        for theme in ("light", "dark")
    )
    return build(page="index.html", link="replay.css", light=light, dark=dark)


def _copy_elsewhere(build: Callable[..., Path], _: pytest.MonkeyPatch) -> Path:
    site = build(link="replay.css")
    (site / "story" / "replay.css").write_bytes(CANONICAL)
    return site


def _second_page_unlinked(
    build: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> Path:
    monkeypatch.setattr(
        check_site_figures,
        "EXPECTED_FIGURES",
        {PAGE: (CLIP,), "story/other.html": (CLIP,)},
    )
    build()
    return build(page="story/other.html", link=None)


def _built(**options: object) -> Callable[..., Path]:
    return lambda build, _: build(**options)


UNLINKED = [f"{PAGE}: no stylesheet link to replay.css"]
NOT_CANONICAL = ["replay.css: not the canonical rule"]
STYLESHEET_CASES = {
    "canonical": (_built(), OK),
    "link_with_a_query": (_built(link="../replay.css?v=1"), OK),
    "root_page": (_root_page, OK),
    "capitalised_rel": (_built(link_rel="Stylesheet"), OK),
    "missing_file": (_built(replay_css=None), ["replay.css: missing from the site"]),
    "one_character_changed": (
        _built(replay_css=CANONICAL.replace(b"100%", b"99%")),
        NOT_CANONICAL,
    ),
    "a_rule_added": (
        _built(replay_css=CANONICAL + b"video { display: none; }\n"),
        NOT_CANONICAL,
    ),
    "no_final_newline": (_built(replay_css=CANONICAL[:-1]), NOT_CANONICAL),
    "commented_out": (_built(replay_css=b"/* " + CANONICAL + b" */"), NOT_CANONICAL),
    "no_link": (_built(link=None), UNLINKED),
    "link_to_another_file": (_built(link="../styles.css"), UNLINKED),
    "link_to_a_copy_elsewhere": (_copy_elsewhere, UNLINKED),
    "root_relative_link": (_built(link="/replay.css"), UNLINKED),
    "not_a_stylesheet_link": (_built(link_rel="preload"), UNLINKED),
    "malformed_link": (_built(link="//[bad"), UNLINKED),
    "nul_in_link": (_built(link="../replay%00.css"), UNLINKED),
    "second_clip_page_unlinked": (
        _second_page_unlinked,
        ["story/other.html: no stylesheet link to replay.css"],
    ),
}


@pytest.mark.parametrize(
    ("make", "expected"), list(STYLESHEET_CASES.values()), ids=list(STYLESHEET_CASES)
)
def test_the_replay_stylesheet(
    clip_site: Callable[..., Path],
    monkeypatch: pytest.MonkeyPatch,
    make: Callable[[Callable[..., Path], pytest.MonkeyPatch], Path],
    expected: list[str],
) -> None:
    """There is no case about how the rule is spelt: nothing parses it, and the
    file is the canonical bytes or it is not (decision D45)."""
    site = make(clip_site, monkeypatch)
    assert check_site_figures.figure_failures(site) == expected


def _write_png(data: bytes) -> Callable[[Path], Path]:
    def write(directory: Path) -> Path:
        path = directory / "poster.png"
        path.write_bytes(data)
        return path

    return write


def _write_jpeg(directory: Path) -> Path:
    path = directory / "poster.png"
    _jpeg(path, (2, 2))
    return path


def _a_directory(directory: Path) -> Path:
    path = directory / "poster.png"
    path.mkdir()
    return path


WHOLE = _png(2, 2)
READ_POSTER_CASES = {
    "whole": (_write_png(WHOLE), (2, 2), None),
    "text": (_write_png(b"JPEG"), None, "cannot be opened as a PNG"),
    "jpeg": (_write_jpeg, None, "cannot be opened as a PNG"),
    "invalid_filter": (_write_png(_png(2, 2, filter_byte=9)), None, "does not decode"),
    "short_data": (_write_png(_png(2, 2, data=b"\0\0\0")), None, "does not decode"),
    "no_iend": (_write_png(WHOLE[:-12]), None, "does not decode"),
    "bad_checksum": (_write_png(_flip_idat_byte(WHOLE)), None, "does not decode"),
    "a_directory": (_a_directory, None, "cannot be read"),
}


@pytest.mark.parametrize(
    ("write", "size", "problem"),
    list(READ_POSTER_CASES.values()),
    ids=list(READ_POSTER_CASES),
)
def test_read_poster(
    tmp_path: Path,
    write: Callable[[Path], Path],
    size: tuple[int, int] | None,
    problem: str | None,
) -> None:
    found_size, found_problem = check_site_figures._read_poster(write(tmp_path))
    assert found_size == size
    if problem is None:
        assert found_problem is None
    else:
        assert found_problem is not None and found_problem.startswith(problem)


def test_plot_pages_need_no_stylesheet_or_encoder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        check_site_figures, "find_encoder", lambda: pytest.fail("encoder looked up")
    )
    assert check_site_figures.figure_failures(_build(tmp_path)) == OK


def test_pages_under_site_libs_are_not_scanned(tmp_path: Path) -> None:
    site = _build(tmp_path)
    _page(site, [_pair(1, 420)[0]], page="site_libs/x/y.html")
    assert check_site_figures.figure_failures(site) == OK


@pytest.mark.parametrize("order", ["in_order", "dark_first"])
def test_an_unknown_kind_is_a_programming_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, order: str
) -> None:
    _set_manifest(monkeypatch, (Fig("map", 420),))
    light, dark = _pair(1, 420)
    site = _page(tmp_path, [light, dark] if order == "in_order" else [dark, light])
    with pytest.raises(ValueError, match="figure 1: no check for kind 'map'"):
        check_site_figures.figure_failures(site)


# --- page 7: unsubstituted expressions, alt text and the rendered prose ------

ALTS = (
    "The one-mass runs, by count.",
    "The two-mass runs, by count.",
    "The three-mass world, clock by clock.",
)
PAGE_7_FIGURES = (Fig("plot", 420), CLIP, Fig("plot", 420), Fig("plot", 420))
UNANIMOUS_FIRST = sentences(
    unanimous_one(), split_two(), clip_replay(), shipped_impersonator()
)
UNANIMOUS_SECOND = sentences(
    majority_one(), unanimous_two(), clip_replay(), shipped_impersonator()
)
MAJORITY_TWO_OTHERS = sentences(
    majority_two_others_one(), majority_two(), clip_replay(), shipped_impersonator()
)
THREE_WAY = sentences(
    three_way_split_one(), split_two(), clip_replay(), slower_impersonator()
)
LEAK = "<p><code>{python} spread_sentence(one_mass)</code></p>\n"


def _paragraphs(found: Sequence[str]) -> list[str]:
    """Page 7's five paragraphs of computed sentences, as Pandoc writes them."""
    groups = (found[:3], found[3:4], found[4:7], found[7:8], found[8:])
    return [f"<p>{' '.join(group)}</p>\n" for group in groups]


@pytest.fixture
def page_7(
    clip_site: Callable[..., Path], monkeypatch: pytest.MonkeyPatch
) -> Callable[..., Path]:
    """A builder of page 7: plot, clip, plot, plot, with the real prose patterns."""
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_FIGURES", {PAGE_7: PAGE_7_FIGURES}
    )
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {PAGE_7: ALTS})
    monkeypatch.setattr(check_site_figures, "EXPECTED_PROSE", {PAGE_7: REAL_PROSE})

    def build(
        *,
        paragraphs: Sequence[str] | None = None,
        alts: Sequence[str | None] = (
            ALTS[0],
            ALTS[0],
            ALTS[1],
            ALTS[1],
            ALTS[2],
            ALTS[2],
        ),
        extra: str = "",
    ) -> Path:
        one, clip, two, counting, world = paragraphs or _paragraphs(UNANIMOUS_FIRST)
        plots = [
            _wrapper(
                theme, [(f"demo_files/{theme}{n}.png", 750)], [CAPTION], 420, alt=alt
            )
            for n, theme, alt in zip(
                (1, 1, 2, 2, 3, 3), ("light", "dark") * 3, alts, strict=True
            )
        ]
        return clip_site(
            page=PAGE_7,
            before=[*plots[:2], one],
            after=[clip, *plots[2:4], two, counting, *plots[4:], world, extra],
        )

    return build


@pytest.mark.parametrize(
    "found",
    [UNANIMOUS_FIRST, UNANIMOUS_SECOND, MAJORITY_TWO_OTHERS, THREE_WAY],
    ids=["unanimous_first", "second", "majority_two_others", "three_way"],
)
def test_a_well_formed_page_7_passes(
    page_7: Callable[..., Path], found: list[str]
) -> None:
    assert "2,000" in found[0] and "20,000" in found[1]
    assert (
        check_site_figures.figure_failures(page_7(paragraphs=_paragraphs(found))) == OK
    )


def test_the_valid_fixtures_hold_every_verdict_and_a_rounded_one() -> None:
    assert UNANIMOUS_FIRST[2].startswith("Every run")
    assert UNANIMOUS_FIRST[6].startswith("The runs disagree")
    assert UNANIMOUS_SECOND[2].startswith("Most runs")
    assert UNANIMOUS_SECOND[6].startswith("Every run")
    assert "two masses and three masses each also led" in MAJORITY_TWO_OTHERS[2]
    assert "but three masses also led" in MAJORITY_TWO_OTHERS[6]
    assert "one mass, two masses and three masses each led" in THREE_WAY[2]
    assert "ranks first: two masses and three masses each led" in THREE_WAY[6]
    assert "1.00 for two" in UNANIMOUS_SECOND[4]


def test_an_expression_left_on_an_unlisted_page(page_7: Callable[..., Path]) -> None:
    site = page_7()
    _page(site, [LEAK], page="story/other.html")
    assert check_site_figures.figure_failures(site) == [
        "story/other.html: unsubstituted {python} in visible text"
    ]


def test_an_expression_left_on_page_7(page_7: Callable[..., Path]) -> None:
    assert check_site_figures.figure_failures(page_7(extra=LEAK)) == [
        f"{PAGE_7}: unsubstituted {{python}} in visible text"
    ]


@pytest.mark.parametrize(
    "extra",
    [
        "<pre>{python} spread_sentence(one_mass)</pre>\n",
        "<details><p>{python}</p></details>\n",
    ],
    ids=["pre", "closed_details"],
)
def test_code_blocks_may_show_source(page_7: Callable[..., Path], extra: str) -> None:
    assert check_site_figures.figure_failures(page_7(extra=extra)) == OK


def _alt_failure(index: int, theme: str, actual: str | None, expected: str) -> str:
    return (
        f"{PAGE_7}: figure {index} {theme}-content: "
        f"alt {actual!r}, expected {expected!r}"
    )


@pytest.mark.parametrize(
    ("alts", "expected"),
    [
        (
            ("Wrong.", ALTS[0], ALTS[1], ALTS[1], ALTS[2], ALTS[2]),
            [_alt_failure(1, "light", "Wrong.", ALTS[0])],
        ),
        (
            (ALTS[0], ALTS[0], ALTS[1], "Wrong.", ALTS[2], ALTS[2]),
            [_alt_failure(3, "dark", "Wrong.", ALTS[1])],
        ),
        (
            (ALTS[1], ALTS[1], ALTS[0], ALTS[0], ALTS[2], ALTS[2]),
            [
                _alt_failure(1, "light", ALTS[1], ALTS[0]),
                _alt_failure(1, "dark", ALTS[1], ALTS[0]),
                _alt_failure(3, "light", ALTS[0], ALTS[1]),
                _alt_failure(3, "dark", ALTS[0], ALTS[1]),
            ],
        ),
        (
            (ALTS[0], "", ALTS[1], ALTS[1], ALTS[2], ALTS[2]),
            [_alt_failure(1, "dark", "", ALTS[0])],
        ),
        (
            (ALTS[0], ALTS[0], None, ALTS[1], ALTS[2], ALTS[2]),
            [_alt_failure(3, "light", None, ALTS[1])],
        ),
    ],
    ids=["wrong_light", "wrong_dark", "swapped", "empty", "missing"],
)
def test_page_7_alt_text(
    page_7: Callable[..., Path], alts: tuple[str | None, ...], expected: list[str]
) -> None:
    assert check_site_figures.figure_failures(page_7(alts=alts)) == expected


def _two_mass_edit(edit: Callable[[list[str]], list[str]]) -> list[str]:
    """The valid paragraphs with only the two-mass sentences edited: the other
    paragraphs are kept as built, so no edit shifts or drops a sentence of
    another paragraph."""
    found = list(UNANIMOUS_FIRST)
    paragraphs = _paragraphs(found)
    paragraphs[2] = f"<p>{' '.join(edit(found[4:7]))}</p>\n"
    return paragraphs


def _malformed(value: str) -> Callable[[list[str]], list[str]]:
    def edit(two: list[str]) -> list[str]:
        assert "0.64 for two" in two[0]
        return [two[0].replace("0.64", value, 1), *two[1:]]

    return edit


@pytest.mark.parametrize(
    ("edit", "expected"),
    [
        (lambda two: two[1:], f"{PAGE_7}: prose 5: not found in order"),
        (
            lambda two: [two[1], two[0], two[2]],
            f"{PAGE_7}: prose 6: not found in order",
        ),
        (_malformed("1.87"), f"{PAGE_7}: prose 5: not found in order"),
        (_malformed("0.5"), f"{PAGE_7}: prose 5: not found in order"),
        (_malformed("0.123"), f"{PAGE_7}: prose 5: not found in order"),
    ],
    ids=["deleted", "swapped", "above_one", "one_decimal", "three_decimals"],
)
def test_page_7_prose_defects(
    page_7: Callable[..., Path],
    edit: Callable[[list[str]], list[str]],
    expected: str,
) -> None:
    site = page_7(paragraphs=_two_mass_edit(edit))
    assert check_site_figures.figure_failures(site) == [expected]


EXCLUSIONS = {
    "hidden": ("<div hidden><p>", "</p></div>"),
    "aria_hidden": ('<div aria-hidden="true"><p>', "</p></div>"),
    "inline_code": ("<p><code>", "</code></p>"),
    "pre": ("<pre>", "</pre>"),
    "closed_details": ("<details><p>", "</p></details>"),
    "figcaption": ("<figure><figcaption>", "</figcaption></figure>"),
    "paragraph_in_a_figcaption": (
        "<figure><figcaption><p>",
        "</p></figcaption></figure>",
    ),
    "heading": ("<h2>", "</h2>"),
    "list_item": ("<ul><li>", "</li></ul>"),
    "list_item_paragraph": ("<ul><li><p>", "</p></li></ul>"),
    "table_cell_paragraph": ("<table><tr><td><p>", "</p></td></tr></table>"),
    "table_header_paragraph": ("<table><tr><th><p>", "</p></th></tr></table>"),
    "definition_paragraph": ("<dl><dt>x</dt><dd><p>", "</p></dd></dl>"),
    "definition_term_paragraph": ("<dl><dt><p>", "</p></dt><dd>x</dd></dl>"),
    "quoted_paragraph": ("<blockquote><p>", "</p></blockquote>"),
}


@pytest.mark.parametrize("around", list(EXCLUSIONS.values()), ids=list(EXCLUSIONS))
def test_a_sentence_where_the_prose_check_must_not_look(
    page_7: Callable[..., Path], around: tuple[str, str]
) -> None:
    one, clip, *_ = _paragraphs(UNANIMOUS_FIRST)
    spread = UNANIMOUS_FIRST[4]
    two = (
        f"{around[0]}{spread}{around[1]}\n"
        f"<p>{UNANIMOUS_FIRST[5]} {UNANIMOUS_FIRST[6]}</p>\n"
    )
    rest = _paragraphs(UNANIMOUS_FIRST)[3:]
    site = page_7(paragraphs=[one, clip, two, *rest])
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE_7}: prose 5: not found in order"
    ]


INLINE_EXCLUSIONS = {
    "inline_code": ("<code>", "</code>"),
    "hidden_span": ("<span hidden>", "</span>"),
    "aria_hidden_span": ('<span aria-hidden="true">', "</span>"),
}


@pytest.mark.parametrize(
    "around", list(INLINE_EXCLUSIONS.values()), ids=list(INLINE_EXCLUSIONS)
)
def test_excluded_text_inside_a_sentence_breaks_it(
    page_7: Callable[..., Path], around: tuple[str, str]
) -> None:
    """Dropped text must not be silently joined: the sentence is then not found."""
    one, clip, *_ = _paragraphs(UNANIMOUS_FIRST)
    spread = UNANIMOUS_FIRST[4]
    cut = spread.index("particles")
    broken = f"{spread[:cut]}{around[0]}x{around[1]}{spread[cut:]}"
    two = f"<p>{broken}</p>\n<p>{UNANIMOUS_FIRST[5]} {UNANIMOUS_FIRST[6]}</p>\n"
    rest = _paragraphs(UNANIMOUS_FIRST)[3:]
    site = page_7(paragraphs=[one, clip, two, *rest])
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE_7}: prose 5: not found in order"
    ]


@pytest.mark.parametrize(
    "manifest", ["EXPECTED_ALT", "EXPECTED_PROSE", "EXPECTED_CLAIMS"]
)
def test_a_page_missing_from_the_figure_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, manifest: str
) -> None:
    site = _build(tmp_path)
    monkeypatch.setattr(check_site_figures, manifest, {"story/gone.html": ()})
    assert check_site_figures.figure_failures(site) == [
        f"story/gone.html: in {manifest} but not in EXPECTED_FIGURES"
    ]


@pytest.mark.parametrize("count", [2, 4])
def test_the_wrong_number_of_alt_strings(
    page_7: Callable[..., Path], monkeypatch: pytest.MonkeyPatch, count: int
) -> None:
    site = page_7()
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_ALT", {PAGE_7: (ALTS * 2)[:count]}
    )
    assert check_site_figures.figure_failures(site) == [
        f"{PAGE_7}: {count} alt strings for 3 plots"
    ]


# --- page 8: a computed sentence counts only in a body paragraph -------------

PAGE_8 = "story/gravitational-echolocation.html"


def _page_8_sentence() -> str:
    from clocks._echo_study import load_study, range_spread_sentence

    study = load_study(
        Path(__file__).resolve().parents[1] / "assets" / "echolocation_range_study.json"
    )
    return range_spread_sentence(study)


@pytest.mark.parametrize(
    ("around", "found"),
    [
        (("<p>", "</p>"), True),
        (("<figure><figcaption>", "</figcaption></figure>"), False),
        (("<figure><figcaption><p>", "</p></figcaption></figure>"), False),
        (('<div class="quarto-figure"><figure><p>', "</p></figure></div>"), True),
        (("<ul><li><p>", "</p></li></ul>"), False),
        (("<table><tr><td><p>", "</p></td></tr></table>"), False),
        (("<ul><li><p>x</p></li></ul><p>", "</p>"), True),
    ],
    ids=[
        "body",
        "caption",
        "paragraph_in_caption",
        "figure_body_paragraph",
        "list_item_paragraph",
        "table_cell_paragraph",
        "body_after_a_closed_list",
    ],
)
def test_a_page_8_sentence_outside_body_prose_is_not_found(
    monkeypatch: pytest.MonkeyPatch, around: tuple[str, str], found: bool
) -> None:
    """Page 8's range-study sentence, rendered: in a body paragraph it is
    found, also after a list has closed; moved into a figure's caption, a
    loose list's ``<li><p>`` or a table cell's ``<td><p>`` it is not, so none
    of them can stand in for the paragraph the pattern binds."""
    monkeypatch.setattr(
        check_site_figures,
        "EXPECTED_PROSE",
        {PAGE_8: (check_site_figures._RANGE_SPREAD,)},
    )
    parser = check_site_figures._FigureParser()
    sentence = html.escape(_page_8_sentence(), quote=False)
    parser.feed(f"<main>{around[0]}{sentence}{around[1]}</main>")
    failures = check_site_figures._prose_failures(PAGE_8, parser)
    assert failures == ([] if found else [f"{PAGE_8}: prose 1: not found in order"])


# --- alt coverage: a check of the manifests alone, made by ``main`` ---------

A_PLOT = Fig("plot", 420)


def _plot_count(figures: Iterable[tuple[object, ...]]) -> int:
    return sum(kind == "plot" for kind, *_ in figures)


def test_every_plot_page_has_alt_text_on_the_real_manifests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Only this catches a page of the real site that draws a plot and has no
    ``EXPECTED_ALT`` entry, which ``figure_failures`` passes."""
    monkeypatch.setattr(check_site_figures, "EXPECTED_FIGURES", REAL_FIGURES)
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", REAL_ALT_MAP)
    assert check_site_figures._alt_coverage_failures() == []

    plot_pages = [page for page, figs in REAL_FIGURES.items() if _plot_count(figs)]
    assert len(plot_pages) == 10
    # A clip-only page needs no entry, and the landing page is one.
    assert [fig.kind for fig in REAL_FIGURES["index.html"]] == ["clip"]
    assert "index.html" not in REAL_ALT_MAP
    for page in plot_pages:
        without = {key: alts for key, alts in REAL_ALT_MAP.items() if key != page}
        monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", without)
        assert check_site_figures._alt_coverage_failures() == [
            f"{page}: has {_plot_count(REAL_FIGURES[page])} plot(s) "
            "but no EXPECTED_ALT entry"
        ]
    # The message once as literal text. Its count is of the page's plots, not
    # its figures: The Search has a clip and two plots.
    search = "story/the-search.html"
    monkeypatch.setattr(
        check_site_figures,
        "EXPECTED_ALT",
        {key: alts for key, alts in REAL_ALT_MAP.items() if key != search},
    )
    assert check_site_figures._alt_coverage_failures() == [
        "story/the-search.html: has 2 plot(s) but no EXPECTED_ALT entry"
    ]


@pytest.mark.parametrize(
    "figures",
    [(), (CLIP,), (CLIP, Fig("clip", 450, "demo_1d"))],
    ids=["no_figures", "one_clip", "two_clips"],
)
def test_a_page_without_a_plot_needs_no_alt_entry(
    monkeypatch: pytest.MonkeyPatch, figures: tuple[object, ...]
) -> None:
    _set_manifest(monkeypatch, figures)
    assert check_site_figures._alt_coverage_failures() == []


def test_alt_coverage_names_each_uncovered_page_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        check_site_figures,
        "EXPECTED_FIGURES",
        {
            "a.html": (A_PLOT,),
            "b.html": (CLIP,),
            "c.html": (CLIP, A_PLOT, A_PLOT, A_PLOT),
            "d.html": (A_PLOT,),
        },
    )
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {"a.html": ("A chart.",)})
    assert check_site_figures._alt_coverage_failures() == [
        "c.html: has 3 plot(s) but no EXPECTED_ALT entry",
        "d.html: has 1 plot(s) but no EXPECTED_ALT entry",
    ]


@pytest.mark.parametrize(
    "blank",
    ["", " ", "\n\t ", "\N{NO-BREAK SPACE}"],
    ids=["empty", "a_space", "mixed", "nbsp"],
)
def test_a_blank_expected_alt_string_is_reported(
    monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    """An entry whose string is blank covers its page in name only."""
    _set_manifest(monkeypatch, (CLIP, *TWO_PLOTS))
    monkeypatch.setattr(
        check_site_figures, "EXPECTED_ALT", {PAGE: ("A line chart.", blank)}
    )
    assert check_site_figures._alt_coverage_failures() == [f"{PAGE}: alt 2 is blank"]
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {PAGE: (blank, blank)})
    assert check_site_figures._alt_coverage_failures() == [
        f"{PAGE}: alt 1 is blank",
        f"{PAGE}: alt 2 is blank",
    ]


def test_main_reports_missing_alt_coverage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only this catches ``main`` dropping the coverage call: the rendered
    fixture passes ``figure_failures``, and its one plot page has no
    ``EXPECTED_ALT`` entry (the autouse manifests)."""
    site = _build(tmp_path)
    monkeypatch.setattr(check_site_figures, "OUTPUT", site)
    assert check_site_figures.figure_failures(site) == []

    assert check_site_figures.main() == 1
    assert capsys.readouterr().out == (
        "Figure contract failures:\n"
        f"  {PAGE}: has 1 plot(s) but no EXPECTED_ALT entry\n"
    )


def test_main_passes_a_covered_site(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    alt = "A line chart."
    wrappers = [
        _wrapper(theme, [(f"demo_files/{theme}1.png", 750)], [CAPTION], 420, alt=alt)
        for theme in ("light", "dark")
    ]
    monkeypatch.setattr(check_site_figures, "OUTPUT", _page(tmp_path, wrappers))
    monkeypatch.setattr(check_site_figures, "EXPECTED_ALT", {PAGE: (alt,)})

    assert check_site_figures.main() == 0
    assert (
        capsys.readouterr().out == "Figure contract OK: 1 pages, 1 figures checked.\n"
    )


# --- Match the clocks: page 2's interactive (`_match_clocks_failures`) -------

MC_PAGE = "story/one-clock-is-not-enough.html"
_MC_ROOT = Path(__file__).resolve().parents[1]
_MC_SCRIPT = _MC_ROOT / "site" / "match-clocks.js"
# The introduction as Pandoc renders it: links reduced to anchors, lines
# broken where the source breaks them, and typographic apostrophes.
_MC_INTRO = """\
<p>Before reading on, try it. Here the clocks sit at x = -5, 0 and 5, each one
unit to the side of the line the mass lies on. Each clock has a target rate:
the rate the hidden mass gives it, without noise. A real reading is that rate
plus random noise whose standard deviation is the
<a href="../method/notation-and-glossary.html#term-sigma-obs">observation noise
σ</a>, a typical size rather than a bound: a single reading can land farther
than σ from the rate.</p>
<p>Below, you place a candidate mass on the line. For each clock, the
interactive draws a bar: the rate your guess predicts minus that clock’s
target, in units of σ. A shaded band of ±1σ marks what counts as close, and
a guess fits when at least one clock is in use and the bar of every clock in
use lies inside the band. Some guesses are outside the model: a mass too heavy
for its distance from any of the three clocks would push that clock past the
<a href="../method/notation-and-glossary.html#term-weak-field">weak-field
limit</a>, and the model refuses such a world even when that clock is not in
use.</p>
"""
_MC_BRIDGE = """\
<p>The twin is one example. The figure answers it for the first noisy reading
in the demo’s archive. It is the question the interactive above asked, now put
to that noisy reading rather than to the noise-free target rates.</p>
"""
_MC_IMAGE = '<p><img src="figure.png" width="750" height="420"></p>\n'
_MC_NOTE = "<noscript><p id"
_MC_TAG = '<script src="../match-clocks.js" defer></script>'


def _mc_widget() -> str:
    """The real block's HTML, the ``{=html}`` fence lines dropped."""
    demo = load_replay(_MC_ROOT / "assets" / "replays" / "demo_1d.npz")
    lines = match_clocks_block(demo).splitlines()
    assert lines[0] == "```{=html}" and lines[-1] == "```"
    return "\n".join(lines[1:-1])


_MC_WIDGET = _mc_widget()
# The root: from its start tag to the end tag before the no-JavaScript note.
_MC_ROOT_HTML = _MC_WIDGET[: _MC_WIDGET.index(f"\n{_MC_NOTE}")]


def _mc_part(pattern: str) -> str:
    """The one part of the widget's HTML that ``pattern`` matches."""
    (part,) = re.findall(pattern, _MC_WIDGET, re.S)
    return part


_MC_DATA_HTML = _mc_part(r'<script type="application/json"[^>]*>.*?</script>')
_MC_NOTE_HTML = _mc_part(r"<noscript>.*?</noscript>")
_MC_EXAMPLE = _mc_part(r'<h3 class="mc-heading[^"]*">.*?mc-invite">[^<]*</p>')
_MC_SLIDERS = _mc_part(r'<div class="mc-sliders">.*?</div>')
_MC_WORLDS = '<section id="which-worlds-survive" class="level2">'

MC_PASSING_PAGE = (
    "<!DOCTYPE html>\n<html><head><title>One Clock Is Not Enough</title></head>\n"
    '<body><main class="content" id="quarto-document-content">\n'
    "<p>The last page ended with one number per clock.</p>\n"
    '<section id="match-the-clocks" class="level2">\n'
    '<h2 class="anchored" data-anchor-id="match-the-clocks">Match the clocks</h2>\n'
    f'{_MC_INTRO}<div class="cell">\n{_MC_WIDGET}\n</div>\n</section>\n'
    f"{_MC_WORLDS}\n"
    '<h2 class="anchored" data-anchor-id="which-worlds-survive">'
    "Which worlds survive</h2>\n"
    f"{_MC_BRIDGE}{_MC_IMAGE}</section>\n</main></body></html>\n"
)


def _mc_with(old: str, new: str, page: str = MC_PASSING_PAGE) -> str:
    """The page with its one copy of ``old`` replaced by ``new``."""
    assert page.count(old) == 1, old
    return page.replace(old, new)


def _mc_moved(part: str, before: str, page: str = MC_PASSING_PAGE) -> str:
    """The page with its one copy of ``part`` cut and put before ``before``."""
    return _mc_with(before, part + before, _mc_with(part, "", page))


def _mc_site(tmp_path: Path, page: str, script: bytes | None = None) -> Path:
    """Write an output directory holding page 2 and the widget's script."""
    path = tmp_path / MC_PAGE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    if script is None:
        shutil.copyfile(_MC_SCRIPT, tmp_path / "match-clocks.js")
    else:
        (tmp_path / "match-clocks.js").write_bytes(script)
    return path


def _mc_rules(failures: list[str]) -> set[str]:
    """The rules the failures name: each message is "<page>: match-clocks <rule>: …"."""
    rules = set()
    for failure in failures:
        match = re.match(rf"{re.escape(MC_PAGE)}: match-clocks (\w+): ", failure)
        assert match is not None, failure
        rules.add(match.group(1))
    return rules


def _mc_failures(tmp_path: Path, page: str, script: bytes | None = None) -> list[str]:
    path = _mc_site(tmp_path, page, script)
    return check_site_figures._match_clocks_failures(MC_PAGE, path, tmp_path)


def test_match_clocks_passing_page(tmp_path: Path) -> None:
    assert _mc_failures(tmp_path, MC_PASSING_PAGE) == []


def test_match_clocks_prose_is_the_rendered_introduction() -> None:
    """The pinned sentences are the passing fixture's, in its typography."""
    prose = check_site_figures.MATCH_CLOCKS_PROSE
    assert len(prose) == 9
    assert prose[5] == (
        "For each clock, the interactive draws a bar: the rate your guess predicts "
        "minus that clock’s target, in units of σ."
    )
    assert prose[8] == (
        "It is the question the interactive above asked, now put to that noisy "
        "reading rather than to the noise-free target rates."
    )


def test_match_clocks_checks_only_page_2(tmp_path: Path) -> None:
    path = _mc_site(tmp_path, "<html><body></body></html>")
    assert check_site_figures._match_clocks_failures(PAGE, path, tmp_path) == []


def _mc_cases() -> list[object]:
    """(page or (page, script bytes), the rules its failures must name)."""
    example, sliders = _MC_EXAMPLE, _MC_SLIDERS
    root_start = '<div id="match-clocks" class="mc" hidden>'
    cases = {
        # 1: the section and its heading
        "section-missing": (
            _mc_with('<section id="match-the-clocks"', '<section id="match-a-clock"'),
            {"section", "root", "note", "prose"},
        ),
        "section-heading": (
            _mc_with("Match the clocks</h2>", "Match a clock</h2>"),
            {"section"},
        ),
        # 2: the root
        "root-twice": (
            _mc_with(_MC_WORLDS, f'<div id="match-clocks" hidden></div>\n{_MC_WORLDS}'),
            {"root"},
        ),
        "root-not-a-div": (
            _mc_with(
                _MC_ROOT_HTML,
                "<section" + _MC_ROOT_HTML[4:-6] + "</section>",
            ),
            {"root"},
        ),
        "root-not-hidden": (
            _mc_with(root_start, '<div id="match-clocks" class="mc">'),
            {"root"},
        ),
        "root-outside-the-section": (
            _mc_moved(_MC_ROOT_HTML, _MC_WORLDS),
            {"root"},
        ),
        # 3: the controls and the worked example
        "example-hidden-in-the-root": (
            _mc_with(example, f"<div hidden>{example}</div>"),
            {"controls"},
        ),
        "example-only-in-the-payload": (_mc_with(example, ""), {"controls"}),
        "root-in-a-hidden-div": (
            _mc_with(_MC_ROOT_HTML, f"<div hidden>{_MC_ROOT_HTML}</div>"),
            {"controls"},
        ),
        "sliders-hidden-in-the-root": (
            _mc_with(sliders, f"<div hidden>{sliders}</div>"),
            {"controls"},
        ),
        "status-missing": (
            _mc_with(' role="status"', ""),
            {"controls"},
        ),
        "a-show-me-button-missing": (
            _mc_with('aria-label="Show me step 2"', 'aria-label="Show me"'),
            {"controls"},
        ),
        "rows-heading-missing": (
            _mc_with(
                _mc_part(r'<h4 class="mc-subheading[^"]*">Predicted[^<]*</h4>'), ""
            ),
            {"controls"},
        ),
        "band-note-hidden": (
            _mc_with('<p class="mc-note">', '<p class="mc-note" hidden>'),
            {"controls"},
        ),
        "map-heading-missing": (
            _mc_with(_mc_part(r'<h4 class="mc-subheading[^"]*">Guesses[^<]*</h4>'), ""),
            {"controls"},
        ),
        # 4: the data element
        "data-id-twice": (
            _mc_with("<title>", '<meta id="match-clocks-data"><title>'),
            {"data"},
        ),
        "data-not-json-typed": (
            _mc_with('type="application/json" id', 'type="text/plain" id'),
            {"data"},
        ),
        "data-outside-the-root": (
            _mc_moved(_MC_DATA_HTML, _MC_TAG),
            {"data"},
        ),
        "data-in-a-template": (
            _mc_with(_MC_DATA_HTML, f"<template>{_MC_DATA_HTML}</template>"),
            {"data"},
        ),
        "data-in-a-noscript": (
            _mc_with(_MC_DATA_HTML, f"<noscript>{_MC_DATA_HTML}</noscript>"),
            {"data"},
        ),
        # 5: the payload
        "payload-does-not-parse": (
            _mc_with(_MC_DATA_HTML, _MC_DATA_HTML.replace('"sigma": ', '"sigma" ')),
            {"payload"},
        ),
        "payload-differs": (
            _mc_with('"sigma": 0.005', '"sigma": 0.006'),
            {"payload"},
        ),
        "payload-string-differs": (
            _mc_with('"cleared": "Dots cleared."', '"cleared": "Dots cleared!"'),
            {"payload"},
        ),
        "payload-float-spelled-as-an-integer": (
            _mc_with('"track_offset": 1.0', '"track_offset": 1'),
            set(),
        ),
        "payload-number-made-a-boolean": (
            _mc_with('"track_offset": 1.0', '"track_offset": true'),
            {"payload"},
        ),
        "payload-integer-too-long-to-convert": (
            _mc_with('"sigma": 0.005', '"sigma": 1' + "0" * 5000),
            {"payload"},
        ),
        # 6: the script
        "script-twice": (
            _mc_with("<title>", '<script src="../match-clocks.js"></script><title>'),
            {"script"},
        ),
        "script-in-a-template": (
            _mc_with(_MC_TAG, f"<template>{_MC_TAG}</template>"),
            {"script"},
        ),
        "script-in-a-noscript": (
            _mc_with(_MC_TAG, f"<noscript>{_MC_TAG}</noscript>"),
            {"script"},
        ),
        "script-json-typed": (
            _mc_with(
                _MC_TAG, _MC_TAG.replace("<script ", '<script type="application/json" ')
            ),
            {"script"},
        ),
        "script-a-module": (
            _mc_with(_MC_TAG, _MC_TAG.replace("<script ", '<script type="module" ')),
            {"script"},
        ),
        "script-type-padded-and-capitalised": (
            _mc_with(
                _MC_TAG,
                _MC_TAG.replace("<script ", '<script type=" Text/JavaScript\t" '),
            ),
            set(),
        ),
        "script-nomodule": (
            _mc_with(_MC_TAG, _MC_TAG.replace(" defer", " defer nomodule")),
            {"script"},
        ),
        "script-type-whitespace-only": (
            _mc_with(_MC_TAG, _MC_TAG.replace("<script ", '<script type=" " ')),
            {"script"},
        ),
        "script-other-src": (
            _mc_with(
                _MC_TAG, _MC_TAG.replace("../match-clocks.js", "/match-clocks.js")
            ),
            {"script"},
        ),
        "script-file-differs": (
            (MC_PASSING_PAGE, _MC_SCRIPT.read_bytes() + b"\n"),
            {"script"},
        ),
        # 7: the no-JavaScript note
        "note-in-a-hidden-div": (
            _mc_with(_MC_NOTE_HTML, f"<div hidden>{_MC_NOTE_HTML}</div>"),
            {"note"},
        ),
        "note-noscript-hidden": (
            _mc_with("<noscript><p", "<noscript hidden><p"),
            {"note"},
        ),
        "note-text-differs": (
            _mc_with(
                _MC_NOTE_HTML, _MC_NOTE_HTML.replace("further down,", "further on,")
            ),
            {"note"},
        ),
        "note-not-a-paragraph": (
            _mc_with(
                _MC_NOTE_HTML,
                _MC_NOTE_HTML.replace("<p ", "<div ").replace("</p>", "</div>"),
            ),
            {"note"},
        ),
        "note-in-the-root": (
            _mc_with(
                f"{_MC_ROOT_HTML}\n{_MC_NOTE_HTML}",
                f"{_MC_ROOT_HTML.removesuffix('</div>')}{_MC_NOTE_HTML}</div>",
            ),
            {"note"},
        ),
        "note-outside-the-section": (
            _mc_moved(_MC_NOTE_HTML, _MC_WORLDS),
            {"note"},
        ),
        "note-twice": (
            _mc_with(_MC_WORLDS, f'<p id="match-clocks-note"></p>{_MC_WORLDS}'),
            {"note"},
        ),
        # 8: the prose
        "image-before-the-bridge": (
            _mc_moved(_MC_IMAGE, _MC_BRIDGE),
            {"prose"},
        ),
        "image-outside-the-section": (
            _mc_moved(_MC_IMAGE, "</main>"),
            {"prose"},
        ),
        "bridge-missing": (
            _mc_with("now put\nto that noisy", "now put\nto the noisy"),
            {"prose"},
        ),
        "straight-apostrophe": (
            _mc_with("that clock’s", "that clock's"),
            {"prose"},
        ),
        "introduction-after-the-root": (
            _mc_moved(_MC_INTRO, "</div>\n</section>"),
            {"prose"},
        ),
        "introduction-sentences-swapped": (
            _mc_with(
                "Before reading on, try it. Here the clocks sit at x = -5, 0 and 5, "
                "each one\nunit to the side of the line the mass lies on.",
                "Here the clocks sit at x = -5, 0 and 5, each one\nunit to the side "
                "of the line the mass lies on. Before reading on, try it.",
            ),
            {"prose"},
        ),
        "introduction-sentence-hidden": (
            _mc_with(
                "Before reading on, try it.",
                "<span hidden>Before reading on, try it.</span>",
            ),
            {"prose"},
        ),
    }
    return [pytest.param(page, rules, id=name) for name, (page, rules) in cases.items()]


@pytest.mark.parametrize(("page", "rules"), _mc_cases())
def test_match_clocks_failure(
    tmp_path: Path, page: str | tuple[str, bytes], rules: set[str]
) -> None:
    """Each fixture alters one thing; its failures name exactly these rules."""
    text, script = page if isinstance(page, tuple) else (page, None)
    assert _mc_rules(_mc_failures(tmp_path, text, script)) == rules


def test_match_clocks_script_file_missing(tmp_path: Path) -> None:
    path = _mc_site(tmp_path, MC_PASSING_PAGE)
    (tmp_path / "match-clocks.js").unlink()
    failures = check_site_figures._match_clocks_failures(MC_PAGE, path, tmp_path)
    assert _mc_rules(failures) == {"script"}


def test_match_clocks_payload_that_does_not_parse_is_a_message(tmp_path: Path) -> None:
    page = _mc_with(_MC_DATA_HTML, _MC_DATA_HTML.replace('"sigma": ', '"sigma" '))
    (failure,) = _mc_failures(tmp_path, page)
    assert "does not parse" in failure


def test_match_clocks_check_is_wired(tmp_path: Path) -> None:
    path = _mc_site(tmp_path, _mc_with(_MC_ROOT_HTML, ""))
    failures = check_site_figures._page_failures(MC_PAGE, path, (), tmp_path, None)
    assert any(f.startswith(f"{MC_PAGE}: match-clocks root: ") for f in failures)
