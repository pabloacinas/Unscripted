export const byId = id => document.getElementById(id);
export const number = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 3 });
export const percent = new Intl.NumberFormat("es-ES", { style: "percent", maximumFractionDigits: 1 });
export const format = value => value == null ? "—" : number.format(value);
export const labelOf = (labels, key) => Object.hasOwn(labels, key) ? labels[key] : key;

export function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

export function options(select, choices, placeholder) {
  select.replaceChildren(...choices.map(([value, text]) => new Option(text, value)));
  if (!choices.length) select.append(new Option(placeholder, ""));
  select.disabled = !choices.length;
}

export const PHASES = { preparation: "Preparación", attack: "Ataque" };
export const ARMS = { enabled: "Transferencia habilitada", disabled: "Reentrenado sin transferencia", random: "Azar uniforme",
  initial: "Generación inicial", selected: "Modelo seleccionado", ablation: "Ablación al evaluar" };
export const SPLITS = { development: "Desarrollo", train: "Entrenamiento", training: "Entrenamiento", validation: "Validación",
  test: "Prueba", known: "Prueba conocida", generalization: "Generalización" };
export const RESULTS = { finished: "Cerrado", partial: "Parcial", failed: "Fallido", invalid: "Inválido" };
export const ACTIONS = { wait: "Esperar", move_n: "Mover al norte", move_e: "Mover al este", move_s: "Mover al sur",
  move_w: "Mover al oeste", gather_food: "Recolectar comida", eat: "Comer", rest: "Descansar",
  melee: "Atacar de cerca", give_food: "Transferir comida" };
export const REASONS = { boundary: "Límite del mapa", energy: "Energía insuficiente", unavailable: "Condiciones de la acción no satisfechas",
  empty: "Inventario vacío", full: "Energía al máximo", disabled: "Transferencia deshabilitada", extinction: "Extinción",
  horizon: "Horizonte alcanzado" };
export const EVENTS = { damage: "Daño", gather: "Recolección", eat: "Consumo", give_attempt: "Intento de transferencia",
  give: "Transferencia efectiva", death: "Baja", spawn: "Aparición", retreat: "Retirada",
  depleted: "Agotamiento", wave_end: "Fin de oleada", end: "Fin de episodio" };
const RESOLUTION = { applied: "Aplicada", no_effect: "Sin efecto", unrecorded: "Resolución sin registrar" };
const STATS = { hp: "Salud", energy: "Energía", hunger: "Hambre", food: "Comida" };

function entityLabel(ref) {
  if (!ref) return "";
  if (ref.type === "agent") return "P" + (ref.id + 1);
  return (ref.type === "enemy" ? "Enemigo " : "Recurso ") + ref.id;
}

export function eventLabel(event) {
  if (event.type === "give") {
    const source = entityLabel(event.actor);
    const recipient = entityLabel(event.target);
    const amount = event.payload.amount;
    const direction = source && recipient ? source + " → " + recipient : source || recipient;
    const units = Number.isFinite(amount) ? format(amount) + (amount === 1 ? " unidad de comida" : " unidades de comida") : "";
    return [EVENTS.give, direction, units].filter(Boolean).join(" · ");
  }
  const detail = [];
  if (event.actor) detail.push(entityLabel(event.actor));
  if (event.target) detail.push(entityLabel(event.target));
  if (Number.isFinite(event.payload.amount)) detail.push(format(event.payload.amount));
  if (Number.isFinite(event.payload.wave)) detail.push("Oleada " + event.payload.wave);
  if (event.payload.end_reason) detail.push(labelOf(REASONS, event.payload.end_reason));
  return [labelOf(EVENTS, event.type), ...detail].join(" · ");
}

export function renderAgent(trace, frame, agent) {
  const container = byId("agent-state");
  byId("agent-empty").hidden = Boolean(agent);
  container.replaceChildren();
  if (!agent) return;
  const position = agent.x === null ? "" : " · Celda " + agent.x + ", " + agent.y;
  container.append(element("p", "P" + (agent.id + 1) + " · " + (agent.alive ? "Con vida" : "Baja") + position));
  const stats = element("div", undefined, "stats");
  for (const [key, label] of Object.entries(STATS)) {
    const row = element("div", undefined, "stat");
    const definition = trace.statDefinitions?.[key];
    row.append(element("span", label), element("b", format(agent[key]) + (definition?.unit ? " " + definition.unit : "")));
    if (definition) {
      const meter = element("meter");
      meter.min = definition.min;
      meter.max = definition.max;
      meter.value = agent[key];
      meter.optimum = definition.higherIsBetter ? definition.max : definition.min;
      meter.setAttribute("aria-label", label);
      row.append(meter);
    }
    stats.append(row);
  }
  container.append(stats, element("p", "Un valor de hambre mayor indica más hambre."));
  container.append(element("h3", "Decisión del paso"));
  if (agent.decision) {
    const { observedTick, resolution, reason } = agent.decision;
    container.append(element("p", labelOf(ACTIONS, trace.actionNames[agent.action]) + " · " + labelOf(RESOLUTION, resolution)),
      element("p", "Observación en tick " + observedTick + " · Estado tras tick " + frame.tick));
    if (reason) container.append(element("p", labelOf(REASONS, reason)));
  } else {
    container.append(element("p", frame.tick === 0 ? "Estado inicial, antes de la primera decisión." : "Sin decisión en este paso."));
  }
  const events = frame.events.filter(event => [event.actor, event.target].some(ref => ref?.type === "agent" && ref.id === agent.id));
  if (events.length) {
    container.append(element("h3", "Eventos del tick"));
    const list = element("ul");
    for (const event of events) list.append(element("li", eventLabel(event)));
    container.append(list);
  }
}

