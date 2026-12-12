# A third world that fits as well: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revision 1 (2026-12-12), written from spec revision 3, which Codex approved ("SOUND ENOUGH TO PLAN"). That review's four Minor findings are folded in:

- the residual case now raises `masses[1]`, the middle mass, by 1.8e-12 (Task 1);
- all six points must lie inside the right panel's axis limits (Task 3);
- the negative alt-count fixture uses two and four strings (Task 5);
- the match sentence gives the solved bound and the rounded values' bound separately (Task 2).

This revision awaits the Codex plan review.

**Goal:** Add a section to page 7, "How Many Masses?", showing that a three-mass world reproduces the two-mass truth's noise-free rates at the demo's five clocks, and that a sixth clock at x = -2.25 tells the two apart.

**Architecture:**
- A new private module, `src/clocks/_impersonator.py`, solves the demo's five equations by Newton's method. The lightest mass is fixed and the start is fixed.
- The module refuses any world that fails the spec's checks, and returns one `Impersonator` object. That object feeds the figure and every computed sentence.
- Page 7 gains a section built from that object.
- The rendered-site checks gain the new figure, its alt text and the computed sentences. A new section-scoped check pins those sentences before and after the new figure.

**Tech Stack:** Python 3.12+ with numpy and matplotlib (uv only), pytest, Quarto 1.11.9.

**Spec:** `docs/plans/2026-12-12-impersonator-design.md`, revision 3. Read it in full before any task. It binds: where this plan and the spec differ, the spec wins.

## Global Constraints

- Every number in the new section comes from code run at build time, through a sentence function that reads the one `Impersonator` object the figure draws. The new section's fixed copy, the caption and the alt text hold no digit. Count words naming the models and clocks (two, three, four masses; five, six clocks) are words, and Task 5's copy test binds them to the setup.
- The page's existing literals and sentences on page 7 are untouched (`tests/test_site_figure_style.py`, the `PROSE_NUMBERS` rows for page 7, `CLOSING_SENTENCE`).
- Banned claims:
  - The page never calls the three-mass world an exact split.
  - It never says the filter was run with six clocks, or that it would settle two masses against three.
  - It never says that six clocks rule out every three-mass world.
  - It never presents this world as the reason the runs tie or lean.
- The phrase "exact posterior" stays read exactly once on page 7 (`test_page_7_new_prose_makes_no_exact_claim`), and `FORBIDDEN_PHRASES` stays unread.
- Measured values, from spec revision 3 and re-measured for this plan:
  - truth: masses 0.045 at x = -2 and 0.030 at x = 3;
  - clocks at -6, -3, 0, 3 and 6, track offset 1;
  - σ = 0.005, 80 observations;
  - prior box x ∈ [-8, 8], M ∈ [0.005, 0.15];
  - the solved world: masses 0.01000000, 0.03452028 and 0.03007771 at x = -2.67444159, -1.81902173 and 3.01136096;
  - total mass 0.07459799;
  - separation at -2.25: +5.167714 standard errors;
  - at -3.5: -0.743540;
  - with the first true mass at 0.043: +5.280869;
  - the eight-decimal rounded world misses by 7.05e-6 SE, the four-decimal one by 0.0339 SE.
- The standard error is σ/√n_observations: 5.59e-4 for the demo.
- "Gap" means the three-mass world's noise-free rate minus the truth's, divided by the standard error. It is signed, never `abs`.
- Computed sentences use a typographic apostrophe (’) and an ASCII hyphen-minus for negative numbers, like the existing sentence functions.
- `_impersonator.py` takes no literal colour. Colours come from the `Palette` passed in (`colors.ink`, `truth`, `belief_alt`, `threshold`, `grid`, `muted`). The only string allowed as a colour is `"none"`, for a hollow marker.
- No local absolute paths, names or emails go in any committed file. The repository is public.
- Use `uv` only: `uv run pytest`, `uv run ruff …`, `uv run --frozen python scripts/…`. Never run bare `python` or `pip`.
- Commits:
  - Each commit message uses a quoted heredoc (`git commit -F - <<'MSG'`) and ends with a `Co-Authored-By:` trailer naming the model that wrote the commit.
  - Begin every git step with an explicit `cd` into the worktree. Never use `git stash`.
- The gate runs before each commit, in its own tool call: `uv run ruff format --check .`, then `uv run ruff check .`, then `uv run pytest`. Read the output before committing.
- Long runs: run `uv run pytest` in the foreground with `timeout: 600000`. If it needs longer, wait in a bounded foreground loop, `until ! pgrep -f '[p]ytest -q' >/dev/null; do sleep 10; done; tail -20 <log>`, and call again. Never end your turn on a background job. The bracket in the pattern is load-bearing: the harness runs each Bash call as `zsh -c "<command>"`, so an unbracketed `pgrep -f 'pytest -q'` matches the loop's own shell and never exits.

## Review Focus

These are the five input classes the spec implies but its tests do not name, most likely first. Each one's test is added to the task named.

1. **A sixth clock placed on one of the five.**
   - Expected: refused. A gap of exactly zero would print "by 0.0 standard errors".
   - Test: `test_a_sixth_clock_on_a_clock_is_refused` (Task 1).
2. **A start that diverges until numpy overflows.**
   - Expected: `solve` raises its one `ValueError`, and no `RuntimeWarning` reaches the build log.
   - Test: `test_a_start_that_does_not_converge_is_refused`, run under `warnings.simplefilter("error")` (Task 1).
3. **A sixth clock where the worlds barely differ** (x = -3.5, |gap| < 1).
   - Expected: the right panel still shows the whole ±1 band and the point, and the sentence says "slower" and "0.7".
   - Tests: `test_every_point_and_the_band_lie_inside_the_axis_limits[slower]` (Task 3) and `test_a_sixth_clock_where_the_world_ticks_slower` (Task 2).
4. **A five-clock gap that is exactly a power of ten.**
   - Expected: the bound is still strictly above it, so 1e-9 gives "less than 10⁻⁸".
   - Test: the `exact_power` case of `test_the_bound_follows_the_five_clock_gaps` (Task 2).
5. **Two builds of the page.**
   - Expected: the same world bit for bit, because the solver is deterministic and the page caches nothing.
   - Test: `test_impersonate_is_deterministic` (Task 1).

---

## File map

