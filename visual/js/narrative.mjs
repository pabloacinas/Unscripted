import { agentNameById } from "./constants.mjs";

const ORDINAL_WAVES = [
  "",
  "primera",
  "segunda",
  "tercera",
  "cuarta",
  "quinta",
  "sexta",
  "séptima",
  "octava",
  "novena",
  "décima",
];

function waveWord(n) {
  return ORDINAL_WAVES[n] || `${n}.ª`;
}

/**
 * Translates a single real simulator event into plain Spanish narrative.
 * Returns null for noisy/redundant events unless includeAll is true.
 * Never fabricates thoughts, emotions, or intentions.
 */
export function translateEvent(event, { tick = 0, agents = null, includeAll = false, firstCoopSeen = false } = {}) {
  if (!event || !event.type) return null;
  const actorName = event.actor?.type === "agent" ? agentNameById(event.actor.id, agents) : null;
  const targetName = event.target?.type === "agent" ? agentNameById(event.target.id, agents) : null;
  const payload = event.payload || {};

  switch (event.type) {
    case "gather":
      return {
        tick,
        type: "gather",
        highlight: false,
        text: `${actorName || "Un protagonista"} ha encontrado alimento.`,
      };

    case "eat":
      return {
        tick,
        type: "eat",
        highlight: false,
        text: `${actorName || "Un protagonista"} ha comido una ración y recupera salud.`,
      };

    case "give": {
      const isFirst = !firstCoopSeen;
      return {
        tick,
        type: "give",
        highlight: true,
        milestone: isFirst ? "first_coop" : null,
        text: isFirst
          ? `¡Primera colaboración observada! ${actorName} ha compartido comida con ${targetName}.`
          : `${actorName} ha compartido comida con ${targetName}.`,
      };
    }

    case "give_attempt":
      if (!includeAll) return null;
      return {
        tick,
        type: "give_attempt",
        highlight: false,
        text: `${actorName} intentó entregar comida${targetName ? ` a ${targetName}` : ""}.`,
      };

    case "damage": {
      const amt = Number.isFinite(payload.amount) ? ` (-${payload.amount} salud)` : "";
      if (event.target?.type === "agent" && event.actor?.type === "enemy") {
        return { tick, type: "damage", highlight: false, text: `${targetName} ha sido atacado por un depredador${amt}.` };
      }
      if (event.target?.type === "agent" && !event.actor) {
        return { tick, type: "damage", highlight: false, text: `${targetName} pierde salud por hambre${amt}.` };
      }
      if (event.actor?.type === "agent" && event.target?.type === "enemy") {
        return { tick, type: "damage", highlight: false, text: `${actorName} ha golpeado a un depredador${amt}.` };
      }
      return null;
    }

    case "death": {
      if (event.target?.type === "agent") {
        const cause = payload.cause === "hunger" ? " por hambre" : payload.cause === "enemy" ? " en combate" : "";
        return { tick, type: "death", highlight: true, text: `${targetName} ha caído${cause}.` };
      }
      if (event.target?.type === "enemy" && actorName) {
        return { tick, type: "kill", highlight: false, text: `${actorName} ha eliminado a un depredador.` };
      }
      return null;
    }

    case "spawn":
      if (!includeAll) return null;
      return { tick, type: "spawn", highlight: false, text: "Un depredador aparece desde el perímetro." };

    case "wave_end": {
      const w = payload.wave;
      return {
        tick,
        type: "wave_end",
        highlight: true,
        text: `El equipo ha superado la ${waveWord(w)} oleada.`,
      };
    }

    case "depleted":
      if (!includeAll) return null;
      return { tick, type: "depleted", highlight: false, text: `${actorName || "El equipo"} ha agotado un arbusto de alimento.` };

    case "end": {
      if (payload.won) {
        return { tick, type: "victory", highlight: true, text: "¡Victoria! Los cuatro protagonistas han superado todas las oleadas." };
      }
      const reason = payload.end_reason === "extinction" ? "todos los protagonistas han caído" : "se alcanzó el límite de oleadas";
      return { tick, type: "end", highlight: false, text: `Fin de la partida (${reason}).` };
    }

    default:
      return null;
  }
}

/**
 * Stateful anti-spam narrative log builder for live streams and replays.
 */
export class NarrativeLog {
  constructor(maxEntries = 140) {
    this.maxEntries = maxEntries;
    this.entries = [];
    this.firstCoopSeen = false;
    this.lastPhase = null;
    this.lastWave = null;
    this.lastRestTickByAgent = new Map();
    this.lastDamageTickByKey = new Map();
  }

  reset() {
    this.entries = [];
    this.lastPhase = null;
    this.lastWave = null;
    this.lastRestTickByAgent.clear();
    this.lastDamageTickByKey.clear();
  }

  push(entry) {
    if (!entry) return;
    this.entries.unshift(entry);
    if (this.entries.length > this.maxEntries) {
      this.entries.length = this.maxEntries;
    }
  }

  addMilestone(text, tick = null) {
    this.push({ tick, type: "milestone", highlight: true, text });
  }

  ingestFrame(frame, { includeAll = false } = {}) {
    if (!frame) return [];
    const added = [];

    if (this.lastPhase !== null && frame.phase !== this.lastPhase && frame.phase === "attack") {
      const item = {
        tick: frame.tick,
        type: "phase",
        highlight: false,
        text: `Comienza la ${waveWord(frame.wave)} oleada de ataque.`,
      };
      this.push(item);
      added.push(item);
    }
    this.lastPhase = frame.phase;
    this.lastWave = frame.wave;

    // Report resting actions gently with cooldown to avoid spam
    if (Array.isArray(frame.agents)) {
      for (const ag of frame.agents) {
        if (ag.alive && ag.action === 7 && ag.decision?.resolution === "applied") {
          const prev = this.lastRestTickByAgent.get(ag.id) ?? -999;
          if (frame.tick - prev >= 12) {
            this.lastRestTickByAgent.set(ag.id, frame.tick);
            const item = { tick: frame.tick, type: "rest", highlight: false, text: `${agentNameById(ag.id, frame.agents)} está descansando.` };
            this.push(item);
            added.push(item);
          }
        }
      }
    }

    for (const ev of frame.events || []) {
      if (ev.type === "damage" && !includeAll) {
        const key = `${ev.actor?.type || "env"}:${ev.target?.type}:${ev.target?.id}`;
        const prev = this.lastDamageTickByKey.get(key) ?? -999;
        if (frame.tick - prev < 4) continue;
        this.lastDamageTickByKey.set(key, frame.tick);
      }
      const item = translateEvent(ev, {
        tick: frame.tick,
        agents: frame.agents,
        includeAll,
        firstCoopSeen: this.firstCoopSeen,
      });
      if (item) {
        if (ev.type === "give") this.firstCoopSeen = true;
        this.push(item);
        added.push(item);
      }
    }
    return added;
  }
}
