import { api } from "../api.mjs";
import { formatDuration } from "../constants.mjs";
import { el, toast } from "../ui_helpers.mjs";

const FALLBACK_PRESETS = {
  presets: [
    {
      id: "fast",
      label: "Experimento rápido",
      description: "Ideal para ver las primeras generaciones en menos de un minuto.",
      config: { generations: 40, population_size: 32, waves_target: 10, cooperation: true, scenario_id: "base", difficulty: "normal" },
      estimatedSeconds: 45,
    },
    {
      id: "standard",
      label: "Experimento estándar",
      description: "Equilibrio entre duración y evolución observable.",
      config: { generations: 120, population_size: 48, waves_target: 10, cooperation: true, scenario_id: "base", difficulty: "normal" },
      estimatedSeconds: 190,
    },
    {
      id: "extended",
      label: "Experimento prolongado",
      description: "Sesión larga con guardado periódico para estudiar adaptación profunda.",
      config: { generations: 300, population_size: 64, waves_target: 10, cooperation: true, scenario_id: "base", difficulty: "normal" },
      estimatedSeconds: 580,
    },
    {
      id: "custom",
      label: "Personalizado",
      description: "Ajusta libremente cualquier parámetro del experimento.",
      config: { generations: 80, population_size: 40, waves_target: 10, cooperation: true, scenario_id: "base", difficulty: "normal" },
      estimatedSeconds: null,
    },
  ],
  scenarios: [
    { id: "base", label: "Claro estándar", description: "Equilibrio normal de alimento y oleadas." },
    { id: "sparse", label: "Recursos escasos", description: "La mitad de arbustos de alimento disponibles." },
    { id: "rush", label: "Asedio rápido", description: "Más depredadores por oleada desde el inicio." },
  ],
  difficulties: [
    { id: "easy", label: "Accesible", description: "Enemigos más débiles y mayor abundancia de comida." },
    { id: "normal", label: "Estándar", description: "Balance oficial de supervivencia." },
    { id: "hard", label: "Exigente", description: "Depredadores más fuertes y menos alimento." },
  ],
  advancedSchema: [
    { key: "mutation_rate", label: "Tasa de mutación", type: "number", min: 0.01, max: 0.5, step: 0.01, default: 0.08, help: "Fracción de conexiones neuronales que cambian en cada nuevo equipo." },
    { key: "elitism", label: "Elitismo", type: "number", min: 1, max: 12, step: 1, default: 4, help: "Número de mejores equipos que pasan intactos a la siguiente generación." },
    { key: "architecture", label: "Arquitectura neuronal", type: "select", options: [{ value: "mlp_v2", label: "Red estándar (MLP 53→32→16→10)" }, { value: "elman_v2", label: "Red con memoria corta (Elman)" }], default: "mlp_v2", help: "Forma interna del cerebro de cada protagonista." },
    { key: "selection_rule", label: "Regla de decisión", type: "select", options: [{ value: "boltzmann_seeded", label: "Probabilística suavizada (Boltzmann)" }, { value: "argmax_first", label: "Determinista estricta (Argmax)" }], default: "boltzmann_seeded", help: "Cómo elige cada protagonista su acción a partir de sus puntuaciones." },
    { key: "temperature", label: "Temperatura de exploración", type: "number", min: 0.05, max: 2.0, step: 0.05, default: 0.3, help: "Valores bajos hacen las decisiones más firmes; valores altos aumentan la exploración." },
    { key: "fitness_mode", label: "Función de fitness", type: "select", options: [{ value: "fitness_v2", label: "Supervivencia continua v2" }], default: "fitness_v2", help: "Criterio con el que se evalúa qué equipos sobreviven mejor (sin puntos artificiales por transferir)." },
    { key: "workers", label: "Hilos de CPU", type: "number", min: 1, max: 12, step: 1, default: 6, help: "Procesos paralelos usados para evaluar equipos en tu ordenador." },
    { key: "max_wall_seconds", label: "Límite de tiempo (segundos)", type: "number", min: 30, max: 7200, step: 30, default: 600, help: "Tope de seguridad tras el cual el entrenamiento se guarda y detiene." },
  ],
};

