const MAX_BYTES = 16 * 1024 * 1024;
const STAT_KEYS = ["hp", "energy", "hunger", "food"];
const EPISODE_STATUS = ["finished", "partial", "failed", "invalid"];

function require(condition, path) {
  if (!condition) throw new Error("Dato incompatible en " + path + ".");
}

const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
const identifier = value => typeof value === "string" && value.length > 0;
const referenceId = value => identifier(value) || Number.isSafeInteger(value);
const count = value => Number.isSafeInteger(value) && value >= 0;
const optionalCount = value => value === null || count(value);
const bounded = (value, min, max) => Number.isFinite(value) && value >= min && value <= max;

function envelope(data) {
  require(record(data) && data.schemaVersion === 1, "schemaVersion (se espera 1)");
}

export function dataPath(path) {
  require(typeof path === "string" && /^\/data\/(?:[A-Za-z0-9_.-]+\/)*[A-Za-z0-9_.-]+\.json$/.test(path)
    && !path.split("/").some(part => part === "." || part === ".."), "ruta local /data/*.json");
  return path;
}

export async function fetchJson(path, signal) {
  const response = await fetch(dataPath(path), { signal, cache: "no-store", mode: "same-origin", redirect: "error" });
  if (!response.ok) throw new Error("El servidor respondió HTTP " + response.status + " en " + path + ".");
  if (Number(response.headers.get("content-length")) > MAX_BYTES) throw new Error("El archivo excede 16 MiB.");
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const reader = response.body.getReader();
  const parts = [];
  let size = 0;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) {
        await reader.cancel();
        throw new Error("El archivo excede 16 MiB.");
      }
      parts.push(decoder.decode(value, { stream: true }));
    }
    parts.push(decoder.decode());
  } finally {
    reader.releaseLock();
  }
  try {
    return JSON.parse(parts.join(""));
  } catch {
    throw new Error("Respuesta JSON inválida en " + path + ".");
  }
}

function unique(items, key, path) {
  require(new Set(items.map(item => item[key])).size === items.length, path);
}

export function validateIndex(data) {
  envelope(data);
  require(Array.isArray(data.runs), "runs");
  for (const run of data.runs) {
    require(record(run) && identifier(run.runId) && identifier(run.label) && Array.isArray(run.replays), "runs[]");
    if (run.metricsUrl !== null) dataPath(run.metricsUrl);
    for (const replay of run.replays) {
      require(record(replay) && identifier(replay.episodeId) && optionalCount(replay.generation)
        && identifier(replay.split) && identifier(replay.arm) && referenceId(replay.caseId)
        && EPISODE_STATUS.includes(replay.status), "replays[]");
      if (replay.status === "finished" || replay.traceUrl !== null) dataPath(replay.traceUrl);
    }
    unique(run.replays, "episodeId", "episodeId repetido");
  }
  unique(data.runs, "runId", "runId repetido");
  return data;
}

function readCapture(capture) {
  require(record(capture) && ["none", "all_decisions"].includes(capture.neuralMode), "capture.neuralMode");
  if (capture.neuralMode === "none") return;
  require(record(capture.policySpecs), "capture.policySpecs");
  for (let id = 0; id < 4; id++) {
    const specs = capture.policySpecs[id];
    require(record(specs) && specs.outputKind === "logits" && Array.isArray(specs.layers), "policySpecs de P" + (id + 1));
    for (const layer of specs.layers) {
      require(record(layer) && identifier(layer.id) && count(layer.size) && layer.size > 0
        && identifier(layer.activation), "policySpecs.layers");
    }
  }
}

function vector(values, size) {
  return Array.isArray(values) && values.length === size && values.every(Number.isFinite);
}

function checkDecision(trace, frame, agent, previous, path) {
  if (frame.tick === 0 || !previous?.alive) {
    require(agent.action === null && agent.decision === null, path);
    return;
  }
  const decision = agent.decision;
  require(count(agent.action) && agent.action < trace.actionNames.length && record(decision)
    && decision.observedTick === frame.tick - 1
    && ["applied", "no_effect", "unrecorded"].includes(decision.resolution)
    && (decision.reason === null || identifier(decision.reason)), path);
  const neural = decision.neural;
  if (trace.capture.neuralMode === "none") {
    require(neural === null, path + ".neural");
    return;
  }
  const { layers } = trace.capture.policySpecs[agent.id];
  require(record(neural) && vector(neural.input, trace.obsNames.length)
    && vector(neural.output, trace.actionNames.length) && Array.isArray(neural.layers)
    && neural.layers.length === layers.length
    && layers.every((layer, index) => vector(neural.layers[index], layer.size)), path + ".neural");
}

function coordinates(entity, trace) {
  return count(entity.x) && entity.x < trace.width && count(entity.y) && entity.y < trace.height;
}

function eventReference(ref) {
  return ref === null || (record(ref) && ["agent", "enemy", "resource"].includes(ref.type) && count(ref.id)
    && (ref.type !== "agent" || ref.id < 4));
}

