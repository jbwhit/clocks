# A third world that fits as well: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revision 1 (2026-12-12), written from spec revision 3, which Codex approved ("SOUND ENOUGH TO PLAN"). That review's four Minor findings are folded in:

- the residual case now raises `masses[1]`, the middle mass, by 1.8e-12 (Task 1);
- all six points must lie inside the right panel's axis limits (Task 3);
- the negative alt-count fixture uses two and four strings (Task 5);
- the match sentence gives the solved bound and the rounded values' bound separately (Task 2).

Revision 2 takes in Codex's plan round 1 on revision 1, which found the plan not sound enough to implement: 7 Important and 6 Minor findings, all accepted. The changes:

- The section check now finds the plot's two themed renderings. The counting sentence must come before the first, and the other sentences after the last (Task 4).
- The page-7 fixtures migrate whole (Task 5): the manifest entry is indexed, the alt tuples gain a third pair, the two-mass edits are confined, and the section has six blocks.
- New cases kill the surviving mutants: light mass 0.012, a non-zero accepted five-clock gap, and the figure's encoding asserted explicitly (Tasks 2 and 3). The guard fixtures are stronger (Task 1).
- The guard against a sixth clock that coincides with one of the five is dropped. Instead, the separation sentence refuses a gap that prints as 0.0 (Task 2).
- The evidence wording is tightened, the precision floor is explained correctly, the rounded bound is strict, the failing-test sequence is fixed, and the provenance wording is clarified.

Revision 3 takes in Codex's plan round 2 on revision 2, which again found the plan not sound enough to implement. Round 1's Important 4 and 7 and its Minor 2 were still open, and there were 4 new Important and 4 new Minor findings; all are accepted. The changes:

- The section check is bound to the impersonator plot's ordinal in the page's `Fig` manifest. The explanation must follow that plot's whole last wrapper and have no themed ancestor (Task 4).
- The band must be one rectangular path, opaque. Every stem must have a positive width (Task 3).
- The match sentence is tested with negative gaps (Task 2).
- The next hundredth uses `Decimal` (Task 2).
- The tests now cover the upper position limit and strict ordering (Task 1).
- The counting test reads its expected mass from the setup (Task 2).
- The failing-test runs state their real errors (Tasks 3 and 5).
- The long-run wait watches the actual command and writes a log.

Revision 4 takes in Codex's plan round 3 on revision 3, which found the plan not sound enough to implement because of one Important and five Minor findings. All are accepted, and the placement and the numbers are unchanged. The changes:

- The band's corners must come in perimeter order, and both mass markers and every stem must be opaque (Task 3).
- The helper converts to a Python float before `Decimal`, and the sentence is tested on an exact hundredth (Task 2).
- The synthetic placement fixture has three plots and two new cases (Task 4).
- `impersonate` refuses a fixed mass that is not the lightest (Task 1).
- The gate's log records its exit status.

Revision 5 takes in Codex's plan round 4 on revision 4. Every round-3 finding was addressed; round 4 raised 2 Important and 3 Minor findings, all accepted. Each round had found one more artist that could be made invisible, so this revision closes the whole class instead of the instance. The changes:

- One generic check covers every identified artist in both themes: its alpha, the alpha of every colour it draws, and its transform (Task 3).
- The rounded world is built from the very strings the world sentence prints (Task 2).
- The lightest-mass guard gets a second case (Task 1).
- The placement check gets two more cases (Task 4).

Revision 6 folds in the two Minor findings of Codex's plan round 5, which approved revision 5 as SOUND ENOUGH TO IMPLEMENT. Task 3's test selection now includes the generic artist check, and Task 2's light-mass cases also pin the printed total.

Revision 7 takes in a Fable review of revision 6, with the coordinator's rulings, and follows spec revision 5. Task numbers in the notes above are the old ones. The changes:

- The remedy paragraph no longer counts equations against unknowns. No number of clocks settles two masses against three, because a near-split matches any clocks as closely as you like (measured at fifteen clocks). The page now says more clocks rule out impersonators whose masses stand far apart, and links to "Occam's razor, automatic" for the near-split. The copy test binds "close to the left mass" and the two left masses' spacing (Task 4).
- The paragraph comparing the masses now contrasts the world with that near-split, and the copy test binds "together weigh nearly as much" (Task 4).
- The page-4 sentence says "on a one-dimensional track" (Task 4).
- The legend moves to the upper right, clear of the left cluster, and the render task checks that cluster by eye (Tasks 3 and 6).
- The band uses the site's band style, `belief` at alpha 0.2, and the generic opacity check names it as the one translucent artist (Task 3).
- For simplicity, the rendered section-scoped prose check and its tests are cut (old Task 4); placement is pinned at source. The encoding test no longer pins marker sizes or z-orders. Tasks are renumbered: old Tasks 5, 6 and 7 are now 4, 5 and 6.

Revision 8 takes in Codex's plan round 6 on revision 7 (NOT SOUND: 3 Important, 2 Minor, all accepted), and follows spec revision 6. The changes:

- More clocks do not in general rule out far-apart impersonators. Codex found another ordered, prior-supported world, with left masses 0.86 apart, within one standard error at all six clocks, and the featured world matches the truth again near x = -1.022; both were re-measured. The remedy now claims only the tie between the two worlds shown (Task 4).
- The near-split is stated as arbitrarily close fits: no number of clocks rules out every near-split by fit alone, and mass counts, not individual worlds, go to the evidence (Task 4).
- The mass paragraph's last claim now has the whole three-mass world as its subject, at the five original clocks: replacing only the left mass, leaving the right unchanged, misses by up to 0.1411 SE (Task 4).
- The read counts and banned claims follow the new copy (Task 4). The right-mass bound uses the truth's zero-based index 1 (Task 4). The generic artist test is renamed for opacity and transforms (Task 3).

**Goal:** Add a section to page 7, "How Many Masses?", showing that a three-mass world reproduces the two-mass truth's noise-free rates at the demo's five clocks, and that a sixth clock at x = -2.25 tells the two apart.

