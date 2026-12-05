# Match the clocks: design

Status: draft, revision 1 (2026-12-05), for Codex xhigh review.

This is track 5 of the work that followed the 2026-11-17 audit
(`docs/audits/2026-11-17/README.md`, finding S5;
`docs/audits/2026-11-17/reviewers/story.md`, "The single interactive that
matters most"). The owner approved building it on 2026-12-05 ("Yeah let's
go ahead and try it"), after being told the plan was to keep page 2's
static figure and put the interactive directly below it. The story-rewrite
spec (`docs/plans/2026-11-30-story-rewrite-design.md`) listed it as the next
track and wrote pages 2 and 3 so that it could slot in.

## Intent

Page 2, "One Clock Is Not Enough", tells the reader that one clock cannot
separate a near, light mass from a far, heavy one. Being told is weaker
than finding it out. The interactive lets the reader play the model's
part: move a candidate mass, watch each clock's predicted rate against the
reading it should match, and discover by hand that with one clock a whole
family of guesses fits, and with more clocks only a small patch does.

Page 3, "The Search", then has a concrete picture to build on: the filter
does what the reader just did, with a thousand guesses at once.

## What the reader sees

```
 Match the clocks
 ┌──────────────────────────────────────────────────────────────┐
 │   clock        clock          clock                          │
 │   x=-5          x=0           x=5        (each 1 unit above   │
 │    ◷             ◷             ◷          the line)           │
 │  ─────────────────────────●──────────── the line ──────────  │
 │                       your guess (drag it)                   │
 ├──────────────────────────────────────────────────────────────┤
 │ position x  [────────●──────]  2.40                           │
 │ mass M      [──────●────────]  0.096                          │
 ├──────────────────────────────────────────────────────────────┤
 │ predicted − reading, in noise standard deviations             │
 │  [ ] x=-5   |      ░░|░░            not used                  │
 │  [x] x=0    |      ░░|█░    +0.4    within the noise          │
 │  [ ] x=5    |      ░░|░░            not used                  │
 ├──────────────────────────────────────────────────────────────┤
 │ (x, M) map: dots where your guesses fitted every clock in use │
 │  M ↑   ·  ··· ·                                               │
 │    └──────────────→ x                       [clear dots]      │
 └──────────────────────────────────────────────────────────────┘
 Status (read aloud): "Fits the clock in use, within the noise."
```

- **The strip** shows the three clocks of the one-dimensional demo at
  x = -5, 0 and 5, one unit to the side of the line, and the reader's
  candidate mass on the line. Its size grows with M. The reader can drag
  it along the line.
- **Two sliders** set position x and mass M. Their ranges are the demo's
  prior box, x from -8 to 8 and M from 0.005 to 0.15, read from the replay
  archive, not typed into the page.
- **One row per clock** has a checkbox that puts the clock in use, and a
  horizontal bar for that clock's predicted rate minus its reading, in units
  of the observation noise σ. A band marks ±1σ. Each row also says in words
  whether the clock is in use and, if so, whether its bar is within the
  noise. The centre clock starts in use; the other two start out of use.
- **The map** has the same axes as the static figure below it (position x
  across, mass M up). It marks the current guess, and leaves a dot wherever
  a guess fitted every clock in use. When the set of clocks in use changes,
  dots that no longer fit are drawn hollow, so the reader sees the family
  shrink. A button clears the dots.
- **A status line** (an ARIA live region) says one of: fits every clock in
  use within the noise; misses at least one clock in use; or this world is
  outside the model (see "Weak-field limit").

The truth is never marked in the interactive. The static figure further
down the page marks it, as it does today.

## The model the interactive runs

The page already states the forward model, and the interactive uses
exactly that, with no other physics:

- A point mass M at position x on the line is at distance
  r = sqrt((x_c − x)² + d²) from a clock at x_c, where d is the track
  offset (1 in the demo).
- The potential at the clock is Φ = −M/r, and the clock's rate is
  sqrt(1 + 2Φ) (`clocks.physics.time_dilation_factor`).
- **The readings are the truth's noise-free rates**, not the archive's
  first noisy reading. The page's opening asks the reader to suppose one
  clock "runs slow by an exactly known amount", and noise-free targets make
  the single-clock family fit exactly along a curve, which is the point.
  The static figure below uses the first noisy reading, as it does today;
  the page's prose already distinguishes the two.
- **Residuals are shown in units of σ**, the demo's observation-noise
  standard deviation (0.005 in the archive), so "within the noise" means
  |predicted − reading| ≤ σ. This is a display rule for the interactive,
  not a statistical test, and the prose must not call it one.
- **Weak-field limit.** The model refuses any world that puts any of the
  three clocks past the weak-field limit, |2Φ| ≤ 0.1
  (`clocks.physics.WEAK_FIELD_LIMIT`), whether or not that clock is in use.
  This matches the static figure's rule ("That rule holds in every panel,
  even the first"). Such a guess shows the "outside the model" status, no
  bars, and leaves no dot.

### What a reader can find (measured)

Measured on 2026-12-05 on a 1601 × 1451 grid over the prior box, with the
targets and the ±1σ rule above (believed accurate to the grid spacing,
0.01 in x and 0.0001 in M):

| Clocks in use | Guesses that fit span x | and M |
|---|---|---|
| centre | -3.12 to 3.12 | 0.032 to 0.123 |
| centre and right | 2.13 to 2.87 | 0.087 to 0.113 |
| all three | 2.13 to 2.87 | 0.087 to 0.113 |
| left only | -8 to 8 | 0.008 to 0.15 |

So with the centre clock alone the reader can fit guesses on both sides of
it and across nearly the whole mass range; adding the right clock leaves
one small patch around the truth (x = 2.5, M = 0.10); the left clock then
adds little at this noise level. The page's prose must say this in words
that stay true if the archive changes, or else be generated from the
archive the way the page's other run-dependent sentences are. No fixed
sentence may assert a measured number (the rule from PR #31).

## Where it goes

- On page 2, in a new section titled "Match the clocks", after the
  opening paragraph (which ends "Near and light, or far and heavy?") and
  before "Two worlds, one reading". The opening paragraph, and its landing
  question, stay first, as the site's checks require.
- Two or three sentences introduce it: what to move, what the bars mean,
  and a suggestion to try with the centre clock alone first and then add
  the right clock.
- Readers without JavaScript see a short note that the interactive needs
  JavaScript and that the figure under "Which worlds survive" shows the
  same result. Nothing else on the page depends on the interactive.
- Page 3, "The Search": one sentence, after its opening question, connects
  back: the filter does what the reader did on page 2, with a thousand
  guesses at once. (The one-dimensional demo runs 1,000 particles; the
  sentence should take that number from the archive, `n_particles`, or say
  "many" instead.)

## Approaches

1. **Hand-written JavaScript and SVG, with the numbers written into the
   page at build time (chosen).** A Python cell reads the replay archive
   and writes the clock positions, offset, target rates, σ, prior box and
   weak-field limit into the page as a JSON block. A small script file
   shipped with the site (`site/match-clocks.js`) draws the SVG and handles
   input. No library, no network fetch at view time, and full control of
   light and dark themes through CSS. The pure functions (rate, residual,
   fit, weak-field check) are separable and can be tested with Node against
   values Python computes. Cost: we write the slider-and-SVG plumbing
   ourselves, a few hundred lines.
2. **Quarto's Observable JS cells with Observable Inputs and Plot.** Native
   to Quarto and less code. But the Observable libraries load from a CDN
   when the page is viewed, the cells are harder to unit-test outside a
   browser, and matching the site's figure style and dark theme in Plot is
   extra work. Rejected for the view-time network dependency and the
   testing gap.
3. **Python widgets (ipywidgets) or precomputed frames.** Widgets need a
   live kernel, which a static site does not have; precomputed frames
   cannot respond to a free drag. Rejected.

## Constraints

- No view-time network requests and no new runtime dependency. The script
  is plain modern JavaScript (ES2020), no build step, no bundler.
- Python stays the single source of numbers: the page's JSON block comes
  from the replay archive and `clocks.physics`, the same sources as the
  static figure. The script holds no physical constants.
- The interactive's JavaScript must agree with `clocks.physics` on rates to
  within 1e-12 for every point a test samples, including points near the
  weak-field boundary on both sides.
- Light and dark themes both work, following Quarto's own theme switch,
  with the site's palette.
- It works at phone width (the site's phone layout, PR #21): no
  horizontal scroll at 360 px, and the drag target is at least 44 px.
- Keyboard and screen reader: the sliders and checkboxes are native
  inputs with labels; the status line is a live region; fit state is said
  in words, never shown by colour alone.
- Site-wide wording rulings from the story rewrite apply: no "exact" for
  grid computations, contours "about", relative plausibility, potential
  differences. The interactive's own text follows them.
- The existing rendered-site checks (`scripts/check_site_figures.py`,
  `scripts/check_site_story.py`, `scripts/check_site_links.py`) and the
  page-prose tests (`tests/test_site_figure_style.py`) keep passing, with
  their expectations extended for the new section rather than loosened.
- The render-time budget is unchanged in practice: the new cell only reads
  the archive.

## Testing

- **Payload test (Python):** the JSON block the cell emits equals the
  archive's clock positions, offset, σ and prior box, and its target rates
  equal `clocks.physics.clock_rates` for the truth.
- **Physics agreement (Node):** a test, run by pytest through `node`, feeds
  the script's pure functions a fixture of points that Python generates and
  compares rates, residuals, fit flags and weak-field flags. CI installs
  Node with a pinned `actions/setup-node`.
- **Rendered check:** the rendered page contains the section, exactly one
  JSON block that parses and matches the archive, a script tag pointing at
  the shipped file, the no-JavaScript note, and the file itself in the
  output.
- **In a browser:** a one-time manual check in a headless browser during
  implementation (screenshots in light and dark, desktop and phone width,
  a drag and a keyboard change), recorded in the PR. An automated browser
  test is out of scope.

## Non-goals

- A two-dimensional version, or interactives on other pages.
- A noise toggle, or noisy targets.
- Changing the static figure, the demo, or the replay archive.
- The landing-page visual (V6), still held.
- Automated browser tests.

## Left to the builder

- Exact layout, sizes and colours within the site palette.
- How the drag maps to x when the pointer leaves the strip.
- How many dots the map keeps (a cap is fine).
- The precise wording of the introduction, the status line and the
  no-JavaScript note, within the rules above.