export function validateTrace(trace, run, replay) {
  envelope(trace);
  require(trace.runId === run.runId && trace.episodeId === replay.episodeId && trace.generation === replay.generation,
    "identidad de la traza");
  require(typeof trace.seed === "string" && /^\d+$/.test(trace.seed)
    && count(trace.width) && trace.width > 0 && trace.width <= 128
    && count(trace.height) && trace.height > 0 && trace.height <= 128, "seed o dimensiones");
  for (const key of ["actionNames", "obsNames"]) {
    require(Array.isArray(trace[key]) && trace[key].length > 0 && trace[key].every(identifier), key);
  }
  const provenance = trace.provenance;
  require(record(provenance) && provenance.caseId === replay.caseId && provenance.split === replay.split
    && provenance.arm === replay.arm && referenceId(provenance.scenarioId) && referenceId(provenance.worldRevision)
    && referenceId(provenance.manifestId) && referenceId(provenance.configId)
    && (provenance.replicateId === null || referenceId(provenance.replicateId))
    && (provenance.modelId === null || referenceId(provenance.modelId))
    && typeof provenance.cooperation === "boolean", "provenance");
  readCapture(trace.capture);
  for (const key of STAT_KEYS) {
    const spec = trace.statDefinitions?.[key];
    if (spec !== undefined) require(record(spec) && Number.isFinite(spec.min) && Number.isFinite(spec.max)
      && spec.max > spec.min && typeof spec.unit === "string" && typeof spec.higherIsBetter === "boolean",
      "statDefinitions." + key);
  }
  require(Array.isArray(trace.frames) && trace.frames.length > 0 && trace.frames.length <= 301, "frames");
  trace.frames.forEach((frame, tick) => {
    const path = "frames[" + tick + "]";
    require(record(frame) && frame.tick === tick && count(frame.wave) && frame.wave >= 1 && frame.wave <= 10
      && ["preparation", "attack"].includes(frame.phase) && count(frame.wavesCompleted) && frame.wavesCompleted <= 10
      && typeof frame.done === "boolean" && (!frame.done || tick === trace.frames.length - 1), path);
    require(Array.isArray(frame.agents) && frame.agents.length === 4, path + ".agents");
    frame.agents.forEach((agent, id) => {
      require(record(agent) && agent.id === id && typeof agent.alive === "boolean"
        && STAT_KEYS.every(key => Number.isFinite(agent[key])) && agent.alive === (agent.hp > 0)
        && (coordinates(agent, trace) || (!agent.alive && agent.x === null && agent.y === null)), path + ".agents");
      checkDecision(trace, frame, agent, trace.frames[tick - 1]?.agents[id], path + ".decision de P" + (id + 1));
    });
    for (const key of ["enemies", "resources"]) {
      require(Array.isArray(frame[key]) && frame[key].every(entity => record(entity) && count(entity.id)
        && identifier(entity.kind) && coordinates(entity, trace)), path + "." + key);
      unique(frame[key], "id", path + "." + key + ".id repetido");
    }
    require(Array.isArray(frame.events) && (tick > 0 || frame.events.length === 0)
      && frame.events.every(event => record(event) && identifier(event.type)
        && eventReference(event.actor) && eventReference(event.target) && record(event.payload)), path + ".events");
  });
  const result = trace.result;
  const last = trace.frames.at(-1);
  require(record(result) && result.status === replay.status && optionalCount(result.terminalTick)
    && (result.terminationReason === null || identifier(result.terminationReason)), "result");
  if (result.status === "finished") {
    require(last.done && last.tick === result.terminalTick && typeof result.victory === "boolean"
      && last.wavesCompleted === result.wavesCompleted
      && last.agents.filter(agent => agent.alive).length === result.survivors, "resultado terminal");
  } else {
    require(result.wavesCompleted === null && result.survivors === null && result.victory === null, "resultado sin cierre válido");
  }
  return trace;
}

export function validateMetrics(data, run) {
  envelope(data);
  require(data.runId === run.runId && Array.isArray(data.series), "identidad de las métricas");
  for (const series of data.series) {
    require(record(series) && identifier(series.seriesId) && identifier(series.comparisonGroupId)
      && identifier(series.arm) && identifier(series.split) && referenceId(series.manifestId)
      && (series.replicateId === null || referenceId(series.replicateId))
      && identifier(series.aggregation) && Array.isArray(series.points), "series[]");
    for (const point of series.points) {
      require(record(point) && count(point.generation) && ["complete", "partial"].includes(point.status)
        && count(point.plannedEpisodes) && count(point.validEpisodes) && count(point.invalidEpisodes)
        && point.validEpisodes + point.invalidEpisodes <= point.plannedEpisodes
        && optionalCount(point.wins) && (point.wins === null || point.wins <= point.validEpisodes), "denominadores de series.points[]");
      require((point.meanWavesCompleted === null || bounded(point.meanWavesCompleted, 0, 10))
        && (point.meanSurvivors === null || bounded(point.meanSurvivors, 0, 4))
        && (point.cpuSecondsCumulative === null || bounded(point.cpuSecondsCumulative, 0, Number.MAX_VALUE))
        && (point.winRateBounds === null || (record(point.winRateBounds)
          && bounded(point.winRateBounds.lower, 0, 1) && bounded(point.winRateBounds.upper, point.winRateBounds.lower, 1))),
        "series.points[]");
      require(point.exampleEpisodeIds === undefined || (Array.isArray(point.exampleEpisodeIds)
        && point.exampleEpisodeIds.every(identifier)), "exampleEpisodeIds");
    }
    unique(series.points, "generation", "generación duplicada en una serie");
  }
  unique(data.series, "seriesId", "seriesId repetido");
  return data;
}

export function metricValue(point, metric) {
  if (metric === "winRate") return point.validEpisodes && point.wins !== null ? point.wins / point.validEpisodes : null;
  return point[metric];
}

export function chartSegments(points, metric) {
  const segments = [];
  let segment = [];
  let previousGeneration = null;
  for (const point of points) {
    const value = metricValue(point, metric);
    if (value === null || point.generation !== previousGeneration + 1) {
      if (segment.length) segments.push(segment);
      segment = [];
    }
    if (value !== null) segment.push({ generation: point.generation, value, partial: point.status === "partial", bounds: point.winRateBounds });
    previousGeneration = point.generation;
  }
  if (segment.length) segments.push(segment);
  return segments;
}