export function createNewExperimentScreen(root, app) {
  let meta = FALLBACK_PRESETS;
  let selectedPreset = "fast";
  let formState = {};
  let estimateTimer = null;
  let starting = false;

  function defaultName() {
    const now = new Date();
    const stamp = `${String(now.getHours()).padStart(2, "0")}${String(now.getMinutes()).padStart(2, "0")}`;
    return `Supervivencia ${stamp}`;
  }

  function applyPreset(presetId) {
    selectedPreset = presetId;
    const p = meta.presets.find((x) => x.id === presetId) || meta.presets[0];
    const baseCfg = {
      generations: 40,
      population_size: 32,
      waves_target: 10,
      cooperation: true,
      scenario_id: "base",
      difficulty: "normal",
      seed: "",
      ...(p?.config || {}),
    };
    for (const adv of meta.advancedSchema || []) {
      if (baseCfg[adv.key] === undefined) baseCfg[adv.key] = adv.default;
    }
    formState = { name: formState.name || defaultName(), ...baseCfg };
    render();
    requestEstimate();
  }

  function collectConfig() {
    // The catalog also returns camelCase aliases, which take precedence on the server.
    const cfg = Object.fromEntries(Object.entries(formState).filter(([key]) => !/[A-Z]/.test(key)));
    cfg.preset_id = selectedPreset;
    delete cfg.name;
    if (cfg.seed === "" || cfg.seed === null || cfg.seed === undefined) {
      delete cfg.seed;
    } else {
      cfg.seed = Number.parseInt(cfg.seed, 10);
    }
    cfg.generations = Number(cfg.generations) || 40;
    cfg.population_size = Number(cfg.population_size) || 32;
    cfg.waves_target = Number(cfg.waves_target) || 10;
    cfg.cooperation = Boolean(cfg.cooperation);
    return cfg;
  }

  function requestEstimate() {
    clearTimeout(estimateTimer);
    estimateTimer = setTimeout(async () => {
      const boxTime = root.querySelector("#est-time");
      const boxNote = root.querySelector("#est-note");
      if (!boxTime) return;
      try {
        const res = await api.estimate(collectConfig());
        if (Array.isArray(res.rangeSeconds) && res.rangeSeconds.length === 2) {
          boxTime.textContent = `${formatDuration(res.rangeSeconds[0])} – ${formatDuration(res.rangeSeconds[1])}`;
        } else {
          boxTime.textContent = formatDuration(res.estimatedSeconds);
        }
        boxNote.textContent = "Puedes pausar y guardar el entrenamiento. Al terminar verás los resultados.";
      } catch {
        const p = meta.presets.find((x) => x.id === selectedPreset);
        boxTime.textContent = p?.estimatedSeconds ? `~${formatDuration(p.estimatedSeconds)}` : "Sin estimación";
        boxNote.textContent = "Conecta con el servidor local para calcular el tiempo exacto.";
      }
    }, 180);
  }

  async function handleStart(ev) {
    ev.preventDefault();
    if (starting) return;
    if ((await api.health().catch(() => null))?.activeExperimentId) {
      toast("Ya hay un entrenamiento en curso. Puedes pausarlo desde Mis experimentos.", {error:true});
      return;
    }
    if (starting) return;
    starting = true;
    const btn = root.querySelector("#btn-start-exp");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "Iniciando entrenamiento…";
    }
    try {
      const res = await api.createExperiment({
        name: (formState.name || defaultName()).trim(),
        presetId: selectedPreset,
        config: collectConfig(),
        autoStart: true,
      });
      const exp = res.experiment || res;
      if (app.currentScreen !== "new") return;
      app.journey(exp.id, "training");
    } catch (err) {
      toast(`No se pudo iniciar el experimento: ${err.message}`, { error: true });
      starting = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = "Iniciar experimento";
      }
    }
  }

  function fieldUpdate(key, value) {
    formState[key] = value;
    if (key === "population_size" && value >= 4) {
      // Keep inherited advanced counts valid when shrinking the population.
      for (const [k, max] of [["elite_count", value-1], ["immigrants", value-Math.min(value-1,formState.elite_count)]]) {
        if (formState[k] > max) {
          formState[k] = max;
          const input = root.querySelector("[data-setting="+k+"]");
          if (input) input.value = max;
        }
      }
    }
    if (selectedPreset !== "custom") {
      selectedPreset = "custom";
      root.querySelectorAll(".preset-card").forEach((c) => { const active=c.dataset.preset==="custom"; c.classList.toggle("selected",active); c.setAttribute("aria-pressed",String(active)); });
    }
    requestEstimate();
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
        el("div", {}, el("h1", {}, "Nuevo experimento"), el("p", {}, "En cada generación compiten varios equipos. Los mejores sirven de base para la siguiente."))
      )
    );

    const presetGrid = el(
      "div",
      { class: "preset-grid", role: "group", "aria-label": "Perfiles predefinidos" },
      (meta.presets || []).map((p) =>
        el(
          "button",
          {
            type: "button",
            class: `preset-card${selectedPreset === p.id ? " selected" : ""}`,
            dataset: { preset: p.id }, "aria-pressed":String(selectedPreset===p.id),
            onClick: () => applyPreset(p.id),
          },
          el("h3", {}, ({fast:"Rápido", standard:"Estándar", extended:"Prolongado", custom:"Personalizado"})[p.id] || p.label),
          
          el(
            "span",
            { class: "preset-meta" },
            p.config && p.id !== "custom"
              ? `${p.config.population_size ?? "?"} equipos · ${p.config.generations ?? "?"} generaciones`
              : "Elige todos los valores"
          )
        )
      )
    );

    const nameInput = el("input", {
      type: "text",
      value: formState.name || "",
      placeholder: "Ej. Prueba de cooperación",
      onInput: (e) => {
        formState.name = e.target.value;
      },
    });
    const genInput = el("input", {
      type: "number",
      min: 1,
      required: true, max: 500,
      value: formState.generations ?? 40,
      onInput: (e) => fieldUpdate("generations", Number(e.target.value)),
    });
    const popInput = el("input", {
      type: "number",
      required: true, min: 4,
      max: 128,
      step: 1,
      value: formState.population_size ?? 32,
      onInput: (e) => fieldUpdate("population_size", Number(e.target.value)),
    });
    const wavesInput = el("input", {
      type: "number",
      min: 1,
      max: 30,
      value: formState.waves_target ?? 10,
      onInput: (e) => fieldUpdate("waves_target", Number(e.target.value)),
    });
    const coopSelect = el(
      "select",
      { onChange: (e) => fieldUpdate("cooperation", e.target.value === "true") },
      el("option", { value: "true", selected: formState.cooperation !== false }, "Activada (compartir)"),
      el("option", { value: "false", selected: formState.cooperation === false }, "Desactivada")
    );
    const activeScen = (meta.scenarios || []).find((s) => s.id === (formState.scenario_id || "base")) || meta.scenarios?.[0];
    const scenHelp = el("small", {}, activeScen?.description || "Condiciones iniciales del terreno y los ataques.");
    const scenSelect = el(
      "select",
      {
        onChange: (e) => {
          fieldUpdate("scenario_id", e.target.value);
          const found = (meta.scenarios || []).find((s) => s.id === e.target.value);
          if (found?.description) scenHelp.textContent = found.description;
        },
      },
      (meta.scenarios || []).map((s) =>
        el("option", { value: s.id, selected: (formState.scenario_id || "base") === s.id }, s.label)
      )
    );
    const difficultyHelp = {easy:"Más comida y enemigos más débiles.",normal:"Disponibilidad de comida y fuerza de los enemigos habituales.",hard:"Menos comida y enemigos más fuertes."};
    const activeDiff = (meta.difficulties || []).find((d) => d.id === (formState.difficulty || "normal")) || meta.difficulties?.[0];
    const diffHelp = el("small", {}, difficultyHelp[activeDiff?.id] || "Fuerza de los depredadores y abundancia de recursos.");
    const diffSelect = el(
      "select",
      {
        onChange: (e) => {
          fieldUpdate("difficulty", e.target.value);
          const found = (meta.difficulties || []).find((d) => d.id === e.target.value);
          if (found?.description) diffHelp.textContent = difficultyHelp[found.id] || found.description;
        },
      },
      (meta.difficulties || []).map((d) =>
        el("option", { value: d.id, selected: (formState.difficulty || "normal") === d.id }, d.id==="normal"?"Normal":d.label)
      )
    );
    const seedInput = el("input", {
      type: "number",
      placeholder: "Automática",
      value: formState.seed ?? "",
      onInput: (e) => fieldUpdate("seed", e.target.value),
    });

    const advFields = (meta.advancedSchema || []).map((f) => {
      let ctrl;
      if (f.type === "select") {
        ctrl = el(
          "select",
          { onChange: (e) => fieldUpdate(f.key, e.target.value) },
          (f.options || []).map((o) =>
            el("option", { value: o.value, selected: String(formState[f.key] ?? f.default) === String(o.value) }, o.label)
          )
        );
      } else if (f.type === "boolean") {
        ctrl = el("input", {
          type: "checkbox",
          checked: Boolean(formState[f.key] ?? f.default),
          onChange: (e) => fieldUpdate(f.key, e.target.checked),
        });
      } else {
        ctrl = el("input", {
          type: "number",
          dataset:{setting:f.key}, min: f.min,
          max: f.max,
          step: f.step ?? "any",
          value: formState[f.key] ?? f.default,
          onInput: (e) => fieldUpdate(f.key, Number(e.target.value)),
        });
      }
      return el("label", { class: "field" }, el("span", {}, f.label), ctrl, el("small", {}, f.help || ""));
    });

    const form = el(
      "form",
      { class: "new-layout", onSubmit: handleStart },
      el(
        "div",
        { class: "panel" },
        el(
          "div",
          { class: "form-grid" },
          el("label", { class: "field" }, el("span", {}, "Nombre del experimento"), nameInput, el("small", {}, "Sirve para identificarlo en tu historial e informes.")),
          el("label", { class: "field" }, el("span", {}, "Generaciones"), genInput, el("small", {}, "Cuántas rondas de evolución completará el equipo.")),
          el("label", { class: "field" }, el("span", {}, "Tamaño de la población"), popInput, el("small", {}, "Cuántos equipos distintos compiten en cada generación.")),
          el("label", { class: "field" }, el("span", {}, "Cooperación"), coopSelect, el("small", {}, "Controla si pueden entregarse raciones de comida.")),
          el("label", { class: "field" }, el("span", {}, "Escenario"), scenSelect, scenHelp),
          el("label", { class: "field" }, el("span", {}, "Dificultad"), diffSelect, diffHelp),
        ),
        el(
          "details",
          { class: "advanced-box" },
          el("summary", {}, "Opciones avanzadas"),
          el("div", { class: "advanced-inner" }, el("div", { class: "form-grid" },
          el("label", { class: "field" }, el("span", {}, "Número de oleadas"), wavesInput, el("small", {}, "Meta de oleadas que deben superar con los cuatro vivos.")),
          el("label", {class:"field"}, "Semilla (opcional)", seedInput), advFields))
        )
      ),
      el(
        "aside",
        { class: "panel estimate-card" },
        el("h2", {}, "Antes de empezar"),
        el("div", {}, el("span", { class: "muted" }, "Tiempo estimado en este equipo"), el("div", { id: "est-time", class: "estimate-time" }, "Calculando…")),
        el("p", { id: "est-note", class: "muted", style: { fontSize: "0.82rem" } }, "Se guarda progreso automáticamente para poder pausar y continuar más tarde."),
        el("button", { id: "btn-start-exp", type: "submit", class: "btn btn-primary", style: { width: "100%", minHeight: "44px" } }, "Iniciar experimento"),
        el("button", { type: "button", class: "btn", onClick: () => app.navigate("menu") }, "Cancelar")
      )
    );

    form.addEventListener("invalid", ev => {
      const details=ev.target.closest("details");
      if(details) details.open=true;
    },true);
    root.append(header, presetGrid, form);
  }

  async function mount() {
    starting = false;
    selectedPreset = "fast";
    try {
      const remote = await api.presets();
      if (remote?.presets?.length) meta = { ...FALLBACK_PRESETS, ...remote };
    } catch {
      meta = FALLBACK_PRESETS;
    }
    formState = { name: defaultName() };
    applyPreset(selectedPreset);
  }

  return { mount, unmount: () => clearTimeout(estimateTimer) };
}
