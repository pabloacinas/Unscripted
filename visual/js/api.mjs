/**
 * Local REST + WebSocket client adhering strictly to docs/ARQUITECTURA_002.md §6.
 * Zero remote requests; all calls are same-origin against 127.0.0.1.
 */

async function request(path, { method = "GET", body = null, signal = null } = {}) {
  const opts = {
    method,
    cache: "no-store",
    credentials: "same-origin",
    headers: {},
    signal,
  };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      if (errJson?.detail) detail = typeof errJson.detail === "string" ? errJson.detail : JSON.stringify(errJson.detail);
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request("/api/health"),
  presets: () => request("/api/presets"),
  estimate: (config) => request("/api/estimate", { method: "POST", body: config }),
  listExperiments: () => request("/api/experiments"),
  createExperiment: (payload) => request("/api/experiments", { method: "POST", body: payload }),
  getExperiment: (id) => request(`/api/experiments/${encodeURIComponent(id)}`),
  controlExperiment: (id, action) =>
    request(`/api/experiments/${encodeURIComponent(id)}/control`, { method: "POST", body: { action } }),
  getMetrics: (id) => request(`/api/experiments/${encodeURIComponent(id)}/metrics`),
  getEpisode: (id, epId) =>
    request(`/api/experiments/${encodeURIComponent(id)}/episodes/${encodeURIComponent(epId)}`),
  getNetwork: (id, gen, agentId, compareGen = 0) =>
    request(
      `/api/experiments/${encodeURIComponent(id)}/network/${encodeURIComponent(gen)}/${encodeURIComponent(agentId)}?compareGen=${encodeURIComponent(compareGen)}`
    ),
  compareSync: (payload) => request("/api/compare/sync", { method: "POST", body: payload }),
  getReport: (id) => request(`/api/experiments/${encodeURIComponent(id)}/report`),
  exportUrl: (id) => `/api/experiments/${encodeURIComponent(id)}/export`,
};

/**
 * WebSocket connection to /ws/experiments/{id} with automatic reconnection
 * and lightweight HTTP polling fallback when WS is unavailable.
 */
export class ExperimentSocket {
  constructor(experimentId, handlers = {}) {
    this.experimentId = experimentId;
    this.handlers = handlers;
    this.ws = null;
    this.closed = false;
    this.reconnectTimer = null;
    this.pollTimer = null;
    this.lastOptions = { mode: "live", targetFps: 10, inspectAgentId: 0, includeNeural: true, viewerPaused: false };
  }

  connect() {
    this.closed = false;
    this._openWs();
  }

  _openWs() {
    if (this.closed) return;
    if (typeof WebSocket === "undefined") {
      this._startFallbackPolling();
      return;
    }
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${location.host}/ws/experiments/${encodeURIComponent(this.experimentId)}`;
    try {
      const ws = new WebSocket(url);
      this.ws = ws;
      ws.addEventListener("open", () => {
        this._stopFallbackPolling();
        this.send({ type: "set_mode", mode: this.lastOptions.mode });
        this.send({
          type: "set_options",
          targetFps: this.lastOptions.targetFps,
          inspectAgentId: this.lastOptions.inspectAgentId,
          includeNeural: this.lastOptions.includeNeural,
          viewerPaused: this.lastOptions.viewerPaused,
        });
        this.handlers.onConnectionChange?.("connected");
      });
      ws.addEventListener("message", (ev) => {
        try {
          const msg = JSON.parse(ev.data);
          this.handlers.onMessage?.(msg);
        } catch {
          // ignore malformed frame
        }
      });
      ws.addEventListener("close", () => {
        if (this.closed) return;
        this.handlers.onConnectionChange?.("reconnecting");
        this._startFallbackPolling();
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = setTimeout(() => this._openWs(), 1800);
      });
      ws.addEventListener("error", () => {
        ws.close();
      });
    } catch {
      this._startFallbackPolling();
    }
  }

  _startFallbackPolling() {
    if (this.pollTimer || this.closed) return;
    this.pollTimer = setInterval(async () => {
      if (this.closed) return;
      try {
        const detail = await api.getExperiment(this.experimentId);
        const exp = detail.experiment;
        if (exp) {
          this.handlers.onMessage?.({
            type: "training_status",
            state: exp.status,
            generation: exp.generationsCompleted ?? 0,
            generationsPlanned: exp.generationsPlanned ?? exp.config?.generations ?? 0,
            bestWavesEver: exp.bestWaves ?? 0,
            victoriesEver: exp.victories ?? 0,
            mode: this.lastOptions.mode,
            viewerPaused: this.lastOptions.viewerPaused,
          });
        }
      } catch {
        // silent retry
      }
    }, 2000);
  }

  _stopFallbackPolling() {
    if (this.pollTimer) {
      clearInterval(this.pollTimer);
      this.pollTimer = null;
    }
  }

  setMode(mode) {
    this.lastOptions.mode = mode;
    this.send({ type: "set_mode", mode });
  }

  setOptions(partial) {
    Object.assign(this.lastOptions, partial);
    this.send({
      type: "set_options",
      targetFps: this.lastOptions.targetFps,
      inspectAgentId: this.lastOptions.inspectAgentId,
      includeNeural: this.lastOptions.includeNeural,
      viewerPaused: this.lastOptions.viewerPaused,
    });
  }

  send(payload) {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }

  close() {
    this.closed = true;
    clearTimeout(this.reconnectTimer);
    this._stopFallbackPolling();
    if (this.ws) {
      try {
        this.ws.close();
      } catch {
        // ignore
      }
      this.ws = null;
    }
  }
}
