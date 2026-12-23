# SMC correctness fixes — design

Status: revision 4, approved. Codex (GPT-6.3-Astra, xhigh) round 1 on
`3f2457c` (4 Important, 3 Minor) and round 2 on `7151b3b` (all round-1
findings addressed; 2 new Important, 5 Minor; all accepted) and round 3 on
`6dfe737` (all round-2 findings addressed; 1 new Important, a real resampler
bug, fixed here rather than documented around; 4 Minor; all accepted). Round
4 on `4f8147d`: all round-3 findings addressed, SOUND ENOUGH TO PLAN, with 5
Minor. Gemini on `4f8147d`: SOUND ENOUGH TO PLAN, with 4 Important and 8
Minor. The plan (`docs/plans/2026-12-12-smc-correctness.md`) folds in both
reviews' findings; this revision corrects only stale references. Source: an
outside review of the inference core by GPT-6.3-Astra on 2026-12-11 (main at
`18c0e0a`), whose numerical claims the author recomputed with the library
("measured" below; round 1 reproduced them independently). One item, the
duplicate-blind ESS, was already finding 2 of the 2026-11-17 audit
(`docs/audits/2026-11-17/reviewers/smc.md`).

## Intent

Make the particle filter's tests and documentation say only what is true, fix
the two real bugs (model probabilities, and resampling a zero-weight
particle), and give readers a
diagnostic that can see particle impoverishment. The demos' results stay
numerically the same (see Acceptance).

## Findings and decisions

### 1. Two regression tests assert a floating-point loss as the right answer

`tests/test_smc_rigorous.py`:

- `test_huge_constant_log_likelihood_preserves_nonuniform_weights` (~984)
  says the second observation's log likelihood is "constant across
  particles". It is not: the observation repeats the informative channel (residuals 1.2σ and
  0.8σ), so exact Bayes moves the weights from 0.401/0.599 to 0.310/0.690
  (measured). A common squared residual of about 2.25e16 (1.125e16 in the
  log likelihood) quantizes the difference away, and the test requires that.
- `test_zero_weight_particle_does_not_erase_the_survivors_weights` (~1286)
  asserts that the particle whose weight rounded to zero stays at zero. Exact
  Bayes over both observations gives (0.3745, 0.3745, 0.2510). The test
  requires (0, 0.599, 0.401).

**Decision: correct the tests' inputs so that each asserted answer is the
exact-arithmetic answer, keeping each test's guard.** The inputs on which the
symmetry depends must be exactly representable, or the corrected tests
reproduce the defect: the current predictions `1 ± 1e-9` are not symmetric
about any binary64 observation (round 1: observation `1.0` leaves a 2.67e−8
posterior change). Other inputs (such as 0.2) need not be exact.

- Test 1 uses unit noise, particles predicting `(-1, 0)` and `(1, 0)`, a first
  observation `(0.2, 0)` and a second `(0, 1.5e8)`. The second observation's
  first channel has residuals of exactly equal magnitude for both particles,
  so its likelihood is genuinely equal across them and the weights must not
  move. The test asserts that per-channel equality (before squares are summed)
  as its premise, alongside the existing premise that the summed likelihood is
  below −1e16.
- Test 2 keeps the dead particle's likelihood the array maximum in the second
  observation (the condition it exists for), e.g. observation `(4e8, 1)`:
  squared residuals 1.6e17+1 for that particle and 3.6e17+1 for both
  survivors. The docstring states the exact statement precisely: the
  particle's exact relative weight is about e^(−4e17), positive but far below
  the smallest binary64 value, so its correctly rounded weight is zero; the
  survivors' likelihoods are exactly equal, so their ratio is preserved in
  exact arithmetic. The computed weights may differ by one ulp (round 2
  measured it), so the test keeps its existing relative tolerance (~1307).
  The plan pins the values. The docstring's mutant explanation is corrected
  to what the mutant now does with this fixture: centering on the weightless
  particle returns (0, 0.5, 0.5) rather than raising.
- Each corrected test must still fail under the mutant its docstring names
  (whole-suite mutation run).

### 2. Resampling can select a zero-weight particle (real bug, fixed here)

All three resamplers (`src/clocks/inference.py` ~99–139) take the cumulative
sum of the weights and force only its *last* entry to 1.0. When the trailing
particles have zero weight, the last positive particle's cumulative value can
round below 1 (weights `[1/7]*7 + [0.0]`: 0.9999999999999998), and a draw at
the largest legal uniform value, 0.9999999999999999, then selects the
zero-weight particle. Round 3 reproduced it in all three resamplers with the
existing `_EndpointRng`, and through `ParticleFilter.update()` (seven particles
predicting 0, one predicting 40, unit noise, a zero observation, ESS target
7/8): the zero-weight particle came out of resampling with weight 0.125. The
existing endpoint tests (`tests/test_inference.py` ~98–113) pass against the
defect because their positive weights sum exactly.

