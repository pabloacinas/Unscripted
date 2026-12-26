import assert from "node:assert/strict";
import test from "node:test";
import { NarrativeLog, translateEvent } from "../js/narrative.mjs";

const AGENTS = [
  { id: 0, name: "Alpha", alive: true },
  { id: 1, name: "Beta", alive: true },
  { id: 2, name: "Gamma", alive: true },
  { id: 3, name: "Delta", alive: true },
];

test("translateEvent translates real simulator events cleanly in Spanish", () => {
  const gather = translateEvent({ type: "gather", actor: { type: "agent", id: 0 } }, { tick: 3, agents: AGENTS });
  assert.equal(gather.type, "gather");
  assert.match(gather.text, /Alpha/);

  const firstGive = translateEvent(
    { type: "give", actor: { type: "agent", id: 0 }, target: { type: "agent", id: 2 } },
    { tick: 14, agents: AGENTS, firstCoopSeen: false }
  );
  assert.equal(firstGive.highlight, true);
  assert.equal(firstGive.milestone, "first_coop");
  assert.match(firstGive.text, /Alpha.*Gamma/);

  const secondGive = translateEvent(
    { type: "give", actor: { type: "agent", id: 1 }, target: { type: "agent", id: 3 } },
    { tick: 20, agents: AGENTS, firstCoopSeen: true }
  );
  assert.equal(secondGive.milestone, null);
  assert.match(secondGive.text, /Beta.*Delta/);

  const death = translateEvent(
    { type: "death", target: { type: "agent", id: 1 }, payload: { cause: "hunger" } },
    { tick: 50, agents: AGENTS }
  );
  assert.equal(death.highlight, true);
  assert.match(death.text, /Beta.*hambre/);

  const victory = translateEvent({ type: "end", payload: { won: true } }, { tick: 300, agents: AGENTS });
  assert.equal(victory.type, "victory");
  assert.equal(victory.highlight, true);
});

test("NarrativeLog applies anti-spam cooldowns and detects phase transitions", () => {
  const log = new NarrativeLog(50);

  log.ingestFrame({ tick: 1, wave: 1, phase: "preparation", agents: AGENTS, events: [] });
  const addedAttack = log.ingestFrame({
    tick: 15,
    wave: 1,
    phase: "attack",
    agents: AGENTS,
    events: [
      { type: "damage", actor: { type: "enemy", id: 0 }, target: { type: "agent", id: 0 }, payload: { amount: 4 } },
    ],
  });
  assert.equal(addedAttack.length, 2);
  assert.equal(addedAttack[0].type, "phase");
  assert.equal(addedAttack[1].type, "damage");

  // Repeated damage within <4 ticks should be throttled unless includeAll=true
  const throttled = log.ingestFrame({
    tick: 16,
    wave: 1,
    phase: "attack",
    agents: AGENTS,
    events: [
      { type: "damage", actor: { type: "enemy", id: 0 }, target: { type: "agent", id: 0 }, payload: { amount: 4 } },
    ],
  });
  assert.equal(throttled.length, 0);

  const afterCooldown = log.ingestFrame({
    tick: 20,
    wave: 1,
    phase: "attack",
    agents: AGENTS,
    events: [
      { type: "damage", actor: { type: "enemy", id: 0 }, target: { type: "agent", id: 0 }, payload: { amount: 4 } },
    ],
  });
  assert.equal(afterCooldown.length, 1);

  // Unknown events return null and never fabricate thoughts
  assert.equal(translateEvent({ type: "unknown_internal_event" }), null);
});
