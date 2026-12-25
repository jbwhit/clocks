// Match the clocks: the pure core. Every physical number and every
// reader-facing template comes from the payload that Python builds
// (clocks._match_clocks). The only constants of its own are two UI ones,
// MAX_DOTS and INTENT_PX. The core never touches `document` or `window`.
const MatchClocksCore = (function () {
  "use strict";

  const MAX_DOTS = 500;
  const INTENT_PX = 8; // horizontal travel that makes a touch a drag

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

  // --- Transitions ------------------------------------------------------
  // What each reader action does to the state {i, j, inUse, dots, step}.
  // None of these mutates its arguments.

  function centreOnly(p) {
    return p.clocks.map((_, k) => k === p.centre);
  }

  function initialState(p) {
    const { i, j } = p.examples[0];
    return { i, j, inUse: centreOnly(p), dots: [], step: 1 };
  }

  function saveIfFits(state, p) {
    const { i, j, inUse, dots } = state;
    if (guessState(i, j, inUse, p) !== "fits") return state;
    return { ...state, dots: saveDot(dots, i, j) };
  }

  function sentenceFor({ i, j, inUse }, p) {
    return stateSentence(i, j, inUse, p);
  }

  // A slider move; `key` is "i" or "j".
  function slide(state, key, index, p) {
    const next = saveIfFits({ ...state, [key]: index, step: 0 }, p);
    return { state: next, message: sentenceFor(next, p) };
  }

  function show(state, n, p) {
    const { i, j } = p.examples[n - 1];
    const shown = { ...state, i, j, inUse: centreOnly(p), step: n };
    const next = saveIfFits(shown, p);
    const message = exampleAnnounce(n, next.dots, next.inUse, p);
    return { state: next, message };
  }

  // Changing the clocks re-evaluates the dots; it never saves one.
  function toggleClock(state, k, checked, p) {
    const inUse = state.inUse.map((flag, m) => (m === k ? checked : flag));
    const next = { ...state, inUse, step: 0 };
    const { surviving } = summaryText(next.dots, inUse, p);
    const parts = [sentenceFor(next, p), surviving];
    return { state: next, message: parts.filter((part) => part !== "").join(" ") };
  }

  // Clearing never evaluates the guess.
  function clearDots(state, p) {
    return { state: { ...state, dots: [] }, message: p.text.cleared };
  }

  // Mouse and pen move the guess on press; touch only once the pointer has
  // travelled INTENT_PX sideways, and farther sideways than up or down, so a
  // vertical swipe (touch-action: pan-y) scrolls the page instead.
  function dragStart(pointerId, pointerType, x, y) {
    const sideways = pointerType !== "touch";
    return { id: pointerId, x0: x, y0: y, sideways, updates: 0 };
  }

  // `apply` says whether this move updates the guess.
  function dragMove(drag, x, y) {
    const dx = Math.abs(x - drag.x0);
    const dy = Math.abs(y - drag.y0);
    const sideways = drag.sideways || (dx >= INTENT_PX && dx > dy);
    return { drag: { ...drag, sideways }, apply: sideways };
  }

  // Every drag update evaluates the guess and saves it if it fits. There is a
  // message only on a drag's first update or when the guess moves, so a
  // pixel-by-pixel drag does not flood the live region.
  function dragUpdate(state, drag, i, p) {
    const announced = drag.updates === 0 || i !== state.i;
    const next = saveIfFits({ ...state, i, step: 0 }, p);
    return {
      state: next,
      drag: { ...drag, updates: drag.updates + 1 },
      message: announced ? sentenceFor(next, p) : null,
    };
  }

  return {
    initialState,
    slide,
    show,
    toggleClock,
    clearDots,
    dragStart,
    dragMove,
    dragUpdate,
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

// The page layer: reads the payload, draws the widget and binds its events.
// It runs only in a browser; Node loads this file for the core alone.
if (typeof document !== "undefined") {
  (function () {
    "use strict";

    const core = MatchClocksCore;
    const SVG = "http://www.w3.org/2000/svg";
    // Layout in viewBox units; the viewBoxes themselves come from the HTML.
    const STRIP = { pad: 64, line: 108, clock: 46, clockR: 13, massMin: 5, massMax: 20 };
    // The map's margins at the label size FONT; they grow with the labels.
    const MAP = { left: 72, right: 16, top: 12, bottom: 52 };
    const BAR_CLIP = 8; // bars are drawn out to ±8σ
    const HIT_CSS_RADIUS = 22; // the drag target spans at least 44 CSS px
    const FONT = 17; // label size in viewBox units on a wide screen
    const MIN_FONT_PX = 12; // a label never renders smaller, in CSS px
    // Map marks in CSS px: a survivor is a filled disc; a rejected fit is a
    // thin ring, smaller and muted, so a dense column of them cannot pass
    // for survivors.
    const DOT_PX = { filled: 4, hollow: 3, ring: 1 };
    const GUESS_PX = { ring: 8, arm: 12 };

    function start() {
      const root = document.getElementById("match-clocks");
      if (root === null) return;
      const data = document.getElementById("match-clocks-data");
      if (data === null) throw new Error("match-clocks: #match-clocks-data is missing");
      const p = JSON.parse(data.textContent);
      const w = {
        p,
        el: elementsOf(root),
        state: core.initialState(p),
        hitRadius: STRIP.massMax,
        pending: null,
      };
      bindEvents(w);
      draw(w); // the start state; it writes no status
      root.hidden = false;
      drawFigures(w); // now the SVGs have widths for the label and mark sizes
      if (typeof ResizeObserver !== "undefined") {
        const observer = new ResizeObserver(() => drawFigures(w));
        observer.observe(w.el.strip);
        observer.observe(w.el.map);
      }
    }

    function elementsOf(root) {
      const one = (selector) => root.querySelector(selector);
      return {
        strip: one(".mc-strip"),
        map: one(".mc-map"),
        x: one("#match-clocks-x"),
        m: one("#match-clocks-m"),
        xOut: one("#match-clocks-x-value"),
        mOut: one("#match-clocks-m-value"),
        rows: Array.from(root.querySelectorAll(".mc-row"), (row) => ({
          box: row.querySelector('input[type="checkbox"]'),
          bar: row.querySelector(".mc-bar"),
          text: row.querySelector(".mc-row-text"),
        })),
        steps: one(".mc-steps"),
        stepItems: Array.from(root.querySelectorAll(".mc-step")),
        shows: Array.from(root.querySelectorAll(".mc-show")),
        saved: one(".mc-saved"),
        surviving: one(".mc-surviving"),
        clear: one(".mc-clear"),
        status: one(".mc-status"),
      };
    }

    // --- Events -----------------------------------------------------------

    function bindEvents(w) {
      w.el.x.addEventListener("input", () => onSlider(w, "i", w.el.x));
      w.el.m.addEventListener("input", () => onSlider(w, "j", w.el.m));
      w.el.rows.forEach((row, k) => {
        row.box.addEventListener("change", () => onCheckbox(w, k, row.box.checked));
      });
      w.el.shows.forEach((button) => {
        const n = Number.parseInt(button.dataset.step, 10);
        button.addEventListener("click", () => onShow(w, n));
      });
      w.el.clear.addEventListener("click", () => onClear(w));
      bindDrag(w);
    }

    // Sliders carry integer indices; no decimal is ever read back.
    function onSlider(w, key, input) {
      const index = Number.parseInt(input.value, 10);
      commit(w, core.slide(w.state, key, index, w.p));
    }

    function onShow(w, n) {
      commit(w, core.show(w.state, n, w.p));
    }

    function onCheckbox(w, k, checked) {
      commit(w, core.toggleClock(w.state, k, checked, w.p));
    }

    function commit(w, { state, message }) {
      w.state = state;
      draw(w);
      announce(w, message);
    }

    // Clearing never evaluates the guess: only the map and summary change.
    function onClear(w) {
      const { state, message } = core.clearDots(w.state, w.p);
      w.state = state;
      drawMap(w);
      drawSummary(w);
      announce(w, message);
    }

    function bindDrag(w) {
      const strip = w.el.strip;
      let drag = null;
      strip.addEventListener("pointerdown", (event) => {
        if (drag !== null || event.button !== 0) return;
        strip.setPointerCapture(event.pointerId);
        const { pointerId, pointerType, clientX, clientY } = event;
        drag = core.dragStart(pointerId, pointerType, clientX, clientY);
        if (drag.sideways) drag = dragTo(w, drag, clientX);
      });
      strip.addEventListener("pointermove", (event) => {
        if (drag === null || event.pointerId !== drag.id) return;
        const move = core.dragMove(drag, event.clientX, event.clientY);
        drag = move.drag;
        if (move.apply) drag = dragTo(w, drag, event.clientX);
      });
      const end = (event) => {
        if (drag !== null && event.pointerId === drag.id) drag = null;
      };
      ["pointerup", "pointercancel", "lostpointercapture"].forEach((type) =>
        strip.addEventListener(type, end),
      );
    }

    // One drag update; returns the drag as it now is. A strip with no width
    // cannot place the guess, so it consumes no update.
    function dragTo(w, drag, clientX) {
      const rect = w.el.strip.getBoundingClientRect();
      if (rect.width === 0) return drag;
      const width = w.el.strip.viewBox.baseVal.width;
      const svgX = ((clientX - rect.left) / rect.width) * width;
      const f = (svgX - STRIP.pad) / (width - 2 * STRIP.pad);
      const i = core.indexFromFraction(f, w.p.grid.x.count);
      const update = core.dragUpdate(w.state, drag, i, w.p);
      w.state = update.state;
      draw(w);
      if (update.message !== null) announce(w, update.message);
      return update.drag;
    }

    // --- Status -----------------------------------------------------------

    // Empty first, write on the next frame: a repeated message is spoken
    // again, and a newer write cancels a pending one.
    function announce(w, message) {
      if (w.pending !== null) cancelAnimationFrame(w.pending);
      w.el.status.textContent = "";
      w.pending = requestAnimationFrame(() => {
        w.pending = null;
        w.el.status.textContent = message;
      });
    }

    // --- Drawing ----------------------------------------------------------

    function draw(w) {
      drawSliders(w);
      drawSteps(w);
      drawRows(w);
      drawFigures(w);
      drawSummary(w);
    }

    function drawFigures(w) {
      drawStrip(w);
      drawMap(w);
    }

    // ViewBox units per CSS px, or null while the SVG has no width.
    function unitsPerPx(svg) {
      const cssWidth = svg.getBoundingClientRect().width;
      return cssWidth > 0 ? svg.viewBox.baseVal.width / cssWidth : null;
    }

    // The label size in viewBox units: FONT, or larger on a narrow screen so
    // that a label never renders below MIN_FONT_PX.
    function fontOf(units) {
      return units === null ? FONT : Math.max(FONT, MIN_FONT_PX * units);
    }

    function xText(i, p) {
      return core.xOf(i, p).toFixed(2);
    }

    function mText(j, p) {
      return core.mOf(j, p).toFixed(4);
    }

    function drawSliders(w) {
      const { p, el, state } = w;
      setSlider(el.x, el.xOut, state.i, core.fill(p.text.x_value, { x: xText(state.i, p) }));
      setSlider(el.m, el.mOut, state.j, core.fill(p.text.m_value, { m: mText(state.j, p) }));
    }

    function setSlider(input, output, index, text) {
      input.value = String(index);
      input.setAttribute("aria-valuetext", text);
      output.textContent = text;
    }

    function drawSteps(w) {
      w.el.steps.classList.toggle("mc-has-current", w.state.step > 0);
      w.el.stepItems.forEach((item, k) => {
        item.classList.toggle("mc-current", k + 1 === w.state.step);
      });
    }

    function drawRows(w) {
      const { p, state } = w;
      const outside = core.isOutside(state.i, state.j, p);
      const z = outside ? null : core.residuals(state.i, state.j, p);
      w.el.rows.forEach((row, k) => {
        row.box.checked = state.inUse[k];
        row.text.textContent = rowText(p, z, k, state.inUse[k]);
        drawBar(row.bar, z === null ? null : z[k], barColour(z, k, state.inUse[k]));
      });
    }

    function rowText(p, z, k, inUse) {
      if (z === null) return p.text.row_outside;
      const values = { z: core.formatResidual(z[k]) };
      if (!inUse) return core.fill(p.text.row_off, values);
      return core.fill(core.classify(z[k]) ? p.text.row_fits : p.text.row_misses, values);
    }

    function barColour(z, k, inUse) {
      if (z === null || !inUse) return "var(--mc-muted)";
      return core.classify(z[k]) ? "var(--mc-belief)" : "var(--mc-belief-alt)";
    }

    // The bar's viewBox is stretched to the row (preserveAspectRatio="none").
    function drawBar(svg, z, colour) {
      clear(svg);
      const { width, height } = svg.viewBox.baseVal;
      const clip = (v) => Math.max(-BAR_CLIP, Math.min(BAR_CLIP, v));
      const u = (v) => width / 2 + (clip(v) / BAR_CLIP) * (width / 2);
      const band = { x: u(-1), y: 0, width: u(1) - u(-1), height };
      const track = { stroke: "var(--mc-rule)", "vector-effect": "non-scaling-stroke" };
      segment(svg, [0, height / 2, width, height / 2], track);
      node(svg, "rect", { ...band, fill: "var(--mc-grid)" });
      [-1, 1].forEach((edge) => rule(svg, u(edge), 1));
      if (z !== null) {
        const x = Math.min(u(0), u(z));
        const size = Math.max(Math.abs(u(z) - u(0)), 0.5);
        const bar = { x, y: height / 4, width: size, height: height / 2 };
        node(svg, "rect", { ...bar, fill: colour });
      }
      rule(svg, u(0), 2);
    }

    function rule(svg, x, strokeWidth) {
      const { height } = svg.viewBox.baseVal;
      segment(svg, [x, 0, x, height], {
        stroke: "var(--mc-threshold)",
        "stroke-width": strokeWidth,
        "vector-effect": "non-scaling-stroke",
      });
    }

    // Maps the x grid onto [from, to] in viewBox units.
    function xScale(p, from, to) {
      const x0 = core.xOf(0, p);
      const x1 = core.xOf(p.grid.x.count - 1, p);
      return (x) => from + ((x - x0) / (x1 - x0)) * (to - from);
    }

    function drawStrip(w) {
      const { p, el, state } = w;
      const svg = el.strip;
      const { width } = svg.viewBox.baseVal;
      const toX = xScale(p, STRIP.pad, width - STRIP.pad);
      const y = STRIP.line;
      const font = fontOf(unitsPerPx(svg));
      clear(svg);
      const axis = { stroke: "var(--mc-rule)", "stroke-width": 2 };
      segment(svg, [STRIP.pad, y, width - STRIP.pad, y], axis);
      tickValues(p).forEach((x) => {
        segment(svg, [toX(x), y - 5, toX(x), y + 5], { stroke: "var(--mc-rule)" });
        label(svg, [toX(x), y + 15 + font], String(x), { font });
      });
      p.clocks.forEach((c, k) => drawClock(svg, toX(c), state.inUse[k]));
      drawMass(w, toX(core.xOf(state.i, p)));
    }

    function drawClock(svg, cx, inUse) {
      const y = STRIP.clock;
      const ink = { stroke: inUse ? "var(--mc-ink)" : "var(--mc-muted)", "stroke-width": 2 };
      const tether = { stroke: "var(--mc-rule)", "stroke-dasharray": "3 4" };
      segment(svg, [cx, y + STRIP.clockR, cx, STRIP.line], tether);
      const face = { cx, cy: y, r: STRIP.clockR, fill: "var(--mc-background)" };
      node(svg, "circle", { ...face, ...ink });
      segment(svg, [cx, y, cx, y - 8], ink);
      segment(svg, [cx, y, cx + 6, y + 3], ink);
    }

    // The mass grows linearly with M. The hit circle around it spans at least
    // 44 CSS px, and keeps its last radius while the strip has no width.
    function drawMass(w, cx) {
      const { p, el, state } = w;
      const fraction = state.j / (p.grid.m.count - 1);
      const r = STRIP.massMin + fraction * (STRIP.massMax - STRIP.massMin);
      const units = unitsPerPx(el.strip);
      if (units !== null) w.hitRadius = Math.max(r, HIT_CSS_RADIUS * units);
      const outside = core.isOutside(state.i, state.j, p);
      const centre = { cx, cy: STRIP.line };
      const look = { fill: outside ? "none" : "var(--mc-belief)", "stroke-width": 2.5 };
      node(el.strip, "circle", { ...centre, r, stroke: "var(--mc-belief)", ...look });
      const hit = { class: "mc-hit", fill: "none", "pointer-events": "all" };
      node(el.strip, "circle", { ...centre, r: w.hitRadius, ...hit });
    }

    function drawMap(w) {
      const { p, el, state } = w;
      const svg = el.map;
      const { width, height } = svg.viewBox.baseVal;
      const units = unitsPerPx(svg);
      const font = fontOf(units);
      const at = (v) => (v * font) / FONT; // a margin, grown with the labels
      const [left, right, top] = [at(MAP.left), at(MAP.right), at(MAP.top)];
      const bottom = height - at(MAP.bottom);
      const toX = xScale(p, left, width - right);
      const toY = (j) => bottom - (j / (p.grid.m.count - 1)) * (bottom - top);
      clear(svg);
      const frame = { x: left, y: top, width: width - left - right, height: bottom - top };
      node(svg, "rect", { ...frame, fill: "none", stroke: "var(--mc-rule)" });
      tickValues(p).forEach((x) => {
        label(svg, [toX(x), bottom + at(24)], String(x), { font });
      });
      [0, p.grid.m.count - 1].forEach((j) => {
        const text = core.mOf(j, p).toFixed(3);
        label(svg, [left - at(8), toY(j) + at(6)], text, { font, anchor: "end" });
      });
      label(svg, [(left + width - right) / 2, height - at(6)], p.text.x_label, { font });
      const title = label(svg, [0, 0], p.text.m_label, { font });
      const middle = (top + bottom) / 2;
      title.setAttribute("transform", `translate(${at(24)} ${middle}) rotate(-90)`);
      const px = (n) => n * (units === null ? 1 : units);
      drawDots(svg, w, { toX, toY, px });
      drawGuessMarker(svg, toX(core.xOf(state.i, p)), toY(state.j), px);
    }

    // Rejected fits first, then survivors, so no ring is ever painted over a
    // survivor; a ring is muted, thin and smaller than a survivor's disc.
    function drawDots(svg, w, { toX, toY, px }) {
      const { p, state } = w;
      const states = core.dotStates(state.dots, state.inUse, p);
      const looks = {
        hollow: {
          r: px(DOT_PX.hollow),
          fill: "none",
          stroke: "var(--mc-muted)",
          "stroke-width": DOT_PX.ring,
          "vector-effect": "non-scaling-stroke",
        },
        filled: { r: px(DOT_PX.filled), fill: "var(--mc-belief)" },
      };
      ["hollow", "filled"].forEach((kind) => {
        state.dots.forEach((dot, k) => {
          if (states[k] !== kind) return;
          const centre = { cx: toX(core.xOf(dot.i, p)), cy: toY(dot.j) };
          const data = { "data-i": dot.i, "data-j": dot.j, "data-state": kind };
          node(svg, "circle", { ...centre, ...looks[kind], ...data });
        });
      });
    }

    // The current guess, drawn apart from the saved dots and never one of them.
    function drawGuessMarker(svg, cx, cy, px) {
      const stroke = { stroke: "var(--mc-belief)" };
      const ring = { class: "mc-guess", cx, cy, r: px(GUESS_PX.ring), fill: "none" };
      node(svg, "circle", { ...ring, "stroke-width": 2.5, ...stroke });
      const arm = px(GUESS_PX.arm);
      segment(svg, [cx - arm, cy, cx + arm, cy], stroke);
      segment(svg, [cx, cy - arm, cx, cy + arm], stroke);
    }

    function drawSummary(w) {
      const { saved, surviving } = core.summaryText(w.state.dots, w.state.inUse, w.p);
      w.el.saved.textContent = saved;
      w.el.surviving.textContent = surviving;
    }

    // The ends of the x range and the clock positions.
    function tickValues(p) {
      const ends = [core.xOf(0, p), core.xOf(p.grid.x.count - 1, p)];
      return Array.from(new Set([...ends, ...p.clocks])).sort((a, b) => a - b);
    }

    function label(svg, [x, y], text, { font, anchor = "middle" }) {
      const look = { "font-size": font, "text-anchor": anchor, fill: "var(--mc-muted)" };
      const el = node(svg, "text", { x, y, ...look });
      el.textContent = text;
      return el;
    }

    function segment(svg, [x1, y1, x2, y2], attrs) {
      return node(svg, "line", { x1, y1, x2, y2, ...attrs });
    }

    function node(parent, tag, attrs) {
      const el = document.createElementNS(SVG, tag);
      Object.entries(attrs).forEach(([name, value]) => el.setAttribute(name, String(value)));
      parent.appendChild(el);
      return el;
    }

    function clear(el) {
      while (el.firstChild) el.removeChild(el.firstChild);
    }

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", start);
    } else {
      start();
    }
  })();
}
