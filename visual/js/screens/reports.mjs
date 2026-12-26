import { api } from "../api.mjs";
import { el, renderMarkdownSafe, toast } from "../ui_helpers.mjs";

export function createReportsScreen(root, app) {
  let experiments = [];
  let currentExpId = null;

  async function loadReport(expId) {
    currentExpId = expId;
    app.activeExperimentId = expId;
    const body = root.querySelector("#report-content");
    const meta = root.querySelector("#report-meta");
    const dl = root.querySelector("#report-download");
    if (!body) return;

    const exp = experiments.find((e) => e.id === expId);
    if (dl) {
      if (exp && !exp.isPilot001) {
        dl.href = api.exportUrl(expId);
        dl.hidden = false;
      } else {
        dl.hidden = true;
      }
    }

    body.replaceChildren(el("p", { class: "muted" }, "Generando informe desde métricas reales…"));
    try {
      const res = await api.getReport(expId);
      if (meta) {
        meta.textContent = res.generatedAt
          ? `Actualizado: ${new Date(res.generatedAt).toLocaleString("es-ES")}`
          : exp?.isPilot001
            ? "Archivo histórico · Piloto 001 (solo lectura)"
            : "";
      }
      body.replaceChildren(renderMarkdownSafe(res.markdown || "Informe vacío."));
    } catch (err) {
      toast(`No se pudo cargar el informe: ${err.message}`, { error: true });
      body.replaceChildren(el("p", { class: "muted" }, `No se pudo obtener el informe: ${err.message}`));
    }
  }

  async function mount(params = {}) {
    root.replaceChildren(el("div", { class: "panel muted" }, "Cargando informes…"));
    try {
      const res = await api.listExperiments();
      experiments = res.experiments || [];
    } catch {
      experiments = [];
    }

    currentExpId = params.experimentId || app.activeExperimentId || experiments[0]?.id || null;
    root.replaceChildren();

    const select = el(
      "select",
      {
        style: { width: "auto", minWidth: "230px" },
        onChange: (e) => loadReport(e.target.value),
      },
      experiments.map((e) =>
        el(
          "option",
          { value: e.id, selected: e.id === currentExpId },
          e.isPilot001 ? "Archivo histórico · Piloto 001" : e.name || e.id
        )
      )
    );

    const downloadLink = el(
      "a",
      { id: "report-download", class: "btn btn-primary", href: currentExpId ? api.exportUrl(currentExpId) : "#", download: "" },
      "Descargar ZIP"
    );

    const header = el(
      "header",
      { class: "topbar" },
      el(
        "div",
        { class: "topbar-left" },
        el("button", { type: "button", class: "btn btn-ghost", onClick: () => app.journey(currentExpId) }, "← Resultados"),
        el("div", {}, el("h1", {}, "Informes"), el("p", { id: "report-meta" }, "Resúmenes científicos generados directamente desde los datos reales"))
      ),
      el(
        "div",
        { style: { display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" } },
        select,
        downloadLink
      )
    );

    const reportBox = el("article", { id: "report-content", class: "report-body" });
    root.append(header, reportBox);

    if (!currentExpId) {
      downloadLink.hidden = true;
      reportBox.append(el("p", { class: "muted" }, "Todavía no hay experimentos con informe disponible."));
      return;
    }

    await loadReport(currentExpId);
  }

  return { mount, unmount: () => {} };
}