**Architecture:**
- A new private module, `src/clocks/_impersonator.py`, solves the demo's five equations by Newton's method. The lightest mass is fixed and the start is fixed.
- The module refuses any world that fails the spec's checks, and returns one `Impersonator` object. That object feeds the figure and every computed sentence.
- Page 7 gains a section built from that object.
- The rendered-site checks gain the new figure, its alt text and the computed sentences, in order. Their placement around the figure is pinned at source, by the page's cell-order test and a pin of the section's six blocks.

**Tech Stack:** Python 3.12+ with numpy and matplotlib (uv only), pytest, Quarto 1.11.9.

**Spec:** `docs/plans/2026-12-12-impersonator-design.md`, revision 6. Read it in full before any task. It binds: where this plan and the spec differ, the spec wins.

## Global Constraints

- Every number in the new section comes from code run at build time, through a sentence function that reads the one `Impersonator` object the figure draws. The new section's fixed copy, the caption and the alt text hold no digit. Count words naming the models and clocks (two and three masses; five and six clocks) are words, and Task 4's copy test binds them to the setup.
- The page's existing literals and sentences on page 7 are untouched (`tests/test_site_figure_style.py`, the `PROSE_NUMBERS` rows for page 7, `CLOSING_SENTENCE`).
- Banned claims:
  - The page never calls the three-mass world an exact split.
  - It never says the filter was run with six clocks, or that it would settle two masses against three.
  - It never says that more clocks rule out far-apart impersonators in general, only that one more clock, close to the left mass, breaks the tie between the two worlds shown. Codex found another far-apart world within one standard error at all six clocks.
  - It never says that a near-split can be ruled out by fit, nor that a particular near-split cannot be told apart: no number of clocks rules out *every* near-split *by fit alone*, because for any finite set of clocks the pieces can be put close enough together to match the readings within any tolerance.
  - It never sends the comparison of individual worlds to the evidence: the evidence compares mass counts.
  - It never presents this world as the reason the runs tie or lean.
- The phrase "exact posterior" stays read exactly once on page 7 (`test_page_7_new_prose_makes_no_exact_claim`), and `FORBIDDEN_PHRASES` stays unread.
- Measured values, from spec revision 3 and re-measured for this plan:
  - truth: masses 0.045 at x = -2 and 0.030 at x = 3;
  - clocks at -6, -3, 0, 3 and 6, track offset 1;
  - σ = 0.005, 80 observations;
  - prior box x ∈ [-8, 8], M ∈ [0.005, 0.15];
  - the solved world: masses 0.01000000, 0.03452028 and 0.03007771 at x = -2.67444159, -1.81902173 and 3.01136096;
  - total mass 0.07459799;
  - the two left masses stand 0.855 apart, and together weigh 0.04452, against the truth's 0.045;
  - separation at -2.25: +5.167714 standard errors;
  - at -3.5: -0.743540;
  - with the first true mass at 0.043: +5.280869;
  - the eight-decimal rounded world misses by 7.05e-6 SE, the four-decimal one by 0.0339 SE.
- The standard error is σ/√n_observations: 5.59e-4 for the demo.
- "Gap" means the three-mass world's noise-free rate minus the truth's, divided by the standard error. It is signed, never `abs`.
- Computed sentences use a typographic apostrophe (’) and an ASCII hyphen-minus for negative numbers, like the existing sentence functions.
- `_impersonator.py` takes no literal colour. Colours come from the `Palette` passed in: `colors.ink`, `truth`, `belief_alt` and `threshold`, and `belief` for the band, through `clocks._figures._band_style`. The only string allowed as a colour is `"none"`, for a hollow marker.
- No local absolute paths, names or emails go in any committed file. The repository is public.
- Use `uv` only: `uv run pytest`, `uv run ruff …`, `uv run --frozen python scripts/…`. Never run bare `python` or `pip`.
- Commits:
  - Each commit message uses a quoted heredoc (`git commit -F - <<'MSG'`) and ends with a `Co-Authored-By:` trailer naming the model that wrote the commit.
  - Begin every git step with an explicit `cd` into the worktree. Never use `git stash`.
- The gate runs before each commit, in its own tool call: `uv run ruff format --check .`, then `uv run ruff check .`, then `uv run pytest`. Read the output before committing.
- Long runs:
  - Run the gate's `uv run pytest -q > <scratch>/pytest.log 2>&1; echo "gate exit $?" >> <scratch>/pytest.log` in the foreground with `timeout: 600000`. `<scratch>` is the scratch directory the controller names.
  - If it runs past that, wait with `until ! pgrep -f '[u]v run pytest' >/dev/null; do sleep 10; done; tail -20 <scratch>/pytest.log` in a foreground call with the same timeout, and call it again as needed. Each call is bounded by its timeout.
  - The run is green only if the log holds both a pytest summary line ("N passed …") and `gate exit 0`. A log without both, whether truncated, killed by the timeout, or from a run the wait loop matched in another checkout, means: run the gate again. It is never green.
  - Never end your turn on a background job.
  - The bracket in the pattern is load-bearing. The harness runs each Bash call as `zsh -c "<command>"`, so an unbracketed pattern matches the loop's own shell and never exits.

## Review Focus

These are the five input classes the spec implies but its tests do not name, most likely first. Each one's test is added to the task named.

1. **A sixth clock where the gap prints as 0.0.** Examples are a clock at x = -3.001, where the gap is −0.0039 SE, or one on a clock.
   - Expected: `separation_sentence` raises, and never prints "slower … by 0.0 standard errors".
   - Test: `test_a_gap_that_prints_as_zero_is_refused` (Task 2).
