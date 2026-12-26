import { ACTION_LABELS, ACTION_SHORT, AGENTS, fmtNum, fmtPct } from "../constants.mjs";
import { formatAgentStat } from "../pilot001_compat.mjs";
import { el } from "../ui_helpers.mjs";

const CARD_ACTION_LABELS = {
  wait: "Esperando",
  move_n: "Al norte",
  move_e: "Al este",
  move_s: "Al sur",
  move_w: "Al oeste",
  gather_food: "Recolectando",
  eat: "Comiendo",
  rest: "Descansando",
  melee: "Combatiendo",
  give_food: "Compartiendo",
};

function describeSensors(obsNames, inputVec) {
  if (!Array.isArray(inputVec) || !Array.isArray(obsNames) || !inputVec.length) return [];
  const map = Object.create(null);
  obsNames.forEach((n, i) => {
    map[n] = inputVec[i];
  });
  const chips = [];
  if (map.food_present > 0.5) {
    const dir = `${map.food_dy < -0.05 ? "N" : map.food_dy > 0.05 ? "S" : ""}${map.food_dx > 0.05 ? "E" : map.food_dx < -0.05 ? "O" : ""}` || "aquí";
    chips.push(map.food_can_gather > 0.5 ? `Alimento al alcance (${dir})` : `Alimento detectado (${dir})`);
  } else {
    chips.push("Sin alimento detectado");
  }
  const hasEnemy = (map.enemy0_present ?? map.enemy_present) > 0.5;
  if (hasEnemy) {
    const canHit = map.enemy0_can_melee > 0.5;
    chips.push(canHit ? "Depredador al alcance de ataque" : "Depredador cercano");
  } else {
    chips.push("Sin amenazas a la vista");
  }
  let alliesNear = 0;
  let canGive = false;
  for (let i = 0; i < 3; i++) {
    if (map[`ally${i}_present`] > 0.5) alliesNear++;
    if (map[`ally${i}_can_give`] > 0.5) canGive = true;
  }
  chips.push(alliesNear ? `${alliesNear} aliado(s) detectado(s)` : "Sin aliados detectados");
  if (canGive) chips.push("Puede compartir comida ahora");
  if (map.last_action_failed > 0.5) chips.push("Última acción sin efecto");
  return chips;
}

/**
 * Renders the 4 protagonist summary cards (Alpha, Beta, Gamma, Delta) and the
 * detailed inspector for the selected protagonist. Never invents thoughts or intentions.
 */