function scaleOf(values, declared) {
  if (declared && Number.isFinite(declared.min) && Number.isFinite(declared.max) && declared.min < declared.max) {
    return { min: declared.min, max: declared.max, source: "Escala exportada" };
  }
  const limit = Math.max(0, ...values.map(Math.abs));
  return { min: -limit, max: limit, source: "Escala del vector en este tick" };
}

export function renderNetwork(trace, frame, agent, inspectNode) {
  const root = byId("network");
  const previouslyFocused = root.contains(document.activeElement) ? document.activeElement?.dataset.node : null;
  root.replaceChildren();
  if (!agent?.decision?.neural) {
    const explanation = !trace ? "Selecciona un episodio para abrir la red."
      : frame.tick === 0 ? "El tick inicial precede a la primera decisión."
      : !agent.decision ? "Este protagonista no tomó una decisión en el paso."
      : "La captura no contiene activaciones para esta decisión.";
    root.append(element("p", explanation));
    return;
  }
  const { neural, observedTick, resolution, reason } = agent.decision;
  const spec = trace.capture.policySpecs[agent.id];
  root.append(element("p", "Observación del tick " + observedTick + " · Resolución en tick " + frame.tick));
  root.append(element("p", labelOf(ACTIONS, trace.actionNames[agent.action]) + " · " + labelOf(RESOLUTION, resolution)
    + (reason ? " · " + labelOf(REASONS, reason) : "")));
  const readout = element("p", "Enfoca un nodo para leer su valor.", "network-value");
  const layers = [
    { id: "Entradas", values: neural.input, names: trace.obsNames },
    ...spec.layers.map((layer, index) => ({ ...layer, values: neural.layers[index] })),
    { id: "Salida · " + spec.outputKind, values: neural.output, names: trace.actionNames, output: true }
  ];
  for (const [layerIndex, layer] of layers.entries()) {
    const section = element("section", undefined, "network-layer");
    const title = layer.id + (layer.activation ? " · " + layer.activation : "");
    section.append(element("h3", title));
    const { min, max, source } = scaleOf(layer.values, layer.scale);
    section.append(element("p", source + " " + format(min) + " a " + format(max)));
    const nodes = element("div", undefined, "network-nodes");
    layer.values.forEach((value, i) => {
      const chosen = layer.output && i === agent.action;
      const outside = value < min || value > max;
      const name = layer.names?.[i] ?? "Nodo " + (i + 1);
      const detail = title + " / " + name + " = " + String(value) + (outside ? " · Fuera de escala" : "") + (chosen ? " · Acción pedida" : "");
      const button = element("button", String(i + 1) + (outside ? "!" : ""), chosen ? "selected" : undefined);
      button.dataset.node = layerIndex + "/" + i;
      const limit = Math.max(Math.abs(min), Math.abs(max));
      const alpha = limit ? Math.min(1, Math.abs(value) / limit) : 0;
      button.style.setProperty("--signal", "rgba(" + (value < 0 ? "201,110,80," : "91,178,152,") + (.09 + alpha * .32) + ")");
      button.setAttribute("aria-label", detail);
      button.title = detail;
      const update = () => { readout.textContent = detail; inspectNode(button.dataset.node); };
      button.addEventListener("focus", update);
      button.addEventListener("click", update);
      button.addEventListener("pointerenter", () => { readout.textContent = detail; });
      if (button.dataset.node === inspectNode()) readout.textContent = detail;
      nodes.append(button);
    });
    section.append(nodes);
    root.append(section);
  }
  root.prepend(readout);
  if (previouslyFocused) {
    Array.from(root.querySelectorAll("button")).find(button => button.dataset.node === previouslyFocused)?.focus({ preventScroll: true });
  }
}
