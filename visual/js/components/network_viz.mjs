import { ACTION_SHORT, AGENTS, fmtNum, fmtPct } from "../constants.mjs";
import { el } from "../ui_helpers.mjs";

const INPUT_GROUPS = [
  { label: "Estado propio (4)", from: 0, to: 3, color: "#66d2c4" },
  { label: "Fase y bordes (7)", from: 4, to: 10, color: "#9db4ab" },
  { label: "Alimento (5)", from: 11, to: 15, color: "#a6cf6b" },
  { label: "Depredadores (11)", from: 16, to: 26, color: "#d65a4f" },
  { label: "Compañeros (21)", from: 27, to: 47, color: "#e6a952" },
  { label: "Acciones válidas (5)", from: 48, to: 52, color: "#c29be6" },
];

function computeSoftProbabilities(logits, temperature) {
  if (!Array.isArray(logits) || !logits.length) return null;
  const tau = Math.max(1e-4, Number(temperature || 0.3));
  const scaled = logits.map((v) => v / tau);
  const m = Math.max(...scaled);
  const exps = scaled.map((v) => Math.exp(v - m));
  const sum = exps.reduce((a, b) => a + b, 0) || 1;
  return exps.map((e) => e / sum);
}

/**
 * Interactive neural network visualizer for a single protagonist (Alpha..Delta).
 * Explicitly distinguishes raw logits from sampling probabilities (or Deterministic mode),
 * shows weights by sign/magnitude, and supports evolutionary delta inspection vs compareGen.
 */
export class NetworkVisualizer {
  constructor(container) {
    this.container = container;
    this.data = null;
    this.liveNeural = null;
    this.viewMode = "weights"; // "weights" | "delta"
    this.threshold = 0.25;
    this.canvas = null;
    this.ro = null;
  }

  setOptions({ viewMode, threshold }) {
    if (viewMode) this.viewMode = viewMode;
    if (threshold != null) this.threshold = Number(threshold);
    this.drawCanvas();
  }

  setData(networkPayload, liveNeural = null) {
    this.data = networkPayload;
    this.liveNeural = liveNeural;
    this.render();
  }