| File | Responsibility | Task |
|---|---|---|
| `src/clocks/_impersonator.py` (new) | setup, solve, checks, gaps (1); sentences (2); figure (3) | 1-3 |
| `tests/test_impersonator.py` (new) | unit tests for all of the above | 1-3 |
| `tests/test_site_figure_style.py` | drawing-module and private-builder registration (3); page-7 pins (5) | 3, 5 |
| `scripts/check_site_figures.py`, `tests/test_check_site_figures.py`, `tests/_rendered_claims.py` | section-scoped prose check (4); page-7 manifests and fixtures (5) | 4, 5 |
| `site/story/how-many-masses.qmd`, `tests/_page_7_sentences.py`, `scripts/check_site_links.py`, `tests/test_generated_assets.py` | the section, its fixtures, its link, the plot inventory | 5 |
| `site/reproduce/reproducibility.qmd`, `tests/test_generated_assets.py` | provenance of the new figure | 6 |

---

### Task 1: Solve the five equations and refuse a bad world

**Files:**
- Create: `src/clocks/_impersonator.py`
- Create: `tests/test_impersonator.py`

**Interfaces:**
- Consumes:
  - `clocks._demos.demo_model_comparison.scenario() -> Scenario`, with fields `clock_array`, `true_params`, `prior_ranges`, `noise_std` and `n_observations`;
  - `clocks.physics.clock_rates(MassConfig, ClockArray)` and `PhysicsDomainError`;
  - `clocks.types.MassConfig(positions (k, 1), masses (k,))` and `ClockArray(positions (n, 1), track_offset)`.
- Produces, all in `clocks._impersonator`:
  - Constants:
    - `LIGHT_MASS = 0.01`;
    - `SIXTH_CLOCK = -2.25`;
    - `GUESS = (-2.7, -1.8, 3.0, 0.035, 0.03)`, the start for x₀, x₁, x₂, M₁ and M₂, with M₀ fixed at the light mass;
    - `MAX_NEWTON_STEPS = 50`;
    - `RESIDUAL_TOLERANCE = 1e-12`.
  - `@dataclass(frozen=True, eq=False) class Setup` (eq=False because it holds arrays), with these fields:
    - `truth: MassConfig`;
    - `clock_array: ClockArray`, the five clocks;
    - `sixth: float`;
    - `light_mass: float`;
    - `prior_ranges: tuple[tuple[float, float], tuple[float, float]]`;
    - `noise_std: float`;
    - `n_observations: int`.

    It also has the property `standard_error -> float`, equal to `noise_std / sqrt(n_observations)`, and the method `six_clocks() -> ClockArray`: the five clocks, then the sixth, at the same track offset.
  - `@dataclass(frozen=True, eq=False) class Impersonator`, with fields `setup: Setup`, `world: MassConfig` (the three masses in solve order) and `gaps: NDArray[np.float64]`, of shape (6,): the five clocks in order, then the sixth.
  - `demo_setup() -> Setup`: the demo's scenario, with `SIXTH_CLOCK` and `LIGHT_MASS`.
  - `solve(setup: Setup, guess: Sequence[float] = GUESS) -> MassConfig`. It raises `ValueError` with a message containing "did not converge" when Newton's method fails. It also raises `ValueError` unless there are exactly five clocks.
  - `check_world(setup: Setup, world: MassConfig) -> None`. It raises `ValueError` at the first failing guard, in this order, each message containing the quoted words:
    1. positions not strictly increasing: "not ordered";
    2. any position or mass outside `prior_ranges` (inclusive): "outside the prior box";
    3. the sixth clock equal to one of the five: "coincides with a clock";
    4. `clock_rates(truth, six_clocks())` raising `PhysicsDomainError`: "the truth leaves the weak field";
    5. the same for the world: "the three-mass world leaves the weak field";
    6. max |rate(world) − rate(truth)| at the five clocks ≥ `RESIDUAL_TOLERANCE`: "rate residual";
    7. the rank of the 5×6 Jacobian of the five clocks' potentials with respect to (x₀, x₁, x₂, M₀, M₁, M₂) ≠ 5: "Jacobian has rank". Use `np.linalg.matrix_rank` with its default tolerance.
  - `rate_gaps(setup: Setup, world: MassConfig) -> NDArray[np.float64]`: (`clock_rates(world, six)` − `clock_rates(truth, six)`) / `standard_error`.
  - `impersonate(setup: Setup) -> Impersonator`: `solve`, then `check_world`, then `rate_gaps`.

- [ ] **Step 1: Write the failing tests** in `tests/test_impersonator.py`. Below, `setup = demo_setup()`, `shipped = impersonate(setup)`, `five = setup.clock_array`, and `replace` is `dataclasses.replace`.

```python
def test_demo_setup_is_the_demos_scenario():
    # clocks [-6, -3, 0, 3, 6] at offset 1.0; truth x (-2, 3), M (0.045, 0.030);
    # prior ((-8, 8), (0.005, 0.15)); noise 0.005; 80 observations;
    # sixth -2.25; light mass 0.01

def test_the_solution_is_the_measured_world():
    np.testing.assert_allclose(shipped.world.positions[:, 0],
        [-2.67444159, -1.81902173, 3.01136096], rtol=0, atol=1e-8)
    np.testing.assert_allclose(shipped.world.masses,
        [0.01, 0.03452028, 0.03007771], rtol=0, atol=1e-8)

def test_the_solution_matches_the_truth_at_the_five_clocks():
    # independent of the module's own residual: kills returning rounded parameters
    np.testing.assert_allclose(clock_rates(shipped.world, five),
        clock_rates(setup.truth, five), rtol=0, atol=1e-12)

@pytest.mark.parametrize(("sixth", "expected"), [(-2.25, 5.167714), (-3.5, -0.743540)])
def test_gaps_are_the_world_minus_the_truth(sixth, expected):
    imp = impersonate(replace(setup, sixth=sixth))
    six = imp.setup.six_clocks()
    recomputed = (clock_rates(imp.world, six) - clock_rates(setup.truth, six)) / (
        0.005 / np.sqrt(80))
    np.testing.assert_allclose(imp.gaps, recomputed, rtol=0, atol=1e-9)
    assert imp.gaps[5] == pytest.approx(expected, abs=1e-6)
    assert np.abs(imp.gaps[:5]).max() < 1e-12 / imp.setup.standard_error

@pytest.mark.parametrize("guess", [(5, 6, 7, 0.1, 0.1), (-1, -5, 3, 0.1, 0.1)],
                         ids=["singular", "step_limit"])
def test_a_start_that_does_not_converge_is_refused(guess):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="did not converge"):
            solve(setup, guess)
```

