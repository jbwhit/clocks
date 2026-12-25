// Runs the Match the clocks core on the cases in a JSON fixture and prints
// one JSON object of answers. The case shapes are defined by
// tests/test_match_clocks_js.py, which writes the fixture.
"use strict";

const fs = require("fs");
const { isDeepStrictEqual } = require("util");
const core = require("../../site/match-clocks.js");

const fixture = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const payloads = fixture.payloads;
const cases = (name) => fixture[name] || [];
const payloadOf = (c) => payloads[c.p];

function convert(c) {
  const p = payloadOf(c);
  return c.kind === "x" ? core.xOf(c.index, p) : core.mOf(c.index, p);
}

function stage(dots, saves) {
  return saves.reduce((acc, [i, j]) => core.saveDot(acc, i, j), dots);
}

function savedStages(c) {
  const out = [];
  let dots = [];
  for (const saves of c.stages) {
    dots = stage(dots, saves);
    out.push(dots);
  }
  return out;
}

function stateOf(c) {
  if (c.z) return core.stateFromResiduals(c.z, c.inUse);
  return core.guessState(c.i, c.j, c.inUse, payloadOf(c));
}

// A number is formatted directly; {p, i, j, k} formats the core's own
// residual k for that guess, so the format sees the core's value, not Python's.
function formatted(c) {
  if (typeof c === "number") return core.formatResidual(c);
  return core.formatResidual(core.residuals(c.i, c.j, payloadOf(c))[c.k]);
}

// The page announces any message that is not null, so a transition that leaves
// it out must not look like a silent one.
function spoken(result) {
  return result.message === undefined ? { ...result, message: "<missing>" } : result;
}

// One reader action applied to {state, drag}: the new pair, what the action
// says, and (for dragMove) whether it moves the guess.
function act({ state, drag }, action, p) {
  const quiet = { state, drag, apply: null, message: null };
  switch (action.do) {
    case "show":
      return { ...quiet, ...spoken(core.show(state, action.n, p)) };
    case "slide":
      return { ...quiet, ...spoken(core.slide(state, action.key, action.index, p)) };
    case "toggle":
      return {
        ...quiet,
        ...spoken(core.toggleClock(state, action.k, action.checked, p)),
      };
    case "clear":
      return { ...quiet, ...spoken(core.clearDots(state, p)) };
    case "dragStart": {
      const { pointerId, pointerType, x, y } = action;
      return { ...quiet, drag: core.dragStart(pointerId, pointerType, x, y) };
    }
    case "dragMove":
      return { ...quiet, ...core.dragMove(drag, action.x, action.y) };
    case "dragUpdate":
      return { ...quiet, ...spoken(core.dragUpdate(state, drag, action.i, p)) };
    default:
      throw new Error(`no such action: ${action.do}`);
  }
}

// Actions in order from the initial state. `unchanged` says that the call left
// the state and drag it was given as they were.
function transitions(c) {
  const p = payloadOf(c);
  const initial = core.initialState(p);
  let current = { state: initial, drag: null };
  const first = structuredClone(initial);
  const results = c.actions.map((action) => {
    const before = structuredClone(current);
    const after = act(current, action, p);
    const unchanged = isDeepStrictEqual(current, before);
    current = { state: after.state, drag: after.drag };
    return structuredClone({ ...after, unchanged });
  });
  return { initial: first, results };
}

const answers = {
  rates: cases("rates").map((c) => core.rates(c.i, c.j, payloadOf(c))),
  residuals: cases("residuals").map((c) => core.residuals(c.i, c.j, payloadOf(c))),
  outside: cases("outside").map((c) => core.isOutside(c.i, c.j, payloadOf(c))),
  states: cases("states").map(stateOf),
  classified: cases("classified").map((z) => core.classify(z)),
  formatted: cases("formatted").map(formatted),
  indices: cases("indices").map((c) => core.indexFromFraction(c.f, c.count)),
  dots: cases("dots").map(savedStages),
  dotStates: cases("dotStates").map((c) =>
    core.dotStates(c.dots, c.inUse, payloadOf(c)),
  ),
  summaries: cases("summaries").map((c) =>
    core.summaryText(c.dots, c.inUse, payloadOf(c)),
  ),
  stateSentences: cases("stateSentences").map((c) =>
    core.stateSentence(c.i, c.j, c.inUse, payloadOf(c)),
  ),
  announcements: cases("announcements").map((c) =>
    core.exampleAnnounce(c.n, c.dots, c.inUse, payloadOf(c)),
  ),
  conversions: cases("conversions").map(convert),
  transitions: cases("transitions").map(transitions),
};
process.stdout.write(JSON.stringify(answers));