2. **A start that diverges until numpy overflows.**
   - Expected: `solve` raises its one `ValueError`, and no `RuntimeWarning` reaches the build log.
   - Test: `test_a_start_that_does_not_converge_is_refused`, run under `warnings.simplefilter("error")`, including an `overflow` start (Task 1).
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
| `tests/test_site_figure_style.py` | drawing-module and private-builder registration (3); page-7 pins (4) | 3, 4 |
| `scripts/check_site_figures.py`, `tests/test_check_site_figures.py` | page-7 manifests and fixtures | 4 |
| `site/story/how-many-masses.qmd`, `tests/_page_7_sentences.py`, `scripts/check_site_links.py`, `tests/test_generated_assets.py` | the section, its fixtures, its link, the plot inventory | 4 |
| `site/reproduce/reproducibility.qmd`, `tests/test_generated_assets.py` | provenance of the new figure | 5 |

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
    3. `clock_rates(truth, six_clocks())` raising `PhysicsDomainError`: "the truth leaves the weak field";
    4. the same for the world: "the three-mass world leaves the weak field";
    5. max |rate(world) − rate(truth)| at the five clocks ≥ `RESIDUAL_TOLERANCE`: "rate residual";
    6. the rank of the 5×6 Jacobian of the five clocks' potentials with respect to (x₀, x₁, x₂, M₀, M₁, M₂) ≠ 5: "Jacobian has rank". Use `np.linalg.matrix_rank` with its default tolerance.
  - `rate_gaps(setup: Setup, world: MassConfig) -> NDArray[np.float64]`: (`clock_rates(world, six)` − `clock_rates(truth, six)`) / `standard_error`.
  - `impersonate(setup: Setup) -> Impersonator`: `solve`, then `check_world`, then `rate_gaps`.
    - Before `rate_gaps`, it refuses a world whose fixed mass is not the lightest of the three: `ValueError(f"the fixed mass {light_mass:g} is not the lightest: masses {tuple(masses)}")`. The counting sentence says "fixing the lightest mass", and the solver fixes the leftmost one.
    - With `light_mass=0.022` the solve converges to the ordered, valid world with masses 0.022, 0.02033 and 0.03050 (measured), so only this guard catches it.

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

@pytest.mark.parametrize("guess", [(5, 6, 7, 0.1, 0.1), (-1, -5, 3, 0.1, 0.1),
                                   (1e200, -1.8, 3.0, 0.035, 0.03)],
                         ids=["singular", "step_limit", "overflow"])
def test_a_start_that_does_not_converge_is_refused(guess):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="did not converge"):
            solve(setup, guess)

def test_the_solve_needs_exactly_five_clocks():
    four = ClockArray(np.array([[-6.0], [-3.0], [0.0], [3.0]]), track_offset=1.0)
    with pytest.raises(ValueError, match="exactly five clocks"):
        solve(replace(setup, clock_array=four))

def test_an_accepted_world_has_its_own_five_clock_gaps():
    # the middle mass raised by 1.4e-12: residual 9.399e-13, below tolerance
    world = <shipped world with masses[1] + 1.4e-12>
    check_world(setup, world)  # accepted
    six = setup.six_clocks()
    recomputed = (clock_rates(world, six) - clock_rates(setup.truth, six)) / (
        0.005 / np.sqrt(80))
    gaps = rate_gaps(setup, world)
    np.testing.assert_allclose(gaps, recomputed, rtol=1e-6, atol=0)
    assert gaps[1] == pytest.approx(-1.68137e-9, rel=1e-4)
    assert np.all(gaps[:5] != 0)  # kills five literal zeros