These starts were measured: from the first, Newton's matrix goes singular after three steps; the second reaches the step limit.

Write the guard tests next. Each calls `check_world` and matches its own message, so removing any one guard reddens exactly its test:
  - `test_an_unordered_world_is_refused`: the shipped world with its three (position, mass) pairs reversed; "not ordered".
  - `test_a_world_outside_the_prior_box_is_refused`: `replace(setup, prior_ranges=((-8.0, 8.0), (0.011, 0.15)))` with the shipped world; "outside the prior box".
  - `test_a_sixth_clock_on_a_clock_is_refused`: `replace(setup, sixth=0.0)`; "coincides with a clock".
  - `test_the_truth_outside_the_weak_field_is_refused`: `replace(setup, sixth=-2.1)` with the shipped world; "the truth leaves the weak field".
  - `test_the_world_alone_outside_the_weak_field_is_refused`:
    - Use `impersonate(replace(setup, truth=<masses (0.0625, 0.030)>, sixth=-0.925))`; "the three-mass world leaves the weak field".
    - First assert that `clock_rates` of that truth at the six clocks does not raise. The measured truth |2Φ| is 0.0999514, and the world's is 0.1000524.
  - `test_a_residual_above_tolerance_is_refused`:
    - Take the shipped world with `masses[1]` (the middle mass) raised by 1.8e-12; "rate residual".
    - First assert, with `clock_rates`, that the largest five-clock rate difference is above 1e-12 (measured 1.208e-12) and that the mean is below it (6.28e-13).
    - Also assert that exactly one clock is above the tolerance, so that a mean or an `all` rule fails this test.
  - `test_a_rank_deficient_solution_is_refused`: `replace(setup, clock_array=ClockArray(np.array([[-6.0], [-3.0], [0.0], [3.0], [3.0]]), track_offset=1.0))` with the shipped world. Its residual is zero and its rank 4; "Jacobian has rank".
  - `test_impersonate_is_deterministic`: two calls give `np.array_equal` positions, masses and gaps.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_impersonator.py -q`
Expected: collection error, `ModuleNotFoundError: No module named 'clocks._impersonator'`.

- [ ] **Step 3: Implement `_impersonator.py`'s core**

The module docstring says what the world is, and that no inference is run.

The solve works on potentials, Φᵢ = −Σⱼ Mⱼ/rᵢⱼ with rᵢⱼ = √((cᵢ − xⱼ)² + offset²). Matching potentials matches rates, since a rate is √(1 + 2Φ), and it keeps `clock_rates`' weak-field refusal out of the iteration. `check_world` then measures the result with `clock_rates`, so the library's forward model, not the solver's formula, judges it.

The analytic Jacobian is ∂Φᵢ/∂xⱼ = −Mⱼ(cᵢ − xⱼ)/rᵢⱼ³ and ∂Φᵢ/∂Mⱼ = −1/rᵢⱼ. The solve uses its columns for x₀, x₁, x₂, M₁ and M₂; the rank guard uses all six columns.

```python
def _newton(setup: Setup, guess: Sequence[float]) -> NDArray[np.float64] | None:
    """Unknowns (x0, x1, x2, M1, M2), M0 fixed; None unless it converges."""
    target = _potentials(truth positions, truth masses, setup)
    u = np.array(guess, dtype=np.float64)
    with np.errstate(all="ignore"):  # a diverging start is reported, not warned
        for _ in range(MAX_NEWTON_STEPS):
            xs, ms = u[:3], np.array([setup.light_mass, u[3], u[4]])
            f = _potentials(xs, ms, setup) - target
            jacobian = _jacobian(xs, ms, setup)[:, [0, 1, 2, 4, 5]]
            try:
                step = np.linalg.solve(jacobian, f)
            except np.linalg.LinAlgError:
                return None
            u = u - step
            if not np.all(np.isfinite(u)):
                return None
            if np.max(np.abs(step)) <= 1e-14 * max(1.0, np.max(np.abs(u))):
                return u
    return None
```

`solve` wraps this. On `None` it raises `ValueError(f"the solve did not converge from {tuple(guess)}")`. Otherwise it returns `MassConfig(positions=xs.reshape(3, 1), masses=[light_mass, M1, M2])`. The measured run converges in five steps from `GUESS`, with residual exactly 0.0.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_impersonator.py -q`
Expected: all pass.

- [ ] **Step 5: Run the gate, then commit** `src/clocks/_impersonator.py` and `tests/test_impersonator.py`, with the message "Solve page 7's three-mass world and refuse a bad one".

---

### Task 2: The four computed sentences

**Files:**
- Modify: `src/clocks/_impersonator.py`
- Modify: `tests/test_impersonator.py`