  render() {
    this.ro?.disconnect();
    this.container.replaceChildren();

    if (!this.data) {
      this.container.append(
        el("div", { class: "panel muted" }, "Selecciona una generación y un protagonista para inspeccionar su red neuronal.")
      );
      return;
    }

    const d = this.data;
    const agent = AGENTS[d.agentId] || AGENTS[0];
    const isRecurrent = d.architecture === "elman_v2" || Boolean(d.weights?.Wr);
    const isDeterministic = d.samplingMode === "argmax_first" || d.temperature === 0;

    this.canvas = el("canvas", { id: "neural-canvas", "aria-label": `Red neuronal de ${agent.name}` });

    // Determine output values (from live neural trace if present, else bias/weight norms)
    const actionNames = d.actionNames || Object.keys(ACTION_SHORT);
    const rawLogits = Array.isArray(this.liveNeural?.output)
      ? this.liveNeural.output
      : Array.isArray(d.weights?.b3)
        ? d.weights.b3
        : null;
    const isLiveScores = Array.isArray(this.liveNeural?.output);
    const probs = isLiveScores
      ? this.liveNeural.probabilities === null
        ? null
        : Array.isArray(this.liveNeural.probabilities)
          ? this.liveNeural.probabilities
          : isDeterministic
            ? null
            : computeSoftProbabilities(rawLogits, d.temperature)
      : null;

    let bestIdx = -1;
    if (Array.isArray(rawLogits) && rawLogits.length) {
      bestIdx = rawLogits.reduce((bi, v, i, arr) => (v > arr[bi] ? i : bi), 0);
    }

    const outputRows = [];
    if (Array.isArray(rawLogits)) {
      const minL = Math.min(...rawLogits);
      const maxL = Math.max(...rawLogits);
      const span = Math.max(1e-4, maxL - minL);
      rawLogits.forEach((logit, idx) => {
        const key = actionNames[idx] || `a${idx}`;
        const label = ACTION_SHORT[key] || key;
        const pctWidth = probs ? Math.round((probs[idx] || 0) * 100) : Math.round(((logit - minL) / span) * 100);
        outputRows.push(
          el(
            "div",
            { class: `logit-row${idx === bestIdx ? " chosen" : ""}` },
            el("span", {}, label),
            el("div", { class: "logit-bar-bg" }, el("div", { class: "logit-bar-fill", style: { width: `${pctWidth}%` } })),
            el("span", { class: "mono", style: { textAlign: "right" } }, fmtNum(logit, 2)),
            el(
              "span",
              { class: "mono muted", style: { textAlign: "right" } },
              probs ? fmtPct(probs[idx], 1) : isDeterministic ? "Det." : "—"
            )
          )
        );
      });
    }

    // Evolutionary delta panel
    const delta = d.deltaFromCompare || {};
    const deltaRows = [];
    if (typeof delta.totalL2 === "number" && Number.isFinite(delta.totalL2)) {
      deltaRows.push(
        el(
          "div",
          { style: { display: "flex", justifyContent: "space-between", fontSize: "0.82rem", padding: "0.22rem 0", borderBottom: "1px solid var(--border)" } },
          el("strong", {}, "Distancia L2 total"),
          el("strong", { class: "mono", style: { color: "var(--accent-strong)" } }, fmtNum(delta.totalL2, 3))
        )
      );
    }
    if (delta.perLayerL2 && typeof delta.perLayerL2 === "object") {
      for (const [layerKey, val] of Object.entries(delta.perLayerL2)) {
        if (typeof val !== "number" || !Number.isFinite(val)) continue;
        deltaRows.push(
          el(
            "div",
            { style: { display: "flex", justifyContent: "space-between", fontSize: "0.78rem", padding: "0.18rem 0" } },
            el("span", { class: "muted mono" }, `Δ ${layerKey}`),
            el("span", { class: "mono" }, fmtNum(val, 4))
          )
        );
      }
    }

    // Layer stats (supports both array [{layer, shape, meanAbs, maxAbs, l2Norm}] and object map)
    const rawStats = d.layerStats || [];
    const statList = Array.isArray(rawStats)
      ? rawStats.map((st, idx) => ({ name: st.layer || st.name || `Capa ${idx + 1}`, ...st }))
      : Object.entries(rawStats).map(([k, st]) => ({ name: k, ...(typeof st === "object" && st ? st : { value: st }) }));
    const statRows = statList.map((st) =>
      el(
        "div",
        { style: { display: "flex", justifyContent: "space-between", fontSize: "0.78rem", padding: "0.22rem 0", borderBottom: "1px solid var(--border)" } },
        el("span", { class: "mono" }, st.shape ? `${st.name} (${st.shape.join("×")})` : st.name),
        el(
          "span",
          { class: "mono muted" },
          st.meanAbs != null
            ? `|μ|=${fmtNum(st.meanAbs, 3)} · |max|=${fmtNum(st.maxAbs, 2)} · L2=${fmtNum(st.l2Norm, 2)}`
            : st.mean != null
              ? `μ=${fmtNum(st.mean, 3)} · σ=${fmtNum(st.std, 3)} · |max|=${fmtNum(st.maxAbs, 2)}`
              : String(st.value ?? "—")
        )
      )
    );

    const sidePanel = el(
      "div",
      { style: { display: "grid", gap: "0.85rem" } },
      el(
        "div",
        { class: "panel" },
        el(
          "div",
          { style: { display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem" } },
          el("h3", { style: { fontSize: "0.92rem" } }, isLiveScores ? "Decisión de salida" : "Sesgos de salida (b3)"),
          el(
            "span",
            {
              class: `badge ${
                !isLiveScores
                  ? ""
                  : isDeterministic || probs === null
                    ? "badge-pilot"
                    : "badge-live"
              }`,
            },
            !isLiveScores
              ? "SOLO SESGOS (logits b3)"
              : isDeterministic || probs === null
                ? "Determinista"
                : `LOGITS Y PROBABILIDADES (τ=${fmtNum(d.temperature ?? 0.3, 2)})`
          )
        ),
        el(
          "p",
          { class: "muted", style: { fontSize: "0.76rem", marginBottom: "0.55rem" } },
          isLiveScores
            ? probs === null
              ? "Se muestran las puntuaciones brutas (logits). En modo determinista no existe distribución probabilística."
              : "Columna izquierda: puntuaciones brutas (logits). Columna derecha: probabilidades reales tras softmax con temperatura."
            : "Sin fotograma en vivo seleccionado: se muestran los sesgos de salida de la capa final. Abre desde un protagonista en simulación para ver activaciones en directo."
        ),
        el(
          "div",
          { class: "logit-row muted", style: { fontSize: "0.72rem", borderBottom: "1px solid var(--border)" } },
          el("span", {}, "Acción"),
          el("span", {}, "Magnitud"),
          el("span", { style: { textAlign: "right" } }, "Logit"),
          el("span", { style: { textAlign: "right" } }, probs ? "Prob." : "Modo")
        ),
        ...outputRows
      ),
      el(
        "div",
        { class: "panel" },
        el("h3", { style: { fontSize: "0.9rem", marginBottom: "0.4rem" } }, `Cambio evolutivo (Gen ${d.generation} vs Gen ${d.compareGen ?? 0})`),
        deltaRows.length
          ? el("div", {}, ...deltaRows)
          : el("p", { class: "muted", style: { fontSize: "0.8rem" } }, "No hay generación de referencia distinta para calcular delta.")
      ),
      el(
        "div",
        { class: "panel" },
        el("h3", { style: { fontSize: "0.9rem", marginBottom: "0.4rem" } }, "Estadísticas de pesos por capa"),
        statRows.length
          ? el("div", {}, ...statRows)
          : el("p", { class: "muted", style: { fontSize: "0.8rem" } }, "Resumen de capas no disponible.")
      )
    );

    const legendBar = el(
      "div",
      { class: "chart-legend", style: { marginTop: "0.5rem" } },
      el("span", {}, el("span", { class: "legend-dot", style: { background: "#56d496" } }), "Peso positivo (+)"),
      el("span", {}, el("span", { class: "legend-dot", style: { background: "#d65a4f" } }), "Peso negativo (−)"),
      isRecurrent ? el("span", {}, el("span", { class: "legend-dot", style: { background: "#c29be6" } }), "Memoria recurrente (Elman H2→H1)") : null,
      el("span", { class: "muted" }, `Arquitectura: ${d.architecture || "mlp_v2"} · Salida: ${d.outputKind || "logits"}`)
    );

    const layout = el(
      "div",
      { class: "neural-layout" },
      el("div", { class: "panel" }, this.canvas, legendBar),
      sidePanel
    );

    this.container.append(layout);
    let rafId = null;
    this.ro = new ResizeObserver(() => {
      if (rafId) return;
      rafId = requestAnimationFrame(() => {
        rafId = null;
        this.drawCanvas();
      });
    });
    this.ro.observe(this.canvas.parentElement || this.canvas);
    requestAnimationFrame(() => this.drawCanvas());
  }

  drawCanvas() {
    if (!this.canvas || !this.data) return;
    const rect = this.canvas.getBoundingClientRect();
    const w = Math.max(360, Math.round(rect.width || 640));
    const h = Math.max(360, Math.round(rect.height || 460));
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (this.canvas.width !== Math.round(w * dpr) || this.canvas.height !== Math.round(h * dpr)) {
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
    }
    const ctx = this.canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#0a0e0d";
    ctx.fillRect(0, 0, w, h);

    const weights = this.data.weights || {};
    const W1 = weights.W1; // [53][32]
    const W2 = weights.W2; // [32][16]
    const W3 = weights.W3; // [16][10]
    const nIn = Array.isArray(W1) ? W1.length : 53;
    const nH1 = Array.isArray(W1?.[0]) ? W1[0].length : 32;
    const nH2 = Array.isArray(W2?.[0]) ? W2[0].length : 16;
    const nOut = Array.isArray(W3?.[0]) ? W3[0].length : 10;

    // Group the 53 inputs into 6 readable macro-nodes if nIn === 53 so the diagram stays clean
    const useGroupedInputs = nIn === 53;
    const inCount = useGroupedInputs ? INPUT_GROUPS.length : Math.min(nIn, 16);

    const cols = [w * 0.14, w * 0.40, w * 0.64, w * 0.86];
    const padY = 44;
    const spanY = h - padY * 2;

    const pos = (colIdx, count) =>
      Array.from({ length: count }, (_, i) => ({
        x: cols[colIdx],
        y: count <= 1 ? h / 2 : padY + (i / (count - 1)) * spanY,
      }));

    const pIn = pos(0, inCount);
    const pH1 = pos(1, nH1);
    const pH2 = pos(2, nH2);
    const pOut = pos(3, nOut);

    // Column titles
    const titles = [
      `Entradas (${nIn})`,
      `Oculta 1 (${nH1})`,
      `Oculta 2 (${nH2})`,
      `Salidas (${nOut})`,
    ];
    ctx.fillStyle = "#9aa89f";
    ctx.font = "600 11px system-ui, sans-serif";
    ctx.textAlign = "center";
    titles.forEach((t, idx) => ctx.fillText(t, cols[idx], 20));

    const drawEdges = (fromPts, toPts, matrix, isGrouped = false) => {
      if (!Array.isArray(matrix)) return;
      const thr = this.threshold;
      for (let i = 0; i < fromPts.length; i++) {
        for (let j = 0; j < toPts.length; j++) {
          let val = 0;
          if (isGrouped) {
            const grp = INPUT_GROUPS[i];
            let best = 0;
            for (let k = grp.from; k <= grp.to && k < matrix.length; k++) {
              const v = matrix[k]?.[j] || 0;
              if (Math.abs(v) > Math.abs(best)) best = v;
            }
            val = best;
          } else {
            val = matrix[i]?.[j] || 0;
          }
          const mag = Math.abs(val);
          if (mag < thr) continue;
          const alpha = Math.min(0.78, 0.12 + mag * 0.45);
          ctx.strokeStyle = val >= 0 ? `rgba(86, 212, 150, ${alpha})` : `rgba(214, 90, 79, ${alpha})`;
          ctx.lineWidth = Math.min(2.6, 0.5 + mag * 1.1);
          ctx.beginPath();
          ctx.moveTo(fromPts[i].x, fromPts[i].y);
          ctx.lineTo(toPts[j].x, toPts[j].y);
          ctx.stroke();
        }
      }
    };

    drawEdges(pIn, pH1, W1, useGroupedInputs);
    drawEdges(pH1, pH2, W2, false);
    drawEdges(pH2, pOut, W3, false);

    // Recurrent loop arc if Elman
    if (this.data.architecture === "elman_v2" || weights.Wr) {
      ctx.save();
      ctx.strokeStyle = "rgba(194, 155, 230, 0.65)";
      ctx.setLineDash([5, 4]);
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      ctx.moveTo(cols[2], padY - 12);
      ctx.quadraticCurveTo((cols[1] + cols[2]) / 2, 4, cols[1], padY - 12);
      ctx.stroke();
      ctx.restore();
    }

    // Draw nodes
    const h1Act = this.liveNeural?.layers?.[0];
    const h2Act = this.liveNeural?.layers?.[1];
    const outAct = this.liveNeural?.output;
    const actionNames = this.data.actionNames || Object.keys(ACTION_SHORT);

    const drawNode = (pt, r, fill, stroke = "#1e2724") => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.fill();
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.4;
      ctx.stroke();
    };

    pIn.forEach((pt, i) => {
      const grp = INPUT_GROUPS[i];
      drawNode(pt, 7, grp?.color || "#66d2c4", "#0a0e0d");
      ctx.fillStyle = "#b7c4bc";
      ctx.font = "10px system-ui, sans-serif";
      ctx.textAlign = "right";
      ctx.fillText(grp ? grp.label : `x${i}`, pt.x - 11, pt.y + 3);
    });

    const actColor = (v) => {
      if (v == null || !Number.isFinite(v)) return "#25312c";
      const clamped = Math.max(-1, Math.min(1, v));
      return clamped >= 0
        ? `rgba(86, 212, 150, ${0.25 + clamped * 0.75})`
        : `rgba(214, 90, 79, ${0.25 + Math.abs(clamped) * 0.75})`;
    };

    pH1.forEach((pt, i) => drawNode(pt, 4.2, actColor(h1Act?.[i]), "#43534c"));
    pH2.forEach((pt, i) => drawNode(pt, 5.2, actColor(h2Act?.[i]), "#53655d"));

    let bestOut = -1;
    if (Array.isArray(outAct) && outAct.length) {
      bestOut = outAct.reduce((bi, v, i, arr) => (v > arr[bi] ? i : bi), 0);
    }
    pOut.forEach((pt, i) => {
      const isChosen = i === bestOut;
      drawNode(pt, isChosen ? 7.5 : 6, isChosen ? "#d4a24c" : "#2e3d37", isChosen ? "#f2cb79" : "#6c7f76");
      ctx.fillStyle = isChosen ? "#f2cb79" : "#c7d1ca";
      ctx.font = isChosen ? "700 11px system-ui, sans-serif" : "10px system-ui, sans-serif";
      ctx.textAlign = "left";
      const key = actionNames[i] || `a${i}`;
      ctx.fillText(ACTION_SHORT[key] || key, pt.x + 11, pt.y + 3);
    });
  }

  destroy() {
    this.ro?.disconnect();
    this.ro = null;
  }
}
