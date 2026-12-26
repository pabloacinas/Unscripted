import assert from "node:assert/strict";
import { test } from "node:test";
import { chartSegments, dataPath, metricValue, validateIndex, validateTrace } from "./data.mjs";
import { eventLabel } from "./ui.mjs";

test("se rechazan rutas ajenas al catálogo local", () => {
  assert.equal(dataPath("/data/run-01/trace.json"), "/data/run-01/trace.json");
  for (const path of ["https://example.test/data/replay.json", "/data/../replay.json", "/data/%2e%2e/replay.json",
    "//data/replay.json", "/data/replay.json?query", "/data/replay.json#fragment"]) {
    assert.throws(() => dataPath(path), /ruta local/);
  }
});

test("el estado vacío y una incidencia sin archivo son estados distintos", () => {
  assert.deepEqual(validateIndex({ schemaVersion: 1, runs: [] }).runs, []);
  const replay = { episodeId: "test", generation: 0, caseId: 7, arm: "enabled", split: "development", status: "partial", traceUrl: null };
  const manifest = { schemaVersion: 1, runs: [{ runId: "test", label: "Test", metricsUrl: null, replays: [replay] }] };
  assert.equal(validateIndex(manifest).runs[0].replays[0].status, "partial");
  assert.throws(() => validateIndex({ ...manifest, schemaVersion: 2 }), /schemaVersion/);
  assert.throws(() => validateIndex({ ...manifest, runs: [manifest.runs[0], manifest.runs[0]] }), /runId repetido/);
});

test("la gráfica conserva ceros y deja huecos en generaciones ausentes", () => {
  const values = [0, null, 2, 3].map((value, index) => ({
    generation: index + (index === 3 ? 1 : 0), meanWavesCompleted: value, status: "complete", winRateBounds: null
  }));
  assert.deepEqual(chartSegments(values, "meanWavesCompleted").map(items => items.map(item => item.generation)), [[0], [2], [4]]);
  assert.equal(metricValue({ wins: 0, validEpisodes: 4 }, "winRate"), 0);
  assert.equal(metricValue({ wins: 0, validEpisodes: 0 }, "winRate"), null);
});

test("la frontera temporal y la forma neuronal se comprueban antes de presentar la traza", () => {
  const episode = { episodeId: "qa", status: "partial", generation: 0, caseId: 7, arm: "enabled", split: "development" };
  const run = { runId: "qa" };
  const brain = { layers: [{ id: "h1", size: 2, activation: "tanh" }], outputKind: "logits" };
  const initial = Array.from({ length: 4 }, (_, id) => ({ id, x: id, y: 1, alive: true,
    hp: 100, energy: 100, hunger: 0, food: 1, action: null, decision: null }));
  const advanced = initial.map(agent => ({ ...agent, action: 0, decision: {
    observedTick: 0, resolution: "applied", reason: null, neural: { input: [1], layers: [[0, 0]], output: [1] }
  } }));
  const frame = { phase: "preparation", wave: 1, wavesCompleted: 0, done: false, enemies: [], resources: [], events: [] };
  const trace = {
    schemaVersion: 1, runId: run.runId, episodeId: episode.episodeId, generation: 0, seed: "7", width: 15, height: 11,
    actionNames: ["wait"], obsNames: ["hp"], provenance: { caseId: 7, arm: "enabled", split: "development",
      scenarioId: "base", worldRevision: "v1", configId: "test", manifestId: "test", modelId: "test", replicateId: 0, cooperation: true },
    capture: { neuralMode: "all_decisions", policySpecs: { 0: brain, 1: brain, 2: brain, 3: brain } },
    frames: [{ ...frame, tick: 0, agents: initial }, { ...frame, tick: 1, agents: advanced }],
    result: { status: "partial", terminalTick: null, terminationReason: null, victory: null, wavesCompleted: null, survivors: null }
  };
  assert.equal(validateTrace(trace, run, episode), trace);
  const displaced = structuredClone(trace);
  displaced.frames[1].agents[0].decision.observedTick = 1;
  assert.throws(() => validateTrace(displaced, run, episode), /decision de P1/);
  const malformed = structuredClone(trace);
  malformed.frames[1].agents[0].decision.neural.layers[0].pop();
  assert.throws(() => validateTrace(malformed, run, episode), /neural/);
});

test("una transferencia efectiva identifica dirección y cantidad", () => {
  const event = { type: "give", actor: { type: "agent", id: 2 }, target: { type: "agent", id: 1 }, payload: { amount: 1 } };
  assert.equal(eventLabel(event), "Transferencia efectiva · P3 → P2 · 1 unidad de comida");
  assert.equal(eventLabel({ ...event, type: "give_attempt", payload: {} }), "Intento de transferencia · P3 · P2");
});