```

These starts were measured:
- from the first, Newton's matrix goes singular after three steps;
- the second reaches the step limit;
- the third overflows on its first step, which `np.errstate` keeps silent, and is reported as singular.

Write the guard tests next. Each calls `check_world` and matches its own message, so removing any one guard reddens exactly its test:
  - `test_an_unordered_world_is_refused`, parametrized; each case raises "not ordered":
    - `reversed`: the shipped world with its three (position, mass) pairs reversed;
    - `coincident`: positions (-2, -2, 3) with masses (0.01, 0.035, 0.03). This kills `np.diff(xs) >= 0`.
  - `test_a_world_outside_the_prior_box_is_refused`: the shipped world against each of these boxes, all raising "outside the prior box", so that checking only the mass floor fails:
    - `low_mass`: `((-8.0, 8.0), (0.011, 0.15))`;
    - `high_mass`: `((-8.0, 8.0), (0.005, 0.03))`, where 0.0345 is above the ceiling;
    - `low_position`: `((-2.5, 8.0), (0.005, 0.15))`, where -2.674 is below the floor;
    - `high_position`: `((-8.0, 3.005), (0.005, 0.15))`, which admits the truth's 3 but not the solved 3.0114.
  - `test_the_truth_outside_the_weak_field_is_refused`: `replace(setup, sixth=-2.1)` with the shipped world; "the truth leaves the weak field".
  - `test_the_world_alone_outside_the_weak_field_is_refused`:
    - Use `impersonate(replace(setup, truth=<masses (0.0625, 0.030)>, sixth=-0.925))`; "the three-mass world leaves the weak field".
    - First assert that `clock_rates` of that truth at the six clocks does not raise. The measured truth |2Φ| is 0.0999514, and the world's is 0.1000524.
  - `test_a_residual_above_tolerance_is_refused`, parametrized over a change of +1.8e-12 and of −1.8e-12 to `masses[1]`, the middle mass; "rate residual".
    - First assert, with `clock_rates`, that the largest five-clock |rate difference| is above 1e-12 (measured 1.208e-12 both ways) and that the mean is below it (6.28e-13).
    - Also assert that exactly one clock is above the tolerance.
    - So a mean rule, an `all` rule, and a signed `max` without `abs` each fail one case.
  - `test_a_rank_deficient_solution_is_refused`: `replace(setup, clock_array=ClockArray(np.array([[-6.0], [-3.0], [0.0], [3.0], [3.0]]), track_offset=1.0))` with the shipped world. Its residual is zero and its rank 4; "Jacobian has rank".
  - `test_impersonate_is_deterministic`: two calls give `np.array_equal` positions, masses and gaps.
  - `test_a_fixed_mass_that_is_not_the_lightest_is_refused`:
    - First assert that `check_world` accepts `solve(replace(setup, light_mass=0.022))`.
    - Then assert that `impersonate(replace(setup, light_mass=0.022))` raises "is not the lightest", with the masses in the message. The fixed mass is heavier than the middle one.
    - Second case: the truth's second mass changed to 0.009, with the light mass 0.01. The solve gives the ordered, valid world with masses 0.01, 0.034516 and 0.009083 (measured): the fixed mass is heavier than the right-hand one. It too raises "is not the lightest", which kills a guard that compares only `masses[0] > masses[1]`.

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
  - `_shown(value: float) -> str`, which returns `f"{float(value):.{DISPLAY_DECIMALS}f}"`. It is the one formatter of the world's printed numbers.
  - `world_sentence`:
    - It prints the world's masses and positions, and its total mass, with `_shown`.
    - It reads the truth's masses, positions and total with `:g`.
  - `match_sentence` (Codex's Minor 4: the solved and the displayed precision, kept apart):
    - The solved bound is 10^k, with k = ⌊log₁₀ v⌋ + 1. Here v is the larger of `max(|gaps[:5]|)` and `np.spacing(1.0) / standard_error`.
    - The floor is needed because the shipped gaps are exactly 0.0. Rates lie in [0.5, 1), where binary64 spacing is 2⁻⁵³. `np.spacing(1.0)` is 2⁻⁵², twice that: a conservative floor that still gives the shipped exponent, -12.
    - The exponent is written in superscripts, ⁻⁰¹²³⁴⁵⁶⁷⁸⁹, as `clocks._scale` writes them.
    - The rounded bound is the largest |gap| at the five clocks of the *printed* world, recomputed with `clock_rates`. That world has positions and masses `float(_shown(v))`: the same strings `world_sentence` prints, read back. It is never built with `np.round`.
      - The two can differ. With `light_mass=0.01025`, `:.4f` prints the first mass as 0.0103, and `np.round` gives 0.0102 (measured). The printed world misses by 0.1544 SE, the `np.round` world by only 0.0379.
    - That bound is the next hundredth strictly above the value, printed `:.2f`, so that "less than" holds even when the value is exactly a hundredth. It is computed by the helper `_next_hundredth(value: float) -> float`. The helper floors `Decimal(repr(float(value)))` to hundredths (`quantize(Decimal("0.01"), rounding=ROUND_FLOOR)`), adds `Decimal("0.01")`, and returns the result as a float.
      - A binary formula is not strict: `100 * 0.29` is 28.999999999999996, so `math.floor` gives 0.29 back. The same happens at 0.57 and 0.58.
      - The `float()` is needed because `repr(np.float64(0.0339))` is `'np.float64(0.0339)'` under NumPy 2, which `Decimal` refuses.
    - The observation count is printed as an integer.
  - `separation_sentence`: reads `setup.sixth` (`:g`). The word is "faster" when `gaps[5] > 0` and "slower" otherwise, followed by `abs(gaps[5])` printed `:.1f`.
    - If that magnitude prints as "0.0", the function raises `ValueError` with a message containing "too small to print". A direction word next to a zero would mislead.
    - The shipped gap, 5.2, never comes near this.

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
  - Parametrize: index 2 at 3e-9 gives "less than 10⁻⁸"; index 4 at 4e-7 gives "less than 10⁻⁶"; `exact_power`, index 0 at 1e-9, gives "less than 10⁻⁸"; `negative`, index 3 at −3e-9, gives "less than 10⁻⁸".
- `test_the_bound_reads_the_accepted_worlds_negative_gaps`:
  - Pass `Impersonator(setup, world, rate_gaps(setup, world))` through `match_sentence`, where `world` is Task 1's accepted world with the middle mass raised by 1.4e-12. All five of its gaps are negative, and the largest |gap| is 1.6814e-9 SE.
  - The sentence contains "less than 10⁻⁸".
  - A signed `max` falls back to the floor and prints 10⁻¹², so it fails.
  - A mutant that reads only `gaps[0]`, or that prints a constant, fails a case.
- `test_the_rounded_bound_is_the_printed_worlds`, parametrized over the shipped setup and `replace(setup, light_mass=0.012)` and `replace(setup, light_mass=0.01025)`:
  - Reconstruct the printed world independently in the test. Parse the six numbers out of `world_sentence(imp)` with a regex, convert them with `float`, and compute the largest five-clock |gap| with `clock_rates`.
  - The value is 0.0339 for the shipped setup, 0.0516 for 0.012 and 0.1544 for 0.01025, each to within 1e-4. All three were measured.
  - The expected bound is carried in the parametrization, 0.04, 0.06 and 0.16, with no formula. The 0.01025 case kills an implementation that prints with `:.4f` but bounds with `np.round`, which would print 0.04. Assert that the match sentence ends "by less than {expected}.", and that the bound is greater than the recomputed value. This kills a bound scaled from the shipped one.
  - Assert that the counting sentence contains `f"fixing the lightest mass at {setup.light_mass:g}"`, which is "0.01", "0.012" and "0.01025". This kills a printed constant.
  - Assert that the world sentence begins `f"The world in the figure has masses {expected_first}, "`, with `expected_first` parametrized as "0.0100", "0.0120" and "0.0103". This kills a world sentence that always prints 0.0100.
  - Assert that the world sentence contains `f"its masses add up to {expected_total}, "`, with `expected_total` parametrized as "0.0746", "0.0745" and "0.0746" (measured). The total is summed from the unrounded masses, and only the sum is formatted. This kills a total summed from the printed masses, which gives 0.0744 for 0.012 and 0.0747 for 0.01025.
  - The 0.012 world was measured: masses 0.012, 0.0323427 and 0.0301079 at x = -2.7012, -1.7614 and 3.0155, with residual 0 and rank 5.
- `test_the_rounded_bound_is_strict`, parametrized over (value, expected): (0.0, 0.01), (0.0339, 0.04), (0.04, 0.05), (0.29, 0.30), (0.57, 0.58), (0.58, 0.59), (0.051635868754246785, 0.06) and (`np.float64(0.0339)`, 0.04).
  - The result equals `expected`.
  - Independently of the formula, `value < result <= value + 0.01`. Written as a subtraction, the check would fail: `0.30 - 0.29` is 0.010000000000000009.
- `test_the_sentence_uses_the_strict_bound`. It uses `replace(setup, n_observations=4, noise_std=0.0009475969226180325)` on the shipped world.
  - First assert the precondition independently: the largest four-decimal rate discrepancy at the five clocks, computed with `clock_rates` and divided by the standard error, is exactly `0.04` in binary64. The measured discrepancy is 1.895193845236065e-05 before the division.
  - Then assert that `match_sentence` ends "by less than 0.05.". This kills a sentence that uses `ceil(100 * v) / 100` instead of `_next_hundredth`.
- `test_a_gap_that_prints_as_zero_is_refused`: with `sixth=-3.001`, where the gap is −0.0039 SE, `separation_sentence` raises "too small to print".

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

  Its axes: xlim is `prior_ranges[0]` and ylim is (0, 1.15 × the largest mass of either world). The x label is "position along the track" and the y label is "mass". The legend, one entry for each world's mass marker, sits in the upper right (`loc="upper right"`). The upper left would cross the left cluster: the truth's stem at x = -2 reaches 87% of the panel's height. Measured with that legend at the shipped size, its box spans x 0.49 to 7.67 and mass 0.0447 to 0.0508, clear of the left cluster (x ≤ -1.8) and above the right-hand pair (mass 0.030).

  The overlap treatment for the right-hand masses, about 0.011 apart (`_blob_figures.py` is the precedent): the solved world's marker is a hollow diamond drawn above the truth's smaller filled circle, so both stay visible.

  The right panel, `axes[1]`:

  | gid | artist | look |
  |---|---|---|
  | `band` | `fill_between(prior x range, -1, 1, **_band_style(colors))`, `_band_style` imported from `clocks._figures` | the site's band: `belief` at alpha 0.2, linewidth 0; zorder 0 |
  | `zero` | `axhline(0)` | `threshold`, dashed |
  | `gaps` | `Line2D` marks: the five clocks' (x, gap) | filled squares, `ink`, zorder 3 |
  | `gap-sixth` | `Line2D` marks: (sixth, gaps[5]) | open square, edge `ink`, zorder 3 |

  Its axes: xlim is `prior_ranges[0]`, and ylim is ±max(1.5, 1.15 × max|gaps|). The x label is "position along the track" and the y label is "rate difference (standard errors)".

- [ ] **Step 1: Write the failing tests** in `tests/test_impersonator.py`. They draw inside `style(theme)`, use `one`, `assert_shown`, `opaque_fills_above`, `band_edges` and `off_palette` from `tests/_figure_artists.py`, and close every figure. Parametrize three objects:
  - `faster`: the shipped object;
  - `slower`: the object with `sixth=-3.5`;
  - `perturbed`: `Impersonator(setup, world, rate_gaps(setup, world))`, built from Task 1's accepted world with the middle mass raised by 1.4e-12. Its five-clock gaps are non-zero, about 1e-9 SE.
  - `test_the_figure_has_two_panels_and_the_solved_coordinates`:
    - `len(fig.axes) == 2`, and the size is (7.5, 4.2).
    - The `clocks` xdata equals the five positions and its ydata is zeros. The `sixth-clock` data is ([sixth], [0]).
    - The `truth-stems` segments equal [((x, 0), (x, M))] for the truth.
    - The `impersonator-stems` segments equal the same for the solved world: five stems in all, at the solved coordinates.
    - The mass markers sit at the same (x, M) points.
  - `test_the_right_panel_plots_the_recomputed_signed_gaps[faster|slower|perturbed]`:
    - Recompute the six gaps from `clock_rates` in the test.
    - The `gaps` data and the `gap-sixth` data, concatenated, equal ([five clocks, sixth], recomputed) with `rtol=1e-6, atol=1e-15`. That tolerance is tight enough that plotting five literal zeros fails the `perturbed` case.
    - `np.sign` of the plotted sixth y equals the sign of the recomputed value (+ for faster, − for slower). This kills `abs`.
  - `test_the_band_is_exactly_one_standard_error`:
    - The band has exactly one path.
    - Drop consecutive repeated vertices from it, and a final vertex equal to the first. What remains must be the corners (−8, −1), (8, −1), (8, 1) and (−8, 1) in perimeter order. Any rotation of that cycle passes, and so does its reverse.
    - The shipped `fill_between` gives (−8, 1), (−8, −1), (8, −1), (8, 1), measured, which is a rotation.
    - This kills:
      - a band that narrows in the middle (`fill_between([-8, 0, 8], [-1, 1, -1], 1)`), which has a vertex at x = 0;
      - the crossed band `fill_between([-8, 8], [-1, 1], [1, -1])`, whose cycle (−8, 1), (−8, −1), (8, 1), (8, −1) has the four corners but crosses its own diagonals.
  - `test_every_point_and_the_band_lie_inside_the_axis_limits[faster|slower]` (Codex's Minor 2):
    - On the right panel, every plotted (x, y) lies strictly inside `get_xlim()` and `get_ylim()`, and so does the band's whole y range, −1 to 1. This kills `set_ylim(-2, 2)`, which would clip +5.17.
    - On the left panel, every clock and every mass top lies inside the limits.
  - `test_marks_and_band_are_shown_in_both_themes[light|dark]`:
    - `assert_shown` holds for `band` ("band"); for `truth-masses`, `impersonator-masses`, `clocks`, `sixth-clock`, `gaps` and `gap-sixth` ("marks"); and for both stem sets ("segments").
    - `opaque_fills_above(left, truth_masses) == []`, and likewise for `gaps` and `gap-sixth` on the right.
    - Coordinates alone would survive `set_visible(False)` and an opaque covering marker; these assertions do not.
  - `test_the_encoding_is_the_captions[light|dark]`. It asserts the encoding the caption and the alt text describe, explicitly (`tests/test_blob_figures.py`, around lines 171-184, is the precedent):
    - Every marks artist has `get_markevery() is None`, so no marker is dropped while its coordinates stay.
    - `clocks` and `gaps`: marker `"s"`, face `colors.ink`.
    - `sixth-clock` and `gap-sixth`: marker `"s"`, face `"none"`, edge `colors.ink`, edge width > 0.
    - `truth-masses`: marker `"o"`, face `colors.truth`.
    - `impersonator-masses`: marker `"D"`, face `"none"`, edge `colors.belief_alt`, edge width > 0.
    - Marker sizes and z-orders are not pinned. The caption names shape, fill, and solid against dashed; those are what the test asserts.
    - `truth-stems` is solid in `colors.truth`. `impersonator-stems` is dashed in `colors.belief_alt`: its linestyle dash pattern is not `None`, and the truth's is.
    - For each stem set, `get_linewidths()` has length 1 or one entry per segment, and every entry is > 0. `set_linewidths([1.8, 1.8, 0])` fails.
    - `band`: face colour, as hex, equals `colors.belief`, as `_band_style` gives it. Measured: `#1a6fa3` in light, `#4595cf` in dark. A background-coloured band fails.
    - `zero`: colour `colors.threshold`, dashed.

    Compare colours with `matplotlib.colors.to_hex`.
  - `test_every_identified_artist_has_its_opacity_and_transform[light|dark]`, one generic check over all ten gids the figure tests identify:
    - the gids: `clocks`, `sixth-clock`, `truth-stems`, `truth-masses`, `impersonator-stems` and `impersonator-masses`; and `band`, `zero`, `gaps` and `gap-sixth`.
    - A test helper `_drawn_colours(artist) -> dict[str, NDArray]` returns the RGBA rows of each part the artist draws.
      - For a `Line2D`: `"line"`, from `get_color()`, when its linestyle draws; `"face"`, from `get_markerfacecolor()`, when it has a marker; `"edge"`, from `get_markeredgecolor()`, when it has a marker and an edge width > 0.
      - For a `Collection`: `"face"`, from `to_rgba_array(get_facecolor())`; `"edge"`, from `to_rgba_array(get_edgecolor())`, when any linewidth is > 0.
    - `HOLLOW = {("sixth-clock", "face"), ("gap-sixth", "face"), ("impersonator-masses", "face")}` lists the faces that are hollow by design. Those must have alpha 0. The stems' `LineCollection` draws no face: its face rows are empty.
    - `TRANSLUCENT = {"band": _band_style(colors)["alpha"]}`, which is 0.2, names the one translucent artist, the site's band convention. The band's face rows and its own `get_alpha()` must equal exactly that alpha. Measured: face alpha 0.2, `get_alpha()` 0.2 and linewidth 0, so it draws no edge.
    - Every other drawn part of every other listed artist has alpha 1.0 in every row, and the artist's own `get_alpha()` is `None` or 1.0.
    - Transform: every listed artist's `get_transform()` is its own axes' `transData`, by identity. `OTHER_TRANSFORMS = {"zero": "yaxis"}` is the one listed exception. `axhline` draws in `get_yaxis_transform()` (measured), and `zero` must be exactly that.
    - This one check kills these mutants, each of which earlier rounds found survived the per-artist tests:
      - `set_alpha(1e-9)` on `clocks`, `sixth-clock`, `gaps`, `gap-sixth`, `truth-masses` or `impersonator-masses` (six mutants; Codex measured zero changed pixels for the five it tried, all but `truth-masses`);
      - a stem colour list with alpha 0 on one segment;
      - a band with alpha 1e-9, or with any alpha other than the band style's;
      - `band.set_transform(right.get_xaxis_transform())`, which keeps the band's path, perimeter order, corners, colour and opacity, yet shades the whole panel.
  - `test_the_figure_uses_only_the_palette[light|dark]`: `off_palette(fig, colors) == set()`.

  In `tests/test_site_figure_style.py`:
  - add `"src/clocks/_impersonator.py"` to `LIBRARY_DRAWING_MODULES`;
  - add `"clocks._impersonator"` to `PRIVATE_FIGURE_MODULES`;
  - add `"impersonator_figure": 420` to `PRIVATE_FIGURE_HEIGHTS`;
  - add `"impersonator_figure": lambda: impersonate(demo_setup())` to `PRIVATE_FIGURE_INPUTS`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_impersonator.py tests/test_site_figure_style.py -q -k "figure or panel or band or limits or themes or palette or encoding or identified_artist or drawing or private"`
Expected: `ImportError` for `impersonator_figure`.

- [ ] **Step 3: Implement `impersonator_figure`** as the tables above specify.

- [ ] **Step 4: Run the tests**

Run: the Step 2 command.
Expected: all pass, including `test_library_drawing_code_has_no_unstyled_colour[src/clocks/_impersonator.py]`, `test_every_figure_builder_module_is_scanned` and `test_private_figure_heights_are_the_drawn_ones[impersonator_figure]`.

- [ ] **Step 5: Run the gate, then commit**, with the message "Draw the impersonator: two worlds' masses and their rate gaps".

---

### Task 4: Page 7's new section and its contracts

The page and its manifests change together: `test_manifest_matches_the_source`, `test_alt_manifest_is_each_pages_fig_alt` and `test_deploy_source_counts_add_up_to_each_pages_plots` each tie one to the other.

**Files:**
- Modify: `site/story/how-many-masses.qmd`
- Modify: `scripts/check_site_figures.py`, `scripts/check_site_links.py`
- Modify: `tests/_page_7_sentences.py`, `tests/test_check_site_figures.py`, `tests/test_site_figure_style.py`, `tests/test_generated_assets.py`

**Interfaces:**
- Consumes:
  - Task 1's `demo_setup` and `impersonate`;
  - Task 2's four sentence functions;
  - Task 3's `impersonator_figure`.
- Produces:
  - In `tests/_page_7_sentences.py`:
    - `shipped_impersonator() -> Impersonator`, which is `impersonate(demo_setup())`;
    - `slower_impersonator() -> Impersonator`, which uses `sixth=-3.5`. Its one use is `SENTENCE_LISTS["three_counts"]`, so the sixth-clock pattern is shown to accept "slower" as well as "faster";
    - `sentences(one, two, replay, impersonator) -> list[str]`, which returns eleven sentences in rendered order: the seven as now, then counting, world, match and separation. Its docstring says eleven.
  - In `check_site_figures`, page 7's entries:
    - `EXPECTED_FIGURES` gains a third `Fig("plot", 420)`.
    - `EXPECTED_ALT` gains the alt string below.
    - `EXPECTED_PROSE` gains `_COUNTING, _WORLD, _MATCH, _SIXTH`, for eleven in all. Page 7's figures become plot, clip, plot, plot, so the impersonator is figure 4.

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

In place of the truth's left mass, the three-mass world has two lighter ones
that straddle it and together weigh nearly as much, and its right mass barely
moves. Unlike the split into nearby pieces described above, these two masses
stand well apart. Even so, the three-mass world matches the truth's noise-free
rates at all five original clocks.

No set of readings from these five clocks can make either world fit better
than the other: any dataset is as likely under one world as under the other.
That does not establish a tie in the evidence. Evidence averages the fit over
each model's whole prior, not only at its best world, so the readings can
still move the odds between two masses and three. This comparison does not
tell us why the runs above lean the way they do; it shows only that, at these
clocks, the readings cannot choose between these two worlds.

Where the clocks stand decides which worlds they can tell apart. Here, one
more clock, close to the left mass, breaks the tie between these two worlds.
We have not run the filter with it. And no number of clocks can rule out every
near-split by fit alone: however many clocks we use, the pieces can be put
close enough together to match the readings as closely as we like. To compare
mass counts, we use the evidence, as in
[Occam's razor, automatic](#occams-razor-automatic).
[Where to Put the Clocks](where-to-put-the-clocks.qmd#two-worlds-a-row-cannot-tell-apart)
showed a row of clocks that cannot tell a mass from its mirror image; this is
the same idea on a one-dimensional track.
````

`<CAPTION>` is this text:

> Two worlds that the five clocks cannot tell apart. Left: the track, with the five clocks as filled squares and a candidate sixth clock as an open square; each mass is a stem as tall as the mass, solid with a dot for the two-mass truth and dashed with an open diamond for the three-mass world. Right: at each of the six clocks, the noise-free rate of the three-mass world minus that of the truth, in standard errors of the average of the readings at one clock; the shaded band spans one standard error either side of zero.

`<ALT>` is this text, and it is also page 7's third `EXPECTED_ALT` string:

> Two panels side by side. The left panel has position along the track across and mass up. Five clocks are filled squares on the axis and a candidate sixth clock is an open square. Two solid stems topped with dots mark the two masses of the truth; three dashed stems topped with open diamonds mark the three masses of the other world: two lighter masses either side of the left mass of the truth, and one almost on top of its right mass. The right panel has position along the track across and, up, the rate of the three-mass world minus that of the truth in standard errors, with a shaded band from minus one to plus one. The points at the five clocks sit at zero; the point at the sixth clock lies far above the band.

Neither holds a digit, an apostrophe or a markup character, so the prose-number guard needs no new row.

The `#occams-razor-automatic` link is same-page: `check_site_links.py` skips it (`_resolve_href` returns `None` for a bare fragment), so it needs no `CONTRACT` row, and the link count stays 35. The id is the one Quarto gives the "Occam's razor, automatic" heading (read from a rendered page 7: `id="occams-razor-automatic"`). Task 6 follows the link by eye.

