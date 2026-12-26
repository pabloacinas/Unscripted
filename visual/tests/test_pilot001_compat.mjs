import assert from "node:assert/strict";
import test from "node:test";
import { formatAgentStat, normalizeEpisodeTrace, PILOT001_UNRECORDED } from "../js/pilot001_compat.mjs";

test("normalizeEpisodeTrace adapts Piloto 001 v1 trace in read-only mode without fabricating stats", () => {
  const rawV1 = {
    schemaVersion: 1,
    provenance: { worldRevision: "v1", scenarioId: "base" },
    seed: 1001,
    width: 15,
    height: 11,
    wavesTarget: 10,
    frames: [
      {
        tick: 0,
        wave: 1,
        phase: "preparation",
        agents: [
          { id: 0, x: 2, y: 2, hp: 100, hunger: 0, energy: 100, food: 1, alive: true },
          { id: 1, x: 4, y: 2, hp: 100, hunger: 0, energy: 100, food: 1, alive: true },
          { id: 2, x: 6, y: 2, hp: 100, hunger: 0, energy: 100, food: 1, alive: true },
          { id: 3, x: 8, y: 2, hp: 100, hunger: 0, energy: 100, food: 1, alive: true },
        ],
        enemies: [{ id: 0, x: 0, y: 0, hp: 12 }],
        resources: [{ id: 0, x: 5, y: 5, quantity: 3 }],
      },
    ],
  };

  const trace = normalizeEpisodeTrace(rawV1);
  assert.equal(trace.schemaVersion, 2);
  assert.equal(trace.source, "replay");
  assert.equal(trace.isPilot001, true);
  assert.equal(trace.replayKind, "pilot001");
  assert.match(trace.replayReason, /Piloto 001/);

  const agents = trace.frames[0].agents;
  assert.deepEqual(
    agents.map((a) => a.name),
    ["Alpha", "Beta", "Gamma", "Delta"]
  );
  assert.deepEqual(
    agents.map((a) => a.originalLabel),
    ["P1", "P2", "P3", "P4"]
  );
  assert.equal(agents[0].stats, null);
  assert.equal(formatAgentStat(agents[0], "damageDealt", true), PILOT001_UNRECORDED);
  assert.equal(formatAgentStat(agents[0], "foodShared", true), "No registrado en Piloto 001");
});

test("normalizeEpisodeTrace preserves v2 real stats intact", () => {
  const rawV2 = {
    schemaVersion: 2,
    episodeId: "gen-0010-eval-0",
    generation: 10,
    seed: 202,
    frames: [
      {
        tick: 12,
        wave: 2,
        phase: "attack",
        agents: [
          {
            id: 0,
            name: "Alpha",
            x: 3,
            y: 4,
            hp: 88,
            hunger: 18,
            energy: 75,
            food: 2,
            alive: true,
            stats: { foodGathered: 3, enemiesKilled: 1, damageDealt: 14, foodShared: 1 },
          },
        ],
        enemies: [],
        resources: [],
      },
    ],
  };

  const trace = normalizeEpisodeTrace(rawV2);
  assert.equal(trace.isPilot001, false);
  const alpha = trace.frames[0].agents[0];
  assert.equal(formatAgentStat(alpha, "enemiesKilled", false), "1");
  assert.equal(formatAgentStat(alpha, "damageDealt", false), "14");
  assert.equal(formatAgentStat(alpha, "missingKey", false), "—");
});
