import { api, ExperimentSocket } from "../api.mjs";
import {
  computeControlFlags,
  describeFrameSource,
  fmtNum,
  formatClock,
  MODE_META,
  PHASE_LABELS,
  TRAINING_STATES,
} from "../constants.mjs";
import { NarrativeLog } from "../narrative.mjs";
import { normalizeEpisodeTrace } from "../pilot001_compat.mjs";
import { WorldRenderer } from "../render/world_renderer.mjs";
import { renderProtagonistsPanel } from "../components/protagonists.mjs";
import { confirmDialog, el, toast } from "../ui_helpers.mjs";

export function createSimulationScreen(root, app) {
  let experimentId = null;
  let experiment = null;
  let readOnly = false;
  let socket = null;
  let renderer = null;

  let mode = "live";
  let trainingStatus = { state: "idle", generation: 0, generationsPlanned: 0, elapsedSeconds: 0, bestWavesEver: 0, victoriesEver: 0, stepsPerSecond: 0 };
  let viewerPaused = false;
  let hudHidden = false;
  let selectedAgent = 0;
  let includeAllEvents = false;

  // Live vs static episode replay state
  let staticTrace = null;
  let staticTick = 0;
  let replayTimer = null;
  let replaySpeed = 1;
  let lastPacket = null;
  let prevFrame = null;

  const narrative = new NarrativeLog(140);
  const actionHistory = new Map([[0, []], [1, []], [2, []], [3, []]]);

  function recordAgentActions(frame, actionNames) {
    if (!frame?.agents) return;
    for (const ag of frame.agents) {
      if (ag.action == null) continue;
      const list = actionHistory.get(ag.id) || [];
      if (list[0]?.tick === frame.tick) continue;
      list.unshift({ tick: frame.tick, action: actionNames?.[ag.action] || String(ag.action) });
      if (list.length > 20) list.length = 20;
      actionHistory.set(ag.id, list);
    }
  }

  function clearHistory() {
    narrative.reset();
    for (let i = 0; i < 4; i++) actionHistory.set(i, []);
  }

  function renderNarrative() {
    const ul = root.querySelector("#sim-narrative-list");
    if (!ul) return;
    if (!narrative.entries.length) {
      ul.replaceChildren(el("li", { class: "narrative-item" }, "Los acontecimientos aparecerán en cuanto avance la simulación."));
      return;
    }
    ul.replaceChildren(
      ...narrative.entries.slice(0, 60).map((item) =>
        el(
          "li",
          { class: `narrative-item${item.highlight ? " highlight" : ""}` },
          item.tick != null ? el("time", {}, `T${item.tick}`) : null,
          item.text
        )
      )
    );
  }

  function updateHudAndControls() {
    const flags = computeControlFlags(trainingStatus.state, viewerPaused, readOnly);
    const srcInfo = describeFrameSource(lastPacket, mode);

    const badge = root.querySelector("#sim-source-badge");
    const reason = root.querySelector("#sim-source-reason");
    if (badge) {
      badge.className = `badge ${srcInfo.badgeClass}`;
      badge.textContent = srcInfo.badgeText;
    }
    if (reason) {
      reason.textContent = flags.trainingActiveInBackground
        ? `${srcInfo.reason} · Visor en pausa (entrenamiento activo en segundo plano)`
        : srcInfo.reason;
    }

    const frame = lastPacket?.frame;
    const set = (id, val) => {
      const node = root.querySelector(`#${id}`);
      if (node) node.textContent = val;
    };
    const genNow = trainingStatus.generation ?? lastPacket?.generation ?? 0;
    const genPlan = trainingStatus.generationsPlanned || experiment?.generationsPlanned || experiment?.config?.generations || 0;
    set("hud-gen", genPlan ? `${genNow} / ${genPlan}` : `${genNow}`);
    set("hud-wave", frame ? `${frame.wave} / ${lastPacket?.wavesTarget || 10}` : "—");
    set("hud-phase", frame ? PHASE_LABELS[frame.phase] || frame.phase : "—");
    set("hud-alive", frame ? `${frame.agents.filter((a) => a.alive).length} / 4` : "—");
    set("hud-record", `${trainingStatus.bestWavesEver ?? experiment?.bestWaves ?? 0} ol.`);
    set("hud-team", lastPacket?.teamLabel || (staticTrace ? `Episodio ${staticTrace.episodeId}` : "—"));
    set("hud-state", TRAINING_STATES[trainingStatus.state] || trainingStatus.state);
    set("hud-elapsed", formatClock(trainingStatus.elapsedSeconds));

    const pct = genPlan > 0 ? Math.min(100, Math.round((genNow / genPlan) * 100)) : 0;
    const fill = root.querySelector("#hud-progress-fill");
    const pctText = root.querySelector("#hud-progress-pct");
    if (fill) fill.style.width = `${pct}%`;
    if (pctText) pctText.textContent = `${pct}%`;

    // Mode buttons
    root.querySelectorAll(".mode-switch button").forEach((b) => {
      b.classList.toggle("active", b.dataset.mode === mode);
      b.disabled = readOnly && b.dataset.mode !== "best_team";
    });

    // Fast overlay
    const fastOv = root.querySelector("#fast-overlay");
    if (fastOv) {
      fastOv.hidden = mode !== "fast";
      set("fast-gen", genPlan ? `${genNow} / ${genPlan}` : `${genNow}`);
      set("fast-sps", trainingStatus.stepsPerSecond ? `${fmtNum(trainingStatus.stepsPerSecond, 0)} pasos/s` : "Calculando…");
      set("fast-record", `${trainingStatus.bestWavesEver ?? 0} oleadas`);
    }

    // Decoupled training vs viewer controls
    const setDis = (id, dis) => {
      const b = root.querySelector(`#${id}`);
      if (b) b.disabled = Boolean(dis);
    };
    setDis("btn-train-start", !flags.canStart);
    setDis("btn-train-pause", !flags.canPauseTraining);
    setDis("btn-train-resume", !flags.canResumeTraining);
    setDis("btn-train-stop", !flags.canStopSave);
    setDis("btn-train-reset", !flags.canReset);

    const vBtn = root.querySelector("#btn-viewer-pause");
    if (vBtn) vBtn.textContent = viewerPaused ? "▶ Reanudar visor" : "⏸ Pausar visor";

    const scrub = root.querySelector("#replay-scrub-wrap");
    if (scrub) scrub.hidden = !staticTrace;
    if (staticTrace) {
      const range = root.querySelector("#replay-range");
      const out = root.querySelector("#replay-tick-out");
      if (range) {
        range.max = String(Math.max(0, staticTrace.frames.length - 1));
        range.value = String(staticTick);
      }
      if (out) out.textContent = `T${staticTick} / ${staticTrace.frames.length - 1}`;
    }
  }

  function renderSidePanels() {
    const cardsRoot = root.querySelector("#protagonists-grid");
    const inspRoot = root.querySelector("#inspector-box");
    if (!cardsRoot || !inspRoot) return;
    renderProtagonistsPanel({
      cardsRoot,
      inspectorRoot: inspRoot,
      frame: lastPacket?.frame,
      actionNames: lastPacket?.actionNames || staticTrace?.actionNames || [],
      obsNames: lastPacket?.obsNames || staticTrace?.obsNames || [],
      selectedId: selectedAgent,
      actionHistoryByAgent: actionHistory,
      isPilot001: Boolean(lastPacket?.isPilot001 || staticTrace?.isPilot001 || experiment?.isPilot001),
      onSelect: (id) => {
        selectedAgent = id;
        renderer?.selectAgent(id);
        socket?.setOptions({ inspectAgentId: id, includeNeural: true });
        renderSidePanels();
      },
      onOpenNeural: (id) => {
        app.openLab(experimentId, "neural", { agentId: id, generation: trainingStatus.generation || lastPacket?.generation || 0 });
      },
    });
    renderNarrative();
  }

  function ingestPacket(pkt) {
    if (!pkt?.frame) return;
    if (lastPacket && (pkt.seed !== lastPacket.seed || pkt.frame.tick < lastPacket.frame.tick)) {
      prevFrame = null;
      clearHistory();
    } else {
      prevFrame = lastPacket?.frame || null;
    }
    lastPacket = pkt;
    renderer?.setArena({
      width: pkt.width || 15,
      height: pkt.height || 11,
      seed: pkt.seed || "1",
      scenarioId: pkt.scenarioId || "base",
    });
    renderer?.setFrame(pkt.frame, prevFrame, 1);
    recordAgentActions(pkt.frame, pkt.actionNames);
    narrative.ingestFrame(pkt.frame, { includeAll: includeAllEvents });
    updateHudAndControls();
    renderSidePanels();
  }

  function showStaticTick(idx) {
    if (!staticTrace || !staticTrace.frames.length) return;
    staticTick = Math.max(0, Math.min(staticTrace.frames.length - 1, idx));
    const frame = staticTrace.frames[staticTick];
    const prev = staticTick > 0 ? staticTrace.frames[staticTick - 1] : null;
    lastPacket = {
      source: "replay",
      isPilot001: staticTrace.isPilot001,
      replayKind: staticTrace.replayKind,
      replayReason: staticTrace.replayReason,
      teamLabel: staticTrace.isPilot001 ? `Piloto 001 · ${staticTrace.episodeId}` : `Episodio ${staticTrace.episodeId}`,
      generation: staticTrace.generation,
      seed: staticTrace.seed,
      scenarioId: staticTrace.scenarioId,
      width: staticTrace.width,
      height: staticTrace.height,
      wavesTarget: staticTrace.wavesTarget,
      actionNames: staticTrace.actionNames,
      obsNames: staticTrace.obsNames,
      frame,
    };
    renderer?.setArena({ width: staticTrace.width, height: staticTrace.height, seed: staticTrace.seed, scenarioId: staticTrace.scenarioId });
    renderer?.setFrame(frame, prev, 1);
    recordAgentActions(frame, staticTrace.actionNames);
    narrative.ingestFrame(frame, { includeAll: includeAllEvents });
    updateHudAndControls();
    renderSidePanels();
  }

  function startStaticLoop() {
    stopStaticLoop();
    replayTimer = setInterval(() => {
      if (viewerPaused || !staticTrace) return;
      if (staticTick >= staticTrace.frames.length - 1) {
        viewerPaused = true;
        updateHudAndControls();
        return;
      }
      showStaticTick(staticTick + 1);
    }, Math.max(40, Math.round(220 / replaySpeed)));
  }

  function stopStaticLoop() {
    if (replayTimer) {
      clearInterval(replayTimer);
      replayTimer = null;
    }
  }

  async function sendControl(action) {
    if (!experimentId || readOnly) return;
    if (action === "reset") {
      const ok = await confirmDialog(
        "Reiniciar experimento",
        "Se descartará el progreso actual de este experimento y volverá a la generación 0. ¿Quieres continuar?",
        "Sí, reiniciar"
      );
      if (!ok) return;
    }
    try {
      const res = await api.controlExperiment(experimentId, action);
      trainingStatus.state = res.status || trainingStatus.state;
      if (action === "stop_and_save") toast("Entrenamiento detenido y guardado.");
      else if (action === "pause_training") toast("Entrenamiento en pausa.");
      else if (action === "resume_training" || action === "start") toast("Entrenamiento en marcha.");
      else if (action === "reset") {
        clearHistory();
        toast("Experimento reiniciado.");
      }
      updateHudAndControls();
    } catch (err) {
      toast(`Acción fallida: ${err.message}`, { error: true });
    }
  }

  function setMode(nextMode) {
    mode = nextMode;
    socket?.setMode(nextMode);
    updateHudAndControls();
  }

  function toggleHud() {
    hudHidden = !hudHidden;
    root.classList.toggle("hud-hidden", hudHidden);
    const restore = root.querySelector("#btn-restore-hud");
    if (restore) restore.hidden = !hudHidden;
    setTimeout(() => renderer?.draw(), 40);
  }

  function toggleFullscreen() {
    if (!document.fullscreenElement) root.requestFullscreen?.().catch(() => {});
    else document.exitFullscreen?.().catch(() => {});
  }

  function onKeyDown(ev) {
    if (root.hidden || ev.target.closest("input, select, textarea, button")) return;
    if (ev.key === "h" || ev.key === "H") toggleHud();
    else if (ev.key === " ") {
      ev.preventDefault();
      viewerPaused = !viewerPaused;
      socket?.setOptions({ viewerPaused });
      updateHudAndControls();
    } else if (/^[1-4]$/.test(ev.key)) {
      selectedAgent = Number(ev.key) - 1;
      renderer?.selectAgent(selectedAgent);
      renderSidePanels();
    }
  }

  function buildDom() {
    root.replaceChildren();
    const topbar = el(
      "header",
      { class: "sim-topbar" },
      el(
        "div",
        { class: "sim-topbar-group" },
        el("button", { type: "button", class: "btn btn-sm btn-ghost", onClick: () => app.journey(experimentId) }, "← Resultados"),
        el("span", { id: "sim-exp-name", class: "sim-exp-name" }, experiment?.name || "Experimento")
      ),
      el(
        "div",
        { class: "mode-switch", role: "tablist", "aria-label": "Modos de observación" },
        Object.values(MODE_META).map((m) =>
          el(
            "button",
            {
              type: "button",
              dataset: { mode: m.id },
              title: m.description,
              onClick: () => setMode(m.id),
            },
            m.short
          )
        )
      ),
      el(
        "div",
        { class: "sim-topbar-group" },
        el("button", { type: "button", class: "btn btn-sm", onClick: () => app.openLab(experimentId, "metrics") }, "Laboratorio"),
        el("button", { type: "button", class: "btn btn-sm", onClick: toggleFullscreen }, "Pantalla completa"),
        el("button", { type: "button", class: "btn btn-sm", onClick: toggleHud, title: "Atajo: tecla H" }, "Ocultar interfaz")
      )
    );

    const hudStrip = el(
      "div",
      { class: "sim-hud-strip" },
      el(
        "div",
        { class: "hud-metrics" },
        el("div", { class: "hud-kv" }, el("span", {}, "Generación"), el("strong", { id: "hud-gen" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Oleada"), el("strong", { id: "hud-wave" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Fase"), el("strong", { id: "hud-phase" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Supervivientes"), el("strong", { id: "hud-alive" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Récord"), el("strong", { id: "hud-record" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Equipo"), el("strong", { id: "hud-team" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Estado"), el("strong", { id: "hud-state" }, "—")),
        el("div", { class: "hud-kv" }, el("span", {}, "Tiempo"), el("strong", { id: "hud-elapsed" }, "00:00"))
      ),
      el(
        "div",
        { class: "hud-progress-wrap" },
        el("div", { class: "hud-progress-bar" }, el("div", { id: "hud-progress-fill", class: "hud-progress-fill" })),
        el("span", { id: "hud-progress-pct", class: "mono", style: { fontSize: "0.78rem" } }, "0%")
      )
    );

    const canvas = el("canvas", { id: "sim-canvas", "aria-label": "Mundo de supervivencia 2D" });
    const fastOverlay = el(
      "div",
      { id: "fast-overlay", class: "fast-overlay", hidden: true },
      el(
        "div",
        { class: "fast-card" },
        el("span", { class: "badge badge-fast", style: { justifySelf: "center" } }, "⚡ ENTRENAMIENTO RÁPIDO"),
        el("h2", {}, "Entrenando a máxima velocidad de CPU"),
        el("p", { class: "muted" }, "El renderizado está desactivado para acelerar las generaciones. Puedes volver a observar en directo cuando quieras sin interrumpir el entrenamiento."),
        el(
          "div",
          { class: "fast-stats" },
          el("div", { class: "fast-stat" }, el("span", {}, "Generación"), el("strong", { id: "fast-gen" }, "—")),
          el("div", { class: "fast-stat" }, el("span", {}, "Velocidad"), el("strong", { id: "fast-sps" }, "—")),
          el("div", { class: "fast-stat" }, el("span", {}, "Récord"), el("strong", { id: "fast-record" }, "—"))
        ),
        el(
          "div",
          { style: { display: "flex", gap: "0.5rem", justifyContent: "center" } },
          el("button", { type: "button", class: "btn btn-primary", onClick: () => setMode("live") }, "Ver EN DIRECTO"),
          el("button", { type: "button", class: "btn", onClick: () => setMode("best_team") }, "Ver MEJOR EQUIPO")
        )
      )
    );

    const viewport = el(
      "div",
      { class: "sim-viewport" },
      canvas,
      el(
        "div",
        { class: "viewport-overlay-top" },
        el(
          "div",
          { class: "source-banner" },
          el("span", { id: "sim-source-badge", class: "badge badge-replay" }, "EN ESPERA"),
          el("span", { id: "sim-source-reason", class: "source-reason" }, "Conectando con el motor local…")
        )
      ),
      fastOverlay,
      el(
        "div",
        { class: "viewport-camera" },
        el("button", { type: "button", class: "btn btn-sm", title: "Alejar", onClick: () => renderer?.zoomBy(0.8) }, "−"),
        el("button", { type: "button", class: "btn btn-sm", title: "Acercar", onClick: () => renderer?.zoomBy(1.25) }, "+"),
        el("button", { type: "button", class: "btn btn-sm", onClick: () => renderer?.fit() }, "Encuadrar"),
        el("button", {
          id: "btn-follow",
          type: "button",
          class: "btn btn-sm",
          "aria-pressed": "false",
          onClick: (e) => {
            const next = e.currentTarget.getAttribute("aria-pressed") !== "true";
            e.currentTarget.setAttribute("aria-pressed", String(next));
            renderer?.setFollow(next);
          },
        }, "Seguir")
      ),
      el("button", { id: "btn-restore-hud", type: "button", class: "btn btn-sm hud-restore-btn", hidden: true, onClick: toggleHud }, "Mostrar interfaz (H)")
    );

    const speedSel = el(
      "select",
      {
        style: { width: "auto", minHeight: "30px", padding: "0.2rem 0.45rem" },
        onChange: (e) => {
          replaySpeed = Number(e.target.value);
          const fps = Math.max(4, Math.min(30, Math.round(app.settings.targetFps * replaySpeed)));
          socket?.setOptions({ targetFps: fps });
          if (staticTrace) startStaticLoop();
        },
      },
      el("option", { value: "0.5" }, "0,5×"),
      el("option", { value: "1", selected: true }, "1×"),
      el("option", { value: "2" }, "2×"),
      el("option", { value: "4" }, "4×")
    );

    const bottombar = el(
      "footer",
      { class: "sim-bottombar" },
      el(
        "div",
        { class: "ctrl-cluster" },
        el("span", { class: "ctrl-label" }, "Entrenamiento"),
        el("button", { id: "btn-train-start", type: "button", class: "btn btn-sm btn-primary", onClick: () => sendControl("start") }, "Iniciar"),
        el("button", { id: "btn-train-pause", type: "button", class: "btn btn-sm", onClick: () => sendControl("pause_training") }, "Pausar"),
        el("button", { id: "btn-train-resume", type: "button", class: "btn btn-sm", onClick: () => sendControl("resume_training") }, "Reanudar"),
        el("button", { id: "btn-train-stop", type: "button", class: "btn btn-sm", onClick: () => sendControl("stop_and_save") }, "Detener y guardar"),
        el("button", { id: "btn-train-reset", type: "button", class: "btn btn-sm btn-danger", onClick: () => sendControl("reset") }, "Reiniciar")
      ),
      el(
        "div",
        { class: "ctrl-cluster" },
        el("span", { class: "ctrl-label" }, "Visor"),
        el("button", {
          id: "btn-viewer-pause",
          type: "button",
          class: "btn btn-sm",
          onClick: () => {
            viewerPaused = !viewerPaused;
            socket?.setOptions({ viewerPaused });
            updateHudAndControls();
          },
        }, "⏸ Pausar visor"),
        speedSel,
        el(
          "div",
          { id: "replay-scrub-wrap", style: { display: "flex", alignItems: "center", gap: "0.35rem" }, hidden: true },
          el("button", { type: "button", class: "btn btn-sm", onClick: () => { viewerPaused = true; showStaticTick(staticTick - 1); } }, "‹"),
          el("input", { id: "replay-range", type: "range", min: 0, max: 0, value: 0, style: { width: "120px" }, onInput: (e) => { viewerPaused = true; showStaticTick(Number(e.target.value)); } }),
          el("button", { type: "button", class: "btn btn-sm", onClick: () => { viewerPaused = true; showStaticTick(staticTick + 1); } }, "›"),
          el("span", { id: "replay-tick-out", class: "mono", style: { fontSize: "0.75rem" } }, "T0")
        )
      )
    );

    const sidebar = el(
      "aside",
      { class: "sim-sidebar" },
      el("div", { id: "protagonists-grid", class: "protagonists-grid" }),
      el("div", { id: "inspector-box", class: "inspector-box" }),
      el(
        "section",
        { class: "narrative-box", "aria-label": "Registro de acontecimientos" },
        el(
          "div",
          { class: "narrative-head" },
          el("strong", { style: { fontSize: "0.8rem" } }, "Acontecimientos"),
          el(
            "label",
            { style: { fontSize: "0.73rem", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: "0.25rem" } },
            el("input", { type: "checkbox", checked: includeAllEvents, onChange: (e) => { includeAllEvents = e.target.checked; } }),
            "Ver todos"
          )
        ),
        el("ul", { id: "sim-narrative-list", class: "narrative-list" })
      )
    );

    const body = el("div", { class: "sim-body" }, el("div", { class: "sim-stage-col" }, hudStrip, viewport, bottombar), sidebar);
    root.append(topbar, body);

    renderer = new WorldRenderer(canvas, {
      settings: app.settings,
      onSelectAgent: (id) => {
        selectedAgent = id;
        socket?.setOptions({ inspectAgentId: id, includeNeural: true });
        renderSidePanels();
      },
      onManualCamera: () => {
        const fb = root.querySelector("#btn-follow");
        if (fb) fb.setAttribute("aria-pressed", "false");
      },
    });
  }

  async function mount(params = {}) {
    experimentId = params.experimentId || app.activeExperimentId;
    staticTrace = null;
    lastPacket = null;
    prevFrame = null;
    viewerPaused = false;
    hudHidden = false;
    root.classList.remove("hud-hidden");
    clearHistory();
    buildDom();
    document.addEventListener("keydown", onKeyDown);

    if (!experimentId) {
      toast("Selecciona o crea un experimento primero.");
      app.navigate("menu");
      return;
    }

    try {
      const detail = await api.getExperiment(experimentId);
      experiment = detail.experiment || detail;
      readOnly = Boolean(experiment.readOnly || experiment.isPilot001 || experiment.frozen);
      trainingStatus = {
        state: readOnly ? "readonly" : experiment.status || "idle",
        generation: experiment.generationsCompleted ?? 0,
        generationsPlanned: experiment.generationsPlanned ?? experiment.config?.generations ?? 0,
        elapsedSeconds: experiment.elapsedSeconds ?? 0,
        bestWavesEver: experiment.bestWaves ?? 0,
        victoriesEver: experiment.victories ?? 0,
        stepsPerSecond: 0,
      };
      const nameNode = root.querySelector("#sim-exp-name");
      if (nameNode) nameNode.textContent = experiment.name || experimentId;

      // If opening a specific historical episode or Pilot 001
      const episodeToOpen = params.episodeId || (experiment.isPilot001 ? detail.episodes?.[0]?.episodeId : null);
      if (episodeToOpen) {
        mode = "best_team";
        const rawEp = await api.getEpisode(experimentId, episodeToOpen);
        staticTrace = normalizeEpisodeTrace(rawEp, { isPilot001: experiment.isPilot001 });
        showStaticTick(0);
        startStaticLoop();
        return;
      }

      // Live / interactive experiment via WebSocket
      mode = "live";
      socket = new ExperimentSocket(experimentId, {
        onMessage: (msg) => {
          if (msg.type === "training_status") {
            trainingStatus = { ...trainingStatus, ...msg };
            updateHudAndControls();
          } else if (msg.type === "sim_frame") {
            if (!viewerPaused) ingestPacket(msg);
          } else if (msg.type === "generation_complete") {
            const g = msg.metric?.gen;
            if (g != null) narrative.addMilestone(`Ha finalizado la generación ${g}.`);
            renderNarrative();
          } else if (msg.type === "milestone") {
            if (msg.message) narrative.addMilestone(msg.message);
            renderNarrative();
          } else if (msg.type === "error") {
            toast(msg.message || "Error en el motor de entrenamiento.", { error: true });
          }
        },
      });
      socket.lastOptions.targetFps = app.settings.targetFps || 10;
      socket.connect();
      updateHudAndControls();
      renderSidePanels();
    } catch (err) {
      toast(`No se pudo abrir el experimento: ${err.message}`, { error: true });
    }
  }

  function unmount() {
    document.removeEventListener("keydown", onKeyDown);
    stopStaticLoop();
    socket?.close();
    socket = null;
    renderer?.destroy();
    renderer = null;
  }

  return { mount, unmount };
}