- [ ] **Step 1: Write the fixture helpers, then the failing tests.**

Both test modules build their sentence lists at import time, so write `tests/_page_7_sentences.py` first: `shipped_impersonator`, `slower_impersonator`, and the eleven-sentence `sentences`, as the Interfaces block defines them. The tests below can then be collected.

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
  - `_page_7_section("A third world that fits as well")` equals the list of its six blocks, whitespace-folded. `_body_paragraphs` empties the cells and groups text by blank lines, so the blocks are:
    1. the counting expression;
    2. the three expressions, together;
    3. the paragraph contrasting the world with the split into nearby pieces;
    4. the evidence paragraph;
    5. the remedy paragraph with its two links;
    6. the closing `The [last page](...)` paragraph.
  - In `_visible_paragraphs`: `_read_count(everything, "exact split") == 0`, `_read_count(everything, "near-split") == 1`, `_read_count(everything, "rule out") == 1`, `_read_count(everything, "no number of clocks") == 1` and `_read_count(everything, "by fit alone") == 1`. So the one "rule out" is the bounded claim, it keeps its qualifier, and no second overclaim joins it. These counts were measured with `_read_count` on the new copy; the page has none of these phrases today.
  - Pin the plot cell's two captions and two alts to `<CAPTION>` and `<ALT>` with `_option_entries`.
