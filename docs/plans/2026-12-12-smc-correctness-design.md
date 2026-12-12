# SMC correctness fixes — design

Status: draft for review. Source: an outside review of the inference core by
GPT-6.3-Astra on 2026-12-11 (main at `18c0e0a`), whose numerical claims the
author recomputed with the library before writing this (results below, marked
"measured"). One item, the duplicate-blind ESS, was already finding 2 of the
2026-11-17 audit (`docs/audits/2026-11-17/reviewers/smc.md`).

## Intent

Make the particle filter's tests and documentation say only what is true, fix
the one real arithmetic bug in model probabilities, and give readers a
diagnostic that can see particle impoverishment. Nothing here changes what the
demos compute in their normal regime.

## Findings and decisions

### 1. Two regression tests assert a floating-point loss as the right answer

`tests/test_smc_rigorous.py`:

- `test_huge_constant_log_likelihood_preserves_nonuniform_weights` (line ~984)
  says the second observation is "equally likely under both particles". It is
  not: the observation repeats the informative channel (residuals 1.2σ and
  0.8σ), so exact Bayes moves the weights from 0.401/0.599 to 0.310/0.690
  (measured). The filter returns the first weights unchanged because a common
  1.125e16 term in the summed squared residual quantizes the 0.4 difference
  away, and the test requires that.
- `test_zero_weight_particle_does_not_erase_the_survivors_weights`
  (line ~1286) asserts that the particle whose weight underflowed stays at
  zero. Across both observations, exact Bayes gives (0.3745, 0.3745, 0.2510)
  (by hand from the test's own numbers; the 1e18 terms cancel exactly). The
  test requires (0, 0.599, 0.401).

**Decision: correct the tests, not the filter.** Each test guards a real past
defect (centering on an enormous shift; centering on a dead particle). Both
keep their guard, but their inputs change so that the asserted answer is the
exact Bayesian answer:

- Test 1: the second observation's informative channel sits midway between
  the particles' predictions (residuals +1σ and −1σ), so the likelihood is
  genuinely equal across particles and the weights genuinely must not move.
- Test 2: the second observation keeps the dead particle's likelihood the
  array maximum (the condition the test exists for), while the particle stays
  dead in exact arithmetic too: e.g. observation `(4e8, 1)` gives squared
  residuals 1.6e17+1 (dead particle), 3.6e17+1 and 3.6e17+1 (survivors), so
  the dead particle's total trails by about 8e17 and the survivors' ratio is
  exactly preserved. The plan pins the exact values.
- Each corrected test must still fail under the mutant its docstring names
  (verified by mutation against the whole suite), and each docstring states
  the exact-arithmetic answer it asserts.

**Why not fix the filter.** At these magnitudes no bookkeeping recovers the
exact answer: binary64 spacing at 1e18 is 128, so carrying log weights between
observations instead of linear weights still rounds the 0.4-sized differences
away. Channel-wise centering of squared residuals would recover test 1's case
but changes the rounding of every likelihood the demos compute, which can
perturb resampling and Metropolis–Hastings paths in the replay archives. Both
cases need residuals of 10⁸σ or more, i.e. a grossly misspecified model.
Instead, the filter's module docstring gains a short "Numerical limits"
paragraph: per-particle log likelihoods are summed in binary64, so when one
channel's squared residual is very large, smaller differences between
particles in other channels are lost; and a particle whose weight underflows
to zero stays at zero until resampling. This is a documented limit, not a fix.

### 2. Model probabilities can sum to more than one (real bug)

`ModelComparison.evidence()` (`src/clocks/inference.py` ~900) adds log priors
to absolute log evidences before `logsumexp`. With both log evidences at
−1e18 and priors 0.25/0.75 it returns posteriors [1.0, 1.0] (measured). The
demos' log evidences are nowhere near this, but the public API can be handed
any filters.

**Decision:** shift by the largest finite log evidence before adding log
priors, then normalize. New test: equal log evidences of −1e18 with unequal
priors return the priors (to 1e-12) and sum to 1; existing evidence tests stay
green. Behaviour when every log evidence is −inf, or any is NaN, is left as it
is today unless the plan finds it undefined, in which case it raises a clear
`ValueError`.

### 3. `_next_beta` promises the largest acceptable exponent

The docstring and `site/method/the-particle-filter.qmd` (lines 46–49) say the
filter picks the *largest* next exponent meeting the ESS target. ESS is not
monotonic in the exponent when the starting weights are uneven: for weights ∝
(1, 1, e⁻⁶), log likelihoods (−20, −8, 0) and target 1.6, ESS is 2.005, 1.271,
2.000 and 1.266 at exponents 0, 0.5, 0.75 and 1, and `_next_beta` returns
0.094, where ESS is 1.6, though 0.75 also qualifies (measured).

**Decision:** the result is valid, so change the words, not the algorithm:
"an exponent at which the reweighted ESS meets the target, found by bisection
(when ESS is not monotonic in the exponent, not necessarily the largest)". Add
a unit test pinning that the returned exponent meets the target on this
non-monotonic example.

### 4. A test assertion that compares an expression with itself

`test_next_beta_hits_target_ess_and_evidence_identity` (line ~438) asserts
that `logsumexp(x)` equals `logsumexp(x)` for the same `x`. **Decision:**
delete that assertion and drop "evidence identity" from the test's name; the
evidence identity is already tested by the filter-level evidence tests (the
plan names them).

### 5. ESS cannot see duplicate particles (audit finding 2, still open)

ESS is `1/Σw²`; it resets to N at every resampling, so a cloud of many copies
of few particles looks healthy. The audit measured the three-mass filter at
observation 80 with ESS 1964/2000 but 378 distinct particles and 1.8% MH
acceptance (historical measurement, not re-run here). The glossary calls ESS
"how many particles are meaningfully alive".

**Decisions:**

- `ParticleFilter.estimate()` gains `distinct`: the number of distinct
  particle rows with positive weight. `converged()` carries it through, and
  its docstring describes it as a concentration-and-stability heuristic that a
  collapsed cloud can also satisfy.
- The glossary entry for ESS says what it measures: how evenly the weight is
  spread, reset to N by resampling, so it does not count duplicates; it points
  to the distinct count.
- Not in scope: changing the replay archives, the demo printout (it reads
  `model_ess` from the committed archive), the method page's ESS figure, the
  rejuvenation schedule, or proposal scales. The audit's advice was to
  instrument before tuning; this adds the instrument.

## Non-goals

- Fixing the precision limits in finding 1 (documented instead).
- Any change to recorded replays or rendered figures. Acceptance: the replay
  gate (`tests/test_replays.py`, including the slow demos) and
  `tests/test_model_study.py` pass unchanged, and no archive is re-recorded.
- The float64 representation of rates near 1 (Astra's finding 5) and the
  site's GR wording: separate follow-ups.

## Testing

- Each corrected or new test is seen to fail first (against the old test
  inputs, the old code, or the named mutant), then to pass.
- Mutation, whole suite, with `PYTHONDONTWRITEBYTECODE=1`: for each corrected
  test, its docstring's mutant must redden it.
- Full gate: `uv run ruff format --check .`, `uv run ruff check .`,
  `CLOCKS_REQUIRE_NODE=1 uv run pytest -m "slow or not slow"`.
- The site renders and its three checks pass (the method and glossary pages
  change).