export function renderProtagonistsPanel({
  cardsRoot,
  inspectorRoot,
  frame,
  actionNames,
  obsNames,
  selectedId,
  actionHistoryByAgent,
  isPilot001 = false,
  onSelect,
  onOpenNeural,
}) {
  const agents = frame?.agents || AGENTS.map((a) => ({ id: a.id, name: a.name, hp: 100, hunger: 0, energy: 100, food: 1, alive: true }));

  // 1. Summary cards (always visible)
  cardsRoot.replaceChildren(
    ...agents.map((ag) => {
      const meta = AGENTS[ag.id] || AGENTS[0];
      const actKey = ag.action != null ? actionNames?.[ag.action] : null;
      const actLabel = !ag.alive ? "Caído" : actKey ? CARD_ACTION_LABELS[actKey] || ACTION_LABELS[actKey] || actKey : "En espera";
      return el(
        "button",
        {
          type: "button",
          class: `agent-card${ag.id === selectedId ? " selected" : ""}${ag.alive ? "" : " dead"}`,
          style: { "--agent-accent": meta.accent },
          "aria-pressed": String(ag.id === selectedId),
          onClick: () => onSelect(ag.id),
        },
        el("img", { src: meta.portrait, alt: meta.name, class: "pixel" }),
        el(
          "div",
          {},
          el("div", { class: "agent-card-head" }, el("span", { style: { color: meta.accent } }, `${meta.shape} ${ag.name || meta.name}${ag.originalLabel || isPilot001 ? ` (${ag.originalLabel || meta.legacy})` : ""}`), el("span", { class: "mono" }, ag.alive ? `${ag.hp}` : "✕")),
          el("div", { class: "agent-card-act" }, actLabel),
          el(
            "div",
            { class: "mini-bars" },
            el("div", { class: "mini-bar bar-hp", title: `Salud ${ag.hp}/100` }, el("i", { style: { width: `${Math.max(0, Math.min(100, ag.hp))}%` } })),
            el("div", { class: "mini-bar bar-hunger", title: `Hambre ${ag.hunger}/100` }, el("i", { style: { width: `${Math.max(0, Math.min(100, ag.hunger))}%` } })),
            el("div", { class: "mini-bar bar-energy", title: `Energía ${ag.energy}/100` }, el("i", { style: { width: `${Math.max(0, Math.min(100, ag.energy))}%` } }))
          )
        )
      );
    })
  );

  // 2. Detailed Inspector for selected protagonist
  const ag = agents[selectedId] || agents[0];
  const meta = AGENTS[ag.id] || AGENTS[0];
  const actKey = ag.action != null ? actionNames?.[ag.action] : null;
  const neural = ag.decision?.neural || null;
  const sensorChips = describeSensors(obsNames, neural?.input);
  const hist = actionHistoryByAgent?.get(ag.id) || [];

  inspectorRoot.replaceChildren(
    el(
      "div",
      { class: "inspector-head" },
      el(
        "div",
        {},
        el("strong", { style: { color: meta.accent, fontSize: "0.94rem" } }, `${ag.name || meta.name}${ag.originalLabel || isPilot001 ? ` (${ag.originalLabel || meta.legacy})` : ""}`),
        el("div", { class: "muted", style: { fontSize: "0.75rem" } }, `${ag.alive ? "Con vida" : "Caído"}${ag.x != null ? ` · Posición (${ag.x}, ${ag.y})` : ""}`)
      ),
      el("button", { type: "button", class: "btn btn-sm", onClick: () => onOpenNeural(ag.id) }, "Red neuronal")
    ),
    el(
      "div",
      { class: "inspector-stats-grid" },
      el("div", { class: "inspector-stat" }, el("span", {}, "Salud"), el("b", {}, `${ag.hp} / 100`)),
      el("div", { class: "inspector-stat" }, el("span", {}, "Hambre"), el("b", {}, `${ag.hunger} / 100`)),
      el("div", { class: "inspector-stat" }, el("span", {}, "Energía"), el("b", {}, `${ag.energy} / 100`)),
      el("div", { class: "inspector-stat" }, el("span", {}, "Inventario"), el("b", {}, `${ag.food} / 4 comida`)),
      el("div", { class: "inspector-stat" }, el("span", {}, "Recolectado"), el("b", {}, formatAgentStat(ag, "gathered", isPilot001))),
      el("div", { class: "inspector-stat" }, el("span", {}, "Enemigos elim."), el("b", {}, formatAgentStat(ag, "kills", isPilot001))),
      el("div", { class: "inspector-stat" }, el("span", {}, "Daño causado"), el("b", {}, formatAgentStat(ag, "damageDealt", isPilot001))),
      el("div", { class: "inspector-stat" }, el("span", {}, "Daño recibido"), el("b", {}, formatAgentStat(ag, "damageTaken", isPilot001))),
      el("div", { class: "inspector-stat" }, el("span", {}, "Compartido (da)"), el("b", {}, formatAgentStat(ag, "sharedGiven", isPilot001))),
      el("div", { class: "inspector-stat" }, el("span", {}, "Compartido (rec)"), el("b", {}, formatAgentStat(ag, "sharedReceived", isPilot001)))
    ),
    el("div", { class: "inspector-section-title" }, "Información sensorial"),
    sensorChips.length
      ? el("div", { class: "sensor-chips" }, sensorChips.map((c) => el("span", { class: "sensor-chip" }, c)))
      : el("p", { class: "muted" }, "Sin vector sensorial capturado en este paso."),
    el("div", { class: "inspector-section-title" }, "Decisión neuronal"),
    ag.decision
      ? el(
          "div",
          {},
          el(
            "p",
            {},
            el("strong", {}, ACTION_LABELS[actKey] || actKey || "—"),
            ` · ${ag.decision.resolution === "applied" ? "Aplicada" : "Sin efecto"}`
          ),
          neural?.output
            ? renderTopOutputs(neural.output, neural.probabilities, actionNames, ag.action)
            : el("p", { class: "muted", style: { fontSize: "0.75rem" } }, "Puntuaciones neuronales disponibles al inspeccionar.")
        )
      : el("p", { class: "muted" }, "Sin decisión en este paso."),
    el("div", { class: "inspector-section-title" }, "Historial reciente"),
    hist.length
      ? el(
          "div",
          { class: "sensor-chips" },
          hist.slice(0, 8).map((h) => el("span", { class: "sensor-chip" }, `T${h.tick}: ${ACTION_SHORT[h.action] || h.action}`))
        )
      : el("p", { class: "muted" }, "Sin acciones registradas aún.")
  );
}

function renderTopOutputs(logits, probabilities, actionNames, chosenIdx) {
  const ranked = logits
    .map((val, idx) => ({ idx, logit: val, prob: probabilities?.[idx] ?? null }))
    .sort((a, b) => b.logit - a.logit)
    .slice(0, 3);
  const modeNote = probabilities ? "Puntuación (logit) y probabilidad real:" : "Puntuaciones sin normalizar (logits · selección determinista):";
  return el(
    "div",
    { style: { marginTop: "0.3rem", fontSize: "0.75rem" } },
    el("div", { class: "muted", style: { marginBottom: "0.2rem" } }, modeNote),
    ...ranked.map((r) =>
      el(
        "div",
        { class: "inspector-stat", style: { color: r.idx === chosenIdx ? "var(--accent-strong)" : "var(--text-muted)" } },
        el("span", {}, `${r.idx === chosenIdx ? "▸ " : ""}${ACTION_SHORT[actionNames?.[r.idx]] || actionNames?.[r.idx] || r.idx}`),
        el("b", {}, r.prob != null ? `${fmtNum(r.logit, 2)} (${fmtPct(r.prob, 0)})` : fmtNum(r.logit, 2))
      )
    )
  );
}
