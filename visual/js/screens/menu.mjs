import { AGENTS } from "../constants.mjs";
import { api } from "../api.mjs";
import { mountMenuBackdrop } from "../render/menu_backdrop.mjs";
import { el } from "../ui_helpers.mjs";

export function createMenuScreen(root, app) {
  let stopBackdrop = null;
  let resumableExp = null;

  async function refreshResumable() {
    try {
      const data = await api.listExperiments();
      const exps = data.experiments || [];
      const trulyResumable = exps.find((e) => !e.readOnly && e.resumable && e.status !== "completed")
        || exps.find((e) => !e.readOnly && e.status === "running");
      const latestExp = trulyResumable || exps.find((e) => !e.readOnly);
      resumableExp = latestExp || null;
      const btn = root.querySelector("#btn-continue");
      const title = root.querySelector("#btn-continue-title");
      const sub = root.querySelector("#btn-continue-sub");
      if (btn && title && sub) {
        if (trulyResumable) {
          btn.disabled = false;
          title.textContent = "Continuar entrenamiento";
          const gen = trulyResumable.generationsCompleted ?? 0;
          const planned = trulyResumable.generationsPlanned ?? trulyResumable.config?.generations ?? "?";
          sub.textContent = `${trulyResumable.name} · Generación ${gen} de ${planned}`;
        } else if (latestExp) {
          btn.disabled = false;
          title.textContent = "Abrir último experimento";
          const gen = latestExp.generationsCompleted ?? 0;
          const planned = latestExp.generationsPlanned ?? latestExp.config?.generations ?? "?";
          sub.textContent = `${latestExp.name} · Finalizado (${gen} de ${planned})`;
        } else {
          btn.disabled = true;
          title.textContent = "Continuar entrenamiento";
          sub.textContent = "Todavía no hay ningún entrenamiento guardado para reanudar";
        }
      }
    } catch {
      // backend might still be starting
    }
  }

  function mount() {
    root.replaceChildren();
    const canvas = el("canvas", { id: "menu-backdrop", "aria-hidden": "true" });
    const vignette = el("div", { class: "menu-vignette" });

    const continueTitle = el("span", { id: "btn-continue-title" }, "Continuar entrenamiento");
    const continueSub = el("small", { id: "btn-continue-sub" }, "Buscando entrenamientos guardados…");
    const continueBtn = el(
      "button",
      {
        id: "btn-continue",
        type: "button",
        class: "menu-btn",
        disabled: true,
        onClick: () => {
          if (resumableExp) app.openSimulation(resumableExp.id);
        },
      },
      el("span", {}, continueTitle, continueSub),
      el("span", { "aria-hidden": "true" }, "→")
    );

    const nav = el(
      "nav",
      { class: "menu-nav", "aria-label": "Menú principal" },
      el(
        "button",
        { type: "button", class: "menu-btn menu-btn-primary", onClick: () => app.navigate("new") },
        el("span", {}, "Nuevo experimento", el("small", {}, "Configura una partida y observa cómo aprende el equipo")),
        el("span", { "aria-hidden": "true" }, "▶")
      ),
      continueBtn,
      el(
        "button",
        { type: "button", class: "menu-btn", onClick: () => app.navigate("history") },
        el("span", {}, "Ver simulaciones anteriores", el("small", {}, "Explora entrenamientos guardados y el Piloto 001")),
        el("span", { "aria-hidden": "true" }, "→")
      ),
      el(
        "button",
        { type: "button", class: "menu-btn", onClick: () => app.navigate("lab") },
        el("span", {}, "Laboratorio científico", el("small", {}, "Gráficas de evolución, redes neuronales y comparación")),
        el("span", { "aria-hidden": "true" }, "→")
      ),
      el(
        "button",
        { type: "button", class: "menu-btn", onClick: () => app.navigate("reports") },
        el("span", {}, "Informes", el("small", {}, "Resumen de resultados reales y exportación")),
        el("span", { "aria-hidden": "true" }, "→")
      ),
      el(
        "button",
        { type: "button", class: "menu-btn", onClick: () => app.navigate("settings") },
        el("span", {}, "Configuración", el("small", {}, "Rendimiento visual, cámara y preferencias locales")),
        el("span", { "aria-hidden": "true" }, "→")
      )
    );

    const cast = el(
      "div",
      { class: "menu-cast", "aria-label": "Protagonistas" },
      AGENTS.map((a) =>
        el(
          "div",
          { class: "menu-cast-item", style: { borderColor: a.accent } },
          el("img", { src: a.portrait, alt: a.name, class: "pixel" }),
          el("span", {}, a.name)
        )
      )
    );

    const content = el(
      "div",
      { class: "menu-content" },
      el(
        "header",
        { class: "menu-brand" },
        el("span", { class: "menu-eyebrow" }, "Supervivencia emergente · IA local"),
        el("h1", { class: "menu-title" }, "UNSCRIPTED", el("span", {}, ".")),
        el(
          "p",
          { class: "menu-tagline" },
          "Cuatro supervivientes sin guion ni reglas fijas. Lanza un experimento, acelera el tiempo y observa cómo aprenden a sobrevivir oleada tras oleada."
        )
      ),
      nav,
      cast
    );

    root.append(canvas, vignette, content);
    stopBackdrop = mountMenuBackdrop(canvas, app.settings.reducedMotion);
    refreshResumable();
  }

  function unmount() {
    stopBackdrop?.();
    stopBackdrop = null;
  }

  return { mount, unmount };
}
