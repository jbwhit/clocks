# Match the clocks: design

Status: approved, revision 8 (2026-12-05). Codex xhigh returned SOUND ENOUGH TO PLAN on revision 7 (6414ab7) in round 6, with two Minor findings, applied here. Revision 2
took in Codex xhigh spec round 1 (NOT YET SOUND: five Important and three
Minor findings, all accepted) and the owner's request for a worked example
before the interactive. Revision 3 took in round 2 (NOT YET SOUND: three
Important and three Minor findings, all accepted). Revision 4 took in
round 3 (NOT YET SOUND: two Important and two Minor findings, all
accepted). Codex returned SOUND ENOUGH TO PLAN on revision 4 (62d76b8) in
round 4, with three Minor findings; revision 5 applied them. Round 4 was
the fourth review round, so Gemini (agy, gemini-4-neon-xhigh) reviewed
revision 4 independently as the escalation reviewer. It returned NOT YET
SOUND with four Important and three Minor findings. Each was verified
against the code, and all were accepted. Revision 6 takes them in. The
largest is that the interactive used σ, the clock layout and the
weak-field rule before page 2 introduces any of them. Codex round 5 on
revision 6 returned NOT YET SOUND with three Important and two Minor
findings, all accepted; revision 7 takes them in. Gemini's follow-up
review of revision 6 did not run: its quota is exhausted for about 57
hours. Codex round 5 checked each Gemini finding and found them
resolved.