**Interfaces:**
- Consumes: Task 1's `Setup`, `Impersonator`, `demo_setup` and `impersonate`.
- Produces: `DISPLAY_DECIMALS = 4` and four functions, each `(imp: Impersonator) -> str`:
  - `counting_sentence`: reads `setup.light_mass` (`:g`).
  - `world_sentence`:
    - It reads the world's masses and positions to `DISPLAY_DECIMALS`, and the world's total mass to `DISPLAY_DECIMALS`.
    - It reads the truth's masses, positions and total with `:g`.
  - `match_sentence` (Codex's Minor 4: the solved and the displayed precision, kept apart):
    - The solved bound is 10^k, with k = ⌊log₁₀ v⌋ + 1. Here v is the larger of `max(|gaps[:5]|)` and `np.spacing(1.0) / standard_error`: no rate difference below one unit in the last place of 1.0 can be represented, and the shipped gaps are exactly 0.0. The exponent is written in superscripts, ⁻⁰¹²³⁴⁵⁶⁷⁸⁹, as `clocks._scale` writes them.
    - The rounded bound is the largest |gap| at the five clocks of the world with positions and masses rounded to `DISPLAY_DECIMALS`, recomputed with `clock_rates`. It is rounded *up* to two decimals (`math.ceil(100 * value) / 100`) and printed `:.2f`.
    - The observation count is printed as an integer.
  - `separation_sentence`: reads `setup.sixth` (`:g`). The word is "faster" when `gaps[5] > 0` and "slower" otherwise, followed by `abs(gaps[5])` printed `:.1f`.

- [ ] **Step 1: Write the failing tests**

```python
SHIPPED = (
    "A three-mass world has six numbers to choose, a position and a mass for each, "
    "and the five clocks give five readings to match, so there is room for a whole "
    "family of three-mass worlds whose noise-free readings all match the truth’s. "
    "The figure shows one member, found by fixing the lightest mass at 0.01 and "
    "solving for the other five numbers.",
    "The world in the figure has masses 0.0100, 0.0345 and 0.0301 at x = -2.6744, "
    "-1.8190 and 3.0114, where the truth has 0.045 at x = -2 and 0.03 at x = 3; its "
    "masses add up to 0.0746, against the truth’s 0.075.",
    "As solved, before rounding, its noise-free rates at the five clocks differ from "
    "the truth’s by less than 10⁻¹² standard errors of the average of 80 readings; "
    "with the values rounded as printed here, by less than 0.04.",
    "At a sixth clock at x = -2.25, on the same line, the three-mass world’s clock "
    "would tick faster than the truth’s by 5.2 standard errors of the same average.",
)

def test_the_shipped_sentences_are_the_exact_copy():
    imp = impersonate(demo_setup())
    assert (counting_sentence(imp), world_sentence(imp), match_sentence(imp),
            separation_sentence(imp)) == SHIPPED
```

Then add these tests:
- `test_the_separation_follows_the_observation_count`:
  - Set `n_observations=20`.
  - `gaps[5]` equals the shipped value / 2 to `rel=1e-12`; this kills a hard-coded 5.2.
  - The separation sentence contains "by 2.6 standard errors".
  - The match sentence contains "the average of 20 readings" and "by less than 0.02.".
- `test_the_sentences_follow_a_changed_truth`: with the first true mass at 0.043, the world sentence is exactly "The world in the figure has masses 0.0100, 0.0325 and 0.0301 at x = -2.6804, -1.8065 and 3.0117, where the truth has 0.043 at x = -2 and 0.03 at x = 3; its masses add up to 0.0726, against the truth’s 0.073.". The separation sentence contains "faster than the truth’s by 5.3 standard errors". This kills a fixed parameter sentence and a scaled constant.
- `test_a_sixth_clock_where_the_world_ticks_slower`: with `sixth=-3.5`, the separation sentence is exactly "At a sixth clock at x = -3.5, on the same line, the three-mass world’s clock would tick slower than the truth’s by 0.7 standard errors of the same average.".
- `test_the_bound_follows_the_five_clock_gaps`:
  - Build `replace(shipped, gaps=g)`, where `g` is the shipped gaps with one five-clock entry set.
  - Parametrize: index 2 at 3e-9 gives "less than 10⁻⁸"; index 4 at 4e-7 gives "less than 10⁻⁶"; `exact_power`, index 0 at 1e-9, gives "less than 10⁻⁸".
  - A mutant that reads only `gaps[0]`, or that prints a constant, fails a case.
- `test_the_rounded_bound_is_the_printed_worlds`:
  - Recompute the rounded world's largest five-clock |gap| independently: round with `np.round(…, 4)` and use `clock_rates`.
  - Assert that it is 0.0339 to within 1e-4, and that `math.ceil(100 * it) / 100 == 0.04`.
  - Assert that the rounded bound is greater than the solved one (10⁻¹²).

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_impersonator.py -q`
Expected: `ImportError: cannot import name 'counting_sentence'`.

- [ ] **Step 3: Implement the four functions** with the copy exactly as `SHIPPED` shows, and with only the values named above computed.

- [ ] **Step 4: Run the tests**

Run: `uv run pytest tests/test_impersonator.py -q`
Expected: all pass.

- [ ] **Step 5: Run the gate, then commit**, with the message "Compute page 7's impersonator sentences from the solved world".

---

### Task 3: The figure

**Files:**
- Modify: `src/clocks/_impersonator.py`
- Modify: `tests/test_impersonator.py`
- Modify: `tests/test_site_figure_style.py` (`LIBRARY_DRAWING_MODULES`, `PRIVATE_FIGURE_MODULES`, `PRIVATE_FIGURE_HEIGHTS`, `PRIVATE_FIGURE_INPUTS`)

**Interfaces:**
- Consumes: Task 1's `Impersonator`, and `clocks._style.Palette`.
- Produces:
  - `IMPERSONATOR_SIZE = (7.5, 4.2)`, which renders 420 pixels high;
  - `impersonator_figure(imp: Impersonator, colors: Palette) -> Figure`, built with `plt.subplots(1, 2, figsize=IMPERSONATOR_SIZE)` and called inside `with style(theme) as colors:`.

  The left panel, `axes[0]`, draws these artists, each with its `gid`:

  | gid | artist | look |
  |---|---|---|
  | `clocks` | `Line2D` marks: the five clocks at y = 0 | filled squares, `ink`, `clip_on=False` |
  | `sixth-clock` | `Line2D` marks: one point at (sixth, 0) | open square: `markerfacecolor="none"`, edge `ink`, `clip_on=False` |
  | `truth-stems` | `vlines` from 0 to each true mass | solid, `truth` |
  | `truth-masses` | `Line2D` marks at the stem tops | `"o"`, markersize 5, `truth`, zorder 3 |
  | `impersonator-stems` | `vlines` from 0 to each solved mass | `linestyles="dashed"`, `belief_alt` |
  | `impersonator-masses` | `Line2D` marks at the stem tops | `"D"`, markersize 9, `markerfacecolor="none"`, markeredgewidth 1.5, `belief_alt`, zorder 4 |

  Its axes: xlim is `prior_ranges[0]` and ylim is (0, 1.15 × the largest mass of either world). The x label is "position along the track" and the y label is "mass". The legend sits in the upper left.

  The overlap treatment for the right-hand masses, about 0.011 apart (`_blob_figures.py` is the precedent): the solved world's marker is a hollow diamond drawn above the truth's smaller filled circle, so both stay visible.

  The right panel, `axes[1]`:

  | gid | artist | look |
  |---|---|---|
  | `band` | `fill_between(prior x range, -1, 1)` | `grid`, zorder 0 |
  | `zero` | `axhline(0)` | `threshold`, dashed |
  | `gaps` | `Line2D` marks: the five clocks' (x, gap) | filled squares, `ink`, zorder 3 |
  | `gap-sixth` | `Line2D` marks: (sixth, gaps[5]) | open square, edge `ink`, zorder 3 |

  Its axes: xlim is `prior_ranges[0]`, and ylim is ±max(1.5, 1.15 × max|gaps|). The x label is "position along the track" and the y label is "rate difference (standard errors)".

- [ ] **Step 1: Write the failing tests** in `tests/test_impersonator.py`. They draw inside `style(theme)`, use `one`, `assert_shown`, `opaque_fills_above`, `band_edges` and `off_palette` from `tests/_figure_artists.py`, and close every figure. Parametrize the shipped object and the `sixth=-3.5` object as ids `faster` and `slower`.
  - `test_the_figure_has_two_panels_and_the_solved_coordinates`:
    - `len(fig.axes) == 2`, and the size is (7.5, 4.2).
    - The `clocks` xdata equals the five positions and its ydata is zeros. The `sixth-clock` data is ([sixth], [0]).
    - The `truth-stems` segments equal [((x, 0), (x, M))] for the truth.
    - The `impersonator-stems` segments equal the same for the solved world: five stems in all, at the solved coordinates.
    - The mass markers sit at the same (x, M) points.
  - `test_the_right_panel_plots_the_recomputed_signed_gaps[faster|slower]`:
    - Recompute the six gaps from `clock_rates` in the test.
    - The `gaps` data and the `gap-sixth` data, concatenated, equal ([five clocks, sixth], recomputed) to 1e-9.
    - `np.sign` of the plotted sixth y equals the sign of the recomputed value (+ for faster, − for slower). This kills `abs`.
  - `test_the_band_is_exactly_one_standard_error`: `band_edges(one(fig, "band"), np.array([-8.0, 8.0]))` gives lower == [-1, -1] and upper == [1, 1], exactly.
  - `test_every_point_and_the_band_lie_inside_the_axis_limits[faster|slower]` (Codex's Minor 2):
    - On the right panel, every plotted (x, y) lies strictly inside `get_xlim()` and `get_ylim()`, and so does the band's whole y range, −1 to 1. This kills `set_ylim(-2, 2)`, which would clip +5.17.
    - On the left panel, every clock and every mass top lies inside the limits.
  - `test_marks_and_band_are_shown_in_both_themes[light|dark]`:
    - `assert_shown` holds for `band` ("band"); for `truth-masses`, `impersonator-masses`, `clocks`, `sixth-clock`, `gaps` and `gap-sixth` ("marks"); and for both stem sets ("segments").
    - `opaque_fills_above(left, truth_masses) == []`, and likewise for `gaps` and `gap-sixth` on the right.
    - The `impersonator-masses` marker face is `"none"`, its marker differs from the truth's, its size is larger, and its zorder is higher.
    - Coordinates alone would survive `set_visible(False)` and an opaque covering marker; these assertions do not.
  - `test_the_figure_uses_only_the_palette[light|dark]`: `off_palette(fig, colors) == set()`.

  In `tests/test_site_figure_style.py`:
  - add `"src/clocks/_impersonator.py"` to `LIBRARY_DRAWING_MODULES`;
  - add `"clocks._impersonator"` to `PRIVATE_FIGURE_MODULES`;
  - add `"impersonator_figure": 420` to `PRIVATE_FIGURE_HEIGHTS`;
  - add `"impersonator_figure": lambda: impersonate(demo_setup())` to `PRIVATE_FIGURE_INPUTS`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_impersonator.py tests/test_site_figure_style.py -q -k "figure or panel or band or limits or themes or palette or drawing or private"`
Expected: `ImportError` for `impersonator_figure`.

- [ ] **Step 3: Implement `impersonator_figure`** as the tables above specify.

- [ ] **Step 4: Run the tests**

Run: the Step 2 command.
Expected: all pass, including `test_library_drawing_code_has_no_unstyled_colour[src/clocks/_impersonator.py]`, `test_every_figure_builder_module_is_scanned` and `test_private_figure_heights_are_the_drawn_ones[impersonator_figure]`.

- [ ] **Step 5: Run the gate, then commit**, with the message "Draw the impersonator: two worlds' masses and their rate gaps".

---

### Task 4: A section-scoped prose check

The spec requires the new sentences' place relative to the new figure to be pinned. `_prose_failures` reads order alone, so moving every sentence above the figure would pass it. This task adds the general mechanism, tested on a synthetic page. Task 5 adds page 7's entry.

**Files:**
- Modify: `scripts/check_site_figures.py`
- Modify: `tests/test_check_site_figures.py`
- Modify: `tests/_rendered_claims.py`

**Interfaces:**
- Produces, in `check_site_figures`:
  - `class SectionProse(NamedTuple)`, with fields `section: str` (the id of a `<section>`), `before: tuple[re.Pattern[str], ...]` and `after: tuple[re.Pattern[str], ...]`.
  - `EXPECTED_SECTION_PROSE: dict[str, SectionProse] = {}`. Task 5 fills it.
  - `_section_prose_failures(page: str, path: Path) -> list[str]`, called from `_page_failures` after `_prose_failures`. It parses the page with `_MatchClocksParser` and finds the one `<section>` with the id, and its first `img`. Then it reads `before` in order in the shown `<p>` text of the section before that `img`, and `after` in order in the shown `<p>` text after it. Its failures, reporting only the first missing pattern on each side:
    - `f"{page}: section#{id}: expected one <section> with this id, found {n}"`;
    - `f"{page}: section#{id}: holds no img"`;
    - `f"{page}: section#{id}: prose {n} not found in order before its first img"`;
    - `f"{page}: section#{id}: prose {n} not found in order after its first img"`.

    Here n counts `before` and then `after` from 1.
  - `_paragraph_text(parser, section, end, start=None)` gains a `start: _Node | None` parameter, which skips text at or before `start.serial`. Its one existing caller is unchanged.
  - `_manifest_failures` also lists `("EXPECTED_SECTION_PROSE", EXPECTED_SECTION_PROSE)`.
  - The module docstring gains a paragraph on the new check, next to the `EXPECTED_PROSE` one: what it reads, where, and that the section's first `img` is its figure.

- [ ] **Step 1: Write the failing tests** in `tests/test_check_site_figures.py`:
  - In the autouse fixture `one_expected_page`, also patch `EXPECTED_SECTION_PROSE` to `{}`. Capture `REAL_SECTION_PROSE = check_site_figures.EXPECTED_SECTION_PROSE` beside `REAL_PROSE`, before any patch.
  - Make `tests/_rendered_claims.py`'s manifest patch, beside the `EXPECTED_PROSE` line, also set `EXPECTED_SECTION_PROSE` to `{}`.
  - Add `"EXPECTED_SECTION_PROSE"` to the parameters of `test_a_page_missing_from_the_figure_manifest`.
  - Add a synthetic fixture on `PAGE` with one plot whose manifest is `{PAGE: SectionProse("s", (re.compile(r"Before\."),), (re.compile(r"After one\."), re.compile(r"After two\.")))}`. Its page is `<section id="s"><h2>S</h2><p>Before.</p>{light}{dark}<p>After one. After two.</p></section>`. Then add these tests:
    - `test_section_prose_in_place_passes` → `OK`.
    - `test_section_prose_moved_above_the_figure`: "After one. After two." go into the first paragraph → `[f"{PAGE}: section#s: prose 2 not found in order after its first img"]`.
    - `test_section_prose_moved_below_the_figure`: "Before." goes after the figure → prose 1, before.
    - `test_section_prose_outside_the_section`: "After two." goes in a `<p>` after `</section>` → prose 3, after.
    - `test_section_prose_in_a_hidden_paragraph`: `<p hidden>After one. After two.</p>` → prose 2, after.
    - `test_section_prose_needs_its_section`: the id is renamed → "expected one <section> with this id, found 0".
    - `test_section_prose_needs_a_figure`: the page has no `img` in the section, and the plot goes outside it. The plot list still passes; expect "holds no img".

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_check_site_figures.py -q -k "section_prose or missing_from_the_figure_manifest"`
Expected: `AttributeError: … has no attribute 'SectionProse'` (or `EXPECTED_SECTION_PROSE`).

- [ ] **Step 3: Implement the check**, as the Interfaces block specifies.

- [ ] **Step 4: Run the checker suites**

Run: `uv run pytest tests/test_check_site_figures.py tests/test_check_site_claims.py tests/test_check_site_copies.py -q`
Expected: all pass.

- [ ] **Step 5: Run the gate, then commit**, with the message "Check computed sentences in place around a section's figure".

---

### Task 5: Page 7's new section and its contracts

The page and its manifests change together: `test_manifest_matches_the_source`, `test_alt_manifest_is_each_pages_fig_alt` and `test_deploy_source_counts_add_up_to_each_pages_plots` each tie one to the other.

**Files:**
- Modify: `site/story/how-many-masses.qmd`
- Modify: `scripts/check_site_figures.py`, `scripts/check_site_links.py`
- Modify: `tests/_page_7_sentences.py`, `tests/test_check_site_figures.py`, `tests/test_site_figure_style.py`, `tests/test_generated_assets.py`

**Interfaces:**
- Consumes:
  - Task 1's `demo_setup` and `impersonate`;
  - Task 2's four sentence functions;
  - Task 3's `impersonator_figure`;
  - Task 4's `SectionProse` and `EXPECTED_SECTION_PROSE`.
- Produces:
  - In `tests/_page_7_sentences.py`:
    - `shipped_impersonator() -> Impersonator`, which is `impersonate(demo_setup())`;
    - `slower_impersonator() -> Impersonator`, which uses `sixth=-3.5`;
    - `sentences(one, two, replay, impersonator) -> list[str]`, which returns eleven sentences in rendered order: the seven as now, then counting, world, match and separation. Its docstring says eleven.
  - In `check_site_figures`, page 7's entries:
    - `EXPECTED_FIGURES` gains a third `Fig("plot", 420)`.
    - `EXPECTED_ALT` gains the alt string below.
    - `EXPECTED_PROSE` gains `_COUNTING, _WORLD, _MATCH, _SIXTH`, for eleven in all.
    - `EXPECTED_SECTION_PROSE` becomes `{"story/how-many-masses.html": SectionProse("a-third-world-that-fits-as-well", (_COUNTING,), (_WORLD, _MATCH, _SIXTH))}`.

The four patterns come next. `_X` is the existing `-?\d+(?:\.\d+)?`, and each pattern is anchored only by its text:

```python
_FOUR = r"\d\.\d{4}"
_X4 = r"-?\d+\.\d{4}"
_COUNTING = re.compile(
    r"A three-mass world has six numbers to choose, a position and a mass for each, "
    r"and the five clocks give five readings to match, so there is room for a whole "
    r"family of three-mass worlds whose noise-free readings all match the truth’s\. "
    rf"The figure shows one member, found by fixing the lightest mass at {_X} and "
    r"solving for the other five numbers\."
)
_WORLD = re.compile(
    rf"The world in the figure has masses {_FOUR}, {_FOUR} and {_FOUR} at x = "
    rf"{_X4}, {_X4} and {_X4}, where the truth has {_X} at x = {_X} and {_X} at "
    rf"x = {_X}; its masses add up to {_FOUR}, against the truth’s {_X}\."
)
_MATCH = re.compile(
    r"As solved, before rounding, its noise-free rates at the five clocks differ "
    r"from the truth’s by less than 10⁻?[⁰¹²³⁴⁵⁶⁷⁸⁹]+ standard errors of the average "
    r"of \d+ readings; with the values rounded as printed here, by less than "
    r"\d+\.\d{2}\."
)
_SIXTH = re.compile(
    rf"At a sixth clock at x = {_X}, on the same line, the three-mass world’s clock "
    r"would tick (?:faster|slower) than the truth’s by \d+\.\d standard errors of "
    r"the same average\."
)
```

- `scripts/check_site_links.py` gets a new `CONTRACT` row after the "prior link on how-many-masses" row: `("content", "story/how-many-masses.html", "story/where-to-put-the-clocks.html", "two-worlds-a-row-cannot-tell-apart")`, with the comment `# The impersonator section links back to page 4's mirror-image section`.

**The page.** In `site/story/how-many-masses.qmd`, insert the following between `These runs leave the exact posterior ranking of two masses against three open.` and the closing `The [last page](...)` paragraph, which stays last. Insert it verbatim, wrapping prose at about 78 columns as the page does:

````markdown
## A third world that fits as well

```{python}
#| code-fold: true
from clocks._impersonator import (
    counting_sentence,
    demo_setup,
    impersonate,
    impersonator_figure,
    match_sentence,
    separation_sentence,
    world_sentence,
)

impersonator = impersonate(demo_setup())
```

`{python} counting_sentence(impersonator)`

```{python}
#| code-fold: true
#| renderings: [light, dark]
#| fig-cap:
#|   - "<CAPTION>"
#|   - "<CAPTION>"
#| fig-alt:
#|   - "<ALT>"
#|   - "<ALT>"
for theme in THEMES:
    with style(theme) as colors:
        fig = impersonator_figure(impersonator, colors)
        show(fig)
```

`{python} world_sentence(impersonator)` `{python} match_sentence(impersonator)` `{python} separation_sentence(impersonator)`

In place of the truth's left mass, the three-mass world has two lighter ones,
one either side of it, and its right mass barely moves. So it is not the left
mass cut in two: the masses add up to a different total, and the right one
shifts too.

No set of readings from these five clocks can make either world fit better
than the other: any dataset is as likely under one world as under the other.
That is not a tie in the evidence. Evidence averages the fit over each model's
whole prior, not only at its best world, so the readings can still move the
odds between two masses and three. This world does not explain why the runs
above lean the way they do; it shows only that, at these clocks, the readings
cannot choose between these two worlds.

Where the clocks stand decides which worlds they can tell apart. One more
clock, in the right place, breaks this tie. We have not run the filter with
it, so this shows only that these two worlds differ there, not that six clocks
would settle two masses against three: with six readings to match and six
numbers to choose, other three-mass worlds may still fit, and a four-mass
world would have numbers to spare.
[Where to Put the Clocks](where-to-put-the-clocks.qmd#two-worlds-a-row-cannot-tell-apart)
showed a row of clocks that cannot tell a mass from its mirror image; this is
the same idea along a line.
````

`<CAPTION>` is this text:

> Two worlds that the five clocks cannot tell apart. Left: the track, with the five clocks as filled squares and a candidate sixth clock as an open square; each mass is a stem as tall as the mass, solid with a dot for the two-mass truth and dashed with an open diamond for the three-mass world. Right: at each of the six clocks, the noise-free rate of the three-mass world minus that of the truth, in standard errors of the average of the readings at one clock; the shaded band spans one standard error either side of zero.

`<ALT>` is this text, and it is also page 7's third `EXPECTED_ALT` string:

> Two panels side by side. The left panel has position along the track across and mass up. Five clocks are filled squares on the axis and a candidate sixth clock is an open square. Two solid stems topped with dots mark the two masses of the truth; three dashed stems topped with open diamonds mark the three masses of the other world: two lighter masses either side of the left mass of the truth, and one almost on top of its right mass. The right panel has position along the track across and, up, the rate of the three-mass world minus that of the truth in standard errors, with a shaded band from minus one to plus one. The points at the five clocks sit at zero; the point at the sixth clock lies far above the band.

Neither holds a digit, an apostrophe or a markup character, so the prose-number guard needs no new row.

- [ ] **Step 1: Write the failing tests.**

In `tests/test_site_figure_style.py`:
- `PAGE_7_EXPRESSIONS` gains `"counting_sentence(impersonator)"`, `"world_sentence(impersonator)"`, `"match_sentence(impersonator)"` and `"separation_sentence(impersonator)"`.
- `PAGE_7_ASSIGNMENTS` gains `"impersonator": "impersonate(demo_setup())"`.
- Add `IMPERSONATOR_PLOT_BODY`: the four-line body above, with `impersonator_figure(impersonator, colors)`.
- In `test_page_7_computes_each_study_before_using_it`:
  - expect `len(plots) == 3`;
  - pair `plots[:2]` with `("one_mass", "two_masses")` as now, and require `_after_options(plots[2][1]) == IMPERSONATOR_PLOT_BODY`;
  - require the impersonator's home to be different from the other studies' homes;
  - extend `order` to `[…, *starts[4:7], cells[impersonator_home][0], starts[7], plots[2][0], *starts[8:]]`.

  So the one object is assigned once, in a setup cell, before every use.
- `test_page_7_copy_counts_follow_the_study_constants` reads `_plot_cells(SITE / PAGE_7)[:2]`.
- `test_page_7_prose_manifest_has_seven_patterns` becomes `…_eleven_patterns`, checking `len == 11`. `test_each_prose_pattern_fully_matches_its_sentence` expects `[True] * 11`.
- `SENTENCE_LISTS` pass `shipped_impersonator()` to the first two lists and `slower_impersonator()` to `three_counts`.
- New `test_page_7_impersonator_section_is_pinned`:
  - `_page_7_section("A third world that fits as well")` equals the list of its eight blocks, whitespace-folded:
    1. the counting expression;
    2. the three expressions;
    3. the three fixed paragraphs, each as one block;
    4. the closing `The [last page](...)` paragraph.
  - In `_visible_paragraphs`: `_read_count(everything, "cut in two") == 1`, `_read_count(everything, "exact split") == 0` and `_read_count(everything, "rule out") == 0`.
  - Pin the plot cell's two captions and two alts to `<CAPTION>` and `<ALT>` with `_option_entries`.
- New `test_page_7_impersonator_copy_follows_the_solution`. On `impersonate(demo_setup())`, it binds each word claim of the fixed copy, the caption and the alt:
  - "five clocks": five clocks in the setup.
  - "two lighter ones, one either side of it": both of the world's first two masses are below the truth's first mass, and x₀ < true x₀ < x₁.
  - "its right mass barely moves": |x₂ − true x₂| < 0.05 and |M₂ − true M₂| < 0.001.
  - "the right one shifts too": |x₂ − true x₂| > 1e-3.
  - "a different total": |ΣM − true ΣM| > 1e-4.
  - "sit at zero": |gaps[:5]| < 1e-6.
  - "lies far above the band" and "breaks this tie": `gaps[5] > 3`.
- New `test_impersonator_patterns_refuse_malformed_numbers`, parametrized over (index, old, new) on `SENTENCE_LISTS["unanimous_first"]`:
  - (8, "0.0345", "0.035");
  - (9, "10⁻¹²", "1e-12");
  - (9, "0.04", "0.0339");
  - (10, "5.2", "5.17");
  - (10, "faster", "quicker").

  Each malformed sentence fails `REAL_PROSE[PAGE_7_HTML][index].fullmatch`, and the original passes it.

In `tests/test_check_site_figures.py`, at the page-7 fixtures:
- `ALTS` gains a third string, `"The three-mass world, clock by clock."`. `PAGE_7_FIGURES` gains a third `Fig("plot", 420)`.
- `UNANIMOUS_FIRST` uses `shipped_impersonator()` and `UNANIMOUS_SECOND` uses `slower_impersonator()`, so both direction words are exercised.
- `_paragraphs` returns five groups: `found[:3]`, `found[3:4]`, `found[4:7]`, `found[7:8]` and `found[8:]`.
- The `page_7` fixture also patches `EXPECTED_SECTION_PROSE` to `{PAGE_7: REAL_SECTION_PROSE}`. It builds the last two groups as `<section id="a-third-world-that-fits-as-well" class="level2"><h2>A third world that fits as well</h2><p>{counting}</p>{plot 3 light}{plot 3 dark}<p>{world match separation}</p></section>`, after the two-mass paragraph and before `extra`. The default `alts` gains `ALTS[2], ALTS[2]`.
- Tests that pass three paragraph pieces take the last two from `_paragraphs(UNANIMOUS_FIRST)[3:]`. Their expected failures are unchanged.
- `test_the_wrong_number_of_alt_strings` is parametrized over `[2, 4]` and expects `f"{PAGE_7}: {count} alt strings for 3 plots"` (Codex's Minor 3).
- New `test_page_7_impersonator_sentences_above_the_figure`: world, match and separation join the counting paragraph. Expect exactly `[f"{PAGE_7}: section#a-third-world-that-fits-as-well: prose 2 not found in order after its first img"]`. The global order still holds, so only the new check catches this, which is the case the spec names.
- New `test_page_7_counting_sentence_below_the_figure`: expect prose 1, before.

In `tests/test_generated_assets.py`: `DEPLOY_SOURCE_COUNTS["story/how-many-masses.html"]` becomes `(0, 0, 0, 3)`, with the comment `# the two study plots; the impersonator`, and the totals become `(4, 5, 2, 8)`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py -q -k "page_7 or PAGE_7 or prose or alt or manifest or impersonator or deploy"`
Expected: failures that name the missing section, the third plot and the eleven patterns.

- [ ] **Step 3: Implement**: the page text above, the four patterns and the manifest entries, the link row, and `tests/_page_7_sentences.py`.

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q` (foreground, `timeout: 600000`).
Expected: all pass. That includes `test_prose_numbers_are_bound[story/how-many-masses.qmd]`, `test_manifest_matches_the_source`, `test_alt_manifest_is_each_pages_fig_alt`, `test_page_7_new_prose_makes_no_exact_claim` and `test_each_hand_off_sentence_is_present`. The existing page-7 pins pass unchanged.

- [ ] **Step 5: Run the gate, then commit**, with the message "Add page 7's third world that fits as well".

---

### Task 6: Provenance on the Reproducibility page

**Files:**
- Modify: `site/reproduce/reproducibility.qmd`, in the "Model-comparison runs." paragraph
- Modify: `tests/test_generated_assets.py`, in `test_current_prose_identifies_corrected_assets_and_honest_model_results`

**Interfaces:**
- Consumes: `LIGHT_MASS` and `SIXTH_CLOCK` from Task 1.

- [ ] **Step 1: Write the failing test.** In the provenance assertions:
  - "The page's two figures and their spread summaries" becomes "The page's two strip charts and their spread summaries".
  - Add an assertion that the whitespace-folded provenance contains this text: `f"The page's third figure, a three-mass world whose noise-free rates match the two-mass truth's at the five clocks, is a noise-free solve of the demo's equations, with no inference run: the lightest mass is fixed at {LIGHT_MASS:g}, the solve is Newton's method from a fixed start (`src/clocks/_impersonator.py`), and the sixth clock it is compared at stands at x = {SIXTH_CLOCK:g}."`

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_generated_assets.py -q -k honest_model_results`
Expected: an `AssertionError` on the "strip charts" text.

- [ ] **Step 3: Edit the page.**
  - Make the "two strip charts" change.
  - Append the new sentence, rendered from the constants (`0.01`, `-2.25`), as the paragraph's last sentence, after "…extra decimal places as certainty.".
  - The page's claim counts (`EXPECTED_CLAIMS`) read "twin", "ridge", "label-switching" and "surviving-worlds" a fixed number of times, so the new sentence must use none of them.

- [ ] **Step 4: Run the test and the claims suites**

Run: `uv run pytest tests/test_generated_assets.py tests/test_check_site_claims.py tests/test_check_site_copies.py -q`
Expected: all pass.

- [ ] **Step 5: Run the gate, then commit**, with the message "Name page 7's third figure on the Reproducibility page".

---

### Task 7: Render the site and run the three checks

This task only verifies. If a check fails, the fix goes to the task that owns the code, as a new commit.

**Files:** none (the output in `site/_output/` is not committed).

- [ ] **Step 1: Render.** The controller supplies the path of a local Quarto 1.11.9 binary; put its directory first on `PATH` for this command only.

Run: `cd site && uv run --frozen quarto render`
Expected: exit 0, with page 7 executing its cells and no Python warning in the log.

- [ ] **Step 2: Run the three checks from the repository root.**

Run: `uv run --frozen python scripts/check_site_links.py`
Expected: "Current-prose contract OK: …" and "Link contract OK: 35 rows checked."

Run: `uv run --frozen python scripts/check_site_figures.py`
Expected: "Figure contract OK: 11 pages, 26 figures checked."

Run: `uv run --frozen python scripts/check_site_story.py`
Expected: "Story contract OK: 8 pages, 7 transitions, 4 hand-offs, 8 questions, 3 redirects."

- [ ] **Step 3: Read the rendered section.** In `site/_output/story/how-many-masses.html`, under `section#a-third-world-that-fits-as-well`, the four computed sentences read as `SHIPPED` in Task 2. Both renderings of the figure show the band, the five zero points and the sixth point above the band. The link reaches page 4's "Two worlds a row cannot tell apart".

- [ ] **Step 4: Run the full gate** (`ruff format --check`, `ruff check`, `pytest`). There is nothing to commit unless Step 1-3 found a fix.

---

## Order and dependencies

Tasks 1 → 2 → 3 build the module in sequence. Task 4 is independent of 1-3. Task 5 needs Tasks 1-4. Task 6 needs Task 1. Task 7 runs last.
