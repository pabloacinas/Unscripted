import { fetchJson, validateIndex, validateTrace, validateMetrics } from "./data.mjs";
import { COLORS, mapView } from "./map.mjs";
import { comparison } from "./compare.mjs";
import { ARMS, EVENTS, PHASES, REASONS, RESULTS, SPLITS, byId, element, eventLabel, labelOf, options,
  renderAgent, renderNetwork } from "./ui.mjs";

const TRANSPORT = ["timeline", "speed", "play", "zoom-out", "zoom-in", "fit", "follow"];
const EVENT_PAGE = 80;
const EXAMPLE = { runId: "r1-enabled", episodeId: "r1-enabled-g0", tick: 131 };
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
if (reducedMotion.matches) byId("motion").checked = false;

let catalog, run, replay, trace;
let indexRequest, episodeRequest, metricsRequest;
let index = 0, selected = 0, eventLimit = EVENT_PAGE;
let playback = null, eventRows = [], eventButtons = [];
let requestedNode = null, view = "field", tab = "state";
let metricsRunId;
const map = mapView(byId("map"), selectAgent, () => byId("follow").setAttribute("aria-pressed", "false"));
const compare = comparison(episodeId => {
  setView("field");
  byId("episodes").value = episodeId;
  openEpisode(episodeId);
});

function setView(next) {
  view = next;
  byId("field").hidden = view !== "field";
  byId("episode-field").hidden = view !== "field";
  byId("compare").hidden = view !== "compare";
  byId("field-view").setAttribute("aria-pressed", String(view === "field"));
  byId("compare-view").setAttribute("aria-pressed", String(view === "compare"));
  pause();
  if (view === "compare") loadMetrics();
}

function setTab(next) {
  tab = next;
  for (const name of ["state", "network"]) {
    byId(name + "-tab").setAttribute("aria-pressed", String(name === tab));
    byId(name + "-panel").hidden = name !== tab;
  }
  showInspector();
}

function selectAgent(id) {
  if (!trace) return;
  selected = id;
  requestedNode = null;
  paint();
  announce();
}

function setStatus(message) { byId("status").textContent = message; }

function showEmpty(title, message) {
  byId("empty-map").hidden = false;
  byId("empty-title").textContent = title;
  byId("empty-text").textContent = message;
}

function announce() {
  if (trace) byId("announce").textContent = "Tick " + index + ". Protagonista P" + (selected + 1) + ".";
}

function showInspector() {
  const frame = trace?.frames[index];
  const agent = frame?.agents[selected];
  if (tab === "state") renderAgent(trace, frame, agent);
  else renderNetwork(trace, frame, agent, key => {
    if (key !== undefined) requestedNode = key;
    return requestedNode;
  });
}

function updateControls() {
  const last = trace?.frames.length - 1;
  for (const id of TRANSPORT) byId(id).disabled = !trace;
  byId("play").disabled = !trace || last === 0;
  byId("first").disabled = byId("prev").disabled = !trace || index === 0;
  byId("last").disabled = byId("next").disabled = !trace || index === last;
  byId("timeline").max = trace ? String(last) : "0";
  byId("timeline").value = String(index);
  byId("tick").value = trace ? index + " / " + last : "—";
  byId("timeline").setAttribute("aria-valuetext", trace ? "Tick " + index + " de " + last : "Sin episodio");
  byId("play").textContent = playback ? "Pausar" : "Reproducir";
}

