export const AGENTS = [
  { id: 0, key: "alpha", name: "Alpha", legacy: "P1", accent: "#66d2c4", shape: "◆", portrait: "/assets/portraits/alpha.png" },
  { id: 1, key: "beta", name: "Beta", legacy: "P2", accent: "#e6a952", shape: "●", portrait: "/assets/portraits/beta.png" },
  { id: 2, key: "gamma", name: "Gamma", legacy: "P3", accent: "#c29be6", shape: "▲", portrait: "/assets/portraits/gamma.png" },
  { id: 3, key: "delta", name: "Delta", legacy: "P4", accent: "#a6cf6b", shape: "■", portrait: "/assets/portraits/delta.png" },
];

export const ACTION_LABELS = {
  wait: "Esperando",
  move_n: "Moviéndose al norte",
  move_e: "Moviéndose al este",
  move_s: "Moviéndose al sur",
  move_w: "Moviéndose al oeste",
  gather_food: "Recolectando alimento",
  eat: "Comiendo",
  rest: "Descansando",
  melee: "Combatiendo",
  give_food: "Compartiendo comida",
};

export const ACTION_SHORT = {
  wait: "Esperar",
  move_n: "Norte",
  move_e: "Este",
  move_s: "Sur",
  move_w: "Oeste",
  gather_food: "Recolectar",
  eat: "Comer",
  rest: "Descansar",
  melee: "Atacar",
  give_food: "Compartir",
};

export const PHASE_LABELS = {
  preparation: "Preparación",
  attack: "Ataque",
};

export const MODE_META = {
  live: { id: "live", label: "EN DIRECTO", short: "Directo", description: "Muestra una partida evaluándose ahora mismo en el motor." },
  best_team: { id: "best_team", label: "MEJOR EQUIPO", short: "Mejor equipo", description: "Reproduce automáticamente al campeón de cada generación terminada." },
  fast: { id: "fast", label: "ENTRENAMIENTO RÁPIDO", short: "Rápido", description: "Dedica toda la CPU a entrenar sin renderizar cada partida." },
  auto: { id: "auto", label: "MODO AUTOMÁTICO", short: "Automático", description: "Reproduce hitos reales del entrenamiento (récords, cooperación, victorias)." },
};

export const TRAINING_STATES = {
  idle: "Listo",
  created: "Preparado",
  running: "Entrenando",
  paused: "En pausa",
  saving: "Guardando",
  stopped: "Detenido y guardado",
  completed: "Finalizado",
  error: "Error",
  readonly: "Solo lectura",
};

export const REPLAY_REASON_LABELS = {
  best_team: "Mejor equipo de la generación",
  milestone_record: "Nuevo récord de oleadas",
  milestone_coop: "Cooperación destacada",
  milestone_victory: "Victoria completa",
  history: "Episodio guardado",
  pilot001: "Archivo histórico · Piloto 001",
};

export const DEFAULT_SETTINGS = {
  targetFps: 10,
  initialZoom: 1,
  autoFollow: false,
  effectsDensity: "normal", // "off" | "low" | "normal"
  showFloatingNumbers: true,
  largeText: false,
  reducedMotion: false,
  showHints: true,
};

const SETTINGS_KEY = "unscripted_settings_v2";

export function loadSettings() {
  try {
    const raw = typeof localStorage !== "undefined" ? localStorage.getItem(SETTINGS_KEY) : null;
    const parsed = raw ? JSON.parse(raw) : {};
    const reduced = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
    return { ...DEFAULT_SETTINGS, reducedMotion: reduced, ...parsed };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

export function saveSettings(next) {
  const merged = { ...DEFAULT_SETTINGS, ...next };
  try {
    if (typeof localStorage !== "undefined") {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(merged));
    }
  } catch {
    // ignore storage quota errors
  }
  return merged;
}

/**
 * Pure helper guaranteeing strict distinction between live simulation and replays.
 * Never labels a replay as live.
 */
export function describeFrameSource(packet, activeMode = "live") {
  if (activeMode === "fast") {
    return {
      isLive: false,
      badgeClass: "badge-fast",
      badgeText: "⚡ ENTRENAMIENTO RÁPIDO",
      reason: "Renderizado en pausa para máxima velocidad de CPU",
    };
  }
  if (!packet) {
    return {
      isLive: false,
      badgeClass: "badge-replay",
      badgeText: "EN ESPERA",
      reason: "Esperando primer fotograma del motor",
    };
  }
  if (packet.source === "live") {
    return {
      isLive: true,
      badgeClass: "badge-live",
      badgeText: "EN DIRECTO",
      reason: packet.teamLabel ? `${packet.teamLabel} · ejecución real en curso` : "Simulación ejecutándose en vivo",
    };
  }
  const kindLabel = REPLAY_REASON_LABELS[packet.replayKind] || "Repetición registrada";
  const reason = packet.replayReason || kindLabel;
  return {
    isLive: false,
    badgeClass: packet.isPilot001 ? "badge-pilot" : "badge-replay",
    badgeText: packet.isPilot001 ? "↻ REPETICIÓN · PILOTO 001" : "↻ REPETICIÓN",
    reason,
  };
}

/**
 * Pure helper validating decoupled pause semantics:
 * viewerPaused never pauses training, and trainingPaused never forces viewer unpaused.
 */
export function computeControlFlags(trainingState, viewerPaused, readOnly = false) {
  const isRunning = trainingState === "running";
  const isPaused = trainingState === "paused";
  const canStart = !readOnly && (trainingState === "idle" || trainingState === "created" || trainingState === "stopped");
  const canPauseTraining = !readOnly && isRunning;
  const canResumeTraining = !readOnly && isPaused;
  const canStopSave = !readOnly && (isRunning || isPaused);
  const canReset = !readOnly;
  return {
    canStart,
    canPauseTraining,
    canResumeTraining,
    canStopSave,
    canReset,
    viewerPaused: Boolean(viewerPaused),
    trainingActiveInBackground: isRunning && Boolean(viewerPaused),
  };
}

export function agentNameById(id, agentsList = null) {
  if (agentsList && agentsList[id]?.name) return agentsList[id].name;
  return AGENTS[id]?.name ?? `Protagonista ${id + 1}`;
}

export function formatDuration(seconds) {
  if (seconds == null || !Number.isFinite(seconds)) return "—";
  const s = Math.max(0, Math.round(seconds));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  if (m >= 60) {
    const h = Math.floor(m / 60);
    return `${h} h ${String(m % 60).padStart(2, "0")} min`;
  }
  if (m > 0) return `${m} min ${String(rem).padStart(2, "0")} s`;
  return `${rem} s`;
}

export function formatClock(seconds) {
  if (seconds == null || !Number.isFinite(seconds)) return "00:00";
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const rem = s % 60;
  if (h > 0) return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
  return `${String(m).padStart(2, "0")}:${String(rem).padStart(2, "0")}`;
}

export function fmtNum(val, digits = 2) {
  if (val == null || !Number.isFinite(val)) return "—";
  return new Intl.NumberFormat("es-ES", { maximumFractionDigits: digits }).format(val);
}

export function fmtPct(val, digits = 1) {
  if (val == null || !Number.isFinite(val)) return "—";
  return new Intl.NumberFormat("es-ES", { style: "percent", maximumFractionDigits: digits }).format(val);
}