- New `test_page_7_impersonator_copy_follows_the_solution`. On `impersonate(demo_setup())`, it binds each word claim of the fixed copy, the caption and the alt:
  - "five clocks": five clocks in the setup.
  - "two lighter ones that straddle it": both of the world's first two masses are below the truth's first mass, and x₀ < true x₀ < x₁.
  - "together weigh nearly as much": |M₀ + M₁ − true M₀| < 0.002. Measured: 0.01 + 0.03452028 = 0.04452, against 0.045, a difference of 0.00048.
  - "these two masses stand well apart": x₁ − x₀ > 0.5. Measured: 0.855.
  - "its right mass barely moves": |x₂ − true x₁| < 0.05 and |M₂ − true M₁| < 0.001, with the truth's masses indexed from 0. Measured: 0.0114 and 0.000078.
  - "close to the left mass": |sixth − true x₀| is smaller than the distance from the truth's left mass to every one of the five clocks. Measured: 0.25, against 1 for the nearest clock, at -3.
  - "sit at zero" and "matches the truth's noise-free rates at all five original clocks": |gaps[:5]| < 1e-6.
  - "lies far above the band" and "breaks the tie between these two worlds": `gaps[5] > 3`.
- New `test_impersonator_patterns_refuse_malformed_numbers`, parametrized over (index, old, new) on `SENTENCE_LISTS["unanimous_first"]`:
  - (8, "0.0345", "0.035");
  - (9, "10⁻¹²", "1e-12");
  - (9, "0.04", "0.0339");
  - (10, "5.2", "5.17");
  - (10, "faster", "quicker").

  Each malformed sentence fails `REAL_PROSE[PAGE_7_HTML][index].fullmatch`, and the original passes it.