function paint(drawMap = true) {
  const frame = trace?.frames[index];
  byId("generation").textContent = trace ? (trace.generation === null ? "Sin generación" : "G" + trace.generation) : "—";
  byId("wave").textContent = frame ? frame.wave + " / 10" : "—";
  byId("phase").textContent = frame ? labelOf(PHASES, frame.phase) : "—";
  byId("cleared").textContent = frame ? String(frame.wavesCompleted) : "—";
  updateControls();
  byId("map-summary").textContent = frame ? "Tick " + frame.tick + ". " + frame.agents.map(agent =>
    "P" + (agent.id + 1) + (agent.alive ? " con vida" : " baja") + (agent.x === null ? "" : " en celda " + agent.x + ", " + agent.y))
    .join(". ") + ". Enemigos " + frame.enemies.length + ". Recursos " + frame.resources.length + "." : "Sin mapa de episodio.";
  for (const [id, button] of Array.from(byId("agent-picker").children).entries()) {
    button.disabled = !trace;
    button.setAttribute("aria-pressed", String(id === selected));
    button.setAttribute("aria-label", "Protagonista P" + (id + 1) + (frame && !frame.agents[id].alive ? ", baja" : ""));
  }
  for (const [tick, button] of eventButtons) {
    if (tick === index) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
  showInspector();
  updateResult();
  if (drawMap) map.render(index, selected);
}

function updateResult() {
  if (!trace) return;
  const result = trace.result;
  const status = labelOf(RESULTS, result.status);
  if (result.status !== "finished" || index === result.terminalTick) {
    byId("result").textContent = [status,
      result.victory === null ? "" : result.victory ? "Victoria W10/4" : "Sin victoria",
      result.terminationReason ? labelOf(REASONS, result.terminationReason) : "",
      result.survivors === null ? "" : "Supervivientes " + result.survivors + "/4"].filter(Boolean).join(" · ");
  } else {
    byId("result").textContent = "";
  }
}

function pause() {
  if (playback) cancelAnimationFrame(playback.raf);
  playback = null;
  updateControls();
  map.render(index, selected);
}

function jump(next) {
  pause();
  if (!trace) return;
  index = Math.max(0, Math.min(trace.frames.length - 1, next));
  paint();
  announce();
}

function tickTime() { return 200 / Number(byId("speed").value); }

function cycle(now) {
  if (!playback) return;
  if (playback.last === null) playback.last = now;
  const duration = tickTime();
  playback.clock += Math.min(now - playback.last, 250);
  playback.last = now;
  const steps = Math.floor(playback.clock / duration);
  if (steps) {
    playback.clock -= steps * duration;
    index = Math.min(index + steps, trace.frames.length - 1);
    playback.interpolate = steps === 1;
    paint(false);
  }
  const motion = byId("motion").checked && playback.interpolate;
  map.render(index, selected, motion ? playback.clock / duration : 1, motion);
  if (index === trace.frames.length - 1 && (!motion || playback.clock / duration > .92)) {
    pause();
    announce();
  } else if (index === trace.frames.length - 1) {
    // At the last tick, finish its visual transition without advancing again.
    playback.raf = requestAnimationFrame(finishCycle);
  } else {
    playback.raf = requestAnimationFrame(cycle);
  }
}

function finishCycle(now) {
  if (!playback) return;
  const fraction = Math.min(1, (playback.clock + now - playback.last) / tickTime());
  if (fraction >= 1 || !byId("motion").checked) {
    pause();
    announce();
    return;
  }
  map.render(index, selected, fraction, true);
  playback.raf = requestAnimationFrame(finishCycle);
}

function togglePlayback() {
  if (!trace || trace.frames.length < 2) return;
  if (playback) {
    pause();
    announce();
    return;
  }
  if (index === trace.frames.length - 1) jump(0);
  playback = { clock: 0, last: null, raf: requestAnimationFrame(cycle), interpolate: false };
  updateControls();
}

function clearTrace(title, message) {
  pause();
  trace = null;
  index = 0;
  requestedNode = null;
  byId("announce").textContent = "";
  map.load(null);
  byId("provenance").textContent = "";
  byId("result").textContent = "";
  showEmpty(title, message);
  prepareEvents();
  paint();
}

function prepareEvents() {
  eventRows = [];
  if (trace) {
    for (const frame of trace.frames) {
      const previous = trace.frames[frame.tick - 1];
      if (previous && previous.phase !== frame.phase) {
        eventRows.push({ tick: frame.tick, type: "phase", label: "Cambio a " + labelOf(PHASES, frame.phase) });
      }
      for (const event of frame.events) eventRows.push({ tick: frame.tick, type: event.type, label: eventLabel(event) });
    }
  }
  const types = Array.from(new Set(eventRows.map(event => event.type)));
  options(byId("event-filter"), types.length ? [["", "Todos"], ...types.map(type =>
    [type, type === "phase" ? "Cambio de fase" : labelOf(EVENTS, type)])] : [], "Todos");
  byId("event-filter").value = "";
  eventLimit = EVENT_PAGE;
  renderEvents();
}

function renderEvents() {
  const root = byId("event-list");
  const filter = byId("event-filter").value;
  const filtered = eventRows.filter(event => !filter || event.type === filter);
  const fragment = document.createDocumentFragment();
  eventButtons = [];
  for (const event of filtered.slice(0, eventLimit)) {
    const row = element("li");
    const button = element("button");
    button.append(element("time", "T" + event.tick), document.createTextNode(event.label));
    button.addEventListener("click", () => jump(event.tick));
    if (event.tick === index) button.setAttribute("aria-current", "true");
    eventButtons.push([event.tick, button]);
    row.append(button);
    fragment.append(row);
  }
  root.replaceChildren(fragment);
  byId("more-events").hidden = filtered.length <= eventLimit;
  byId("event-empty").hidden = Boolean(filtered.length);
  byId("event-empty").textContent = trace ? "El episodio no contiene eventos de este tipo." : "Los eventos aparecerán cuando se abra una traza.";
}

async function openEpisode(episodeId) {
  episodeRequest?.abort();
  const controller = new AbortController();
  episodeRequest = controller;
  const selectedRun = run;
  replay = selectedRun?.replays.find(item => item.episodeId === episodeId);
  const entry = replay;
  if (!entry?.traceUrl) {
    const message = entry ? "Estado de la exportación · " + labelOf(RESULTS, entry.status) + ". Sin archivo de reproducción."
      : "La corrida aún no contiene episodios exportados.";
    clearTrace("Sin reproducción", message);
    setStatus(message);
    return;
  }
  clearTrace("Abriendo episodio", "Leyendo traza local…");
  setStatus("Cargando la traza…");
  try {
    const payload = await fetchJson(entry.traceUrl, controller.signal);
    if (controller.signal.aborted) return;
    trace = validateTrace(payload, selectedRun, entry);
    index = 0;
    selected = 0;
    byId("empty-map").hidden = true;
    const source = trace.provenance;
    byId("provenance").textContent = [labelOf(ARMS, source.arm), labelOf(SPLITS, source.split),
      "Caso " + source.caseId, "Escenario " + source.scenarioId, "Semilla " + trace.seed,
      source.replicateId == null ? "" : "Réplica " + source.replicateId,
      source.modelId == null ? "" : "Modelo " + source.modelId].filter(Boolean).join(" · ");
    map.load(trace);
    prepareEvents();
    paint();
    setStatus("Reproducción " + trace.episodeId + " abierta.");
  } catch (error) {
    if (controller.signal.aborted) return;
    clearTrace("Traza no disponible", error.message);
    setStatus(error.message);
  }
}

async function loadMetrics() {
  if (metricsRunId === run?.runId && metricsRunId !== undefined) return;
  metricsRequest?.abort();
  const selectedRun = run;
  if (!selectedRun?.metricsUrl) {
    compare.load(selectedRun, null);
    return;
  }
  const controller = new AbortController();
  metricsRequest = controller;
  compare.load(selectedRun, null, "Cargando métricas registradas…");
  try {
    const payload = await fetchJson(selectedRun.metricsUrl, controller.signal);
    if (controller.signal.aborted) return;
    compare.load(selectedRun, validateMetrics(payload, selectedRun));
    metricsRunId = selectedRun.runId;
  } catch (error) {
    if (!controller.signal.aborted) compare.load(selectedRun, null, error.message);
  }
}

function openRun(runId, preferredEpisode) {
  run = catalog?.runs.find(item => item.runId === runId);
  metricsRunId = undefined;
  metricsRequest?.abort();
  compare.load(run, null);
  const choices = (run?.replays ?? []).map(item => [item.episodeId,
    [item.generation === null ? "Sin generación" : "G" + item.generation,
      "Caso " + item.caseId, labelOf(SPLITS, item.split), labelOf(RESULTS, item.status)].join(" · ")]);
  options(byId("episodes"), choices, "Sin episodios");
  const candidate = run?.replays.find(item => item.episodeId === preferredEpisode)
    ?? run?.replays.find(item => item.status === "finished") ?? run?.replays[0];
  if (candidate) byId("episodes").value = candidate.episodeId;
  const opening = openEpisode(candidate?.episodeId);
  if (view === "compare") loadMetrics();
  return opening;
}

function updateGuideExample(message) {
  const available = catalog?.runs.some(item => item.runId === EXAMPLE.runId
    && item.replays.some(entry => entry.episodeId === EXAMPLE.episodeId && entry.traceUrl));
  byId("guide-transfer").disabled = !available;
  byId("guide-availability").textContent = available ? "" : message ?? "Este catálogo no incluye el episodio del ejemplo.";
}

async function openGuideExample() {
  byId("guide").close();
  setView("field");
  setTab("state");
  byId("runs").value = EXAMPLE.runId;
  await openRun(EXAMPLE.runId, EXAMPLE.episodeId);
  if (trace?.episodeId !== EXAMPLE.episodeId || view !== "field") return;
  const transfer = trace.frames[EXAMPLE.tick]?.events.find(event => event.type === "give"
    && event.actor?.type === "agent" && event.target?.type === "agent");
  if (!transfer) {
    setStatus("La traza se abrió, pero el tick 131 no contiene la transferencia del ejemplo.");
    return;
  }
  selected = transfer.actor.id;
  byId("event-filter").value = "give";
  eventLimit = EVENT_PAGE;
  renderEvents();
  jump(EXAMPLE.tick);
  setStatus("Tick " + EXAMPLE.tick + " · " + eventLabel(transfer));
  byId("agent-picker").children[selected].focus();
}

async function loadIndex() {
  catalog = null;
  updateGuideExample("Comprobando si el ejemplo está en el catálogo…");
  indexRequest?.abort();
  episodeRequest?.abort();
  metricsRequest?.abort();
  const controller = new AbortController();
  indexRequest = controller;
  const previousRun = run?.runId;
  const previousEpisode = replay?.episodeId;
  options(byId("runs"), [], "Cargando…");
  options(byId("episodes"), [], "Cargando…");
  setStatus("Cargando el índice local…");
  clearTrace("Cuenca seca", "Leyendo el catálogo de episodios…");
  compare.load(null, null, "Cargando el índice local…");
  try {
    const payload = await fetchJson("/data/index.json", controller.signal);
    if (controller.signal.aborted) return;
    catalog = validateIndex(payload);
    updateGuideExample();
    options(byId("runs"), catalog.runs.map(item => [item.runId, item.label]), "Sin corridas");
    if (catalog.runs.length) {
      const candidate = catalog.runs.find(item => item.runId === previousRun) ?? catalog.runs[0];
      byId("runs").value = candidate.runId;
      openRun(candidate.runId, previousEpisode);
    } else {
      run = null;
      replay = null;
      options(byId("episodes"), [], "Sin episodios");
      const message = "El índice local aún no contiene ejecuciones.";
      clearTrace("Sin ejecuciones", message);
      setStatus(message);
      compare.load(null, null, message);
    }
  } catch (error) {
    if (controller.signal.aborted) return;
    run = null;
    replay = null;
    updateGuideExample("No se pudo leer el catálogo. Usa Actualizar índice para volver a intentarlo.");
    options(byId("runs"), [], "Índice no disponible");
    options(byId("episodes"), [], "Sin episodios");
    clearTrace("Índice no disponible", error.message);
    setStatus(error.message);
    compare.load(null, null, error.message);
  }
}

for (const [id, color] of COLORS.entries()) {
  const button = element("button", "P" + (id + 1));
  button.style.setProperty("--agent-color", color);
  button.addEventListener("click", () => selectAgent(id));
  byId("agent-picker").append(button);
}
byId("guide-open").addEventListener("click", () => {
  if (playback) pause();
  byId("guide").showModal();
});
byId("guide-close").addEventListener("click", () => byId("guide").close());
byId("guide-transfer").addEventListener("click", openGuideExample);
byId("reload").addEventListener("click", loadIndex);
byId("runs").addEventListener("change", event => openRun(event.target.value));
byId("episodes").addEventListener("change", event => openEpisode(event.target.value));
byId("field-view").addEventListener("click", () => setView("field"));
byId("compare-view").addEventListener("click", () => setView("compare"));
byId("state-tab").addEventListener("click", () => setTab("state"));
byId("network-tab").addEventListener("click", () => setTab("network"));
byId("play").addEventListener("click", togglePlayback);
byId("first").addEventListener("click", () => jump(0));
byId("last").addEventListener("click", () => jump(trace.frames.length - 1));
byId("prev").addEventListener("click", () => jump(index - 1));
byId("next").addEventListener("click", () => jump(index + 1));
byId("timeline").addEventListener("input", event => jump(Number(event.target.value)));
byId("speed").addEventListener("change", () => { if (playback) playback.clock = 0; });
byId("zoom-in").addEventListener("click", () => map.zoom(1.25));
byId("zoom-out").addEventListener("click", () => map.zoom(.8));
byId("fit").addEventListener("click", map.fit);
byId("follow").addEventListener("click", event => {
  const enabled = event.currentTarget.getAttribute("aria-pressed") !== "true";
  event.currentTarget.setAttribute("aria-pressed", String(enabled));
  map.follow(enabled);
});
byId("event-filter").addEventListener("change", () => { eventLimit = EVENT_PAGE; renderEvents(); });
byId("more-events").addEventListener("click", () => { eventLimit += EVENT_PAGE; renderEvents(); });
document.addEventListener("visibilitychange", () => { if (document.hidden && playback) pause(); });
reducedMotion.addEventListener("change", event => { if (event.matches) byId("motion").checked = false; });
document.addEventListener("keydown", event => {
  if (!trace || view !== "field" || event.altKey || event.ctrlKey || event.metaKey
    || event.target.closest("button, input, select, textarea, a, summary, [contenteditable=true]")) return;
  const bindings = { " ": togglePlayback, ArrowLeft: () => jump(index - 1), ArrowRight: () => jump(index + 1) };
  if (Object.hasOwn(bindings, event.key)) {
    event.preventDefault();
    bindings[event.key]();
  } else if (/^[1-4]$/.test(event.key)) selectAgent(Number(event.key) - 1);
});
loadIndex();
