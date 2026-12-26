import { api } from "../api.mjs";
import { ACTION_SHORT, AGENTS, fmtNum, fmtPct } from "../constants.mjs";
import { createBarChartCard, createInteractionMatrixCard, createLineChartCard } from "../components/charts.mjs";
import { NetworkVisualizer } from "../components/network_viz.mjs";
import { normalizeEpisodeTrace } from "../pilot001_compat.mjs";
import { WorldRenderer } from "../render/world_renderer.mjs";
import { el, toast } from "../ui_helpers.mjs";

export function createLabScreen(root, app) {
  let experiments = [];
  let currentExpId = null;
  let currentExpDetail = null;
  let metricsData = null;
  let activeSubtab = "metrics"; // "metrics" | "neural" | "compare"

  // Neural subtab state
  let neuralAgentId = 0;
  let neuralGen = null;
  let neuralCompareGen = null;
  let neuralThreshold = 0.25;
  let neuralViz = null;

  // Sync comparison state
  let leftRenderer = null;
  let rightRenderer = null;
  let compareResult = null;
  let compareTick = 0;
  let comparePlaying = false;
  let compareTimer = null;
  let compareSpeed = 1;

  const activeCharts = [];

  function cleanupCharts() {
    while (activeCharts.length) {
      const c = activeCharts.pop();
      c?._destroy?.();
    }
  }

  function stopComparePlayback() {
    comparePlaying = false;
    if (compareTimer) {
      clearInterval(compareTimer);
      compareTimer = null;
    }
  }

  function cleanupCompareRenderers() {
    stopComparePlayback();
    leftRenderer?.destroy();
    rightRenderer?.destroy();
    leftRenderer = null;
    rightRenderer = null;
  }

  function cleanupSubtab() {
    cleanupCharts();
    neuralViz?.destroy();
    neuralViz = null;
    cleanupCompareRenderers();
  }

  async function loadExperimentData(expId) {
    currentExpId = expId;
    app.activeExperimentId = expId;
    try {
      const [detail, metrics] = await Promise.all([api.getExperiment(expId), api.getMetrics(expId)]);
      currentExpDetail = detail;
      metricsData = metrics;
      const gens = detail.generationsAvailable || (metrics.generations || []).map((g) => g.gen);
      if (gens.length && (neuralGen === null || !gens.includes(neuralGen))) {
        neuralGen = gens[gens.length - 1];
      }
      if (gens.length && (neuralCompareGen === null || !gens.includes(neuralCompareGen))) {
        neuralCompareGen = gens[0];
      }
    } catch (err) {
      toast(`No se pudieron cargar las métricas: ${err.message}`, { error: true });
      metricsData = null;
    }
    renderSubtabBody();
  }

  function renderMetricsTab(body) {
    cleanupCharts();
    const gens = metricsData?.generations || [];
    const isPilot = Boolean(metricsData?.readOnly || currentExpDetail?.experiment?.isPilot001);

    if (!gens.length) {
      body.append(
        el(
          "div",
          { class: "panel" },
          el("h3", {}, "Sin generaciones completadas todavía"),
          el(
            "p",
            { class: "muted", style: { marginTop: "0.4rem" } },
            "Inicia o deja avanzar al menos una generación para ver las curvas de evolución, distribución de acciones y cooperación."
          )
        )
      );
      return;
    }

    const xLabels = gens.map((g) => g.gen);
    const last = gens[gens.length - 1];
    const rand = metricsData?.randomBaseline || last.randomBaseline || null;

    // Summary KPI strip
    const bestWaves = Math.max(...gens.map((g) => g.eval?.wavesBest ?? g.train?.wavesBest ?? 0));
    const latestWinRate = last.eval?.winRate ?? last.train?.winRate ?? 0;
    const latestInvalid = last.actionFreq?.invalidRate;
    const totalShared = gens.reduce((acc, g) => acc + (g.sharedFood?.units || 0), 0);

    const kpiStrip = el(
      "div",
      {
        class: "panel",
        style: {
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
          gap: "0.75rem",
          marginBottom: "1rem",
        },
      },
      el("div", {}, el("div", { class: "muted", style: { fontSize: "0.76rem" } }, "Generaciones"), el("strong", { class: "mono", style: { fontSize: "1.15rem" } }, String(gens.length))),
      el("div", {}, el("div", { class: "muted", style: { fontSize: "0.76rem" } }, "Récord de oleadas"), el("strong", { class: "mono", style: { fontSize: "1.15rem" } }, `${fmtNum(bestWaves, 0)}`)),
      el("div", {}, el("div", { class: "muted", style: { fontSize: "0.76rem" } }, "Tasa de victorias (últ. gen)"), el("strong", { class: "mono", style: { fontSize: "1.15rem" } }, fmtPct(latestWinRate, 1))),
      el("div", {}, el("div", { class: "muted", style: { fontSize: "0.76rem" } }, "Acciones sin efecto"), el("strong", { class: "mono", style: { fontSize: "1.15rem" } }, latestInvalid != null ? fmtPct(latestInvalid, 1) : "—")),
      el("div", {}, el("div", { class: "muted", style: { fontSize: "0.76rem" } }, "Comida compartida acum."), el("strong", { class: "mono", style: { fontSize: "1.15rem" } }, `${totalShared} rac.`))
    );

    const grid = el("div", { class: "charts-grid" });
    const addChart = (card) => {
      activeCharts.push(card);
      grid.append(card);
    };

    // 1. Fitness medio y mejor
    addChart(
      createLineChartCard({
        title: "Fitness medio y mejor por generación",
        explain: "Mide qué tan bien sobreviven los equipos (progreso en oleadas, cohesión y vitalidad; sin puntos artificiales por entregar comida).",
        xLabels,
        series: [
          { label: "Mejor (entrenamiento)", color: "#d4a24c", values: gens.map((g) => g.train?.fitnessBest) },
          { label: "Media (entrenamiento)", color: "#66d2c4", values: gens.map((g) => g.train?.fitnessMean) },
          { label: "Evaluación (campeón)", color: "#a6cf6b", values: gens.map((g) => g.eval?.fitnessMean) },
        ],
      })
    );

    // 2. Oleadas por generación + línea base aleatoria
    addChart(
      createLineChartCard({
        title: "Oleadas alcanzadas vs línea base aleatoria",
        explain: "Compara cuántas oleadas superan los equipos entrenados frente a un equipo que actúa al azar en las mismas condiciones.",
        xLabels,
        yMin: 0,
        series: [
          { label: "Evaluación (media)", color: "#66d2c4", values: gens.map((g) => g.eval?.wavesMean) },
          { label: "Evaluación (mejor)", color: "#d4a24c", values: gens.map((g) => g.eval?.wavesBest), dashed: true },
          { label: "Entrenamiento (media)", color: "#9db4ab", values: gens.map((g) => g.train?.wavesMean) },
        ],
        referenceLines: rand?.wavesMean != null ? [{ label: "Línea base azar", value: rand.wavesMean, color: "#d65a4f" }] : [],
      })
    );

    // 3. Supervivientes al final (escala 0..4)
    addChart(
      createLineChartCard({
        title: "Supervivientes al final",
        explain: "Número medio de protagonistas (de 0 a 4) que llegan vivos al cierre de cada partida.",
        xLabels,
        yMin: 0,
        yMax: 4,
        series: [
          { label: "Evaluación", color: "#a6cf6b", values: gens.map((g) => g.eval?.survivorsMean) },
          { label: "Entrenamiento", color: "#66d2c4", values: gens.map((g) => g.train?.survivorsMean) },
        ],
        referenceLines: rand?.survivorsMean != null ? [{ label: "Supervivientes azar", value: rand.survivorsMean, color: "#d65a4f" }] : [],
      })
    );

    // 3b. Tasa de victorias (%) en escala explícita 0 % - 100 %
    addChart(
      createLineChartCard({
        title: "Tasa de victorias (%)",
        explain: "Porcentaje de partidas en las que los cuatro protagonistas superan todas las oleadas con vida (W10/4).",
        xLabels,
        yMin: 0,
        yMax: 1,
        yFormat: (v) => fmtPct(v, 0),
        series: [
          { label: "Evaluación", color: "#e6a952", values: gens.map((g) => g.eval?.winRate ?? 0) },
          { label: "Entrenamiento", color: "#66d2c4", values: gens.map((g) => g.train?.winRate ?? 0), dashed: true },
        ],
        referenceLines: rand?.winRate != null ? [{ label: "Victorias azar", value: rand.winRate, color: "#d65a4f" }] : [],
      })
    );

    // 4. Duración media
    addChart(
      createLineChartCard({
        title: "Duración media de las partidas (pasos)",
        explain: "Cada oleada dura 30 pasos. Mayor duración indica que el equipo aguanta más tiempo antes de caer.",
        xLabels,
        yMin: 0,
        yFormat: (v) => fmtNum(v, 0),
        series: [
          { label: "Evaluación", color: "#c29be6", values: gens.map((g) => g.eval?.durationMean) },
          { label: "Entrenamiento", color: "#66d2c4", values: gens.map((g) => g.train?.durationMean) },
        ],
        referenceLines: rand?.durationMean != null ? [{ label: "Duración azar", value: rand.durationMean, color: "#d65a4f" }] : [],
      })
    );

    // 5. Diversidad poblacional
    addChart(
      createLineChartCard({
        title: "Diversidad poblacional",
        explain: "Indica si la población mantiene variedad de estrategias (relación respecto a Gen 0 y entropía de comportamiento) o si ha colapsado en clones.",
        xLabels,
        yMin: 0,
        series: [
          { label: "Diversidad vs Gen 0", color: "#66d2c4", values: gens.map((g) => g.diversity?.ratioG0) },
          { label: "Entropía conductual (bits)", color: "#e6a952", values: gens.map((g) => g.diversity?.phenotypicEntropyBits) },
        ],
      })
    );

    // 6. Recursos compartidos
    addChart(
      createLineChartCard({
        title: "Cooperación: comida compartida por generación",
        explain: "Distingue intentos de entrega, entregas efectivas y entregas hechas a un compañero hambriento o sin raciones.",
        xLabels,
        yMin: 0,
        yFormat: (v) => fmtNum(v, 0),
        series: [
          { label: "Intentos", color: "#8c9c94", values: gens.map((g) => g.sharedFood?.attempts), dashed: true },
          { label: "Efectivas", color: "#66d2c4", values: gens.map((g) => g.sharedFood?.effective) },
          { label: "Por necesidad", color: "#a6cf6b", values: gens.map((g) => g.sharedFood?.needful) },
        ],
      })
    );

    // 7. Frecuencia de acciones (última generación)
    const af = last.actionFreq;
    if (af?.names?.length) {
      addChart(
        createBarChartCard({
          title: `Frecuencia de acciones (Gen ${last.gen})`,
          explain: "Compara acciones intentadas frente a acciones que tuvieron efecto real en el mundo.",
          badgeText: af.invalidRate != null ? `Sin efecto: ${fmtPct(af.invalidRate, 1)}` : null,
          labels: af.names.map((n) => ACTION_SHORT[n] || n),
          yFormat: (v) => fmtNum(v, 0),
          series: [
            { label: "Intentadas", color: "#586b63", values: af.attempted || [] },
            { label: "Aplicadas", color: "#66d2c4", values: af.applied || [] },
          ],
        })
      );
    }

    // 8. Causas de muerte acumuladas
    const deathsEnemy = gens.reduce((a, g) => a + (g.deathCauses?.enemy || 0), 0);
    const deathsHunger = gens.reduce((a, g) => a + (g.deathCauses?.hunger || 0), 0);
    const deathsOther = gens.reduce((a, g) => a + (g.deathCauses?.other || 0), 0);
    addChart(
      createBarChartCard({
        title: "Causas de muerte acumuladas",
        explain: "Permite ver si el equipo cae principalmente por ataques de depredadores o por no gestionar a tiempo el hambre.",
        labels: ["Combate", "Hambre", "Otras"],
        yFormat: (v) => fmtNum(v, 0),
        series: [{ label: "Bajas", color: "#d65a4f", values: [deathsEnemy, deathsHunger, deathsOther] }],
      })
    );

    // 9. Comparación global Entrenamiento vs Evaluación vs Azar
    addChart(
      createBarChartCard({
        title: `Comparación final (Gen ${last.gen}): Entrenamiento vs Evaluación vs Azar`,
        explain: "Contrasta el rendimiento del campeón en evaluación independiente frente a la media de entrenamiento y el azar puro.",
        labels: ["Oleadas", "Supervivientes", "Victorias (%)"],
        series: [
          {
            label: "Entrenamiento",
            color: "#9db4ab",
            values: [last.train?.wavesMean ?? 0, last.train?.survivorsMean ?? 0, (last.train?.winRate ?? 0) * 100],
          },
          {
            label: "Evaluación",
            color: "#66d2c4",
            values: [last.eval?.wavesMean ?? 0, last.eval?.survivorsMean ?? 0, (last.eval?.winRate ?? 0) * 100],
          },
          {
            label: "Azar",
            color: "#d65a4f",
            values: [rand?.wavesMean ?? 0, rand?.survivorsMean ?? 0, (rand?.winRate ?? 0) * 100],
          },
        ],
      })
    );

    // 10. Matriz 4x4 de interacciones
    const accMatrix = last.interactionMatrix4x4
      ? [0, 1, 2, 3].map((r) =>
          [0, 1, 2, 3].map((c) => gens.reduce((acc, g) => acc + Number(g.interactionMatrix4x4?.[r]?.[c] || 0), 0))
        )
      : null;
    grid.append(
      createInteractionMatrixCard({
        title: "Matriz 4×4 de comida compartida",
        explain: "Cada celda muestra cuántas veces el protagonista de la fila entregó alimento al protagonista de la columna.",
        matrix: accMatrix,
        isPilot001: isPilot,
      })
    );

    body.append(kpiStrip, grid);
  }

  async function renderNeuralTab(body) {
    neuralViz?.destroy();
    const gens = currentExpDetail?.generationsAvailable || (metricsData?.generations || []).map((g) => g.gen);
    const isPilot = Boolean(currentExpDetail?.experiment?.isPilot001);

    const agentSelect = el(
      "select",
      {
        onChange: (e) => {
          neuralAgentId = Number(e.target.value);
          loadNeural();
        },
      },
      AGENTS.map((a) => el("option", { value: a.id, selected: a.id === neuralAgentId }, a.name))
    );

    const genSelect = el(
      "select",
      {
        onChange: (e) => {
          neuralGen = Number(e.target.value);
          loadNeural();
        },
      },
      (gens.length ? gens : [0]).map((g) => el("option", { value: g, selected: g === neuralGen }, `Generación ${g}`))
    );

    const cmpSelect = el(
      "select",
      {
        onChange: (e) => {
          neuralCompareGen = Number(e.target.value);
          loadNeural();
        },
      },
      (gens.length ? gens : [0]).map((g) => el("option", { value: g, selected: g === neuralCompareGen }, `Gen ${g}`))
    );

    const thrRange = el("input", {
      type: "range",
      min: 0.05,
      max: 1.2,
      step: 0.05,
      value: neuralThreshold,
      onInput: (e) => {
        neuralThreshold = Number(e.target.value);
        neuralViz?.setOptions({ threshold: neuralThreshold });
      },
    });

    const controls = el(
      "div",
      { class: "neural-controls panel" },
      el("label", { class: "field" }, el("span", {}, "Protagonista"), agentSelect),
      el("label", { class: "field" }, el("span", {}, "Generación"), genSelect),
      el("label", { class: "field" }, el("span", {}, "Comparar delta contra"), cmpSelect),
      el("label", { class: "field" }, el("span", {}, "Filtro de peso mínimo"), thrRange)
    );

    const mountHost = el("div", {});
    body.append(controls, mountHost);

    if (isPilot) {
      mountHost.append(
        el(
          "div",
          { class: "panel muted" },
          "El archivo histórico Piloto 001 conserva sus trazas en modo solo lectura; la inspección interactiva de pesos por generación está disponible en experimentos v2."
        )
      );
      return;
    }

    neuralViz = new NetworkVisualizer(mountHost);
    neuralViz.setOptions({ threshold: neuralThreshold });

    async function loadNeural() {
      if (!currentExpId) return;
      try {
        const net = await api.getNetwork(currentExpId, neuralGen, neuralAgentId, neuralCompareGen);
        neuralViz.setData(net, null);
      } catch (err) {
        mountHost.replaceChildren(
          el("div", { class: "panel muted" }, `No se pudo cargar la red neuronal de la generación ${neuralGen}: ${err.message}`)
        );
      }
    }

    await loadNeural();
  }

  function renderCompareTab(body) {
    cleanupCompareRenderers();
    const v2Exps = experiments.filter((e) => !e.isPilot001);
    const defaultExpId = (!currentExpDetail?.experiment?.isPilot001 && currentExpId) || v2Exps[0]?.id || currentExpId;
    const gens = currentExpDetail?.generationsAvailable || (metricsData?.generations || []).map((g) => g.gen);
    const firstGen = gens[0] ?? 0;
    const lastGen = gens[gens.length - 1] ?? 0;

    const state = {
      leftExp: defaultExpId,
      leftKind: "champion",
      leftGen: firstGen,
      rightExp: defaultExpId,
      rightKind: "champion",
      rightGen: lastGen,
      scenarioId: currentExpDetail?.experiment?.config?.scenario_id || "base",
      difficulty: currentExpDetail?.experiment?.config?.difficulty || "normal",
      wavesTarget: currentExpDetail?.experiment?.config?.waves_target || 10,
      seed: 101,
    };

    const makeExpSelect = (val, onChange) =>
      el(
        "select",
        { onChange: (e) => onChange(e.target.value) },
        (v2Exps.length ? v2Exps : experiments).map((e) =>
          el("option", { value: e.id, selected: e.id === val }, e.name || e.id)
        )
      );

    const makeKindSelect = (val, onChange) =>
      el(
        "select",
        { onChange: (e) => onChange(e.target.value) },
        el("option", { value: "champion", selected: val === "champion" }, "Campeón entrenado"),
        el("option", { value: "random", selected: val === "random" }, "Equipo al azar"),
        el("option", { value: "ablation", selected: val === "ablation" }, "Sin cooperación (ablación)")
      );

    const leftGenIn = el("input", { type: "number", min: 0, value: state.leftGen, onInput: (e) => (state.leftGen = Number(e.target.value)) });
    const rightGenIn = el("input", { type: "number", min: 0, value: state.rightGen, onInput: (e) => (state.rightGen = Number(e.target.value)) });
    const seedIn = el("input", { type: "number", min: 0, value: state.seed, onInput: (e) => (state.seed = Number(e.target.value)) });
    const scenSel = el(
      "select",
      { onChange: (e) => (state.scenarioId = e.target.value) },
      el("option", { value: "base", selected: state.scenarioId === "base" }, "Claro estándar"),
      el("option", { value: "sparse", selected: state.scenarioId === "sparse" }, "Recursos escasos"),
      el("option", { value: "rush", selected: state.scenarioId === "rush" }, "Asedio rápido")
    );
    const diffSel = el(
      "select",
      { onChange: (e) => (state.difficulty = e.target.value) },
      el("option", { value: "easy", selected: state.difficulty === "easy" }, "Accesible"),
      el("option", { value: "normal", selected: state.difficulty === "normal" }, "Estándar"),
      el("option", { value: "hard", selected: state.difficulty === "hard" }, "Exigente")
    );

    const leftKindSel = makeKindSelect(state.leftKind, (v) => (state.leftKind = v));
    const rightKindSel = makeKindSelect(state.rightKind, (v) => (state.rightKind = v));

    const quickPreset = (label, fn) =>
      el(
        "button",
        {
          type: "button",
          class: "btn btn-sm",
          onClick: () => {
            fn();
            leftGenIn.value = state.leftGen;
            rightGenIn.value = state.rightGen;
            leftKindSel.value = state.leftKind;
            rightKindSel.value = state.rightKind;
            runCompare();
          },
        },
        label
      );

    const presetsRow = el(
      "div",
      { style: { display: "flex", gap: "0.45rem", flexWrap: "wrap", marginBottom: "0.75rem" } },
      quickPreset(`Gen ${firstGen} vs Gen ${lastGen}`, () => {
        state.leftKind = "champion";
        state.leftGen = firstGen;
        state.rightKind = "champion";
        state.rightGen = lastGen;
      }),
      quickPreset("Entrenado vs Azar", () => {
        state.leftKind = "random";
        state.rightKind = "champion";
        state.rightGen = lastGen;
      }),
      quickPreset("Con coop vs Sin coop (ablación)", () => {
        state.leftKind = "ablation";
        state.leftGen = lastGen;
        state.rightKind = "champion";
        state.rightGen = lastGen;
      })
    );

    const runBtn = el("button", { type: "button", class: "btn btn-primary", onClick: () => runCompare() }, "Ejecutar comparación sincronizada");

    const bar = el(
      "div",
      { class: "panel", style: { marginBottom: "0.9rem" } },
      presetsRow,
      el(
        "div",
        { class: "sync-bar" },
        el("label", { class: "field" }, el("span", {}, "Izquierda · Experimento"), makeExpSelect(state.leftExp, (v) => (state.leftExp = v))),
        el("label", { class: "field" }, el("span", {}, "Izquierda · Tipo"), leftKindSel),
        el("label", { class: "field", style: { maxWidth: "100px" } }, el("span", {}, "Gen"), leftGenIn),
        el("label", { class: "field" }, el("span", {}, "Derecha · Experimento"), makeExpSelect(state.rightExp, (v) => (state.rightExp = v))),
        el("label", { class: "field" }, el("span", {}, "Derecha · Tipo"), rightKindSel),
        el("label", { class: "field", style: { maxWidth: "100px" } }, el("span", {}, "Gen"), rightGenIn),
        el("label", { class: "field", style: { maxWidth: "145px" } }, el("span", {}, "Escenario"), scenSel),
        el("label", { class: "field", style: { maxWidth: "120px" } }, el("span", {}, "Dificultad"), diffSel),
        el("label", { class: "field", style: { maxWidth: "100px" } }, el("span", {}, "Semilla"), seedIn),
        runBtn
      )
    );

    const leftCanvas = el("canvas", { "aria-label": "Simulación izquierda" });
    const rightCanvas = el("canvas", { "aria-label": "Simulación derecha" });
    const leftTitle = el("strong", {}, "Equipo A");
    const rightTitle = el("strong", {}, "Equipo B");
    const leftMeta = el("span", { class: "mono muted", style: { fontSize: "0.78rem" } }, "Esperando comparación…");
    const rightMeta = el("span", { class: "mono muted", style: { fontSize: "0.78rem" } }, "Esperando comparación…");

    const scrubber = el("input", {
      type: "range",
      min: 0,
      max: 0,
      value: 0,
      style: { flex: "1" },
      onInput: (e) => {
        stopComparePlayback();
        showCompareTick(Number(e.target.value));
      },
    });
    const tickLabel = el("span", { class: "mono", style: { minWidth: "84px", textAlign: "right" } }, "Paso 0 / 0");
    const playBtn = el(
      "button",
      {
        type: "button",
        class: "btn btn-sm btn-primary",
        onClick: () => {
          if (!compareResult) return;
          if (comparePlaying) stopComparePlayback();
          else startComparePlayback();
          playBtn.textContent = comparePlaying ? "Pausar" : "Reproducir";
        },
      },
      "Reproducir"
    );

    const controlsBar = el(
      "div",
      { class: "panel", style: { display: "flex", gap: "0.55rem", alignItems: "center", flexWrap: "wrap", marginBottom: "0.9rem" } },
      playBtn,
      el("button", { type: "button", class: "btn btn-sm", onClick: () => { stopComparePlayback(); playBtn.textContent = "Reproducir"; showCompareTick(Math.max(0, compareTick - 1)); } }, "◀ Paso"),
      el("button", { type: "button", class: "btn btn-sm", onClick: () => { stopComparePlayback(); playBtn.textContent = "Reproducir"; showCompareTick(compareTick + 1); } }, "Paso ▶"),
      el("button", { type: "button", class: "btn btn-sm", onClick: () => { stopComparePlayback(); playBtn.textContent = "Reproducir"; showCompareTick(0); } }, "Inicio"),
      el(
        "select",
        {
          style: { width: "auto" },
          onChange: (e) => {
            compareSpeed = Number(e.target.value);
            if (comparePlaying) {
              stopComparePlayback();
              startComparePlayback();
            }
          },
        },
        el("option", { value: 0.5 }, "0.5×"),
        el("option", { value: 1, selected: true }, "1×"),
        el("option", { value: 2 }, "2×"),
        el("option", { value: 4 }, "4×")
      ),
      scrubber,
      tickLabel
    );

    const arenas = el(
      "div",
      { class: "sync-arenas" },
      el("div", { class: "sync-panel" }, el("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center" } }, leftTitle, leftMeta), el("div", { class: "sync-canvas-wrap" }, leftCanvas)),
      el("div", { class: "sync-panel" }, el("div", { style: { display: "flex", justifyContent: "space-between", alignItems: "center" } }, rightTitle, rightMeta), el("div", { class: "sync-canvas-wrap" }, rightCanvas))
    );

    const diffTableHost = el("div", { class: "panel", style: { marginTop: "0.9rem" } }, el("p", { class: "muted" }, "Pulsa «Ejecutar comparación sincronizada» para contrastar dos equipos sobre exactamente la misma semilla y escenario."));

    body.append(bar, controlsBar, arenas, diffTableHost);

    leftRenderer = new WorldRenderer(leftCanvas, { settings: app.settings });
    rightRenderer = new WorldRenderer(rightCanvas, { settings: app.settings });

    function maxFrames() {
      if (!compareResult) return 0;
      return Math.max(compareResult.left.frames.length, compareResult.right.frames.length);
    }

    function showCompareTick(idx) {
      if (!compareResult) return;
      const total = maxFrames();
      compareTick = Math.max(0, Math.min(Math.max(0, total - 1), idx));
      scrubber.max = String(Math.max(0, total - 1));
      scrubber.value = String(compareTick);
      tickLabel.textContent = `Paso ${compareTick} / ${Math.max(0, total - 1)}`;

      const lfIdx = Math.min(compareTick, compareResult.left.frames.length - 1);
      const rfIdx = Math.min(compareTick, compareResult.right.frames.length - 1);
      const lf = compareResult.left.frames[lfIdx];
      const rf = compareResult.right.frames[rfIdx];
      leftRenderer.setFrame(lf, lfIdx > 0 ? compareResult.left.frames[lfIdx - 1] : null, 1);
      rightRenderer.setFrame(rf, rfIdx > 0 ? compareResult.right.frames[rfIdx - 1] : null, 1);

      if (lf) leftMeta.textContent = `Oleada ${lf.wave} · Vivos ${lf.agents.filter((a) => a.alive).length}/4`;
      if (rf) rightMeta.textContent = `Oleada ${rf.wave} · Vivos ${rf.agents.filter((a) => a.alive).length}/4`;

      renderCompareTable(lf, rf);
    }

    function renderCompareTable(lf, rf) {
      const lRes = compareResult.left.result || {};
      const rRes = compareResult.right.result || {};
      const avgHp = (f) => (f?.agents?.length ? fmtNum(f.agents.reduce((a, x) => a + (x.hp || 0), 0) / f.agents.length, 1) : "—");
      const rows = [
        ["Oleada actual", lf ? `Ol. ${lf.wave}` : "—", rf ? `Ol. ${rf.wave}` : "—"],
        ["Supervivientes vivos", lf ? `${lf.agents.filter((a) => a.alive).length} / 4` : "—", rf ? `${rf.agents.filter((a) => a.alive).length} / 4` : "—"],
        ["Salud media actual", avgHp(lf), avgHp(rf)],
        ["Oleadas finales", String(lRes.wavesReached ?? lRes.waves ?? "—"), String(rRes.wavesReached ?? rRes.waves ?? "—")],
        ["Duración total (pasos)", String(lRes.steps ?? compareResult.left.frames.length), String(rRes.steps ?? compareResult.right.frames.length)],
        ["Victoria completa", lRes.won ? "Sí" : "No", rRes.won ? "Sí" : "No"],
      ];
      diffTableHost.replaceChildren(
        el("h3", { style: { fontSize: "0.92rem", marginBottom: "0.55rem" } }, `Tabla comparativa sincronizada (semilla ${compareResult.seed} · ${compareResult.scenarioId} · ${compareResult.difficulty})`),
        el(
          "table",
          { style: { width: "100%", borderCollapse: "collapse", fontSize: "0.84rem" } },
          el("thead", {}, el("tr", {}, el("th", { style: { textAlign: "left", padding: "0.35rem" } }, "Indicador"), el("th", { style: { textAlign: "right", padding: "0.35rem" } }, leftTitle.textContent), el("th", { style: { textAlign: "right", padding: "0.35rem" } }, rightTitle.textContent))),
          el(
            "tbody",
            {},
            ...rows.map(([k, a, b]) =>
              el(
                "tr",
                { style: { borderTop: "1px solid var(--border)" } },
                el("td", { style: { padding: "0.35rem" } }, k),
                el("td", { class: "mono", style: { textAlign: "right", padding: "0.35rem" } }, a),
                el("td", { class: "mono", style: { textAlign: "right", padding: "0.35rem" } }, b)
              )
            )
          )
        )
      );
    }

    function startComparePlayback() {
      stopComparePlayback();
      comparePlaying = true;
      const ms = Math.max(40, Math.round(1000 / ((app.settings.targetFps || 10) * compareSpeed)));
      compareTimer = setInterval(() => {
        if (compareTick + 1 >= maxFrames()) {
          stopComparePlayback();
          playBtn.textContent = "Reproducir";
          return;
        }
        showCompareTick(compareTick + 1);
      }, ms);
    }

    async function runCompare() {
      stopComparePlayback();
      playBtn.textContent = "Reproducir";
      runBtn.disabled = true;
      runBtn.textContent = "Simulando…";
      try {
        const res = await api.compareSync({
          left: { experimentId: state.leftExp, generation: state.leftGen, kind: state.leftKind },
          right: { experimentId: state.rightExp, generation: state.rightGen, kind: state.rightKind },
          scenarioId: state.scenarioId,
          difficulty: state.difficulty,
          wavesTarget: state.wavesTarget,
          seed: state.seed,
        });
        const left = normalizeEpisodeTrace(res.leftTrace);
        const right = normalizeEpisodeTrace(res.rightTrace);
        compareResult = { ...res, left, right };
        leftTitle.textContent = state.leftKind === "random" ? "Equipo al azar" : `${state.leftKind === "ablation" ? "Ablación" : "Campeón"} · Gen ${state.leftGen}`;
        rightTitle.textContent = state.rightKind === "random" ? "Equipo al azar" : `${state.rightKind === "ablation" ? "Ablación" : "Campeón"} · Gen ${state.rightGen}`;
        leftRenderer.setArena({ width: left.width, height: left.height, seed: res.seed, scenarioId: res.scenarioId });
        rightRenderer.setArena({ width: right.width, height: right.height, seed: res.seed, scenarioId: res.scenarioId });
        showCompareTick(0);
      } catch (err) {
        toast(`No se pudo ejecutar la comparación: ${err.message}`, { error: true });
      } finally {
        runBtn.disabled = false;
        runBtn.textContent = "Ejecutar comparación sincronizada";
      }
    }
  }

  function renderSubtabBody() {
    cleanupSubtab();
    const body = root.querySelector("#lab-body");
    if (!body) return;
    body.replaceChildren();
    root.querySelectorAll(".subtabs button").forEach((b) => {
      b.classList.toggle("active", b.dataset.subtab === activeSubtab);
    });

    if (activeSubtab === "metrics") renderMetricsTab(body);
    else if (activeSubtab === "neural") renderNeuralTab(body);
    else if (activeSubtab === "compare") renderCompareTab(body);
  }

  function buildShell() {
    root.replaceChildren();
    const expSelect = el(
      "select",
      {
        id: "lab-exp-select",
        style: { width: "auto", minWidth: "230px" },
        onChange: (e) => loadExperimentData(e.target.value),
      },
      experiments.map((e) =>
        el(
          "option",
          { value: e.id, selected: e.id === currentExpId },
          e.isPilot001 ? `Archivo histórico · Piloto 001` : `${e.name || e.id} (Gen ${e.generationsCompleted ?? 0})`
        )
      )
    );

    const header = el(
      "header",
      { class: "topbar" },
      el(
        "div",
        { class: "topbar-left" },
        el("button", { type: "button", class: "btn btn-ghost", onClick: () => app.journey(currentExpId) }, "← Resultados"),
        el("div", {}, el("h1", {}, "Laboratorio científico"), el("p", {}, "Métricas reales, inspección de redes neuronales y comparación sincronizada"))
      ),
      el(
        "div",
        { style: { display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" } },
        expSelect,
        el("button", { type: "button", class: "btn btn-sm", onClick: () => currentExpId && app.journey(currentExpId, "viewer") }, "Ver partida"),
        el("button", { type: "button", class: "btn btn-sm", onClick: () => currentExpId && app.openReport(currentExpId) }, "Informe")
      )
    );

    const tabs = el(
      "div",
      { class: "subtabs", role: "tablist" },
      ...[
        ["metrics", "Métricas y evolución"],
        ["neural", "Red neuronal"],
        ["compare", "Comparación sincronizada"],
      ].map(([id, label]) =>
        el(
          "button",
          {
            type: "button",
            class: `btn${activeSubtab === id ? " active" : ""}`,
            dataset: { subtab: id },
            onClick: () => {
              activeSubtab = id;
              renderSubtabBody();
            },
          },
          label
        )
      )
    );

    root.append(header, tabs, el("div", { id: "lab-body" }));
  }

  async function mount(params = {}) {
    activeSubtab = params.subtab || "metrics";
    if (params.agentId != null) neuralAgentId = Number(params.agentId);
    if (params.generation != null) neuralGen = Number(params.generation);

    try {
      const list = await api.listExperiments();
      experiments = list.experiments || [];
    } catch {
      experiments = [];
    }

    currentExpId = params.experimentId || app.activeExperimentId || experiments[0]?.id || null;
    buildShell();

    if (!currentExpId) {
      root.querySelector("#lab-body")?.append(
        el("div", { class: "panel muted" }, "Todavía no hay experimentos registrados. Crea uno nuevo desde el menú principal.")
      );
      return;
    }
    await loadExperimentData(currentExpId);
  }

  function unmount() {
    cleanupSubtab();
  }

  return { mount, unmount };
}
