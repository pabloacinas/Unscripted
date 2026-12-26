import { AGENTS } from "../constants.mjs";
import { mountMenuBackdrop } from "../render/menu_backdrop.mjs";
import { el } from "../ui_helpers.mjs";

export function createMenuScreen(root, app) {
  let stopBackdrop = null;
  function mount() {
    root.replaceChildren();
    const canvas = el("canvas", { id: "menu-backdrop", "aria-hidden": "true" });
    const vignette = el("div", { class: "menu-vignette" });

    const nav = el(
      "nav",
      { class: "menu-nav", "aria-label": "Menú principal" },
      el(
        "button",
        { type: "button", class: "menu-btn menu-btn-primary", onClick: () => app.navigate("new") },
        el("span", {}, "Nuevo experimento", el("small", {}, "Elige las condiciones y empieza a entrenar")),
        el("span", { "aria-hidden": "true" }, "▶")
      ),
      el(
        "button",
        { type: "button", class: "menu-btn", onClick: () => app.navigate("history") },
        el("span", {}, "Mis experimentos", el("small", {}, "Continúa un entrenamiento o revisa sus resultados")),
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
          "¿Hasta dónde llegarán los cuatro? Entrena equipos, descubre si mejoran y compara sus partidas."
        )
      ),
      nav,
      cast
    );

    root.append(canvas, vignette, content);
    stopBackdrop = mountMenuBackdrop(canvas, app.settings.reducedMotion);

  }

  function unmount() {
    stopBackdrop?.();
    stopBackdrop = null;
  }

  return { mount, unmount };
}