In `tests/test_check_site_figures.py`, at the page-7 fixtures:
- `ALTS` gains a third string, `"The three-mass world, clock by clock."`. `PAGE_7_FIGURES` gains a third `Fig("plot", 420)`.
- `UNANIMOUS_FIRST` and `UNANIMOUS_SECOND` both pass `shipped_impersonator()` as the fourth argument of `sentences`.
- `_paragraphs` returns five groups: `found[:3]`, `found[3:4]`, `found[4:7]`, `found[7:8]` and `found[8:]`.
- The fixture builds the last two groups as `<p>{counting}</p>{plot 3 light}{plot 3 dark}<p>{world match separation}</p>`, after the two-mass paragraph and before `extra`.
- The wrapper builder's strict `zip` runs over six entries: indices `(1, 1, 2, 2, 3, 3)`, themes `("light", "dark") * 3` and `alts`. The default `alts` gains `ALTS[2], ALTS[2]`.
- Each of the five explicit four-entry tuples of `test_page_7_alt_text` gains `ALTS[2], ALTS[2]` at its end. Its expected failures are unchanged: figure 3 is still the second plot, and the new plot is figure 4.
- Tests that pass paragraph pieces pass all five, taking the last two from `_paragraphs(UNANIMOUS_FIRST)[3:]`. Their expected failures are unchanged.
- `_two_mass_edit(edit)` edits only the two-mass sentences, `found[4:7]`. It returns `_paragraphs(found)` with group 2 replaced by `<p>{' '.join(edit(found[4:7]))}</p>\n`; the other groups are kept as built.
  - A deletion therefore no longer shifts the counting sentence into the two-mass paragraph, and a swap no longer drops the four new sentences.
  - So `test_page_7_prose_defects` keeps its five expected diagnostics exactly.
