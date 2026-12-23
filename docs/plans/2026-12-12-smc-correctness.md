# SMC correctness fixes: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Status: revision 6 (2026-12-12). Codex plan round 5 on `da18513`: SOUND
ENOUGH TO IMPLEMENT, with two Minor findings; an independent Fable reading:
no Critical or Important, five Minor, and the mutation campaign judged
over-built. Revision 6 simplifies the campaign on the controller's ruling:
Task 8 is a fast acceptance run (about 6 minutes, the inference-facing test
files) that gates the PR, from a script of about 100 lines with an exact
mutant table; Task 9 runs the same mutants once against the whole suite,
for information. Also: the low-evidence model moves last in the shift test
(Codex Minor 1; Minor 2 lapses with `--only`); the cap is called defensive
and mutant 6 is dropped; the collapse test starts from a spread cloud that
resampling collapses; the glossary links the diagnostics section; the
production lines the mutants edit are pinned; and `estimate()`'s docstring
notes that it sorts the cloud.

Revision 5 took in Codex plan round 4 on
`ca49c04` (1 Important, 4 Minor, all verified and accepted): the first
passing baseline's test and skip sets are fixed for a SHA's campaign and a
retry's baseline must match them; a self-test needs every required case;
the distinct test covers last-occurrence deduplication; the equal-evidence
test passes a NumPy input; the detached check requires exit status 1.

Revision 4 took in Codex plan round 3 on
`71cec69` (3 Important, 5 Minor, all verified and accepted): each attempt's
junit file is deleted before launch; exit codes must agree with failures
and skipped tests must match the baseline; the report path carries the
SHA; the standalone `--self-test` form is declared; the harness refuses an
attached HEAD; Task 5's first run expects four failures; and two
assertions pin `distinct` against first-occurrence deduplication and the
evidence mapping's Python `float` values.

Revision 3 took in Codex plan round 2 on
`c1a12ba` (NOT SOUND ENOUGH TO IMPLEMENT; round-1 findings 1-9 addressed;
5 Important on the harness and 3 Minor, all verified and accepted): the
harness runs only in a detached mutation worktree pinned to `--sha`, checks
HEAD and cleanliness around every run, judges completeness from junit test
IDs against the baseline, restores each mutant from its recorded bytes in
one protected operation, self-tests its classifier, and merges retries by
SHA; the controller has a recovery check; the stable spread test pins
`distinct == 2`; a zero-draw double and mutant 28 cover the lower endpoint.

Revision 2 took in Codex plan round 1 on
`3ef41a0` (NOT SOUND ENOUGH TO IMPLEMENT; 5 Important, 5 Minor, all verified
and accepted): the mutation campaign runs the whole suite, slow tests
included, in a self-monitoring harness (Tasks 8 and 9); `converged()` and
the method page no longer overstate what a collapsed cloud does or what
bisection guarantees; the spanning-evidence test is expected to fail first;
the missing failure demonstrations are mutants; test 2 pins its residuals;
the evidence tests assert the whole returned mapping; the numerical prose is
scoped; `distinct`'s type is checked wherever it is forwarded.

Revision 1 folded in every finding that came with the spec's two approvals,
each as a test, a value or pinned wording:

- Codex round 4, Minor 1-5: the filter-level assertion (Task 1), the
  interior-and-trailing-zeros fixture (Task 1), the residual-specific case
  and the docstring qualification (Task 1), the capped cumulative sum
  (Task 1), the stale references (fixed in the spec, `5ce6282`).
- Gemini, Important 1: method-page and glossary wording (Task 7).
  Important 2: shift-by-maximum, log-space and NaN-position tests (Task 3).
  Important 3: the single-index mutant, killed by Codex's fixture (Task 1).
  Gemini's own fixture, `[1/7]*7 + [0, 0]` with nine draws, is not used:
  measured, the residual resampler passes it under the single-index mutant,
  and all three pass it under the `count_nonzero - 1` mutant.
  Important 4: the `5e-324` weight (replacing the spec's `2**-40`, which a
  `weights > 1e-15` mutant passes) and the stable spread cloud (Task 5).
  Minor 1, 6 (location, README scope) and 7: fixed in the spec. Minor 2:
  Task 1. Minor 3: Task 1. Minor 4: priors pinned and Python-float shift
  (Task 3). Minor 5: whitespace folding and split keys (Task 7). Minor 6
  (underflow assertions, spelling): Tasks 6 and 7. Minor 8: Task 5.

Every numerical value below was recomputed with the library at `4f8147d`
(measured) unless marked otherwise.

**Goal:** Make the particle filter's tests and documentation say only what is
true, fix model probabilities and zero-weight resampling, and add a distinct
particle count that can see impoverishment.

**Architecture:** All library changes are in `src/clocks/inference.py`: one
new private helper for the resamplers' cumulative sum, a rewritten
`ModelComparison.evidence()`, a `distinct` entry in `estimate()` and
`converged()`, and docstrings. Tests go next to the code they cover. Site
prose changes on two method pages and the README, guarded by new entries in
`scripts/check_site_links.py`'s banned-phrase table.

**Tech Stack:** Python 3.12+, numpy, scipy, pytest, ruff, uv; Quarto for the
site.

**Spec:** `docs/plans/2026-12-12-smc-correctness-design.md`, revision 4,
approved. Read it before any task. Where the plan and the spec differ, the
spec wins, except where this plan states a reviewer finding that overrides
the spec's example values.

## Global Constraints

- uv only: `uv run …`, never bare `python` or `pip`.
- No replay archive is re-recorded. The replay gate (`tests/test_replays.py`,
  slow tests included) and `tests/test_model_study.py` pass within their
  tolerances.
- `infer()` results, history entries, the demo CLI printout and the archive
  schema are unchanged. `distinct` is reachable through `pf.estimate()`,
  `pf.converged()` and `ModelComparison.estimate()` only.
- No algorithm changes beyond Tasks 1 and 3: no log-weight state, no change
  to `_next_beta`'s search, no rejuvenation or proposal tuning.
- New site sentences quote no numbers (computed-prose convention). Site prose
  uses US spelling ("centered", "normalizes").
