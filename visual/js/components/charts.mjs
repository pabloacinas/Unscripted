import { AGENTS, fmtNum, fmtPct } from "../constants.mjs";
import { el } from "../ui_helpers.mjs";

const DPR = () => Math.min(window.devicePixelRatio || 1, 2);

function setupCanvas(canvas) {
  const rect = canvas.getBoundingClientRect();
  const w = Math.max(240, Math.round(rect.width || 420));
  const h = Math.max(160, Math.round(rect.height || 220));
  const dpr = DPR();
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

/**
 * Interactive multi-series line chart rendered on Canvas 2D with hover tooltip.
 */
export function createLineChartCard({
  title,
  explain,
  xLabels = [],
  series = [],
  yMin = null,
  yMax = null,
  yFormat = (v) => fmtNum(v, 2),
  referenceLines = [],
  emptyText = "Todavía no hay datos suficientes para esta gráfica.",
}) {
  const canvas = el("canvas", { "aria-label": title });
  const tooltip = el("div", { class: "chart-tooltip", hidden: true });
  const wrap = el("div", { class: "chart-wrap" }, canvas, tooltip);

  const legend = el(
    "div",
    { class: "chart-legend" },
    ...series.map((s) =>
      el("span", {}, el("span", { class: "legend-dot", style: { background: s.color } }), s.label)
    ),
    ...referenceLines.map((r) =>
      el("span", {}, el("span", { class: "legend-dot", style: { background: r.color } }), r.label)
    )
  );

  const card = el(
    "article",
    { class: "chart-card" },
    el("div", { class: "chart-card-head" }, el("h3", {}, title)),
    el("p", { class: "chart-explain" }, explain),
    wrap,
    legend
  );

  let hoverIdx = -1;

  function computeBounds() {
    let minV = yMin;
    let maxV = yMax;
    const vals = [];
    for (const s of series) {
      for (const v of s.values || []) {
        if (v != null && Number.isFinite(v)) vals.push(v);
      }
    }
    for (const r of referenceLines) {
      if (r.value != null && Number.isFinite(r.value)) vals.push(r.value);
    }
    if (!vals.length) return { minV: 0, maxV: 1, hasData: false };
    if (minV == null) minV = Math.min(...vals);
    if (maxV == null) maxV = Math.max(...vals);
    if (minV === maxV) {
      minV = Math.min(0, minV - 1);
      maxV = maxV + 1;
    } else {
      const pad = (maxV - minV) * 0.08;
      if (yMin == null) minV = minV >= 0 ? Math.max(0, minV - pad) : minV - pad;
      if (yMax == null) maxV = maxV + pad;
    }
    return { minV, maxV, hasData: true };
  }

  function draw() {
    const { ctx, w, h } = setupCanvas(canvas);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#0a0e0d";
    ctx.fillRect(0, 0, w, h);

    const { minV, maxV, hasData } = computeBounds();
    if (!hasData || !xLabels.length) {
      ctx.fillStyle = "#7e8d84";
      ctx.font = "12px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(emptyText, w / 2, h / 2);
      return;
    }

    const padL = 48;
    const padR = 22;
    const padT = 14;
    const padB = 26;
    const plotW = Math.max(40, w - padL - padR);
    const plotH = Math.max(40, h - padT - padB);
    const n = xLabels.length;

    const xAt = (i) => (n <= 1 ? padL + plotW / 2 : padL + (i / (n - 1)) * plotW);
    const yAt = (v) => padT + plotH - ((v - minV) / (maxV - minV)) * plotH;

    // Horizontal grid & Y ticks
    ctx.strokeStyle = "#1e2724";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#8a9990";
    ctx.font = "10px ui-monospace, monospace";
    ctx.textAlign = "right";
    const ticks = 4;
    for (let t = 0; t <= ticks; t++) {
      const frac = t / ticks;
      const val = minV + (maxV - minV) * (1 - frac);
      const y = Math.round(padT + frac * plotH) + 0.5;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(w - padR, y);
      ctx.stroke();
      ctx.fillText(yFormat(val), padL - 6, y + 3);
    }

    // X ticks
    ctx.textAlign = "center";
    const xStep = Math.max(1, Math.ceil(n / 6));
    for (let i = 0; i < n; i += xStep) {
      if (i > 0 && i < n - 1 && xAt(n - 1) - xAt(i) < 38) continue;
      ctx.fillText(String(xLabels[i]), xAt(i), h - 8);
    }
    if (n > 1 && (n - 1) % xStep !== 0) {
      ctx.fillText(String(xLabels[n - 1]), xAt(n - 1), h - 8);
    }

    // Reference lines (e.g. random baseline)
    for (const ref of referenceLines) {
      if (ref.value == null || !Number.isFinite(ref.value)) continue;
      const y = yAt(ref.value);
      ctx.save();
      ctx.strokeStyle = ref.color || "#9ca3af";
      ctx.setLineDash([5, 4]);
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(w - padR, y);
      ctx.stroke();
      ctx.restore();
    }

    // Series lines
    for (const s of series) {
      ctx.save();
      ctx.strokeStyle = s.color;
      ctx.lineWidth = s.width || 2;
      if (s.dashed) ctx.setLineDash([4, 3]);
      ctx.beginPath();
      let started = false;
      for (let i = 0; i < n; i++) {
        const v = s.values?.[i];
        if (v == null || !Number.isFinite(v)) {
          started = false;
          continue;
        }
        const x = xAt(i);
        const y = yAt(v);
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
      ctx.restore();

      // Single point dot
      if (n <= 24) {
        ctx.fillStyle = s.color;
        for (let i = 0; i < n; i++) {
          const v = s.values?.[i];
          if (v == null || !Number.isFinite(v)) continue;
          ctx.beginPath();
          ctx.arc(xAt(i), yAt(v), 2.5, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // Hover marker
    if (hoverIdx >= 0 && hoverIdx < n) {
      const hx = xAt(hoverIdx);
      ctx.strokeStyle = "rgba(212, 162, 76, 0.55)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(hx, padT);
      ctx.lineTo(hx, padT + plotH);
      ctx.stroke();

      for (const s of series) {
        const v = s.values?.[hoverIdx];
        if (v == null || !Number.isFinite(v)) continue;
        ctx.fillStyle = s.color;
        ctx.beginPath();
        ctx.arc(hx, yAt(v), 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#0a0e0d";
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }
    }
  }

  canvas.addEventListener("mousemove", (ev) => {
    if (!xLabels.length) return;
    const rect = canvas.getBoundingClientRect();
    const mx = ev.clientX - rect.left;
    const padL = 48;
    const padR = 22;
    const plotW = Math.max(40, rect.width - padL - padR);
    const frac = Math.max(0, Math.min(1, (mx - padL) / plotW));
    const idx = xLabels.length <= 1 ? 0 : Math.round(frac * (xLabels.length - 1));
    hoverIdx = idx;
    draw();

    const lines = [`Gen ${xLabels[idx]}`];
    for (const s of series) {
      const v = s.values?.[idx];
      if (v != null && Number.isFinite(v)) lines.push(`${s.label}: ${yFormat(v)}`);
    }
    for (const r of referenceLines) {
      if (r.value != null && Number.isFinite(r.value)) lines.push(`${r.label}: ${yFormat(r.value)}`);
    }
    tooltip.textContent = lines.join("\n");
    tooltip.style.whiteSpace = "pre";
    tooltip.hidden = false;
    const tx = Math.min(rect.width - 170, Math.max(8, mx + 12));
    const ty = Math.max(8, ev.clientY - rect.top - 12);
    tooltip.style.left = `${tx}px`;
    tooltip.style.top = `${ty}px`;
  });

  canvas.addEventListener("mouseleave", () => {
    hoverIdx = -1;
    tooltip.hidden = true;
    draw();
  });

  let rafId = null;
  const ro = new ResizeObserver(() => {
    if (rafId) return;
    rafId = requestAnimationFrame(() => {
      rafId = null;
      draw();
    });
  });
  ro.observe(wrap);
  requestAnimationFrame(draw);

  card._destroy = () => {
    if (rafId) cancelAnimationFrame(rafId);
    ro.disconnect();
  };
  return card;
}

/**
 * Interactive grouped bar chart on Canvas 2D with hover tooltip.
 */
export function createBarChartCard({
  title,
  explain,
  badgeText = null,
  labels = [],
  series = [],
  yFormat = (v) => fmtNum(v, 1),
  emptyText = "Sin datos registrados para esta gráfica.",
}) {
  const canvas = el("canvas", { "aria-label": title });
  const tooltip = el("div", { class: "chart-tooltip", hidden: true });
  const wrap = el("div", { class: "chart-wrap" }, canvas, tooltip);
  const legend = el(
    "div",
    { class: "chart-legend" },
    ...series.map((s) =>
      el("span", {}, el("span", { class: "legend-dot", style: { background: s.color } }), s.label)
    )
  );
  const card = el(
    "article",
    { class: "chart-card" },
    el(
      "div",
      { class: "chart-card-head" },
      el("h3", {}, title),
      badgeText ? el("span", { class: "badge" }, badgeText) : null
    ),
    el("p", { class: "chart-explain" }, explain),
    wrap,
    legend
  );

  let hoverGroup = -1;

  function draw() {
    const { ctx, w, h } = setupCanvas(canvas);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#0a0e0d";
    ctx.fillRect(0, 0, w, h);

    const vals = [];
    for (const s of series) {
      for (const v of s.values || []) if (v != null && Number.isFinite(v)) vals.push(v);
    }
    if (!labels.length || !vals.length) {
      ctx.fillStyle = "#7e8d84";
      ctx.font = "12px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(emptyText, w / 2, h / 2);
      return;
    }

    const maxV = Math.max(1e-6, ...vals) * 1.12;
    const padL = 44;
    const padR = 12;
    const padT = 14;
    const padB = 34;
    const plotW = Math.max(40, w - padL - padR);
    const plotH = Math.max(40, h - padT - padB);
    const gW = plotW / labels.length;
    const barGap = 2;
    const groupPad = Math.max(4, gW * 0.16);
    const barW = Math.max(4, (gW - groupPad * 2 - barGap * (series.length - 1)) / Math.max(1, series.length));

    // Grid
    ctx.strokeStyle = "#1e2724";
    ctx.fillStyle = "#8a9990";
    ctx.font = "10px ui-monospace, monospace";
    ctx.textAlign = "right";
    for (let t = 0; t <= 4; t++) {
      const frac = t / 4;
      const y = Math.round(padT + frac * plotH) + 0.5;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(w - padR, y);
      ctx.stroke();
      ctx.fillText(yFormat(maxV * (1 - frac)), padL - 5, y + 3);
    }

    // Bars
    labels.forEach((lbl, gi) => {
      const gx = padL + gi * gW;
      if (gi === hoverGroup) {
        ctx.fillStyle = "rgba(212, 162, 76, 0.08)";
        ctx.fillRect(gx, padT, gW, plotH);
      }
      series.forEach((s, si) => {
        const v = Math.max(0, Number(s.values?.[gi] || 0));
        const bh = (v / maxV) * plotH;
        const bx = gx + groupPad + si * (barW + barGap);
        const by = padT + plotH - bh;
        ctx.fillStyle = s.color;
        ctx.fillRect(bx, by, barW, bh);
      });

      ctx.fillStyle = "#9ea9a2";
      ctx.font = "10px system-ui, sans-serif";
      ctx.textAlign = "center";
      const shortLbl = lbl.length > 9 ? `${lbl.slice(0, 8)}…` : lbl;
      ctx.fillText(shortLbl, gx + gW / 2, h - 10);
    });
  }

  canvas.addEventListener("mousemove", (ev) => {
    if (!labels.length) return;
    const rect = canvas.getBoundingClientRect();
    const padL = 44;
    const padR = 12;
    const plotW = Math.max(40, rect.width - padL - padR);
    const mx = ev.clientX - rect.left;
    const gi = Math.max(0, Math.min(labels.length - 1, Math.floor(((mx - padL) / plotW) * labels.length)));
    hoverGroup = gi;
    draw();

    const lines = [labels[gi]];
    for (const s of series) {
      const v = s.values?.[gi];
      if (v != null && Number.isFinite(v)) lines.push(`${s.label}: ${yFormat(v)}`);
    }
    tooltip.textContent = lines.join("\n");
    tooltip.style.whiteSpace = "pre";
    tooltip.hidden = false;
    tooltip.style.left = `${Math.min(rect.width - 170, Math.max(8, mx + 12))}px`;
    tooltip.style.top = `${Math.max(8, ev.clientY - rect.top - 12)}px`;
  });

  canvas.addEventListener("mouseleave", () => {
    hoverGroup = -1;
    tooltip.hidden = true;
    draw();
  });

  let rafId = null;
  const ro = new ResizeObserver(() => {
    if (rafId) return;
    rafId = requestAnimationFrame(() => {
      rafId = null;
      draw();
    });
  });
  ro.observe(wrap);
  requestAnimationFrame(draw);

  card._destroy = () => {
    if (rafId) cancelAnimationFrame(rafId);
    ro.disconnect();
  };
  return card;
}

/**
 * 4x4 cooperation interaction matrix (giver -> receiver).
 */
export function createInteractionMatrixCard({ title, explain, matrix, isPilot001 = false }) {
  const card = el(
    "article",
    { class: "chart-card" },
    el("div", { class: "chart-card-head" }, el("h3", {}, title)),
    el("p", { class: "chart-explain" }, explain)
  );

  if (!Array.isArray(matrix) || matrix.length < 4) {
    card.append(
      el(
        "p",
        { class: "muted", style: { padding: "1.5rem 0", textAlign: "center" } },
        isPilot001
          ? "No registrado en Piloto 001 (la matriz 4×4 se incorporó en el motor v2)."
          : "Sin transferencias registradas todavía."
      )
    );
    return card;
  }

  let maxVal = 0;
  for (let r = 0; r < 4; r++) {
    for (let c = 0; c < 4; c++) {
      if (r !== c) maxVal = Math.max(maxVal, Number(matrix[r]?.[c] || 0));
    }
  }

  const grid = el("div", { class: "matrix-grid", role: "table", "aria-label": title });
  grid.append(el("div", { class: "matrix-cell matrix-head" }, "De \\ A"));
  AGENTS.forEach((a) => {
    grid.append(el("div", { class: "matrix-cell matrix-head", style: { color: a.accent } }, a.name));
  });

  AGENTS.forEach((rowAgent, r) => {
    grid.append(el("div", { class: "matrix-cell matrix-head", style: { color: rowAgent.accent } }, rowAgent.name));
    AGENTS.forEach((colAgent, c) => {
      const val = Number(matrix[r]?.[c] || 0);
      const isDiag = r === c;
      const intensity = !isDiag && maxVal > 0 ? val / maxVal : 0;
      const bg = isDiag
        ? "rgba(255,255,255,0.02)"
        : intensity > 0
          ? `rgba(102, 210, 196, ${0.12 + intensity * 0.55})`
          : "var(--bg-deep)";
      grid.append(
        el(
          "div",
          {
            class: "matrix-cell",
            style: { background: bg, color: isDiag ? "var(--text-dim)" : "var(--text)" },
            title: isDiag ? "Mismo protagonista" : `${rowAgent.name} → ${colAgent.name}: ${val} raciones compartidas`,
          },
          isDiag ? "—" : String(val)
        )
      );
    });
  });

  card.append(grid);
  return card;
}

export { fmtPct };
