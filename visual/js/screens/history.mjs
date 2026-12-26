import { api } from "../api.mjs";
import { fmtNum, fmtPct, TRAINING_STATES } from "../constants.mjs";
import { el, toast } from "../ui_helpers.mjs";

function formatDate(iso) {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("es-ES", { dateStyle: "short", timeStyle: "short" }).format(new Date(iso));
  } catch {
    return String(iso);
  }
}

export function createHistoryScreen(root, app) {
  let experiments = [];

  async function openEpisodePicker(exp, host) {
    host.replaceChildren(el("p", { class: "muted", style: { fontSize: "0.82rem" } }, "Cargando episodios guardados…"));
    try {
      const detail = await api.getExperiment(exp.id);
      const eps = detail.episodes || [];
      if (!eps.length) {
        host.replaceChildren(el("p", { class: "muted", style: { fontSize: "0.82rem" } }, "Este experimento no tiene episodios guardados todavía."));
        return;
      }
      host.replaceChildren(
        el(
          "div",
          { style: { display: "flex", gap: "0.45rem", flexWrap: "wrap", marginTop: "0.5rem" } },
          ...eps.slice(0, 24).map((ep) =>
            el(
              "button",
              {
                type: "button",
                class: "btn btn-sm",
                onClick: () => app.openSimulation(exp.id, { episodeId: ep.episodeId || ep.id }),
              },
              ep.label || ep.episodeId || ep.id
            )
          )
        )
      );
    } catch (err) {
      host.replaceChildren(el("p", { class: "muted", style: { fontSize: "0.82rem" } }, `Error al cargar episodios: ${err.message}`));
    }
  }

  function renderCard(exp) {
    const isPilot = Boolean(exp.isPilot001 || exp.readOnly);
    const episodesHost = el("div", {});
    const genDone = exp.generationsCompleted ?? 0;
    const genPlan = exp.generationsPlanned ?? exp.config?.generations ?? "?";
    const statusText = isPilot ? "Solo lectura" : TRAINING_STATES[exp.status] || exp.status || "Guardado";

    return el(
      "article",
      {
        class: "panel",
        style: {
          display: "grid",
          gap: "0.65rem",
          borderColor: isPilot ? "rgba(194, 155, 230, 0.45)" : undefined,
        },
      },
      el(
        "div",
        { style: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.75rem", flexWrap: "wrap" } },
        el(
          "div",
          {},
          el(
            "div",
            { style: { display: "flex", gap: "0.5rem", alignItems: "center", flexWrap: "wrap" } },
            el("h2", { style: { fontSize: "1.05rem" } }, exp.name || exp.id),
            isPilot
              ? el("span", { class: "badge badge-pilot" }, "Archivo histórico · Piloto 001")
              : el("span", { class: `badge ${exp.status === "running" ? "badge-live" : ""}` }, statusText)
          ),
          el(
            "p",
            { class: "muted", style: { fontSize: "0.82rem", marginTop: "0.25rem" } },
            isPilot
              ? "Congelado e inmutable · Protagonistas P1–P4 mapeados a Alpha–Delta · Contadores no registrados en v1 se muestran explícitamente como «No registrado en Piloto 001»."
              : `Generaciones: ${genDone} / ${genPlan} · Mejor oleada: ${fmtNum(exp.bestWaves, 0)} · Victorias: ${fmtPct(exp.winRate, 1)} · Actualizado: ${formatDate(exp.updatedAt)}`
          )
        ),
        el(
          "div",
          { style: { display: "flex", gap: "0.45rem", flexWrap: "wrap" } },
          el(
            "button",
            {
              type: "button",
              class: `btn btn-sm${!isPilot && exp.resumable ? " btn-primary" : ""}`,
              onClick: () => app.openSimulation(exp.id),
            },
            isPilot ? "Ver en visor" : exp.resumable && exp.status !== "completed" ? "Reanudar / Ver" : "Abrir visor"
          ),
          el(
            "button",
            { type: "button", class: "btn btn-sm", onClick: () => app.openLab(exp.id, "metrics") },
            "Laboratorio"
          ),
          el(
            "button",
            { type: "button", class: "btn btn-sm", onClick: () => app.openReport(exp.id) },
            "Informe"
          ),
          !isPilot
            ? el("a", { class: "btn btn-sm", href: api.exportUrl(exp.id), download: "" }, "Exportar ZIP")
            : null,
          el(
            "button",
            { type: "button", class: "btn btn-sm btn-ghost", onClick: () => openEpisodePicker(exp, episodesHost) },
            "Episodios ▾"
          )
        )
      ),
      episodesHost
    );
  }

  function render() {
    root.replaceChildren();
    const header = el(
      "header",
      { class: "topbar" },
      el(
        "div",
        { class: "topbar-left" },
        el("button", { type: "button", class: "btn btn-ghost", onClick: () => app.navigate("menu") }, "← Menú"),
        el("div", {}, el("h1", {}, "Simulaciones anteriores"), el("p", {}, "Reanuda experimentos guardados o revisa el archivo histórico del Piloto 001"))
      ),
      el("button", { type: "button", class: "btn btn-primary", onClick: () => app.navigate("new") }, "+ Nuevo experimento")
    );

    if (!experiments.length) {
      root.append(
        header,
        el(
          "div",
          { class: "panel muted" },
          "No se han encontrado simulaciones guardadas todavía. Crea un nuevo experimento para empezar."
        )
      );
      return;
    }

    const list = el("div", { style: { display: "grid", gap: "0.85rem" } }, ...experiments.map(renderCard));
    root.append(header, list);
  }

  async function mount() {
    root.replaceChildren(el("div", { class: "panel muted" }, "Cargando historial de simulaciones…"));
    try {
      const res = await api.listExperiments();
      experiments = res.experiments || [];
    } catch (err) {
      experiments = [];
      toast(`No se pudo cargar el historial: ${err.message}`, { error: true });
    }
    render();
  }

  return { mount, unmount: () => {} };
}
