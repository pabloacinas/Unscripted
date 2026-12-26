import { DEFAULT_SETTINGS } from "../constants.mjs";
import { el, toast } from "../ui_helpers.mjs";

export function createSettingsScreen(root, app) {
  function render() {
    const s = app.settings;
    root.replaceChildren();

    const header = el(
      "header",
      { class: "topbar" },
      el(
        "div",
        { class: "topbar-left" },
        el("button", { type: "button", class: "btn btn-ghost", onClick: () => app.navigate("menu") }, "← Menú"),
        el("div", {}, el("h1", {}, "Configuración"), el("p", {}, "Preferencias locales de visualización y rendimiento (se guardan en este navegador)"))
      ),
      el(
        "button",
        {
          type: "button",
          class: "btn",
          onClick: () => {
            app.updateSettings({ ...DEFAULT_SETTINGS });
            render();
            toast("Preferencias restauradas a los valores por defecto.");
          },
        },
        "Restaurar valores por defecto"
      )
    );

    const update = (patch) => {
      app.updateSettings(patch);
    };

    const fpsLabel = el("span", { class: "mono" }, `${s.targetFps} FPS`);
    const fpsInput = el("input", {
      type: "range",
      min: 4,
      max: 30,
      step: 1,
      value: s.targetFps,
      onInput: (e) => {
        const v = Number(e.target.value);
        fpsLabel.textContent = `${v} FPS`;
        update({ targetFps: v });
      },
    });

    const zoomLabel = el("span", { class: "mono" }, `${Math.round(s.initialZoom * 100)}%`);
    const zoomInput = el("input", {
      type: "range",
      min: 0.75,
      max: 2.0,
      step: 0.05,
      value: s.initialZoom,
      onInput: (e) => {
        const v = Number(e.target.value);
        zoomLabel.textContent = `${Math.round(v * 100)}%`;
        update({ initialZoom: v });
      },
    });

    const effectsSel = el(
      "select",
      { onChange: (e) => update({ effectsDensity: e.target.value }) },
      el("option", { value: "normal", selected: s.effectsDensity === "normal" }, "Normal (partículas y atmósfera)"),
      el("option", { value: "low", selected: s.effectsDensity === "low" }, "Reducida (menor carga gráfica)"),
      el("option", { value: "off", selected: s.effectsDensity === "off" }, "Desactivada (solo sprites y terreno)")
    );

    const makeToggle = (label, help, key) =>
      el(
        "label",
        {
          style: {
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "1rem",
            padding: "0.65rem 0",
            borderBottom: "1px solid var(--border)",
            cursor: "pointer",
          },
        },
        el("div", {}, el("strong", { style: { display: "block", fontSize: "0.88rem" } }, label), el("small", { class: "muted" }, help)),
        el("input", {
          type: "checkbox",
          checked: Boolean(s[key]),
          style: { width: "18px", height: "18px" },
          onChange: (e) => update({ [key]: e.target.checked }),
        })
      );

    const form = el(
      "div",
      { style: { display: "grid", gap: "1rem", maxWidth: "760px" } },
      el(
        "section",
        { class: "panel", style: { display: "grid", gap: "0.9rem" } },
        el("h2", { style: { fontSize: "1.02rem" } }, "Rendimiento y cámara"),
        el(
          "label",
          { class: "field" },
          el("span", {}, "Velocidad objetivo del visor: ", fpsLabel),
          fpsInput,
          el("small", {}, "Controla cuántos fotogramas por segundo dibuja el visor en directo y en repeticiones.")
        ),
        el(
          "label",
          { class: "field" },
          el("span", {}, "Zoom inicial de cámara: ", zoomLabel),
          zoomInput,
          el("small", {}, "Nivel de acercamiento al abrir una simulación.")
        ),
        el(
          "label",
          { class: "field" },
          el("span", {}, "Densidad de efectos visuales"),
          effectsSel,
          el("small", {}, "Ajusta las motas ambientales y partículas discretas de combate y recolección.")
        )
      ),
      el(
        "section",
        { class: "panel" },
        el("h2", { style: { fontSize: "1.02rem", marginBottom: "0.35rem" } }, "Accesibilidad y ayuda"),
        makeToggle("Seguir automáticamente al protagonista seleccionado", "La cámara centrará al superviviente activo al abrir la simulación.", "autoFollow"),
        makeToggle("Mostrar números flotantes", "Indica daño recibido, curación y raciones recolectadas sobre el tablero.", "showFloatingNumbers"),
        makeToggle("Texto ampliado", "Aumenta el tamaño base de la tipografía en toda la aplicación.", "largeText"),
        makeToggle("Movimiento reducido", "Suaviza o desactiva animaciones de fondo y transiciones.", "reducedMotion"),
        makeToggle("Mostrar ayudas contextuales", "Mantiene visibles las explicaciones breves en formularios y gráficas.", "showHints")
      )
    );

    root.append(header, form);
  }

  return { mount: render, unmount: () => {} };
}