**Decision: fix it.** Set every cumulative entry from the last positive-weight
index onward to 1.0 (the residual resampler inherits the fix through its
systematic draw of the fractional remainders). With no trailing zeros this is
the current behaviour, so the demos are unaffected in practice; the replay
gate confirms it (Acceptance). Tests, for each of the three resamplers: the
eight-particle case above with `_EndpointRng` selects no zero-weight index;
and the filter-level case above leaves the zero-weight particle at zero after
`update()`. Each fails before the fix.

### 3. Underflow and precision limits: documented, not fixed

Two different limits, both real:

- **Within one observation:** log likelihoods are sums of squared residuals in
  binary64, so a channel with a large squared residual swallows smaller
  differences between particles in the other channels. How large depends on
  the size of the difference lost: order-one differences vanish beside
  residuals of roughly 10⁸σ (finding 1's first test), but round 2 measured a
  2^−15σ difference vanishing beside a common residual of 4096σ.
- **Across observations (cumulative underflow):** the state keeps binary64
  linear weights between observations, so a particle whose weight rounds to
  zero cannot recover through later reweighting, even if later data would
  restore it in exact arithmetic; resampling draws only from the surviving
  particles. This does not need large residuals. Round 1
  measured six equally weighted particles (five predicting 0, one predicting
  4, unit noise, the default ESS target): after 100 observations of 0 and
  then 100 of 4, exact Bayes restores equal weights, but the sixth particle's
  weight reaches zero at observation 93 and stays there; no resampling
  occurred; no residual exceeded 4σ.

**Decision: document both, change no algorithm in this PR.** The fix for the
second is to carry log weights in the filter state. That touches every update
and its arithmetic, so it needs its own design with a replay-archive
measurement, and is recorded as a follow-up. This PR:

- adds a "Numerical limits" paragraph to `src/clocks/inference.py`'s module
  docstring stating both limits, with the conditions above;
- qualifies the README's rounding guarantee (`README.md` ~43–48) as applying
  to the binary64 log weights handed to the normalizer at each accepted
  stage;
- replaces the method page's "All normalization is done in log space"
  (`site/method/the-particle-filter.qmd` ~58), which overstates it, with
  (wording close to round 2's): "Each stage builds centred log weights and
  computes its log evidence increment with log-sum-exp. It normalizes the
  shifted exponentials and stores the resulting binary64 weights. A weight
  rounded to zero cannot recover through later reweighting; resampling draws
  from the surviving particles." That last clause is true once finding 2 is
  fixed, and the module docstring and `_tempered_log_weights`'s docstring
  (its existing claim at ~331–332) use the same account;
- adds a test pinning the cumulative-underflow behaviour as documented (the
  six-particle case), named as a known limitation, so a future fix has to
  update it deliberately.

### 4. Model probabilities can sum to more than one (real bug)

`ModelComparison.evidence()` (`src/clocks/inference.py` ~900–911) adds log
priors to absolute log evidences before `logsumexp`. With both log evidences
at −1e18 and priors 0.25/0.75 it returns [1.0, 1.0] (measured).

**Decision:** shift by the largest log evidence before adding log priors, then
normalize. `log_evidence` in the result keeps the original absolute values.
Input policy:

- one or more finite log evidences, others −inf: the −inf models get
  posterior exactly 0;
- every log evidence −inf, or any NaN or +inf: raise `ValueError` naming the
  model orders and values (today these produce invalid posteriors; round 1
  showed all −inf is reachable through accumulated evidence).

Tests:

- equal log evidences of −1e18 with priors 0.25/0.75 return the priors
  (to 1e−12) and sum to 1;
- log evidences (−1e16 − 2, −1e16) give the same posterior as (−2, 0), about
  (0.04316, 0.95684), to 1e−12 (today: about (0.01832, 1.0)); this kills a
  mutant that special-cases equal evidences;
- mixed: log evidences (−inf, −1e18, −1e18) with priors (0.5, 0.125, 0.375)
  give the complete posterior: exactly 0 for the first model, and 0.25 and
  0.75, and a sum of 1, each to an absolute 1e−12 (today: (0, 1, 1),
  reachable through ordinary updates, round 2); this kills a mutant that
  keeps the old arithmetic whenever any evidence is −inf;
- each invalid case raises `ValueError` whose message contains the model
  orders and their log evidences (asserted, so a bare `ValueError()` fails);
- `log_evidence` in the result equals the filters' absolute values.

### 5. `_next_beta` promises the largest acceptable exponent

The docstring and `site/method/the-particle-filter.qmd` (~46–49) say the filter
picks the *largest* next exponent meeting the ESS target. ESS is not monotonic
in the exponent when the starting weights are uneven: for weights ∝
(1, 1, e⁻⁶), log likelihoods (−20, −8, 0) and target 1.6, ESS is 2.005, 1.271,
2.000 and 1.266 at exponents 0, 0.5, 0.75 and 1, and `_next_beta` returns
0.0937, where ESS is 1.6, though 0.75 also qualifies (measured).

**Decision:** the result is valid; change the words, not the algorithm: "an
exponent at which the reweighted ESS meets the target, found by bisection when
the full step is too sharp (ESS need not be monotonic in the exponent, so it
is not necessarily the largest)". Keep the full-step shortcut. Tests: on this
example, the returned exponent is strictly greater than the starting one, and
its ESS, computed independently in the test, equals 1.6 to 1e−9; and a
companion case pinning the shortcut on non-monotonic ESS: same weights, log
likelihoods (−15, −6, 0), where ESS is 1.123 at 0.5 and 2.000 at 1, so the
answer is exactly 1.0 (bisection alone gives 0.12499).

### 6. A test assertion that compares an expression with itself

`test_next_beta_hits_target_ess_and_evidence_identity` (~438) asserts that
`logsumexp(x)` equals `logsumexp(x)` for the same `x`. **Decision:** delete
that assertion and drop "evidence identity" from the name; the evidence
identity is covered by the filter-level tests at ~448–470 and ~509–578.

### 7. ESS cannot see duplicate particles (audit finding 2, still open)

ESS is `1/Σw²`; it resets to N at every resampling, so many copies of few
particles look healthy. The audit measured the three-mass filter at
observation 80 with ESS 1964/2000 but 378 distinct particles (historical, not
re-run here). The glossary calls ESS "how many particles are meaningfully
alive".

**Decisions:**

- `ParticleFilter.estimate()` gains `distinct`: the number of distinct
  particle rows (whole rows compared) with positive weight. `converged()`
  carries it through. The supported access path is
  `pf.estimate()["distinct"]`, documented in the method page; the `infer()`
  result and history objects are unchanged.
- `converged()`'s docstring says it is a concentration-and-stability
  heuristic, which a collapsed cloud can also satisfy.
- The glossary entry says ESS measures how evenly the weight is spread and is
  reset to N by resampling, so it does not count duplicates; it points to the
  distinct count.
- The method page's ESS figure (~196–204, "What the diagnostics can and cannot
  show") gains a sentence that its ESS cannot see duplicates.
- Tests: particles `[(1,2), (1,2), (1,3), (4,2), (4,5)]` with weights
  `[0.25, 0.25, 0.5 − 2⁻⁴⁰, 2⁻⁴⁰, 0]` give `distinct == 3` from both
  `estimate()` and `converged()` (deduplicating on either coordinate gives 2;
  counting positive weights or all unique rows gives 4; treating a tiny
  positive weight as zero gives 2). `converged()["converged"]` is `True` for a
  stable, fully collapsed cloud (pinning the docstring's caveat), `False` for
  a spread cloud (kills an unconditional `True`), and `False` for a collapsed
  cloud whose mean moves 0.002 per observation across the default window
  (kills dropping the stability term).
- Not in scope: the demo CLI printout and archive schema (the CLI records a
  fresh run, `demo_model_comparison.py` ~128–177, and prints its weight ESS;
  the site reads the committed archive), the rejuvenation schedule, proposal
  scales. The audit's advice was to instrument before tuning.

## Site wording guards

The three misleading phrases ("the largest next exponent", "All
normalization is done in log space", and the glossary's "meaningfully
alive") must not
return: add them, whitespace-insensitively, to the site's banned-phrase checks
(`scripts/check_site_links.py` ~36–103, following its existing entries). Any
new sentence quoting a number follows the computed-prose convention; none is
planned.

## Acceptance (unchanged results)

- No archive is re-recorded. The replay gate (`tests/test_replays.py`,
  including the slow demos) and `tests/test_model_study.py` pass. These
  checks are tolerance-based, so "unchanged" means within their tolerances,
  not bit-identical. Round 1 measured the new normalization on the archived
  evidences: probabilities change by at most 7.15e−14, with the same leaders
  and the same four-decimal values.

## Non-goals

- Carrying log weights in the filter state (follow-up, finding 3).
- The float64 representation of rates near 1, and the site's GR wording:
  separate follow-ups.

## Testing

- Each corrected or new test is seen to fail first (against the old inputs,
  the old code, or a named mutant), then to pass.
- Mutation, whole suite, with `PYTHONDONTWRITEBYTECODE=1`: each corrected
  test's named mutant must redden it; the evidence mutant above must redden
  the near-equal test.
- Full gate: `uv run ruff format --check .`, `uv run ruff check .`,
  `CLOCKS_REQUIRE_NODE=1 uv run pytest -m "slow or not slow"`.
- The site renders and its three checks pass (the method and glossary pages
  change).
