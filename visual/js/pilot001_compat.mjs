import { AGENTS } from "./constants.mjs";

export const PILOT001_UNRECORDED = "No registrado en Piloto 001";

/**
 * Normalizes a Piloto 001 (schema v1) or v2 episode trace into the unified v2 viewer shape
 * without ever mutating disk files or fabricating unrecorded counters.
 */
export function normalizeEpisodeTrace(raw, { isPilot001 = false } = {}) {
  if (!raw || typeof raw !== "object") {
    throw new Error("Traza de episodio inválida.");
  }
  const pilot = Boolean(isPilot001 || raw.provenance?.worldRevision === "v1" || raw.schemaVersion === 1);
  const frames = (raw.frames || []).map((frame) => {
    const agents = (frame.agents || []).map((ag, idx) => {
      const id = Number.isInteger(ag.id) ? ag.id : idx;
      const meta = AGENTS[id] || { name: `Protagonista ${id + 1}`, legacy: `P${id + 1}` };
      return {
        ...ag,
        id,
        name: ag.name || meta.name,
        originalLabel: ag.originalLabel || (pilot ? meta.legacy : null),
        stats: ag.stats !== undefined ? ag.stats : null,
      };
    });
    const enemies = (frame.enemies || []).map((e) => ({
      ...e,
      maxHp: e.maxHp ?? Math.max(e.hp || 10, 10 + 2 * (frame.wave || 1)),
    }));
    const resources = (frame.resources || []).map((r) => ({
      ...r,
      quantity: r.quantity ?? 3,
      maxQuantity: r.maxQuantity ?? 3,
    }));
    return { ...frame, agents, enemies, resources };
  });

  return {
    schemaVersion: 2,
    source: "replay",
    isPilot001: pilot,
    replayKind: pilot ? "pilot001" : raw.replayKind || "history",
    replayReason: pilot ? "Archivo histórico · Piloto 001 (solo lectura)" : raw.replayReason || "Episodio guardado",
    episodeId: raw.episodeId || raw.episodeMeta?.episodeId || "episode",
    generation: raw.generation ?? raw.episodeMeta?.generation ?? null,
    seed: String(raw.seed ?? ""),
    scenarioId: raw.scenarioId || raw.provenance?.scenarioId || raw.episodeMeta?.scenarioId || "base",
    difficulty: raw.difficulty || raw.episodeMeta?.difficulty || "normal",
    width: raw.width || 15,
    height: raw.height || 11,
    wavesTarget: raw.wavesTarget || 10,
    actionNames: raw.actionNames || [],
    obsNames: raw.obsNames || [],
    frames,
    result: raw.result || null,
    actionsSha256: raw.actionsSha256 || null,
  };
}

/**
 * Formats an agent counter value honestly: returns "No registrado en Piloto 001"
 * when stats are absent in historical v1 traces.
 */
export function formatAgentStat(agent, key, isPilot001 = false) {
  if (!agent?.stats || agent.stats[key] === undefined || agent.stats[key] === null) {
    return isPilot001 ? PILOT001_UNRECORDED : "—";
  }
  return String(agent.stats[key]);
}
