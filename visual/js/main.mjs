import { loadSettings, saveSettings } from "./constants.mjs";
import { createMenuScreen } from "./screens/menu.mjs";
import { createNewExperimentScreen } from "./screens/new_experiment.mjs";
import { createSimulationScreen } from "./screens/simulation.mjs";
import { createLabScreen } from "./screens/lab.mjs";
import { createHistoryScreen } from "./screens/history.mjs";
import { createReportsScreen } from "./screens/reports.mjs";
import { createSettingsScreen } from "./screens/settings.mjs";

import { createJourney } from "./screens/journey.mjs";

const SCREEN_IDS = {
  journey: "screen-journey",
  menu: "screen-menu",
  new: "screen-new",
  sim: "screen-sim",
  lab: "screen-lab",
  history: "screen-history",
  reports: "screen-reports",
  settings: "screen-settings",
};

function applyGlobalSettings(settings) {
  document.body.classList.toggle("text-large", Boolean(settings.largeText));
}

function bootstrap() {
  const app = {
    settings: loadSettings(),
    activeExperimentId: null,
    currentScreen: null,
    controllers: {},

    updateSettings(patch) {
      this.settings = saveSettings({ ...this.settings, ...patch });
      applyGlobalSettings(this.settings);
    },

    navigate(name, params = {}) {
      if (!SCREEN_IDS[name]) name = "menu";
      if (this.currentScreen && this.controllers[this.currentScreen]) {
        this.controllers[this.currentScreen].unmount?.();
      }
      for (const [key, domId] of Object.entries(SCREEN_IDS)) {
        const node = document.getElementById(domId);
        if (node) node.hidden = key !== name;
      }
      document.title = "Unscripted · Supervivencia emergente";
      this.currentScreen = name;
      window.scrollTo(0, 0);
      this.controllers[name]?.mount?.(params);
    },

    journey(id, view = "results", opts = {}) {
      this.activeExperimentId = id;
      this.navigate("journey", { id, view, ...opts });
    },

    openSimulation(experimentId, opts = {}) {
      this.activeExperimentId = experimentId;
      this.navigate("sim", { experimentId, ...opts });
    },

    openLab(experimentId = null, subtab = "metrics", opts = {}) {
      if (experimentId) this.activeExperimentId = experimentId;
      this.navigate("lab", { experimentId: experimentId || this.activeExperimentId, subtab, ...opts });
    },

    openReport(experimentId = null) {
      if (experimentId) this.activeExperimentId = experimentId;
      this.navigate("reports", { experimentId: experimentId || this.activeExperimentId });
    },
  };

  applyGlobalSettings(app.settings);

  app.controllers = {
    journey: createJourney(document.getElementById(SCREEN_IDS.journey), app),
    menu: createMenuScreen(document.getElementById(SCREEN_IDS.menu), app),
    new: createNewExperimentScreen(document.getElementById(SCREEN_IDS.new), app),
    sim: createSimulationScreen(document.getElementById(SCREEN_IDS.sim), app),
    lab: createLabScreen(document.getElementById(SCREEN_IDS.lab), app),
    history: createHistoryScreen(document.getElementById(SCREEN_IDS.history), app),
    reports: createReportsScreen(document.getElementById(SCREEN_IDS.reports), app),
    settings: createSettingsScreen(document.getElementById(SCREEN_IDS.settings), app),
  };

  app.navigate("menu");
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", bootstrap, { once: true });
} else {
  bootstrap();
}
