import { chartSegments, metricValue } from "./data.mjs";
import { ARMS, SPLITS, byId, element, format, labelOf, options, percent } from "./ui.mjs";

const METRICS = {
  meanWavesCompleted: { label: "Oleadas completadas", max: 10, format },
  winRate: { label: "Tasa W10/4", max: 1, format: value => value === null ? "—" : percent.format(value) },
  meanSurvivors: { label: "Supervivientes", max: 4, format }
};

export function comparison(openEpisode) {
  const canvas = byId("chart");
  const select = byId("series");
  let run, data;
  let points = [];
  const observer = new ResizeObserver(drawChart);
  observer.observe(canvas);

  function changeSeries() {
    const series = data?.series.find(candidate => candidate.seriesId === select.value);
    points = series ? series.points.slice().sort((a, b) => a.generation - b.generation) : [];
    const choices = points.map(point => [point.generation, "G" + point.generation]);
    options(byId("gen-a"), choices, "Sin generaciones");
    options(byId("gen-b"), choices, "Sin generaciones");
    if (points.length) byId("gen-b").value = String(points.at(-1).generation);
    byId("series-context").textContent = series ? [
      labelOf(SPLITS, series.split), labelOf(ARMS, series.arm),
      series.replicateId == null ? "Agregación " + series.aggregation : "Réplica " + series.replicateId,
      "Banco " + series.manifestId, "Grupo " + series.comparisonGroupId
    ].join(" · ") : "";
    refresh();
  }

  function drawChart() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const ctx = canvas.getContext("2d");
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const metric = byId("metric").value;
    const definition = METRICS[metric];
    const left = 51;
    const right = width - 18;
    const top = 20;
    const bottom = height - 33;
    const first = points[0]?.generation ?? 0;
    const last = points.at(-1)?.generation ?? first;
    const x = generation => first === last ? (left + right) / 2 : left + (generation - first) * (right - left) / (last - first);
    const y = value => bottom - value * (bottom - top) / definition.max;
    ctx.font = "12px system-ui";
    ctx.textAlign = "right";
    ctx.fillStyle = "#b0bcb2";
    ctx.strokeStyle = "#394640";
    for (let i = 0; i <= 4; i++) {
      const value = definition.max * i / 4;
      const row = y(value);
      ctx.beginPath(); ctx.moveTo(left, row); ctx.lineTo(right, row); ctx.stroke();
      ctx.fillText(definition.format(value), left - 7, row + 4);
    }
    ctx.textAlign = "center";
    const step = Math.max(1, Math.ceil(points.length / Math.max(2, Math.floor((right - left) / 42))));
    points.forEach((point, index) => {
      if (index % step === 0 && (index === points.length - 1 || x(points.at(-1).generation) - x(point.generation) > 31)) {
        ctx.fillText("G" + point.generation, x(point.generation), bottom + 21);
      } else if (index === points.length - 1) {
        ctx.fillText("G" + point.generation, x(point.generation), bottom + 21);
      }
    });
    const selections = [Number(byId("gen-a").value), Number(byId("gen-b").value)];
    for (const segment of chartSegments(points, metric)) {
      ctx.strokeStyle = "#83c7b1";
      ctx.lineWidth = 2;
      ctx.beginPath();
      segment.forEach((point, i) => i ? ctx.lineTo(x(point.generation), y(point.value)) : ctx.moveTo(x(point.generation), y(point.value)));
      ctx.stroke();
      for (const point of segment) {
        const px = x(point.generation), py = y(point.value);
        if (metric === "winRate" && point.bounds && point.partial) {
          ctx.strokeStyle = "#997f56";
          ctx.beginPath();
          ctx.moveTo(px, y(point.bounds.lower)); ctx.lineTo(px, y(point.bounds.upper)); ctx.stroke();
        }
        ctx.fillStyle = selections.includes(point.generation) ? "#d7bd85" : "#83c7b1";
        ctx.strokeStyle = ctx.fillStyle;
        ctx.beginPath(); ctx.arc(px, py, point.partial ? 5 : 4, 0, 2 * Math.PI);
        if (point.partial) ctx.stroke(); else ctx.fill();
      }
    }
  }

  function summary(point) {
    return "Válidos " + point.validEpisodes + " de " + point.plannedEpisodes + " previstos"
      + " · Inválidos " + point.invalidEpisodes + " · Victorias " + format(point.wins) + "/" + point.validEpisodes
      + (point.cpuSecondsCumulative === null ? "" : " · CPU acumulada " + format(point.cpuSecondsCumulative) + " s");
  }

  function table() {
    const root = byId("series-table");
    const table = element("table");
    const head = element("thead");
    const header = element("tr");
    for (const title of ["Generación", "Estado", "Oleadas", "W10/4", "Intervalo W10/4", "Supervivientes", "Válidos / previstos", "Inválidos", "CPU (s)"]) {
      const cell = element("th", title);
      cell.scope = "col";
      header.append(cell);
    }
    head.append(header);
    const body = element("tbody");
    for (const point of points) {
      const row = element("tr");
      const bounds = point.winRateBounds;
      const rate = metricValue(point, "winRate");
      const values = ["G" + point.generation, point.status === "partial" ? "Parcial" : "Completa",
        format(point.meanWavesCompleted), (rate === null ? "—" : percent.format(rate) + " (" + point.wins + "/" + point.validEpisodes + ")"),
        bounds ? percent.format(bounds.lower) + "–" + percent.format(bounds.upper) : "—",
        format(point.meanSurvivors), point.validEpisodes + " / " + point.plannedEpisodes, point.invalidEpisodes, format(point.cpuSecondsCumulative)];
      values.forEach((value, i) => {
        const cell = element(i ? "td" : "th", String(value));
        if (!i) cell.scope = "row";
        row.append(cell);
      });
      body.append(row);
    }
    table.append(head, body);
    root.replaceChildren(table);
  }

  function refresh() {
    const metric = byId("metric").value;
    const definition = METRICS[metric];
    const shown = points.filter(point => metricValue(point, metric) !== null).length;
    byId("chart-summary").textContent = !points.length ? "Esta serie aún no contiene generaciones."
      : definition.label + " · " + shown + " de " + points.length + " generaciones con datos."
        + (shown === 1 ? " Se necesita otro punto para comparar este indicador." : "")
        + (points.some(point => point.status === "partial") ? " Los puntos huecos señalan evaluaciones parciales." : "");
    const pair = byId("compare-pair");
    pair.replaceChildren();
    for (const [letter, id] of [["A", "gen-a"], ["B", "gen-b"]]) {
      const point = points.find(candidate => String(candidate.generation) === byId(id).value);
      if (!point) continue;
      const card = element("article");
      card.append(element("h3", letter + " · Generación " + point.generation),
        element("p", definition.label + " · " + definition.format(metricValue(point, metric))), element("p", summary(point)));
      const replays = (point.exampleEpisodeIds ?? []).map(episodeId => run.replays.find(replay => replay.episodeId === episodeId))
        .filter(replay => replay?.traceUrl && replay.generation === point.generation);
      for (const replay of replays) {
        const button = element("button", "Ver episodio de G" + point.generation + " · " + replay.caseId);
        button.addEventListener("click", () => openEpisode(replay.episodeId));
        card.append(button);
      }
      pair.append(card);
    }
    table();
    drawChart();
  }

  select.addEventListener("change", changeSeries);
  for (const id of ["gen-a", "gen-b", "metric"]) byId(id).addEventListener("change", refresh);
  return {
    load(currentRun, currentData, message) {
      run = currentRun;
      data = currentData;
      byId("metrics-content").hidden = !data?.series.length;
      byId("metrics-status").textContent = message ?? (data?.series.length ? "" : "El evaluador aún no ha publicado series para esta corrida.");
      options(select, (data?.series ?? []).map(series => [series.seriesId, labelOf(ARMS, series.arm) + " · "
        + labelOf(SPLITS, series.split) + " · " + (series.replicateId ?? series.aggregation)]), "Sin series");
      changeSeries();
    }
  };
}