- The three banned phrases ("the largest next exponent", "All normalization
  is done in log space", "meaningfully alive") appear in no current-facing
  prose: `README.md`, `docs/` outside `plans/`, `superpowers/`, `audits/`,
  `site/**/*.qmd`, `src/clocks/**/*.py`, `scripts/**/*.py`.
- No absolute local path, name or email in a committed file.
- Commits: one per task, message passed with a quoted heredoc
  (`git commit -F - <<'MSG'`), ending with a `Co-Authored-By:` line for the
  model that wrote the commit. Before each commit, run
  `uv run ruff format --check .` and `uv run ruff check .` in a separate call
  from the commit. Never `git stash`.
- Every `git` step starts with an explicit `cd` into the worktree.
- Long runs (an implementer's full-suite run): run pytest in the foreground
  with `timeout: 600000`; if it needs longer, wait in a bounded foreground
  loop,
  `until ! pgrep -f '[u]v run --frozen pytest' >/dev/null; do sleep 10; done; tail -20 <log>`,
  and call again; never end a turn on a background job. The Task 9
  whole-suite mutation run is not an implementer's run: the controller
  launches it in the background from the main session.

## Review Focus

1. All weight on one particle, zeros on both sides: every resampler returns
   that index, at the endpoint draw and at ordinary draws (Task 1,
   `test_single_positive_weight_is_always_selected`).
2. Log evidences at opposite ends of the float range, `(-1e308, 1e308)`: the
   posterior is `(0, 1)` with no NumPy overflow warning (Task 3,
   `test_model_posterior_tolerates_evidences_spanning_the_float_range`).
3. A comparison of one model: posterior `{1: 1.0}` when finite, `ValueError`
   when `-inf` (Task 3, `test_model_posterior_of_a_single_model` and the
   rejection parametrization).
4. The motivating case through the real update path: a spread cloud with
   one dominant weight is resampled onto one hypothesis; ESS reports `N`
   before and after while `distinct` falls from `N` to 1 (Task 5,
   `test_distinct_sees_a_collapse_that_ess_cannot`).
5. `distinct` is a Python `int`, and `ModelComparison.estimate()` carries it
   (Task 5, `test_distinct_counts_whole_rows_that_carry_weight`).

---

### Task 1: Never resample a zero-weight particle

**Files:**
- Modify: `src/clocks/inference.py:99-139` (resamplers; new helper above
  `_systematic_indices`)
- Test: `tests/test_inference.py`

**Interfaces:**
- Produces: `_cumulative_weights(weights: NDArray[np.float64]) -> NDArray[np.float64]`
  in `clocks.inference`, called by `_systematic_indices` and
  `_stratified_indices` on the validated weights in place of
  `np.cumsum(...)` plus `cumulative[-1] = 1.0`. `_residual_indices` is
  unchanged and inherits the fix through `_systematic_indices`.

- [ ] **Step 1: Write the failing tests** in `tests/test_inference.py`.
  Import `ParticleFilter` from `clocks.inference` and `Observation` from
  `clocks.types`; the `_cumulative_weights` import arrives with its test in
  Step 2. Add an RNG double beside `_EndpointRng`:

```python
class _EndpointMoveRng(_EndpointRng):
    """Endpoint uniforms, zero MH displacement, and MH draws that accept."""

    def normal(self, size: tuple[int, int]) -> NDArray[np.float64]:
        return np.zeros(size)

    def random(self, size: int) -> NDArray[np.float64]:
        return np.full(size, 0.5)
```

  And a zero-draw double, for the lower endpoint:

```python
class _ZeroUniformRng:
    """RNG double returning the smallest legal uniform value, zero."""

    def uniform(self, size: int | None = None) -> float | NDArray[np.float64]:
        return 0.0 if size is None else np.zeros(size)
```

  Tests (parametrize over `RESAMPLERS` unless noted):

```python
def test_trailing_zero_weight_is_never_selected_at_the_endpoint(
    helper: Resampler,
) -> None:
    weights = np.array([1 / 7] * 7 + [0.0])
    assert np.cumsum(weights)[6] < 1.0  # premise: the sum rounds below one
    indices = helper(weights, 8, _EndpointRng())
    np.testing.assert_array_equal(indices, [0, 1, 2, 3, 4, 5, 6, 6])

def test_interior_and_trailing_zero_weights_are_never_selected(
    helper: Resampler,
) -> None:
    # Codex round 4: kills "repair only the final two entries" (selects 8),
    # "repair only the last positive index" (selects 9) and
    # "last positive = count_nonzero - 1" (selects 6).
    weights = np.array([1 / 7] * 6 + [0.0, 1 / 7, 0.0, 0.0])
    indices = helper(weights, 8, _EndpointRng())
    np.testing.assert_array_equal(indices, [0, 1, 2, 3, 4, 5, 7, 7])

def test_residual_draws_its_remainder_only_from_positive_fractions() -> None:
    # Not parametrized. Every weight is positive, but the fractional
    # remainders are [1/7]*7 + [0]; before the fix the eighth draw is a
    # copy of index 7, whose remainder is zero.
    weights = np.array([1 / 56] * 7 + [7 / 8])
    indices = _residual_indices(weights, 8, _EndpointRng())
    np.testing.assert_array_equal(indices, [7] * 7 + [6])

def test_cumulative_weights_stay_sorted_and_end_at_one() -> None:
    # Not parametrized.
    weights = np.array([1 / 9] * 9 + [2.0**-60, 0.0, 0.0])
    assert np.cumsum(weights)[8] > 1.0  # premise: the sum overshoots early
    cumulative = _cumulative_weights(weights)
    assert np.all(np.diff(cumulative) >= 0.0)
    assert cumulative.max() == 1.0
    assert np.all(cumulative[9:] == 1.0)
    assert np.all(_cumulative_weights(np.array([1 / 7] * 7 + [0.0]))[6:] == 1.0)

@pytest.mark.parametrize(
    "rng_factory",
    [_EndpointRng, _ZeroUniformRng, lambda: np.random.default_rng(3)],
    ids=["endpoint", "zero", "seeded"],
)
def test_single_positive_weight_is_always_selected(
    helper: Resampler, rng_factory: Callable[[], object]
) -> None:
    indices = helper(np.array([0.0, 0.0, 1.0, 0.0]), 5, rng_factory())
    np.testing.assert_array_equal(indices, [2] * 5)

def test_residual_fraction_draw_at_zero_skips_a_zero_fraction() -> None:
    # Not parametrized. Remainders [0, 0.5, 0.5]: a zero draw must land on
    # index 1, not on index 0, whose remainder is zero (side="left" picks 0).
    weights = np.array([0.5, 0.25, 0.25])
    indices = _residual_indices(weights, 2, _ZeroUniformRng())
    np.testing.assert_array_equal(indices, [0, 1])

@pytest.mark.parametrize("method", ["systematic", "stratified", "residual"])
def test_update_never_resamples_a_zero_weight_particle(method: str) -> None:
    initial = np.array([[0.0]] * 7 + [[40.0]])
    pf = ParticleFilter(
        8,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        resampling=method,
        ess_target=7 / 8,
        rng=_EndpointMoveRng(),
    )
    pf.update(Observation(np.array([0.0]), 0.0))
    assert pf.last_diagnostics.tempering_stages == 1
    assert pf.last_diagnostics.mh_proposals == 16  # resampling happened
    np.testing.assert_array_equal(pf.state.particles, np.zeros((8, 1)))
```

  (The weights after resampling are uniform `0.125` before and after the fix,
  so the assertion is on the particles, not the weights; the moves are zero,
  so a particle at 40 can only come from resampling.)

- [ ] **Step 2: Run them and see them fail.** Add
  `test_cumulative_weights_stay_sorted_and_end_at_one` and its import last,
  after this run.

  Run: `uv run pytest tests/test_inference.py -q`
  Expected: the endpoint, interior, residual and filter-level tests fail
  (index 7 or 9 selected; a particle at 40 remains);
  `test_single_positive_weight_is_always_selected` and
  `test_residual_fraction_draw_at_zero_skips_a_zero_fraction` already pass
  (guards; Task 8's mutants 7 and 28 show them failing).
  After adding the cumulative test: collection fails with an `ImportError`
  for `_cumulative_weights`.

- [ ] **Step 3: Implement `_cumulative_weights`**, verbatim (Task 8's mutants
  edit these exact lines; validated weights always have a positive entry).
  Use it in `_systematic_indices` and `_stratified_indices` in place of
  their two `cumulative` lines:

```python
def _cumulative_weights(weights: NDArray[np.float64]) -> NDArray[np.float64]:
    """Cumulative weights, exactly one from the last positive weight onward.

    A sum that rounds below one before trailing zero weights leaves a gap
    through which the largest legal draw selects a zero-weight particle.
    Residual resampling inherits this through its systematic draw of the
    fractional remainders, which can end in zeros even when every weight is
    positive. The cap at one is defensive: it keeps the array sorted, as
    ``searchsorted`` requires, when the sum rounds above one early. No legal
    draw depends on it, since every entry at one or above exceeds every draw.
    """
    cumulative = np.minimum(np.cumsum(weights), 1.0)
    last_positive = int(np.flatnonzero(weights)[-1])
    cumulative[last_positive:] = 1.0
    return cumulative
```

- [ ] **Step 4: Run the tests and see them pass**

  Run: `uv run pytest tests/test_inference.py -q`
  Expected: all pass (the existing endpoint tests included).

- [ ] **Step 5: Commit** (`src/clocks/inference.py`, `tests/test_inference.py`).

---

### Task 2: Correct the two centering regression tests

**Files:**
- Modify: `tests/test_smc_rigorous.py:960-1018` (`_echolocation_style_filter`,
  `test_huge_constant_log_likelihood_preserves_nonuniform_weights`) and
  `:1286-1307` (`test_zero_weight_particle_does_not_erase_the_survivors_weights`)

**Interfaces:** none; test-only.

- [ ] **Step 1: Replace `_echolocation_style_filter` with `_unit_noise_pair_filter() -> ParticleFilter`**:
  two particles `[[-1.0], [1.0]]`; batch forward model writes the particle
  into channel 0 and `0.0` into channel 1 (predictions `(-1, 0)` and
  `(1, 0)`); `noise_std=1.0`, `ess_target=0.8`,
  `rng=np.random.default_rng(0)`, zero log prior. Docstring: "Two particles
  predicting (-1, 0) and (1, 0) at unit noise. The inputs the second
  observation's symmetry depends on (the predictions and that observation)
  are exactly representable."

- [ ] **Step 2: Rewrite test 1** (same name). Docstring, verbatim:

```python
    """A likelihood equal across particles must not erase their prior weights.

    The second observation misses both particles by exactly one noise width
    in its first channel, in opposite directions, and by 1.5e8 noise widths
    in its second, so its likelihood is exactly equal for the two particles
    and exact Bayes leaves their weights where the first observation put
    them. The shared log likelihood is about -1.125e16, where the float
    spacing is 2.0, so ``log(weights) + delta * likelihood`` without
    centering quantizes the order-one log weights away: with the centering
    removed (``_centering_shift`` returning 0.0) the weights come back
    0.5/0.5.

    ``test_constant_unlikely_observation_keeps_equal_weights_and_finite_evidence``
    cannot catch this: it starts from uniform weights, whose collapse is
    indistinguishable from the correct answer.
    """
```

  Body:

```python
    pf = _unit_noise_pair_filter()
    first = pf.update(Observation(np.array([0.2, 0.0]), 0.0))
    expected_first = np.array([1.0, np.exp(0.4)]) / (1.0 + np.exp(0.4))
    np.testing.assert_allclose(first.weights, expected_first, rtol=1e-12)
    evidence_after_first = pf.log_evidence

    unlikely = Observation(np.array([0.0, 1.5e8]), 1.0)
    # Premises: the residuals are equal channel by channel, before squares
    # are summed, and the summed likelihood is where one float step is 2.0.
    residual = pf.forward_model_batch(pf.state.particles) - unlikely.rates
    assert abs(residual[0, 0]) == abs(residual[1, 0]) == 1.0
    assert residual[0, 1] == residual[1, 1] == -1.5e8
    shared = pf._observation_log_likelihood(pf.state.particles, unlikely)
    assert shared[0] == shared[1] < -1e16
```

  then the existing second update and its four assertions, unchanged.

- [ ] **Step 3: Rewrite test 2** (same name, same `_weightless_prediction_filter`
  and first update with its assertions). Docstring, verbatim:

```python
    """The centering shift must come from particles that still carry weight.

    The first observation misses particle 0 by 1e9 noise widths and separates
    the survivors 0.599/0.401. The second misses particle 0 by (4e8, 1) and
    both survivors by (6e8, 1), so particle 0's likelihood is the array
    maximum and the survivors' likelihoods are exactly equal. In exact
    arithmetic particle 0's relative weight after both observations is about
    e**(-4e17): positive, but far below the smallest binary64 value, so its
    correctly rounded weight is zero; and the survivors' ratio is unchanged.
    The computed weights may differ from that by one ulp. Centering on every
    particle instead of the weighted ones leaves the survivors' centered
    likelihoods near -1e17, rounds their order-one log weights away, and
    returns (0, 0.5, 0.5).
    """
```

  After the first update:

```python
    second_observation = Observation([4e8, 1.0], 1.0)
    # Premises, before squares are summed: particle 0 misses by (4e8, 1) and
    # both survivors by (6e8, 1), so particle 0 is the array maximum.
    residual = np.abs(pf.state.particles - second_observation.rates)
    np.testing.assert_array_equal(residual, [[4e8, 1.0], [6e8, 1.0], [6e8, 1.0]])
    likelihood = pf._observation_log_likelihood(pf.state.particles, second_observation)
    assert likelihood[1] == likelihood[2] < likelihood[0]
    second = pf.update(second_observation)
    assert second.weights[0] == 0.0
    np.testing.assert_allclose(second.weights[1:], first.weights[1:], rtol=1e-12)
```

- [ ] **Step 4: Run them and see them pass**

  Run: `uv run pytest tests/test_smc_rigorous.py -q -k "huge_constant or zero_weight_particle_does_not"`
  Expected: 2 passed.

  Their failure demonstrations are Task 8's mutants 1 and 2 (measured at
  `4f8147d`: second weights `[0.5, 0.5]` and `[0, 0.5, 0.5]`); do not
  mutate the source here.

- [ ] **Step 5: Commit** (`tests/test_smc_rigorous.py`).

---

### Task 3: Model probabilities that sum to one

**Files:**
- Modify: `src/clocks/inference.py:900-911` (`ModelComparison.evidence`)
- Test: `tests/test_smc_rigorous.py` (after
  `test_model_comparison_combines_evidence_with_model_prior`)

**Interfaces:**
- Produces: `ModelComparison.evidence() -> ModelComparisonResult`, signature
  unchanged; `log_evidence` values are Python floats equal to each filter's
  `log_evidence`; raises `ValueError` as below.

- [ ] **Step 1: Write the failing tests.** Helper:
  `_comparison_with_evidence(log_evidence: Sequence[float], prior: Sequence[float] | None = None) -> ModelComparison`,
  keys `1..n`, each filter as in the existing test (two particles at zero,
  `log_evidence` assigned), `model_prior` built from `prior` when given.
  Tests (`approx` below means `pytest.approx(..., abs=1e-12)` unless stated):

  | Test | log evidence | prior | assertions |
  |---|---|---|---|
  | `test_model_posterior_returns_the_prior_for_equal_enormous_evidences` | `(np.float64(-1e18), -1e18)` (a NumPy input, so the `float` conversion is exercised) | `(0.25, 0.75)` | posterior approx `{1: 0.25, 2: 0.75}`; sum approx 1; `result["log_evidence"] == {1: -1e18, 2: -1e18}`; `all(type(value) is float for value in result["log_evidence"].values())` |
  | `test_model_posterior_depends_only_on_evidence_differences`, first comparison | `(-1e16 - 2.0, -1e16)` | `(0.25, 0.75)` | premise `(-1e16 - 2.0) - (-1e16) == -2.0`; posterior approx `{1: 0.043164532979996256, 2: 0.9568354670200038}`; `result["log_evidence"] == {1: -1e16 - 2.0, 2: -1e16}` (today about `(0.01832, 1.0)`) |
  | same test, second comparison | `(-2.0, 0.0)` | `(0.25, 0.75)` | posterior approx the same mapping |
  | `test_model_posterior_gives_an_impossible_model_exactly_zero` | `(-inf, -1e18, -1e18)` | `(0.5, 0.125, 0.375)` | `posterior[1] == 0.0`; `[2]`, `[3]` approx `0.25`, `0.75`; sum approx 1; `result["log_evidence"] == {1: -inf, 2: -1e18, 3: -1e18}` (today `(0, 1, 1)`) |
  | `test_model_posterior_shifts_by_the_largest_evidence` | `(0.0, 0.0, -1e18)` (the low model last) | `(0.125, 0.375, 0.5)` | `posterior[3] == 0.0`; `[1]`, `[2]` approx `0.25`, `0.75`; `result["log_evidence"] == {1: 0.0, 2: 0.0, 3: -1e18}` (a shift by the smallest finite evidence, or by the largest model number's evidence, gives `(1, 1, 0)`) |
  | `test_model_posterior_normalizes_in_log_space_for_extreme_priors`, first comparison | `(0.0, -745.0)` | `(5e-324, 1.0)` | posterior `pytest.approx(..., rel=1e-9)` `{1: 0.6364358988983844, 2: 0.36356410110155896}` (direct `exp`/sum after the shift gives `(0.5, 0.5)`) |
  | same test, second comparison | `(0.0, -746.0)` | `(5e-324, 1.0)` | posterior `pytest.approx(..., rel=1e-9)` `{1: 0.8263430324888247, 2: 0.1736569675111634}` (direct `exp`/sum gives `(1, 0)`) |
  | `test_model_posterior_tolerates_evidences_spanning_the_float_range` | `(-1e308, 1e308)` | uniform | under `warnings.simplefilter("error")`: posterior `== {1: 0.0, 2: 1.0}` |
  | `test_model_posterior_of_a_single_model` | `(-5.0,)` | none | posterior `== {1: 1.0}` |

  And `test_model_comparison_rejects_unusable_evidence`, parametrized over
  `(log_evidence, shown)`:
  `((-inf, -inf), "{1: -inf, 2: -inf}")`, `((-1.0, nan), "{1: -1.0, 2: nan}")`
  (NaN in a non-first slot: Python `max([-1.0, nan])` is `-1.0`),
  `((nan, -1.0), "{1: nan, 2: -1.0}")`, `((-1.0, inf), "{1: -1.0, 2: inf}")`,
  `((-inf,), "{1: -inf}")`, with ids `all-minus-inf`, `nan-second`,
  `nan-first`, `plus-inf`, `single-minus-inf`; asserts
  `pytest.raises(ValueError)` and `shown in str(error.value)`.

- [ ] **Step 2: Run them and see them fail**

  Run: `uv run pytest tests/test_smc_rigorous.py -q -k model_`
  Expected: the equal, near-equal, impossible-model, spanning and rejection
  tests fail against today's code (the spanning test on NumPy's
  "overflow encountered in subtract" warning, measured); the shift,
  log-space and single-model tests pass already (they guard the new code
  against Task 8's mutants).

- [ ] **Step 3: Implement**, verbatim (Task 8's mutants edit these exact
  lines). NaN is checked elementwise, not through `max`; `value - shift` is
  a Python-float subtraction, so `-1e308 - 1e308` is `-inf` with no NumPy
  warning; `-inf` models come out exactly `0.0`, and the returned
  `log_evidence` keeps every model:

```python
    def evidence(self) -> ModelComparisonResult:
        log_evidence = {k: float(pf.log_evidence) for k, pf in self.filters.items()}
        values = list(log_evidence.values())
        unusable = any(math.isnan(value) or value == math.inf for value in values)
        if unusable or all(value == -math.inf for value in values):
            raise ValueError(
                "cannot compare models: every log evidence must be finite or -inf, "
                f"with at least one finite; got {log_evidence}"
            )
        shift = max(value for value in values if math.isfinite(value))
        log_joint = np.array(
            [
                (log_evidence[k] - shift) + math.log(self.model_prior[k])
                for k in log_evidence
            ]
        )
        log_norm = float(logsumexp(log_joint))
        posterior = {
            k: float(math.exp(value - log_norm))
            for k, value in zip(log_evidence, log_joint, strict=True)
        }
        return {"log_evidence": log_evidence, "posterior": posterior}
```

- [ ] **Step 4: Run the tests and see them pass**

  Run: `uv run pytest tests/test_smc_rigorous.py -q -k model_`
  Expected: all pass, including the existing combination test.

- [ ] **Step 5: Commit** (`src/clocks/inference.py`, `tests/test_smc_rigorous.py`).

---

### Task 4: `_next_beta` promises a qualifying exponent, not the largest

**Files:**
- Modify: `src/clocks/inference.py:371` (`_next_beta` docstring)
- Test: `tests/test_smc_rigorous.py:434-446`

**Interfaces:** none new.

- [ ] **Step 1: Edit the existing test.** Rename
  `test_next_beta_hits_target_ess_and_evidence_identity` to
  `test_next_beta_hits_target_ess` and delete its last assertion
  (`log_increment == approx(logsumexp(<same expression>))`).

- [ ] **Step 2: Write the new tests.** Helper
  `_reference_ess(weights, log_likelihood, beta) -> float`: normalize
  `np.log(weights) + beta * log_likelihood` with `logsumexp`, return
  `1 / sum(p**2)`. Module constant for the starting weights,
  `_UNEVEN_START = np.array([1.0, 1.0, math.exp(-6.0)]) / (2.0 + math.exp(-6.0))`,
  bound to `w` in each test; target `1.6`, starting exponent `0.0`.

```python
def test_next_beta_meets_the_target_where_ess_is_not_monotonic() -> None:
    log_likelihood = np.array([-20.0, -8.0, 0.0])
    # Premise: ESS 2.005, 1.271, 2.000, 1.266 at 0, 0.5, 0.75, 1.
    assert _reference_ess(w, log_likelihood, 0.5) < 1.6
    assert _reference_ess(w, log_likelihood, 0.75) >= 1.6
    assert _reference_ess(w, log_likelihood, 1.0) < 1.6
    beta = _next_beta(w, log_likelihood, 0.0, target_ess=1.6)
    assert 0.0 < beta < 1.0
    assert _reference_ess(w, log_likelihood, beta) == pytest.approx(1.6, abs=1e-9)

def test_next_beta_takes_the_full_step_when_it_meets_the_target() -> None:
    log_likelihood = np.array([-15.0, -6.0, 0.0])
    assert _reference_ess(w, log_likelihood, 0.5) < 1.6  # premise: 1.123
    assert _reference_ess(w, log_likelihood, 1.0) >= 1.6  # premise: 2.000
    assert _next_beta(w, log_likelihood, 0.0, target_ess=1.6) == 1.0
    # Bisection alone would return 0.12499.
```

- [ ] **Step 3: Run them**

  Run: `uv run pytest tests/test_smc_rigorous.py -q -k next_beta`
  Expected: all pass (the behaviour is already right; Task 8's mutants 17
  and 18 show the new tests failing).

- [ ] **Step 4: Replace the docstring**, verbatim:

```python
    """Choose an exponent at which the reweighted ESS meets the target.

    The full step to 1 is taken when it meets the target; otherwise
    bisection searches for a qualifying exponent and raises ``RuntimeError``
    if it cannot make positive progress. ESS need not be monotonic in the
    exponent, so the result is not necessarily the largest that qualifies.
    """
```

- [ ] **Step 5: Commit** (`src/clocks/inference.py`, `tests/test_smc_rigorous.py`).

---

### Task 5: A distinct particle count, and an honest `converged()`

**Files:**
- Modify: `src/clocks/inference.py:402-414` (`Estimate`, `ConvergenceInfo`),
  `:811-847` (`estimate`, `converged`)
- Create: `tests/test_particle_diagnostics.py`

**Interfaces:**
- Produces: `Estimate["distinct"]: int` and `ConvergenceInfo["distinct"]: int`
  (Python `int`): the number of distinct particle rows, whole rows compared,
  among particles with weight `> 0`. `converged()` copies it from
  `estimate()`. `ModelComparison.estimate()` carries it unchanged.

- [ ] **Step 1: Write the failing tests** in the new file. Helper
  `_filter_at(clouds: list[list[list[float]]]) -> ParticleFilter`: a
  two-particle one-parameter filter (zeros prior sampler, identity forward
  model, unit noise, zero log prior) whose `_history` is replaced by
  `ParticleState(np.array(cloud), uniform weights, i)` for each cloud and
  whose `_state` is the last of them.

```python
def test_distinct_counts_whole_rows_that_carry_weight() -> None:
    particles = np.array([[1, 2], [1, 2], [1, 3], [4, 2], [4, 5]], dtype=float)
    weights = np.array([0.25, 0.25, 0.5, 5e-324, 0.0])
    assert weights.sum() == 1.0  # premise: a valid ParticleState
    pf = ParticleFilter(
        5,
        lambda rng, n: particles.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
    )
    pf._state = ParticleState(particles, weights, 0)
    distinct = pf.estimate()["distinct"]
    assert distinct == 3 and type(distinct) is int
    forwarded = pf.converged()["distinct"]
    assert forwarded == 3 and type(forwarded) is int
    from_comparison = ModelComparison({1: pf}).estimate(1)["distinct"]
    assert from_comparison == 3 and type(from_comparison) is int
    # One copy of (1, 2) is weightless, the other is not: deduplicating
    # first and reading only the first (or last) occurrence's weight gives 2.
    for duplicated in ([0.0, 0.5], [0.5, 0.0]):
        weights = np.array([*duplicated, 0.5, 5e-324, 0.0])
        pf._state = ParticleState(particles, weights, 0)
        assert pf.estimate()["distinct"] == 3
```

  (On the original weights `[0.25, 0.25, 0.5, 5e-324, 0]`: counting
  positive weights or all unique rows gives 4; deduplicating on either
  coordinate gives 2; treating any weight up to `1e-15`, or
  `np.isclose(w, 0)`, as zero gives 2; counting distinct positive weight
  values gives 3, so the stable spread test pins that mutant: 1, not 2. On
  the two exchanged arrangements, first- and last-occurrence deduplication
  each give 2 on one of them.)

  `_StillRng` in the same file: `uniform(size=None)` returns `0.25` (or a
  full array), `normal(size)` zeros, `random(size)` `0.5`, the shape of
  `_ZeroMoveRng` in `tests/test_smc_rigorous.py`.

  The resampling step itself makes the collapse here: eight distinct
  particles, one at 0 and seven at 10 to 16, observe 0 at unit noise. All
  eight weights stay positive (the smallest is about `2.6e-56`), so eight
  distinct rows carry weight entering resampling, but ESS rounds to exactly
  1, which meets the target `1/8 * 8`: one full stage, then resampling (ESS
  at or below the target) copies the particle at 0 eight times, and the
  zero MH moves keep the copies. Measured at `b7ed10d`: positive-weight
  rows 8 entering resampling; ESS 8.0 before and after; distinct rows 8
  before, 1 after; `estimate()["distinct"]` raises `KeyError` today.

```python
def test_distinct_sees_a_collapse_that_ess_cannot() -> None:
    initial = np.array([[0.0]] + [[10.0 + k] for k in range(7)])
    pf = ParticleFilter(
        8,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        ess_target=1 / 8,
        rng=_StillRng(),
    )
    before = pf.estimate()
    assert before["ess"] == 8.0 and before["distinct"] == 8
    pf.update(Observation(np.array([0.0]), 0.0))
    assert pf.last_diagnostics.mh_proposals == 16  # premise: it resampled
    after = pf.estimate()
    assert after["ess"] == 8.0  # ESS reports a full, healthy cloud ...
    assert after["distinct"] == 1  # ... of one hypothesis

def test_converged_accepts_a_stable_collapsed_cloud() -> None:
    info = _filter_at([[[1.0], [1.0]]] * 10).converged()
    assert info["converged"] is True and info["estimates_stable"] is True
    assert info["distinct"] == 1

def test_converged_rejects_a_stable_spread_cloud() -> None:
    info = _filter_at([[[0.0], [1.0]]] * 10).converged()
    assert info["estimates_stable"] is True
    assert info["converged"] is False
    assert info["distinct"] == 2  # one distinct weight value, two particles

def test_converged_rejects_a_drifting_collapsed_cloud() -> None:
    clouds = [[[1.0 + 0.002 * t], [1.0 + 0.002 * t]] for t in range(10)]
    info = _filter_at(clouds).converged()
    assert bool(np.all(info["per_param_converged"])) is True
    assert info["estimates_stable"] is False
    assert info["converged"] is False
```

- [ ] **Step 2: Run them and see them fail**

  Run: `uv run pytest tests/test_particle_diagnostics.py -q`
  Expected: four fail with `KeyError: 'distinct'` (the two distinct tests,
  the collapsed-cloud test, and the stable spread test, which now asserts
  `distinct`); the drift test passes (a guard for Task 8's mutant 24).

- [ ] **Step 3: Implement.** Add `distinct: int` to both TypedDicts. Two
  lines verbatim, which Task 8's mutants edit: in `estimate()`'s returned
  dict,
  `            "distinct": len(np.unique(particles[weights > 0], axis=0)),`
  and in `converged()`'s, `            "distinct": estimate["distinct"],`.
  Docstrings, verbatim:

```python
    def estimate(self) -> Estimate:
        """Weighted mean and standard deviation, ESS, and distinct particles.

        ``ess`` is ``1 / sum(w**2)``. Resampling resets it to N and it counts
        every copy of a duplicated particle separately, so it cannot see a
        cloud collapsed onto a few hypotheses. ``distinct`` counts the
        distinct particle rows, compared whole, that carry positive weight;
        computing it sorts the weighted rows (``np.unique``), O(N log N) on
        every call.
        """
```

```python
        """Report whether the cloud is concentrated and its mean is stable.

        A concentration-and-stability heuristic, not a convergence proof: a
        stable, fully collapsed cloud can also satisfy it. ``distinct`` is
        reported alongside so a caller can see that case.
        """
```

- [ ] **Step 4: Run the tests and see them pass**

  Run: `uv run pytest tests/test_particle_diagnostics.py tests/test_replay.py tests/test_api.py -q`
  Expected: all pass.

- [ ] **Step 5: Commit** (`src/clocks/inference.py`, `tests/test_particle_diagnostics.py`).

---

### Task 6: Document the numerical limits, and pin the known one

**Files:**
- Modify: `src/clocks/inference.py:1` (module docstring), `:331-332`
  (`_tempered_log_weights` docstring), `README.md:43-48`
- Test: `tests/test_smc_rigorous.py` (after
  `test_zero_weight_particle_does_not_erase_the_survivors_weights`)

**Interfaces:** none.

- [ ] **Step 1: Write the limitation test** (passes today; it pins documented
  behaviour so a future log-weight state must update it deliberately):

```python
def test_known_limitation_a_weight_rounded_to_zero_never_recovers() -> None:
    """Binary64 linear weights between observations cannot revive a particle.

    Five particles predict 0 and one predicts 4, at unit noise. After 100
    observations of 0 and 100 of 4, exact Bayes restores equal weights. The
    stored sixth weight instead reaches zero at observation 93 and stays
    there, with no resampling and no residual above 4 noise widths. Carrying
    log weights in the filter state would fix this and must change this test.
    """
    initial = np.array([[0.0]] * 5 + [[4.0]])
    pf = ParticleFilter(
        6,
        lambda rng, n: initial.copy(),
        lambda p: p,
        1.0,
        log_prior_density=lambda p: np.zeros(len(p)),
        forward_model_batch=lambda p: p,
        rng=np.random.default_rng(0),
    )
    sixth: list[float] = []
    for index in range(200):
        rate = 0.0 if index < 100 else 4.0
        state = pf.update(Observation(np.array([rate]), float(index)))
        assert pf.last_diagnostics.mh_proposals == 0  # never resampled
        sixth.append(state.weights[5])
    assert sixth[91] > 0.0  # observation 92 (measured: 4.575e-321)
    assert all(weight == 0.0 for weight in sixth[92:])
    np.testing.assert_allclose(pf.state.weights[:5], 0.2, rtol=1e-12)
```

- [ ] **Step 2: Run it**

  Run: `uv run pytest tests/test_smc_rigorous.py -q -k known_limitation`
  Expected: 1 passed.

- [ ] **Step 3: Replace the module docstring**, verbatim:

```python
"""Adaptive tempered resample-move SMC for static parameter inference.

Numerical limits. Two binary64 effects are documented rather than fixed.

Within one observation, a particle's log likelihood is a Gaussian
normalizing term minus half the sum of its squared scaled residuals over the
channels, and that sum is formed in binary64. A channel with a large squared
residual can absorb smaller differences between particles in the other
channels. How large depends on the difference: residuals of 1 and 1.2 noise
widths in one channel become indistinguishable beside a common residual of
1.5e8 in another; residuals of 0 and 2**-15 become indistinguishable beside
one of 4096, though residuals of 1 and 1 + 2**-15 do not.

Across observations, the filter state keeps binary64 linear weights. Each
stage builds centered log weights, computes its log evidence increment with
log-sum-exp, and normalizes back to binary64 weights. A weight rounded to
zero cannot recover through later reweighting, even when later data would
restore it in exact arithmetic; resampling draws only from the surviving
particles. This needs no large residual: with five particles predicting 0
and one predicting 4 at unit noise, the sixth weight reaches zero at the
93rd of 100 observations of 0, and 100 observations of 4 do not bring it
back. Carrying log weights in the state would remove this limit.
"""
```

- [ ] **Step 4: Replace in `_tempered_log_weights`'s docstring** the sentence
  "A particle rounded to zero there is gone for good, since resampling drops
  it." with: "A particle rounded to zero there cannot recover through later
  reweighting, and resampling draws only from the surviving particles (see
  the module docstring's numerical limits)."

- [ ] **Step 5: Replace `README.md` lines 43-48** ("For accepted stages, …
  every finite population completes.") with, verbatim:

```markdown
At each accepted stage, the rounding guarantee is relative to the binary64 log
weights handed to the normalizer: exact subnormal weights are rounded
nearest-even, and a narrow near-normal strip can also change. Ordinary weights
remain approximate. The guarantee does not reach back past those log weights:
summing squared residuals in binary64 can lose small differences between
particles, and a weight rounded to zero cannot recover through later
reweighting (see the numerical limits in the `clocks.inference` module
docstring). If the
strict precision cap cannot settle a required rounding decision,
`ParticleFilter.update` raises `WeightRoundingUndecided` and rolls the update
back. Do not blindly retry unchanged inputs; correct rounding does not promise
that every finite population completes.
```

- [ ] **Step 6: Run the affected tests**

  Run: `uv run pytest tests/test_smc_rigorous.py tests/test_site_prose_contract.py -q`
  Expected: all pass.

- [ ] **Step 7: Commit** (`src/clocks/inference.py`, `README.md`, `tests/test_smc_rigorous.py`).

---

### Task 7: Site wording and its guards

**Files:**
- Modify: `scripts/check_site_links.py:39-103`,
  `site/method/the-particle-filter.qmd:46-49,58,127,196-204`,
  `site/method/notation-and-glossary.qmd:115-117`
- Test: `tests/test_site_prose_contract.py`

**Interfaces:**
- Consumes: Tasks 4 and 6 removed the phrase from `inference.py`.
- Produces: `_prose_claim_failures` matches whitespace-insensitively.

- [ ] **Step 1: Write the failing test**:

```python
def test_prose_contract_catches_line_wrapped_stale_claims(tmp_path: Path) -> None:
    page = tmp_path / "site" / "method" / "page.qmd"
    page.parent.mkdir(parents=True)
    page.write_text(
        "The filter chooses the largest next\nexponent.\n\n"
        "All normalization is\n  done in log space.\n\n"
        "ESS says how many particles are meaningfully\n  alive.\n",
        encoding="utf-8",
    )
    assert check_site_links._prose_claim_failures(tmp_path) == [
        "site/method/page.qmd: 'the largest next exponent' "
        "(ESS need not be monotonic; the exponent meets the target)",
        "site/method/page.qmd: 'all normalization is done in log space' "
        "(weights are stored as binary64 between stages)",
        "site/method/page.qmd: 'meaningfully alive' "
        "(ESS measures how evenly weight is spread; it cannot see duplicates)",
    ]
```

- [ ] **Step 2: Run it and see it fail**

  Run: `uv run pytest tests/test_site_prose_contract.py -q`
  Expected: the new test fails (empty list).

- [ ] **Step 3: Implement.** Append to `FORBIDDEN_CURRENT_CLAIMS`, keys split
  with `+` because the script scans itself, all lower case:

```python
    "the largest " + "next exponent": (
        "ESS need not be monotonic; the exponent meets the target"
    ),
    "all normalization is done " + "in log space": (
        "weights are stored as binary64 between stages"
    ),
    "meaningfully " + "alive": (
        "ESS measures how evenly weight is spread; it cannot see duplicates"
    ),
```

  In `_prose_claim_failures`, replace
  `        text = path.read_text(encoding="utf-8").casefold()` with, verbatim
  (Task 8's mutant 27 reverts it),
  `        text = " ".join(path.read_text(encoding="utf-8").casefold().split())`.
  Claims contain single spaces only.

- [ ] **Step 4: Edit `site/method/the-particle-filter.qmd`.** Replace lines
  46-49 (through "would be too sharp.") with, verbatim:

```markdown
At a stage with exponent $\beta$, the filter takes the whole remaining
step, $\beta' = 1$, when the reweighted effective sample size still meets
the configured target `ess_target * N`. Otherwise bisection searches for
an exponent $\beta' < 1$ at which it does, and the update raises an error
if the search cannot make positive progress. The effective sample size need
not be monotonic in the exponent, so $\beta'$ is an exponent that meets the
target, not necessarily the largest one. With
```

  (the existing "$\ell_i = \log p(y_t\mid\theta_i)$," line follows). Replace
  line 58's first sentence, "All normalization is done in log space.", with,
  verbatim:

```markdown
Each stage builds centered log weights and computes its log evidence
increment with log-sum-exp. It normalizes the shifted exponentials and
stores the resulting binary64 weights; a weight small enough to be
subnormal is instead rounded correctly from its log weight, or the update
raises `WeightRoundingUndecided` and rolls back. A weight rounded to zero
cannot recover through later reweighting; resampling draws only from the
surviving particles.
```

  (the "Completed independent Gaussian observations …" sentences follow
  unchanged). Give the section that holds the figure and the diagnostics
  callout an id: line 127, `## Watch tempering and ESS`, becomes
  `## Watch tempering and ESS {#sec-diagnostics}`. In the "What the
  diagnostics can and cannot show" callout, insert after its first
  paragraph, verbatim:

```markdown
The ESS in the figure above is $1/\sum_i w_i^2$. Resampling resets it to
$N$, and it counts every copy of a duplicated particle separately, so it
cannot see a cloud that has collapsed onto a few hypotheses.
`pf.estimate()["distinct"]` counts the distinct particles that still carry
weight. `pf.converged()` reports the same count; its own test of
concentration and stability can also be passed by a stable, fully collapsed
cloud.
```

- [ ] **Step 5: Edit the glossary entry** (lines 115-117) to, verbatim:

```markdown
- [**Effective sample size**]{#term-ess} — $1/\sum_i w_i^2$; how evenly the
  weight is spread across the particles. Resampling resets it to $N$, and it
  counts every copy of a duplicated particle separately, so it cannot see
  duplicates; the distinct count from `estimate()` can
  ([The Particle Filter](the-particle-filter.qmd#sec-diagnostics)).
```

- [ ] **Step 6: Run the tests and see them pass**

  Run: `uv run pytest tests/test_site_prose_contract.py tests/test_story_structure.py -q`
  Expected: all pass, including `test_repository_current_prose_contract_is_clean`.

- [ ] **Step 7: Render and check the site** (the controller supplies the
  Quarto binary; never commit its path):

  Run: `cd site && uv run --frozen quarto render`, then from the repo root
  `uv run --frozen python scripts/check_site_links.py`,
  `uv run --frozen python scripts/check_site_figures.py`,
  `uv run --frozen python scripts/check_site_story.py`.
  Expected: render succeeds; the link check prints
  "Current-prose contract OK: … 23 stale claims checked." and
  "Link contract OK: 34 rows checked."; the other two exit 0.

- [ ] **Step 8: Commit** (the script, the two pages, the test).

---

### Task 8: Mutation acceptance (the PR's gate)

Since `e8930c2` the script is authoritative for the runner's behaviour; it
hardens the description below: untracked files are always shown, a failed
restore exits 3, unreadable junit gives NO RESULT, a timeout kills the
process group, the import guard checks exact file paths, an empty
`must_redden` is refused, and the types are tightened.

**Files:**
- Create: `docs/plans/2026-12-12-smc-correctness-mutants.py` (a one-off
  script kept with the plan, like `2026-11-28-how-many-masses-probe.py`;
  stdlib only; about 100 lines; outside the prose contract's scan)

**Interfaces:**
- Consumes: the exact lines Tasks 1, 3, 5 and 7 pin, and the test names of
  Tasks 1-7.
- Produces, for Task 9, run from inside a mutation worktree:
  `uv run --frozen python docs/plans/2026-12-12-smc-correctness-mutants.py --sha <40-char SHA> --out <absolute dir> [--whole-suite]`.
  Exit 0: both baselines passed and every mutant was KILLED; 1: a mutant
  SURVIVED or gave NO RESULT; 2: refused to start or a baseline failed; 3:
  a source file could not be restored.

- [ ] **Step 1: Copy the mutant table into the script**, verbatim. Each entry
  is `(number, name, path, old, new, must_redden)`; `old` must occur exactly
  once in `path`; a `must_redden` entry matches a junit testcase whose name
  equals it or starts with it followed by `[`, and every entry must match a
  failed testcase. Numbers are kept from earlier revisions; 6 (the cap) was
  dropped because no legal draw depends on the cap. The table is fenced by
  `# fmt: off` / `# fmt: on`: formatting it would split mutants 14 and 27
  into lines over 88 characters.

```python
# fmt: off
INFERENCE = "src/clocks/inference.py"
LINKS = "scripts/check_site_links.py"
SHIFT = "        shift = max(value for value in values if math.isfinite(value))\n"
DISTINCT = '            "distinct": len(np.unique(particles[weights > 0], axis=0)),\n'
CONVERGED = '            "converged": bool(np.all(per_param_converged)) and stable,\n'
SHORTCUT = "    if ess_at(1.0) >= target_ess:\n        return 1.0\n"
CENTER = "    supported = log_likelihood[base_log_weights > -np.inf]\n"
SYSTEMATIC = (
    "    positions = (rng.uniform() + np.arange(n_draws)) / n_draws\n"
    "    positions = np.minimum(positions, _UNIT_INTERVAL_MAX)\n"
    '    indices = np.searchsorted(cumulative, positions, side="right")\n'
)
TRAILING = "test_trailing_zero_weight_is_never_selected_at_the_endpoint"
INTERIOR = "test_interior_and_trailing_zero_weights_are_never_selected"
FRACTIONS = "test_residual_draws_its_remainder_only_from_positive_fractions"
UPDATE = "test_update_never_resamples_a_zero_weight_particle"
SINGLE = "test_single_positive_weight_is_always_selected"
EQUAL = "test_model_posterior_returns_the_prior_for_equal_enormous_evidences"
DIFFERENCES = "test_model_posterior_depends_only_on_evidence_differences"
IMPOSSIBLE = "test_model_posterior_gives_an_impossible_model_exactly_zero"
DISTINCT_TEST = "test_distinct_counts_whole_rows_that_carry_weight"

MUTANTS = (
    (1, "no centering", INFERENCE, CENTER, "    return 0.0\n" + CENTER,
     ("test_huge_constant_log_likelihood_preserves_nonuniform_weights",)),
    (2, "center on every particle", INFERENCE, CENTER,
     "    supported = log_likelihood\n",
     ("test_zero_weight_particle_does_not_erase_the_survivors_weights",)),
    (3, "old cumulative sum", INFERENCE,
     "    cumulative = np.minimum(np.cumsum(weights), 1.0)\n"
     "    last_positive = int(np.flatnonzero(weights)[-1])\n"
     "    cumulative[last_positive:] = 1.0\n",
     "    cumulative = np.cumsum(weights)\n    cumulative[-1] = 1.0\n",
     (TRAILING, INTERIOR, FRACTIONS, UPDATE)),
    (4, "repair one index", INFERENCE, "    cumulative[last_positive:] = 1.0\n",
     "    cumulative[last_positive] = 1.0\n    cumulative[-1] = 1.0\n",
     (INTERIOR,)),
    (5, "last positive by count", INFERENCE,
     "    last_positive = int(np.flatnonzero(weights)[-1])\n",
     "    last_positive = int(np.count_nonzero(weights)) - 1\n", (INTERIOR,)),
    (7, "compressed residual copies", INFERENCE,
     "    deterministic = np.repeat("
     "np.arange(len(weights_array), dtype=np.intp), counts)\n",
     "    positive = counts[counts > 0]\n"
     "    deterministic = np.repeat("
     "np.arange(len(positive), dtype=np.intp), positive)\n",
     (SINGLE,)),
    (8, "no evidence shift", INFERENCE, SHIFT, "        shift = 0.0\n",
     (EQUAL, DIFFERENCES, IMPOSSIBLE)),
    (9, "shift only equal evidences", INFERENCE, SHIFT,
     "        finite = [value for value in values if math.isfinite(value)]\n"
     "        shift = finite[0] if len(set(finite)) == 1 else 0.0\n",
     (DIFFERENCES,)),
    (10, "no shift beside -inf", INFERENCE, SHIFT,
     SHIFT + "        if -math.inf in values:\n            shift = 0.0\n",
     (IMPOSSIBLE,)),
    (11, "shift by the smallest", INFERENCE, SHIFT, SHIFT.replace("max", "min"),
     ("test_model_posterior_shifts_by_the_largest_evidence",)),
    (12, "normalize by exp and sum", INFERENCE,
     "        log_norm = float(logsumexp(log_joint))\n"
     "        posterior = {\n"
     "            k: float(math.exp(value - log_norm))\n"
     "            for k, value in zip(log_evidence, log_joint, strict=True)\n"
     "        }\n",
     "        raw = np.exp(log_joint)\n"
     "        posterior = {\n"
     "            k: float(value / raw.sum())\n"
     "            for k, value in zip(log_evidence, raw, strict=True)\n"
     "        }\n",
     ("test_model_posterior_normalizes_in_log_space_for_extreme_priors",)),
    (13, "validate through max", INFERENCE,
     "        unusable = any("
     "math.isnan(value) or value == math.inf for value in values)\n"
     "        if unusable or all(value == -math.inf for value in values):\n",
     "        if not math.isfinite(max(values)):\n",
     ("test_model_comparison_rejects_unusable_evidence[nan-second]",)),
    (14, "refuse one model", INFERENCE,
     "        values = list(log_evidence.values())\n",
     "        values = list(log_evidence.values())\n"
     "        if len(values) == 1:\n"
     '            raise ValueError(f"need two or more models; got {log_evidence}")\n',
     ("test_model_posterior_of_a_single_model",)),
    (15, "shift in NumPy", INFERENCE,
     "        log_joint = np.array(\n"
     "            [\n"
     "                (log_evidence[k] - shift) + math.log(self.model_prior[k])\n"
     "                for k in log_evidence\n"
     "            ]\n"
     "        )\n",
     "        log_joint = np.array(values) - shift + np.log(\n"
     "            [self.model_prior[k] for k in log_evidence]\n"
     "        )\n",
     ("test_model_posterior_tolerates_evidences_spanning_the_float_range",)),
    (16, "drop -inf evidence", INFERENCE,
     '        return {"log_evidence": log_evidence, "posterior": posterior}\n',
     "        kept = {k: v for k, v in log_evidence.items() if v > -math.inf}\n"
     '        return {"log_evidence": kept, "posterior": posterior}\n',
     (IMPOSSIBLE,)),
    (17, "no full-step shortcut", INFERENCE, SHORTCUT, "",
     ("test_next_beta_takes_the_full_step_when_it_meets_the_target",)),
    (18, "always the full step", INFERENCE, SHORTCUT, "    return 1.0\n",
     ("test_next_beta_meets_the_target_where_ess_is_not_monotonic",)),
    (19, "count positive weights", INFERENCE, DISTINCT,
     '            "distinct": int(np.count_nonzero(weights > 0)),\n',
     (DISTINCT_TEST,)),
    (20, "unique rows ignoring weight", INFERENCE, DISTINCT,
     '            "distinct": len(np.unique(particles, axis=0)),\n',
     (DISTINCT_TEST,)),
    (21, "first coordinate only", INFERENCE, DISTINCT,
     '            "distinct": len(np.unique(particles[weights > 0][:, 0])),\n',
     (DISTINCT_TEST,)),
    (22, "weights above 1e-15", INFERENCE, DISTINCT,
     DISTINCT.replace("weights > 0", "weights > 1e-15"), (DISTINCT_TEST,)),
    (23, "forward np.int64", INFERENCE,
     '            "distinct": estimate["distinct"],\n',
     '            "distinct": np.int64(estimate["distinct"]),\n',
     (DISTINCT_TEST,)),
    (24, "no stability term", INFERENCE, CONVERGED,
     '            "converged": bool(np.all(per_param_converged)),\n',
     ("test_converged_rejects_a_drifting_collapsed_cloud",)),
    (25, "stability alone", INFERENCE, CONVERGED,
     '            "converged": stable,\n',
     ("test_converged_rejects_a_stable_spread_cloud",)),
    (26, "flush subnormal weights", INFERENCE,
     "            weights, log_increment = "
     "_normalize_log_weights(candidate_log_weights)\n",
     "            weights, log_increment = "
     "_normalize_log_weights(candidate_log_weights)\n"
     "            weights[weights < 2.0**-1022] = 0.0\n",
     ("test_known_limitation_a_weight_rounded_to_zero_never_recovers",)),
    (27, "no whitespace folding", LINKS,
     '        text = " ".join(path.read_text(encoding="utf-8").casefold().split())\n',
     '        text = path.read_text(encoding="utf-8").casefold()\n',
     ("test_prose_contract_catches_line_wrapped_stale_claims",)),
    (28, "searchsorted left", INFERENCE, SYSTEMATIC,
     SYSTEMATIC.replace('side="right"', 'side="left"'),
     (SINGLE, "test_residual_fraction_draw_at_zero_skips_a_zero_fraction")),
)
# fmt: on
```

  The acceptance files, measured at `da18513` before the new tests (the
  twelve existing ones: 768 passed, 10 deselected, in 12.2 s, 12.8 s wall;
  about 810 with Tasks 1-7's tests), are the inference-facing test files,
  including the non-slow replay gate:

```python
ACCEPTANCE_FILES = (
    "tests/test_inference.py",
    "tests/test_smc_rigorous.py",
    "tests/test_particle_diagnostics.py",
    "tests/test_site_prose_contract.py",
    "tests/test_smc_api.py",
    "tests/test_api.py",
    "tests/test_weight_normalization.py",
    "tests/test_weight_filter.py",
    "tests/test_replays.py",
    "tests/test_replay.py",
    "tests/test_model_study.py",
    "tests/test_acceptance_echolocation_3d.py",
    "tests/test_acceptance_multi_mass_2d.py",
)
```

- [ ] **Step 2: Write the runner**, in this order:
  1. Guards, run before the first run and after every run: `git rev-parse
     HEAD` equals `--sha`; `git symbolic-ref -q HEAD` exits exactly 1
     (detached); `git status --porcelain` is empty. Failing before the first
     run is exit 2, after a run exit 3.
  2. Environment for every subprocess: the caller's, minus `PYTEST_ADDOPTS`
     and `PYTHONPYCACHEPREFIX`, plus `PYTHONDONTWRITEBYTECODE=1` and
     `CLOCKS_REQUIRE_NODE=1`.
  3. Import guard, after `scripts/check_normalizer_mutations.py:28-48`:
     `uv run --frozen python -c` printing `clocks.inference.__file__` and
     `clocks._weight_normalization.__file__`; both must resolve inside the
     worktree's `src/clocks/`, or exit 2.
  4. A run: delete `<out>/<label>.xml` if present; `subprocess.run` of
     `uv run --frozen pytest -q -p no:cacheprovider -rf --junitxml=<out>/<label>.xml`
     plus `ACCEPTANCE_FILES`, or plus `-m "slow or not slow"` with
     `--whole-suite`; output to `<out>/<label>.log`; `timeout=900`, or
     `7200` with `--whole-suite` (a timeout is NO RESULT). From the junit
     file read the testcase count, the error count (the testsuite's
     `errors` plus `error` elements) and the failed testcase names.
  5. Opening baseline: exit 0, a junit file, zero errors and zero failures,
     or exit 2. Its testcase count is the reference.
  6. Each mutant: remove every `__pycache__` outside `.venv`; read the
     target's bytes; `old` must occur once (otherwise exit 2); then in one
     `try`/`finally`: write the mutant, `compile(source, path, "exec")`,
     run; and in the `finally`, write the recorded bytes back, read them,
     compare, and rerun the guards (exit 3 on any mismatch).
  7. A mutant run is complete only if its junit file exists, its testcase
     count equals the reference, it has zero errors, and its exit code
     agrees with the junit failures (exit 1 with at least one failed
     testcase, or exit 0 with none). Verdict: KILLED if complete, exit 1,
     and every `must_redden` entry matches a failed test; SURVIVED if
     complete otherwise; NO RESULT if not complete (naming why).
  8. Closing baseline, as the opening one, with the same testcase count.
  9. Write `<out>/mutants-<sha12>-<acceptance|whole-suite>.md`: one row per
     mutant with number, name, verdict, the number of failed tests, and
     every failed test's name; print one line per mutant as it finishes.

- [ ] **Step 3: Lint and commit the script**: `uv run ruff format --check .`
  and `uv run ruff check .` in one call, then commit in another.

- [ ] **Step 4: Run the acceptance** at the head just committed
  (`<head SHA>`, 40 characters). From the main checkout's root (where
  `.worktrees/` is ignored):
  `git worktree add --detach .worktrees/claude-smc-mutants <head SHA>`;
  then from inside that worktree:
  `uv run --frozen python docs/plans/2026-12-12-smc-correctness-mutants.py --sha <head SHA> --out <scratchpad>/smc-mutants`.
  29 runs of about 13 s: about 6 minutes. Run it in the foreground with
  `timeout: 600000`, then the bounded wait of the Global Constraints if it
  is still running.
  Expected: both baselines pass, 27 KILLED, exit 0, and
  `git status --porcelain` empty in the worktree afterwards.

  A SURVIVED mutant sends its owning task back for a stronger test; a
  harness fault is fixed in the script. Either way, commit, remove the
  worktree, recreate it at the new head and rerun the whole acceptance:
  it is cheap. Rerun it likewise after any later code or test change.
  If a run ends abruptly (killed, SIGTERM, the machine sleeping), its tree
  may still hold a mutant. Since `e8930c2` the harness runs pytest in its own
  process group, so a signal sent to the harness (SIGTERM, a stopped
  background task) no longer reaches pytest, and an orphaned pytest can keep
  running against that tree. First find and kill it
  (`pkill -f '[p]ytest.*<out dir>'`, where `<out dir>` is this run's `--out`
  directory, so other projects' pytest runs are left alone), then discard the
  worktree (`git worktree remove --force`), and restart with a fresh
  worktree and a fresh output directory.

- [ ] **Step 5: Full gate** in the implementation worktree, each in its own
  call, from the repo root: `uv run ruff format --check .` ("… files already
  formatted"), `uv run ruff check .` ("All checks passed!"),
  `CLOCKS_REQUIRE_NODE=1 uv run pytest -m "slow or not slow"` (all pass;
  `git status --porcelain` empty afterwards, so no archive was
  re-recorded), then the site render and three checks exactly as in Task 7
  Step 7.

- [ ] **Step 6: Record.** Append the acceptance report, with its SHA, to this
  plan under "## Mutation acceptance", commit, push, post it on the PR, and
  `git worktree remove .worktrees/claude-smc-mutants`.

---

### Task 9: Whole-suite mutation run (controller; informational)

The standing rule runs mutations against the whole suite. This run does
that once, for information; it does not gate the merge.

- [ ] **Step 1: When.** Once, after final review, at the final head (`<final
  SHA>`). It is not repeated after later changes unless production code
  changes (`src/` or `scripts/check_site_links.py`).

- [ ] **Step 2: Launch** from a fresh detached worktree at `<final SHA>`
  (made as in Task 8 Step 4), in a `run_in_background` Bash call, awake for
  exactly its lifetime:
  `caffeinate -i uv run --frozen python docs/plans/2026-12-12-smc-correctness-mutants.py --sha <final SHA> --out <scratchpad>/smc-mutants-whole --whole-suite > <scratchpad>/smc-mutants-whole.out 2>&1`.
  Measured at `3ef41a0`: one full-suite run, slow tests included, is 3840
  passed in 491 s (493 s wall), so 29 runs take about four hours. Watch the
  `.out` file with a Monitor filtered on
  `KILLED|SURVIVED|NO RESULT|baseline|Traceback|Error`.

- [ ] **Step 3: Read and report.** The report lists, per mutant, every test
  across the whole suite that reddened. Any mutant that does not redden its
  `must_redden` tests here is investigated (a required test that fails
  under a mutant in the acceptance run but passes under the same mutant in
  the whole suite is a finding). An abrupt end is recovered as in Task 8
  Step 4: the harness's pytest has its own process group and can outlive the
  harness, so find and kill it before removing the worktree. Post the table
  on the PR, append it to this plan under "## Whole-suite mutation run",
  and remove the worktree.

## Mutation acceptance

Mutation acceptance run at `882f5d5c599786f3f1846f4ddffae5b050858d5c`: 27 of 27 KILLED.
Both baselines passed with 814 testcases.

| # | Mutant | Verdict | Failed | Failed tests |
|---|---|---|---|---|
| 1 | no centering | KILLED | 14 | test_huge_constant_log_likelihood_preserves_nonuniform_weights, test_constant_offset_log_likelihood_leaves_the_posterior_unchanged[-1e+16], test_constant_offset_log_likelihood_leaves_the_posterior_unchanged[1e+16], test_impossible_particles_get_exactly_zero_weight_under_large_offsets[-1e+16], test_impossible_particles_get_exactly_zero_weight_under_large_offsets[1e+16], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[-10000000000.0], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[-1e+16], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[1e+16], test_next_beta_probes_ess_without_multiplying_one_ulp_differences_away, test_next_beta_from_a_partial_temperature_keeps_one_ulp_differences, test_update_stage_keeps_the_particle_favoured_by_one_ulp, test_zero_weight_particle_does_not_erase_the_survivors_weights, test_full_beta_cap_is_speculative_and_production_update_completes, test_cap_after_progress_rolls_back_every_checkpoint_field |
| 2 | center on every particle | KILLED | 2 | test_zero_weight_particle_does_not_erase_the_survivors_weights, test_next_beta_survives_an_uncenterable_spread_from_a_weightless_particle |
| 3 | old cumulative sum | KILLED | 11 | test_trailing_zero_weight_is_never_selected_at_the_endpoint[_systematic_indices], test_trailing_zero_weight_is_never_selected_at_the_endpoint[_stratified_indices], test_trailing_zero_weight_is_never_selected_at_the_endpoint[_residual_indices], test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_residual_draws_its_remainder_only_from_positive_fractions, test_update_never_resamples_a_zero_weight_particle[systematic], test_update_never_resamples_a_zero_weight_particle[stratified], test_update_never_resamples_a_zero_weight_particle[residual], test_cumulative_weights_stay_sorted_and_end_at_one |
| 4 | repair one index | KILLED | 3 | test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices] |
| 5 | last positive by count | KILLED | 9 | test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_single_positive_weight_is_always_selected[endpoint-_systematic_indices], test_single_positive_weight_is_always_selected[endpoint-_stratified_indices], test_single_positive_weight_is_always_selected[zero-_systematic_indices], test_single_positive_weight_is_always_selected[zero-_stratified_indices], test_single_positive_weight_is_always_selected[seeded-_systematic_indices], test_single_positive_weight_is_always_selected[seeded-_stratified_indices] |
| 7 | compressed residual copies | KILLED | 7 | test_residual_regression_selects_second_source_index, test_residual_empirical_frequencies_match_weights, test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_residual_draws_its_remainder_only_from_positive_fractions, test_single_positive_weight_is_always_selected[endpoint-_residual_indices], test_single_positive_weight_is_always_selected[zero-_residual_indices], test_single_positive_weight_is_always_selected[seeded-_residual_indices] |
| 8 | no evidence shift | KILLED | 4 | test_model_posterior_returns_the_prior_for_equal_enormous_evidences, test_model_posterior_depends_only_on_evidence_differences, test_model_posterior_gives_an_impossible_model_exactly_zero, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 9 | shift only equal evidences | KILLED | 2 | test_model_posterior_depends_only_on_evidence_differences, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 10 | no shift beside -inf | KILLED | 1 | test_model_posterior_gives_an_impossible_model_exactly_zero |
| 11 | shift by the smallest | KILLED | 2 | test_model_posterior_shifts_by_the_largest_evidence, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 12 | normalize by exp and sum | KILLED | 1 | test_model_posterior_normalizes_in_log_space_for_extreme_priors |
| 13 | validate through max | KILLED | 2 | test_model_comparison_rejects_unusable_evidence[nan-second], test_model_comparison_estimate_without_k_rejects_unusable_evidence |
| 14 | refuse one model | KILLED | 1 | test_model_posterior_of_a_single_model |
| 15 | shift in NumPy | KILLED | 1 | test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 16 | drop -inf evidence | KILLED | 1 | test_model_posterior_gives_an_impossible_model_exactly_zero |
| 17 | no full-step shortcut | KILLED | 1 | test_next_beta_takes_the_full_step_when_it_meets_the_target |
| 18 | always the full step | KILLED | 11 | test_next_beta_hits_target_ess, test_next_beta_meets_the_target_where_ess_is_not_monotonic, test_update_never_leaves_ess_below_tempering_target, test_conjugate_normal_posterior_and_evidence[3], test_conjugate_normal_posterior_and_evidence[11], test_next_beta_probes_ess_without_multiplying_one_ulp_differences_away, test_next_beta_from_a_partial_temperature_keeps_one_ulp_differences, test_single_mass_3d_recovery, test_gaussian_update_matches_fast_accepted_stage_control, test_full_beta_cap_is_speculative_and_production_update_completes, test_cap_after_progress_rolls_back_every_checkpoint_field |
| 19 | count positive weights | KILLED | 3 | test_distinct_counts_whole_rows_that_carry_weight, test_distinct_sees_a_collapse_that_ess_cannot, test_converged_accepts_a_stable_collapsed_cloud |
| 20 | unique rows ignoring weight | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 21 | first coordinate only | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 22 | weights above 1e-15 | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 23 | forward np.int64 | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 24 | no stability term | KILLED | 1 | test_converged_rejects_a_drifting_collapsed_cloud |
| 25 | stability alone | KILLED | 2 | test_converged_rejects_a_stable_spread_cloud, test_converged_requires_every_parameter_to_be_concentrated |
| 26 | flush subnormal weights | KILLED | 1 | test_known_limitation_a_weight_rounded_to_zero_never_recovers |
| 27 | no whitespace folding | KILLED | 1 | test_prose_contract_catches_line_wrapped_stale_claims |
| 28 | searchsorted left | KILLED | 2 | test_single_positive_weight_is_always_selected[zero-_systematic_indices], test_residual_fraction_draw_at_zero_skips_a_zero_fraction |

The per-mutant logs and junit files were written to `<scratchpad>/smc-mutants-r4`.
Negative control (run at `e8930c2`): a docstring-only mutant was reported SURVIVED (exit 1), and with a one-second mutant timeout NO RESULT (exit 1).

## Whole-suite mutation run

Mutation whole-suite run at `2323b122b004d801650c42ed82cd6c6c3d369821`: 27 of 27 KILLED.
Both baselines passed with 3962 testcases.

| # | Mutant | Verdict | Failed | Failed tests |
|---|---|---|---|---|
| 1 | no centering | KILLED | 14 | test_huge_constant_log_likelihood_preserves_nonuniform_weights, test_constant_offset_log_likelihood_leaves_the_posterior_unchanged[-1e+16], test_constant_offset_log_likelihood_leaves_the_posterior_unchanged[1e+16], test_impossible_particles_get_exactly_zero_weight_under_large_offsets[-1e+16], test_impossible_particles_get_exactly_zero_weight_under_large_offsets[1e+16], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[-10000000000.0], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[-1e+16], test_next_beta_reaches_one_whatever_the_shared_likelihood_magnitude[1e+16], test_next_beta_probes_ess_without_multiplying_one_ulp_differences_away, test_next_beta_from_a_partial_temperature_keeps_one_ulp_differences, test_update_stage_keeps_the_particle_favoured_by_one_ulp, test_zero_weight_particle_does_not_erase_the_survivors_weights, test_full_beta_cap_is_speculative_and_production_update_completes, test_cap_after_progress_rolls_back_every_checkpoint_field |
| 2 | center on every particle | KILLED | 2 | test_zero_weight_particle_does_not_erase_the_survivors_weights, test_next_beta_survives_an_uncenterable_spread_from_a_weightless_particle |
| 3 | old cumulative sum | KILLED | 11 | test_trailing_zero_weight_is_never_selected_at_the_endpoint[_systematic_indices], test_trailing_zero_weight_is_never_selected_at_the_endpoint[_stratified_indices], test_trailing_zero_weight_is_never_selected_at_the_endpoint[_residual_indices], test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_residual_draws_its_remainder_only_from_positive_fractions, test_update_never_resamples_a_zero_weight_particle[systematic], test_update_never_resamples_a_zero_weight_particle[stratified], test_update_never_resamples_a_zero_weight_particle[residual], test_cumulative_weights_stay_sorted_and_end_at_one |
| 4 | repair one index | KILLED | 3 | test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices] |
| 5 | last positive by count | KILLED | 9 | test_interior_and_trailing_zero_weights_are_never_selected[_systematic_indices], test_interior_and_trailing_zero_weights_are_never_selected[_stratified_indices], test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_single_positive_weight_is_always_selected[endpoint-_systematic_indices], test_single_positive_weight_is_always_selected[endpoint-_stratified_indices], test_single_positive_weight_is_always_selected[zero-_systematic_indices], test_single_positive_weight_is_always_selected[zero-_stratified_indices], test_single_positive_weight_is_always_selected[seeded-_systematic_indices], test_single_positive_weight_is_always_selected[seeded-_stratified_indices] |
| 7 | compressed residual copies | KILLED | 7 | test_residual_regression_selects_second_source_index, test_residual_empirical_frequencies_match_weights, test_interior_and_trailing_zero_weights_are_never_selected[_residual_indices], test_residual_draws_its_remainder_only_from_positive_fractions, test_single_positive_weight_is_always_selected[endpoint-_residual_indices], test_single_positive_weight_is_always_selected[zero-_residual_indices], test_single_positive_weight_is_always_selected[seeded-_residual_indices] |
| 8 | no evidence shift | KILLED | 4 | test_model_posterior_returns_the_prior_for_equal_enormous_evidences, test_model_posterior_depends_only_on_evidence_differences, test_model_posterior_gives_an_impossible_model_exactly_zero, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 9 | shift only equal evidences | KILLED | 2 | test_model_posterior_depends_only_on_evidence_differences, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 10 | no shift beside -inf | KILLED | 1 | test_model_posterior_gives_an_impossible_model_exactly_zero |
| 11 | shift by the smallest | KILLED | 2 | test_model_posterior_shifts_by_the_largest_evidence, test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 12 | normalize by exp and sum | KILLED | 1 | test_model_posterior_normalizes_in_log_space_for_extreme_priors |
| 13 | validate through max | KILLED | 2 | test_model_comparison_rejects_unusable_evidence[nan-second], test_model_comparison_estimate_without_k_rejects_unusable_evidence |
| 14 | refuse one model | KILLED | 1 | test_model_posterior_of_a_single_model |
| 15 | shift in NumPy | KILLED | 1 | test_model_posterior_tolerates_evidences_spanning_the_float_range |
| 16 | drop -inf evidence | KILLED | 1 | test_model_posterior_gives_an_impossible_model_exactly_zero |
| 17 | no full-step shortcut | KILLED | 1 | test_next_beta_takes_the_full_step_when_it_meets_the_target |
| 18 | always the full step | KILLED | 15 | test_single_mass_3d_recovery, test_gate_summaries[demo_echolocation_3d], test_arbitrary_case_survives_nonconvex_invalid_cartesian_mean, test_fixed_echo_wrapper_matches_frozen_c6e0744_small_run, test_fixed_echo_wrapper_matches_frozen_multi_observation_run, test_next_beta_hits_target_ess, test_next_beta_meets_the_target_where_ess_is_not_monotonic, test_update_never_leaves_ess_below_tempering_target, test_conjugate_normal_posterior_and_evidence[3], test_conjugate_normal_posterior_and_evidence[11], test_next_beta_probes_ess_without_multiplying_one_ulp_differences_away, test_next_beta_from_a_partial_temperature_keeps_one_ulp_differences, test_gaussian_update_matches_fast_accepted_stage_control, test_full_beta_cap_is_speculative_and_production_update_completes, test_cap_after_progress_rolls_back_every_checkpoint_field |
| 19 | count positive weights | KILLED | 3 | test_distinct_counts_whole_rows_that_carry_weight, test_distinct_sees_a_collapse_that_ess_cannot, test_converged_accepts_a_stable_collapsed_cloud |
| 20 | unique rows ignoring weight | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 21 | first coordinate only | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 22 | weights above 1e-15 | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 23 | forward np.int64 | KILLED | 1 | test_distinct_counts_whole_rows_that_carry_weight |
| 24 | no stability term | KILLED | 1 | test_converged_rejects_a_drifting_collapsed_cloud |
| 25 | stability alone | KILLED | 2 | test_converged_rejects_a_stable_spread_cloud, test_converged_requires_every_parameter_to_be_concentrated |
| 26 | flush subnormal weights | KILLED | 1 | test_known_limitation_a_weight_rounded_to_zero_never_recovers |
| 27 | no whitespace folding | KILLED | 1 | test_prose_contract_catches_line_wrapped_stale_claims |
| 28 | searchsorted left | KILLED | 2 | test_single_positive_weight_is_always_selected[zero-_systematic_indices], test_residual_fraction_draw_at_zero_skips_a_zero_fraction |

The per-mutant logs and junit files were written to `<scratchpad>/smc-mutants-whole`.
This run is informational (Task 9); it did not gate the merge of PR #37, which landed at `30786e2`.
