// Match the clocks: the pure core. It holds no physical constant and no
// reader-facing sentence; every number and every template comes from the
// payload that Python builds (clocks._match_clocks). The core never touches
// `document` or `window`.
const MatchClocksCore = (function () {
  "use strict";

  const MAX_DOTS = 500;

  function xOf(i, p) {
    return (i + p.grid.x.offset) / p.grid.x.scale;
  }

  function mOf(j, p) {
    return (j + p.grid.m.offset) / p.grid.m.scale;
  }

  // Distance as clocks.physics computes it: sqrt(dx * dx + d * d), not hypot.
  function distances(i, p) {
    const x = xOf(i, p);
    const d = p.track_offset;
    return p.clocks.map((c) => {
      const dx = x - c;
      return Math.sqrt(dx * dx + d * d);
    });
  }

  // A zero distance with positive mass gives Infinity, so it is outside too.
  function isOutside(i, j, p) {
    const m = mOf(j, p);
    return distances(i, p).some((r) => m / r > p.weak_field_limit / 2);
  }

  // Valid (inside the model) guesses only.
  function rates(i, j, p) {
    const m = mOf(j, p);
    return distances(i, p).map((r) => Math.sqrt(1 + 2 * -(m / r)));
  }

  function residuals(i, j, p) {
    return rates(i, j, p).map((r, k) => (r - p.targets[k]) / p.sigma);
  }

  // Within the noise: inclusive, on the unrounded value.
  function classify(z) {
    return Math.abs(z) <= 1;
  }

  // Two signed decimals, rounded toward the verdict and never across it.
  function formatResidual(z) {
    const scaled = Math.abs(z) * 100;
    const hundredths = classify(z) ? Math.floor(scaled) : Math.ceil(scaled);
    const sign = z < 0 && hundredths !== 0 ? "-" : "+";
    const cents = String(hundredths % 100).padStart(2, "0");
    return `${sign}${Math.floor(hundredths / 100)}.${cents}`;
  }

  function stateFromResiduals(z, inUse) {
    const used = z.filter((_, k) => inUse[k]);
    if (used.length === 0) return "none";
    return used.every(classify) ? "fits" : "misses";
  }

  function guessState(i, j, inUse, p) {
    if (isOutside(i, j, p)) return "outside";
    return stateFromResiduals(residuals(i, j, p), inUse);
  }

  function indexFromFraction(f, count) {
    const index = Math.round(f * (count - 1));
    return Math.min(count - 1, Math.max(0, index));
  }

  // A re-saved key moves to the end; the oldest dots drop past the cap.
  function saveDot(dots, i, j) {
    const kept = dots.filter((dot) => dot.i !== i || dot.j !== j);
    kept.push({ i, j });
    return kept.slice(-MAX_DOTS);
  }

  function dotStates(dots, inUse, p) {
    return dots.map((dot) =>
      guessState(dot.i, dot.j, inUse, p) === "fits" ? "filled" : "hollow",
    );
  }

  function fill(template, values) {
    return template.replace(/\{(\w+)\}/g, (_, name) => {
      if (!(name in values)) throw new Error(`no value for {${name}}`);
      return String(values[name]);
    });
  }

  function stateSentence(i, j, inUse, p) {
    const state = guessState(i, j, inUse, p);
    if (state === "outside") return p.text.state_outside;
    if (state === "none") return p.text.state_none;
    if (state === "misses") return p.text.state_misses;
    const many = inUse.filter(Boolean).length > 1;
    return many ? p.text.state_fits_many : p.text.state_fits_one;
  }

  function spanOf(dots, p) {
    const xs = dots.map((dot) => xOf(dot.i, p));
    const ms = dots.map((dot) => mOf(dot.j, p));
    return {
      count: dots.length,
      x: xs[0].toFixed(2),
      m: ms[0].toFixed(4),
      x0: Math.min(...xs).toFixed(2),
      x1: Math.max(...xs).toFixed(2),
      m0: Math.min(...ms).toFixed(4),
      m1: Math.max(...ms).toFixed(4),
    };
  }

  function lineFor(dots, p, none, one, many) {
    if (dots.length === 0) return none === null ? "" : p.text[none];
    return fill(p.text[dots.length === 1 ? one : many], spanOf(dots, p));
  }

  function summaryText(dots, inUse, p) {
    const saved = lineFor(dots, p, "saved_none", "saved_one", "saved_many");
    if (!inUse.some(Boolean)) {
      return { saved, surviving: p.text.surviving_none_in_use };
    }
    if (dots.length === 0) return { saved, surviving: "" };
    const states = dotStates(dots, inUse, p);
    const survivors = dots.filter((_, k) => states[k] === "filled");
    const surviving =
      survivors.length === 0
        ? p.text.surviving_zero
        : lineFor(survivors, p, null, "surviving_one", "surviving_many");
    return { saved, surviving };
  }

  function exampleAnnounce(n, dots, inUse, p) {
    const { i, j } = p.examples[n - 1];
    const summary = summaryText(dots, inUse, p);
    const message = fill(p.text.example_announce, {
      n,
      x: xOf(i, p).toFixed(2),
      m: mOf(j, p).toFixed(4),
      state: stateSentence(i, j, inUse, p),
      surviving: summary.surviving,
      saved: summary.saved,
    });
    return message.replace(/\s+/g, " ").trim();
  }

  return {
    xOf,
    mOf,
    rates,
    residuals,
    isOutside,
    stateFromResiduals,
    guessState,
    classify,
    formatResidual,
    indexFromFraction,
    saveDot,
    dotStates,
    stateSentence,
    summaryText,
    fill,
    exampleAnnounce,
  };
})();

if (typeof module !== "undefined" && module.exports) module.exports = MatchClocksCore;