This is track 5 of the work that followed the 2026-11-17 audit
(`docs/audits/2026-11-17/README.md`, finding S5;
`docs/audits/2026-11-17/reviewers/story.md`, "The single interactive that
matters most"). The story-rewrite spec
(`docs/plans/2026-11-30-story-rewrite-design.md`) listed it as the next
track and wrote pages 2 and 3 so that it could slot in.

**Owner decisions (2026-12-05).**
- "Yeah let's go ahead and try it": build it.
- A clickable prototype was shown together with a list of the calls in
  this spec. The list included the placement below, before "Two worlds,
  one reading", which replaces an earlier remark that the interactive
  would sit below the static figure. The owner replied "Looks good,
  perhaps a simple example of what it means first?"
- That reply added the worked example (below).

## Intent

Page 2, "One Clock Is Not Enough", tells the reader that one clock cannot
separate a near, light mass from a far, heavy one. Being told is weaker
than finding it out. The interactive lets the reader play the model's
part. They move a candidate mass and compare each clock's predicted rate
with the rate it should match. With one clock, a whole family of guesses
fits; adding the right clock leaves only a small patch.

Page 3, "The Search", can then build on a concrete picture. The filter
makes the same predict-and-compare step for many guesses at once, and
weighs them against each noisy reading in turn.

## What the reader sees

```
 Match the clocks
 Introduction (page prose): three clocks at x = -5, 0, 5; noise σ;
 some guesses are outside the model.
 ┌──────────────────────────────────────────────────────────────┐
 │ First, an example                                            │
 │  1. A light mass right under the centre clock ...  [Show me] │
 │  2. Raise the mass until the bar is in the band ... [Show me]│
 │  3. Move the mass to x = -2; raise it again ...    [Show me] │
 │ Now try your own guesses, then put the right clock in use.   │
 ├──────────────────────────────────────────────────────────────┤
 │   clock        clock          clock                          │
 │   x=-5          x=0           x=5        (each 1 unit off    │
 │    ◷             ◷             ◷          the line)           │
 │  ─────────────────────────●──────────── the line ──────────  │
 │                       your guess (drag it)                   │
 ├──────────────────────────────────────────────────────────────┤
 │ position x  [────────●──────]  2.40                           │
 │ mass M      [──────●────────]  0.096                          │
 ├──────────────────────────────────────────────────────────────┤
 │ predicted rate − target rate, in noise standard deviations    │
 │  [ ] x=-5   |      ░░|░░    +0.07 σ  not in use               │
 │  [x] x=0    |      ░░|░░    +0.04 σ  within the noise         │
 │  [ ] x=5    |      ░░|░░    +0.55 σ  not in use               │
 ├──────────────────────────────────────────────────────────────┤
 │ (x, M) map: a dot where a guess fitted every clock in use     │
 │  M ↑   ·  ··· ·                                               │
 │    └──────────────→ x                       [Clear dots]      │
 │ Saved fits: 14, x -2.9 to 2.6, M 0.040 to 0.115.              │
 │ Still fitting the clocks in use: 14, same spans.              │
 └──────────────────────────────────────────────────────────────┘
 Status (read aloud): "Fits the clock in use, within the noise."
```

(The numbers in the sketch are illustrative; the measured ones are below.)

- **The worked example** comes first, at the top of the widget. It is
  part of the HTML the widget emits, not page prose, and is hidden with
  the rest of the widget when JavaScript is off: its text refers to bars
  and a band that only exist when the script runs. Each step has a "Show
  me" button that sets the guess and puts only the centre clock in use.
  Each button's accessible name names its step (for example "Show me step
  2"), so the three are distinct to a screen reader. Each activation also
  puts a distinct announcement in the status line that names the step and
  gives the new position, mass and centre-clock result (for example "Step
  3: x = -2.00, M = 0.0830. Fits the centre clock within the noise."). So
  pressing step 3 right after step 2, when both fit, still tells the
  reader what changed. Two rules cover repeats:
  - The announcement ends with the saved-fit count after the action.
  - The status region is emptied before each new announcement is
    written, so a message identical to the last one is still spoken.

  "Clear dots" announces that the dots were cleared. So the sequence step
  2, Clear dots, step 2 is spoken as three announcements:
  1. A light mass right under the centre clock (x = 0). The centre clock's
     bar sits right of the band: the guess predicts a faster rate than the
     target, because a lighter mass slows a clock less.
  2. The same position with the mass raised until the centre clock's bar
     sits in the band: this guess matches the target within the noise.
  3. The guess moved to x = -2 with the mass raised until the bar is back
     in the band. A heavier mass farther away also fits the centre clock's
     target within the band: two very different worlds, and both fit the
     one clock.

  The example claims only that both guesses fit within the displayed
  band. It never says their rates are equal, and never says one clock
  "cannot tell them apart". Rounded to the slider step, steps 2 and 3 sit
  at about +0.03σ and +0.004σ. Their predicted rates differ slightly, so
  enough readings could in principle separate those two guesses. The
  stronger claim, that no number of readings from one clock can separate
  two worlds, belongs to worlds with equal M/r. The page already makes it
  for the static twin in "Two worlds, one reading", and the example may
  point there.

  The interactive starts in step 1's state. The example's masses are
  computed from the archive and never printed in its text (see "Numbers
  and where they come from"). The step texts contain no numbers except
  the chosen positions x = 0 and x = -2. After the steps, a line inside
  the widget invites the reader to try guesses of their own and then to
  put the right clock in use.
- **The strip** shows the three clocks of the one-dimensional demo at
  x = -5, 0 and 5, one unit to the side of the line, and the reader's
  candidate mass on the line. Its size grows with M. The reader can drag
  it along the line.
- **Two sliders** set position x and mass M. Their ranges are the demo's
  prior box, x from -8 to 8 and M from 0.005 to 0.15, read from the
  archive. Their steps are 0.05 in x and 0.0005 in M.
- **One grid, held as integers.** The guess is a single state: two
  integer step indices, i for position and j for mass.
  - Each slider is a native range input over its integer index (x: 0 to
    320; M: 0 to 290). It shows and announces the physical value through
    a visible output and `aria-valuetext`. The script never reads a
    decimal back from the input.
  - A drag converts the pointer to the nearest i before anything is
    evaluated.
  - There is one canonical conversion from index to value, used for
    every evaluation: of the current guess, of saved dots, and of the
    test fixture:
    - x = (i + i0) / 20, where i0 = x_min × 20 = -160;
    - M = (j + j0) / 2000, where j0 = M_min × 2000 = 10.

    Both are an exact integer divided by an exact integer, so they give
    the correctly rounded decimal in JavaScript and in Python alike.
    For example, (112 - 160) / 20 = -2.4, whereas -8 + 112 × 0.05 does
    not, and that difference flips the weak-field flag at (-2.4, 0.13).
  - The payload carries i0, j0, both scales and both index ranges. A test
    checks that x_min × 20 and M_min × 2000 are integers for the archive's
    box, and fails otherwise.
  - The sliders, bars, status line and saved dots all read the one
    state, so no control ever evaluates a position the slider could not
    show.
- **One row per clock** has:
  - a checkbox that puts the clock in use;
  - a horizontal bar for that clock's predicted rate minus its target
    rate, in units of the observation noise σ, with a band marking ±1σ;
  - the value in σ and, in words, whether the clock is in use and, if
    so, whether its bar is within the noise.
    - The words decide; the number is classified unrounded and displayed
      to two decimals, rounded away from the cutoff. A miss rounds its
      size up and a fit rounds its size down. So a miss never shows as
      ±1.00σ: (-2.55, 0.0885), at +1.00116σ, shows +1.01σ and "misses".

  Bars are drawn for clocks not in use too, greyed, so the reader can see
  what turning one on would do.
- **The map** has the same axes as the static figure below it (position x
  across, mass M up). It marks the current guess and keeps the saved fits
  (see "State rules"). Saved fits that do not match the clocks now in use
  are drawn hollow. A "Clear dots" button empties the map.
- **A text summary** under the map, for every reader, gives:
  - the number of saved fits, with their span in x and in M;
  - how many of them still fit the clocks now in use, with the span of
    those survivors.

  The summary is how a reader who cannot see the map learns where the
  surviving fits lie, so it carries positions and masses, not only counts.
- **A status line** is an ARIA live region. It gives the current guess's
  state (see "State rules"). Whenever the set of clocks in use changes,
  by a checkbox or by a "Show me" button, it also gives the summary's
  survivor sentence.

The truth is never marked in the interactive. The static figure further
down the page marks it, as it does today.

## State rules

- **Guess states.** Every guess is in exactly one state, checked in this
  order:
  1. Outside the model: it puts any of the three clocks past the
     weak-field limit, whether or not that clock is in use. No bars are
     drawn and nothing is saved.
  2. No clock in use. Bars are drawn grey, the status asks the reader to
     put a clock in use, and nothing is saved.
  3. Fits: every clock in use is within the noise.
  4. Misses: at least one clock in use is outside the noise.
- **Saving a fit.** Every guess the widget evaluates in the fits state
  is saved as a dot. Evaluations happen on each slider input, each "Show
  me" button and each pointer update during a drag, at the snapped
  position.
  - A fast drag saves only the snapped positions actually evaluated. It
    does not fill in grid positions crossed between two pointer updates.
  - A dot is identified by the guess's two integer step indices (i, j),
    and stores them, not decimals. It is evaluated through the canonical
    conversion. No rounding is involved, so no tie rule is needed.
  - Each dot evaluates as the grid point it stands for. Saving a grid
    point that is already saved moves it to the most recent end of the
    list.
  - The map keeps the most recent 500 dots.
- **Changing the clocks in use** re-evaluates every saved dot against the
  new set, with the same guess-state function as the current guess. A dot
  is filled only in the fits state; it is hollow in every other state. A
  dot drawn hollow becomes filled again if a later change makes it fit.
  Changing the clocks never adds or removes dots.
- **No clock in use.** Every saved dot is hollow. The summary does not
  claim any survivors; it says that no clock is in use.
- **Summary wording in edge states** (the builder words them within these
  rules):
  - no saved fits: says there are none yet;
  - one saved fit: singular, giving its position and mass instead of a
    span;
  - no survivors: says none of the saved fits fits the clocks in use;
  - no clock in use: as above.
- **Clear dots** removes all dots. The map stays empty until the next
  saved fit.
- **Start state:** step 1 of the worked example, with only the centre
  clock in use and no dots.

Acceptance, keyboard only:
1. With only the centre clock in use, the reader saves a fit at x ≤ -1
   (step 3 of the example, x = -2, is one) and a fit at x ≥ 1 near the
   patch the right clock leaves (x = 2.40, M = 0.096 is one; both values
   lie on the slider steps).
2. The reader then puts the right clock in use.
3. At least one saved fit stays filled (the one near x = 2.4) and at least
   one goes hollow (the one at x = -2).
4. The summary's counts and spans say so.

## The model the interactive runs

The page already states the forward model, and the interactive uses
exactly that, with no other physics:

- A point mass M at position x on the line is at distance
  r = sqrt((x_c − x)² + d²) from a clock at x_c, where d is the track
  offset (1 in the demo).
- The potential at the clock is Φ = −M/r, and the clock's rate is
  sqrt(1 + 2Φ) (`clocks.physics.time_dilation_factor`).
- **The targets are the truth's noise-free rates.** Page 2 defines a
  reading as a rate plus noise, so the interactive never calls its targets
  "readings". It calls them each clock's target rate, which the hidden mass
  gives without noise.
  - The page's opening asks the reader to suppose one clock "runs slow by
    an exactly known amount", and noise-free targets make the single-clock
    family fit along a curve.
  - The static figure below uses the archive's first noisy reading, as it
    does today. The centre clock's first reading is about 1.04σ from the
    truth's rate, so the two cannot show "the same result". The page
    presents the figure as the same question asked of a noisy reading, not
    as a copy of the interactive.
- **Residuals are shown in units of σ**, the demo's observation-noise
  standard deviation (0.005 in the archive), so "within the noise" means
  |predicted − target| ≤ σ. This is a display rule for the interactive,
  not a statistical test, and the prose must not call it one.
- **Weak-field limit.** The model refuses any world that puts any of the
  three clocks past the weak-field limit, |2Φ| ≤ 0.1
  (`clocks.physics.WEAK_FIELD_LIMIT`), whether or not that clock is in use.
  This matches the static figure. It applies the limit at all three clocks
  before choosing which clocks enter the likelihood ("That rule holds in
  every panel, even the first").

### What a reader can find (measured)

Measured on 2026-12-05 on a 1601 × 1451 grid over the prior box, with the
targets and the ±1σ rule above (`numpy.linspace(-8, 8, 1601)` by
`numpy.linspace(0.005, 0.15, 1451)`, the weak-field test inclusive). Codex
reproduced the counts independently in spec rounds 1 to 3.
- The grid spacing is 0.01 in x and 0.0001 in M.
- The table rounds spans to two decimals in x and three in M. The
  centre-only mass span is 0.0324 to 0.1227 on the grid.
- No test pins these counts. A point can lie exactly on the weak-field
  boundary, such as (-1.05, 0.0725) for the centre clock (r = 1.45,
  |2Φ| = 0.1), and changing the
  order of floating-point operations can move it in or out.

| Clocks in use | x span of guesses that fit | M span | Grid points |
|---|---|---|---|
| centre | -3.12 to 3.12 | 0.032 to 0.123 | 104,892 |
| centre and right | 2.13 to 2.87 | 0.087 to 0.113 | 9,743 |
| all three | 2.13 to 2.87 | 0.087 to 0.113 | 9,743 |
| left only | -8 to 8 | 0.008 to 0.15 | 327,146 |

With the centre clock alone, guesses fit on both sides of it and across a
broad range of masses, about 62% of the prior's mass interval. (That
figure is for this spec only. Page 2's prose states no percentage other
than its contour levels, because
`test_pages_2_and_3_name_the_contour_levels_in_order` reads every
percentage on the page as a contour level.) Adding the
right clock leaves one small patch around the truth (x = 2.5, M = 0.10).
At this noise level the left clock then removes no grid point.

Any prose sentence that states such a result must either be generated from
the archive or be fixed text pinned by a test that checks it against the
archive. This is the data rule from the story rewrite.

## Numbers and where they come from

A Python function in a new module, `src/clocks/_match_clocks.py`, builds
the widget's payload from the replay archive and `clocks.physics`. The
payload holds:
- the clock positions and track offset;
- the target rates, from `clock_rates` at `true_params`;
- σ, the prior box and the weak-field limit;
- the three worked-example guesses, each a position and mass.

The worked-example masses are:
- for steps 2 and 3, the mass that gives the centre clock its target rate
  at that position, rounded to the slider step;
- for step 1, half of step 2's mass, rounded to the slider step. In this
  archive that is 0.0185, about 3.8σ right of zero; a test requires more
  than 2σ.

Tests check that every example guess is inside the box and the model, and
that steps 2 and 3 fit while step 1 misses on the correct side.

The page's JSON block carries this payload. The script holds no physical
constants.

The same module holds the widget's fixed text, as constants pinned by its
own tests. That text is the worked example's steps, the invitation, the
labels, and the templates for the status and summary. It is fixed text,
not generated from results, so the data rule above does not touch it.

## Where it goes

- **Page 2.** A new section titled "Match the clocks" goes after the
  opening paragraph (which ends "Near and light, or far and heavy?") and
  before "Two worlds, one reading".
  - The opening paragraph and its landing question stay first, as
    `scripts/check_site_story.py` requires.
  - The section opens with page prose that introduces what the widget
    uses before the reader meets it, without revealing the truth:
    - the setup: three clocks at x = -5, 0 and 5, each one unit to the
      side of the line the candidate mass moves on;
    - the noise: each reading is the clock's rate plus random noise
      whose standard deviation is σ, linked to the glossary's
      `term-sigma-obs` entry. A single reading can land more than σ from
      the rate; σ is a typical size, not a bound;
    - what the widget compares: each clock's predicted rate against its
      noise-free target rate, the one the hidden mass gives. σ only sets
      the scale of the bars, and the band of ±1σ marks what counts as
      close;
    - the model's limit: some guesses are outside the model, because they
      would put a clock past the weak-field limit, linked to the
      glossary's `term-weak-field` entry. The widget refuses them even
      when that clock is not in use.

    These sentences are page prose, so the existing page-2 checks read
    them. They state positions and rules, not run-dependent results.
  - Then comes the widget, with the worked example, the interactive and
    the invitation inside it.
  - "Two worlds, one reading" stays as it is, including its pinned
    geometry sentence (`test_page_2_fixed_geometry_is_the_archives`),
    which now repeats the setup and goes on to place the truth and its
    twin.
  - "Which worlds survive" gains one sentence before its figure. The
    sentence says the figure asks the interactive's question of the
    first noisy reading, rather than of the noise-free target rates.
- **Readers without JavaScript** see the introduction, then a short
  note. The note says the interactive needs JavaScript, and that the
  figure under "Which worlds survive" asks the same question of a noisy
  reading.
  - The whole widget is hidden in the emitted HTML: the worked example,
    its buttons, the invitation, the strip, sliders, checkboxes, map,
    summary and status. The script reveals it once it has initialised.
    A reader without JavaScript therefore never sees a control that does
    nothing, or text about bars that are not there.
  - The note sits outside the hidden widget, in a `<noscript>` element.
  - Nothing else on the page depends on the interactive.
- **Page 3, "The Search".** One sentence after its opening question
  connects back. The filter makes the same predict-and-compare step for
  many guesses at once, and weighs them against each noisy reading in
  turn. It says "many guesses" and gives no number. Page 3's opening
  paragraph comes before the cell that loads the archive, so a number
  there could not come from an inline expression.

## Approaches

1. **Hand-written JavaScript and SVG, with the numbers written into the
   page at build time (chosen).**
   - A Python cell on page 2 reads the archive and prints the widget,
     with `#| output: asis` and `#| echo: false`:
     - `echo: false` because the site folds code by default
       (`code-fold: true`), and a fold would put a "Code" toggle in the
       section that shows even without JavaScript;
     - the cell prints the widget's HTML and JSON block inside a
       ```` ```{=html} ```` fence. `output: asis` hands stdout to Pandoc as
       Markdown, so the fence keeps indented HTML from being read as a
       code block.

     The fence exists only in the cell's output, never in the page
     source, so the source guard on `{=html}` fences is untouched.
   - A small script file shipped with the site, `site/match-clocks.js`,
     draws the SVG and handles input. No library or bundler is needed.
     It is a classic script, not an ES module, so it also runs from a
     `file://` page and under Node 22 without a `package.json`.
     - Its pure functions live in one object, exported for Node through a
       `typeof module !== "undefined"` guard.
     - Light and dark themes come from CSS.
   - The pure functions are separable and can be tested with Node against
     values Python computes: rate, residual, the guess-state function and
     the weak-field check.
   - Cost: we write the slider-and-SVG plumbing ourselves, a few hundred
     lines.
2. **Quarto's Observable JS cells with Observable Inputs and Plot.** These
   are native to Quarto and need less code. But:
   - the Observable libraries load from a third-party CDN when the page
     is viewed;
   - the cells are harder to unit-test outside a browser;
   - matching the site's figure style and dark theme in Plot is extra
     work.

   Rejected for the third-party runtime dependency and the testing gap.
3. **Python widgets (ipywidgets).** Widget state can be embedded in static
   HTML, but the forward model would live in Python callbacks, which need
   a live kernel that a static site does not have. Precomputed frames
   cannot follow a free drag. Rejected.

## Constraints

- **Dependencies.** The widget makes no data requests and has no
  third-party runtime dependency. The browser loads only the same-origin
  script. It is plain ES2020 JavaScript with no build step.
- **One source of numbers.** Python is the only source: the payload
  comes from the archive and `clocks.physics`, the same sources as the
  static figure.
- **Agreement with Python.** For every valid point a test samples, the
  script's rates agree with `clocks.physics` to within 1e-12. Its guess
  states and weak-field flags agree exactly, including at points just
  inside and just outside the weak-field boundary.
  - The script computes distance as `Math.sqrt(dx * dx + d * d)`, the
    same operations as `clocks.physics`.
  - It does not use `Math.hypot`, which rounds differently. At the
    reachable slider point (-2.4, 0.13), `Math.hypot(-2.4, 1)` returns
    2.5999999999999996 while Python returns 2.6, and that difference
    flips the weak-field flag.
  - The fixture includes that point, reached from its integer indices
    (i = 112, j = 250) through the canonical conversion, as the widget
    reaches it.
- **Themes.** Light and dark both work, follow Quarto's own theme switch,
  and use the site's figure palette (`src/clocks/_style.py`).
  - The widget's styles go in the existing `site/styles.css`. No new
    stylesheet is added, because `SITE_STYLESHEETS` in
    `check_site_figures.py` and the `_quarto.yml` text pin both fix the
    list.
  - Colours are CSS custom properties set for each theme from Quarto's
    `body.quarto-light` and `body.quarto-dark` classes.
  - A test pins those values to `_style.py`'s light and dark palettes.
    The site's SCSS themes do not carry those exact values.
- **Phone width** (the site's phone layout, PR #21):
  - no horizontal scroll at 360 CSS px;
  - the drag target is at least 44 CSS px after the SVG scales;
  - touch dragging moves the mass sideways while vertical swipes still
    scroll the page.
- **Keyboard and screen reader.**
  - The sliders, checkboxes and buttons are native inputs with labels.
  - The status line is a live region.
  - Fit state and the saved-fit summary are given in words, never by
    colour alone.
- **Wording.** The site-wide rulings from the story rewrite apply: no
  "exact" for grid computations, contours "about", relative plausibility,
  potential differences. Targets are never called readings.
- **Existing checks keep passing, extended rather than loosened.** They
  are the rendered-site checks (`scripts/check_site_figures.py`,
  `scripts/check_site_story.py`, `scripts/check_site_links.py`) and the
  page-source tests (`tests/test_site_figure_style.py`). Known contact
  points, from spec round 1:
  - The source guard treats every extra `{=html}` fence or literal
    `<figure` in a QMD as unpinned video markup. The cell-emitted HTML
    avoids both in the source, and must not emit a `<figure>`.
  - Page 2's pinned cell inventory gains the new cell.
  - `match-clocks.js` is registered as a project resource in
    `site/_quarto.yml`.
    `test_quarto_config_text_names_the_script_the_media_and_the_css` in
    `tests/test_generated_assets.py` pins that list to the two media
    globs, so it is extended to name the script. A rendered check
    confirms that the story page's relative script path resolves to the
    file in the output.
  - Page 2's rendered prose checks in `check_site_figures.py` read the
    page's paragraphs and already skip hidden subtrees. The widget is
    emitted hidden, so its text never reaches them; the module's own
    tests pin that text.
  - The new fixed page prose is the introduction and the "Which worlds
    survive" sentence. It contains no inline Python expressions, so it
    does not go in `EXPECTED_PROSE`, whose test wants one pattern per
    inline expression. It is checked in two places instead:
    - the new rendered section check in `check_site_figures.py` pins its
      sentences;
    - `test_page_2_fixed_geometry_is_the_archives` is extended to check
      the introduction's statement of the clock layout against the
      archive, as it already does for the sentence in "Two worlds, one
      reading".
  - The `<noscript>` note: `check_site_figures.py` treats `<noscript>`
    content as hidden when it parses figures. The rendered check for the
    note reads it directly.
  - A rendered check finds the widget's JSON block by its id, since
    Quarto's search emits a JSON script of its own.
  - The figure checker counts `light-content` and `dark-content`
    wrappers. The widget is themed by CSS and adds neither.
- **Render time.** The render-time budget is unchanged in practice: the
  new cell only reads the archive.

## Testing

- **Payload tests (Python):**
  - the payload equals the archive's clock positions, offset, σ and prior
    box;
  - its target rates equal `clocks.physics.clock_rates` for the truth;
  - the worked-example guesses meet the conditions in "Numbers and where
    they come from".
- **Cutoff tests (Node and Python):**
  - The classification and display functions get synthetic residuals at
    exactly ±1σ and one floating-point step to either side of each. On
    the archive's slider grid no residual lands exactly on ±1σ: Codex
    scanned all 53,357 valid points. Without these tests, changing `≤` to
    `<` would pass.
  - The reachable miss (-2.55, 0.0885), at +1.00116σ, is pinned to
    display +1.01σ with "misses".
- **Physics and state agreement (Node):**
  - A pytest test runs the script's pure functions under `node` against a
    fixture that Python generates. It compares rates on valid points, and
    guess states and weak-field flags on points on both sides of the
    boundary and with each set of clocks in use, including none.
  - Locally the test is skipped, with a reason, when `node` is absent.
    The README says so next to the local pytest command.
  - CI sets an environment variable that turns that skip into a failure.
    `ci.yml` installs Node 22 with a pinned `actions/setup-node`, setting
    `node-version: "22"`, before pytest.
  - The render workflows need no Node; their checks are in Python.
- **Rendered check** (in `scripts/check_site_figures.py`): the rendered
  page 2 contains:
  - the section, its introduction, the widget (hidden until the script
    runs) with its worked example, and the no-JavaScript note;
  - exactly one widget JSON block, found by id, that parses and equals
    the payload;
  - a script tag whose path resolves to the shipped file in the output.
- **In a browser (manual, recorded in the PR):** a headless browser run
  during implementation, with screenshots in light and dark at desktop
  and 360 px width, covering:
  - the worked-example buttons;
  - a keyboard-only pass of the acceptance check in "State rules";
  - a touch drag and a vertical scroll in touch emulation;
  - the size of the drag target;
  - the page with JavaScript disabled: the text and the note show, and no
    control does.

  The same run records the browser's accessibility tree for the widget:
  - the accessible names of the three "Show me" controls, the sliders and
    the checkboxes;
  - the text the status region and the summary hold after the
    acceptance check.
- **Screen reader (manual, recorded in the PR separately):** a VoiceOver
  pass in a headed macOS browser on the rendered page. It listens for the
  spoken names of the three "Show me" controls, activates step 2 and then
  step 3 and records both announcements, runs step 2, Clear dots, step 2
  and records all three announcements, runs the acceptance check
  in "State rules", and records what the status and the summary announce
  about where the surviving fits lie. The implementer cannot drive
  VoiceOver unattended, so this pass is asked of the owner before merging.
  The PR records either its result or that it was not done.

An automated browser test, run on every change, is out of scope.

## Non-goals

- A two-dimensional version, or interactives on other pages.
- A noise toggle, or noisy targets.
- Changing the static figure, the demo, or the replay archive.
- The landing-page visual (V6), still held.
- Automated browser tests.

## Left to the builder

- Exact layout, sizes and colours within the site palette.
- How the drag maps to x when the pointer leaves the strip.
- The precise wording of the introduction, the worked example, the status
  line and the no-JavaScript note, within the rules above.