- `test_the_wrong_number_of_alt_strings` is parametrized over `[2, 4]` and expects `f"{PAGE_7}: {count} alt strings for 3 plots"` (Codex's Minor 3).

In `tests/test_generated_assets.py`: `DEPLOY_SOURCE_COUNTS["story/how-many-masses.html"]` becomes `(0, 0, 0, 3)`, with the comment `# the two study plots; the impersonator`, and the totals become `(4, 5, 2, 8)`.

- [ ] **Step 2: Run them to see them fail**

Run: `uv run pytest tests/test_site_figure_style.py tests/test_check_site_figures.py tests/test_generated_assets.py -q -k "page_7 or PAGE_7 or prose or alt or manifest or impersonator or deploy"`
Expected: no collection error, but these failures:
- `test_impersonator_patterns_refuse_malformed_numbers` fails with `IndexError`, since the page's prose manifest holds only seven patterns;
- the remaining assertion failures name the third plot, the six-block section and the eleven patterns (`len(REAL_PROSE[PAGE_7_HTML]) == 7`, a `zip(..., strict=True)` length mismatch).

All of these clear in Step 3.

- [ ] **Step 3: Implement**: the page text above, the four patterns and the manifest entries, and the link row.

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -q` (foreground, `timeout: 600000`).
Expected: all pass. That includes `test_prose_numbers_are_bound[story/how-many-masses.qmd]`, `test_manifest_matches_the_source`, `test_alt_manifest_is_each_pages_fig_alt`, `test_page_7_new_prose_makes_no_exact_claim` and `test_each_hand_off_sentence_is_present`. The existing page-7 pins pass unchanged.

- [ ] **Step 5: Run the gate, then commit**, with the message "Add page 7's third world that fits as well".

---

### Task 5: Provenance on the Reproducibility page

**Files:**
- Modify: `site/reproduce/reproducibility.qmd`, in the "Model-comparison runs." paragraph
- Modify: `tests/test_generated_assets.py`, in `test_current_prose_identifies_corrected_assets_and_honest_model_results`

**Interfaces:**
- Consumes: `LIGHT_MASS` and `SIXTH_CLOCK` from Task 1.

- [ ] **Step 1: Write the failing test.** In the provenance assertions:
  - "The page's two figures and their spread summaries" becomes "The page's two strip charts and their spread summaries".
  - Add an assertion that the whitespace-folded provenance contains this text: `f"The page's third plot, a three-mass world whose noise-free rates match the two-mass truth's at the five clocks, is a noise-free solve of the demo's equations, with no inference run: the lightest mass is fixed at {LIGHT_MASS:g}, the solve is Newton's method from a fixed start (`src/clocks/_impersonator.py`), and the sixth clock it is compared at stands at x = {SIXTH_CLOCK:g}."`

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_generated_assets.py -q -k honest_model_results`
Expected: an `AssertionError` on the "strip charts" text.

- [ ] **Step 3: Edit the page.**
  - Make the "two strip charts" change.
  - Append the new sentence as the paragraph's last sentence, after "…extra decimal places as certainty.". The `.qmd` holds the literal values `0.01` and `-2.25`; only the test formats its expected text from `LIGHT_MASS` and `SIXTH_CLOCK`.
  - Add no inline Python expression to this page. Its inline expressions are pinned to `POPULATION_EXPRESSIONS` (`_assert_population_order` in `tests/test_site_figure_style.py`).
  - Say "third plot", not "third figure": the figure manifest counts the clip too, which makes the new plot page 7's fourth figure in document order.
  - The page's claim counts (`EXPECTED_CLAIMS`) read "twin", "ridge", "label-switching" and "surviving-worlds" a fixed number of times, so the new sentence must use none of them.

- [ ] **Step 4: Run the test and the claims suites**

Run: `uv run pytest tests/test_generated_assets.py tests/test_check_site_claims.py tests/test_check_site_copies.py -q`
Expected: all pass.

- [ ] **Step 5: Run the gate, then commit**, with the message "Name page 7's third figure on the Reproducibility page".

---

### Task 6: Render the site and run the three checks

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

- [ ] **Step 3: Read the rendered section.** In `site/_output/story/how-many-masses.html`, under `section#a-third-world-that-fits-as-well`, the four computed sentences read as `SHIPPED` in Task 2. Both renderings of the figure show the band, the five zero points and the sixth point above the band. The page-4 link reaches "Two worlds a row cannot tell apart", and the in-page link reaches "Occam's razor, automatic".

- [ ] **Step 4: Check the left cluster by eye, in both themes.** In the light and the dark rendering, the legend touches none of the left panel's stems or markers. Around x = -2, the truth's solid stem and dot and the three-mass world's two dashed stems and open diamonds can each be told apart, and the right-hand pair shows both the dot and the diamond.

- [ ] **Step 5: Run the full gate** (`ruff format --check`, `ruff check`, `pytest`). There is nothing to commit unless Steps 1-4 found a fix.

---

## Order and dependencies

Tasks 1 → 2 → 3 build the module in sequence. Task 4 needs Tasks 1-3. Task 5 needs Task 1. Task 6 runs last.
