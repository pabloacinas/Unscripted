import assert from "node:assert/strict";
import test from "node:test";
import { computeControlFlags, describeFrameSource, MODE_META } from "../js/constants.mjs";

test("all 4 observation modes are defined", () => {
  assert.deepEqual(Object.keys(MODE_META).sort(), ["auto", "best_team", "fast", "live"]);
});

test("describeFrameSource strictly separates EN DIRECTO from REPETICIÓN", () => {
  const live = describeFrameSource({ source: "live", teamLabel: "Equipo 4 · Gen 3" }, "live");
  assert.equal(live.isLive, true);
  assert.equal(live.badgeClass, "badge-live");
  assert.equal(live.badgeText, "EN DIRECTO");

  const replay = describeFrameSource(
    { source: "replay", replayKind: "best_team", replayReason: "Campeón Gen 12" },
    "best_team"
  );
  assert.equal(replay.isLive, false);
  assert.equal(replay.badgeClass, "badge-replay");
  assert.match(replay.badgeText, /REPETICIÓN/);
  assert.equal(replay.reason, "Campeón Gen 12");

  // Even if activeMode is "live", a replay packet MUST NEVER be labeled as live
  const replayInLiveMode = describeFrameSource({ source: "replay", replayKind: "milestone_record" }, "live");
  assert.equal(replayInLiveMode.isLive, false);
  assert.match(replayInLiveMode.badgeText, /REPETICIÓN/);

  const pilot = describeFrameSource({ source: "replay", isPilot001: true, replayKind: "pilot001" }, "best_team");
  assert.equal(pilot.isLive, false);
  assert.equal(pilot.badgeClass, "badge-pilot");
  assert.match(pilot.badgeText, /PILOTO 001/);

  const fast = describeFrameSource({ source: "live" }, "fast");
  assert.equal(fast.isLive, false);
  assert.equal(fast.badgeClass, "badge-fast");
});

test("computeControlFlags keeps viewer pause decoupled from training pause", () => {
  const runningViewerPaused = computeControlFlags("running", true, false);
  assert.equal(runningViewerPaused.canPauseTraining, true);
  assert.equal(runningViewerPaused.canResumeTraining, false);
  assert.equal(runningViewerPaused.viewerPaused, true);
  assert.equal(runningViewerPaused.trainingActiveInBackground, true);

  const pausedTrainingViewerActive = computeControlFlags("paused", false, false);
  assert.equal(pausedTrainingViewerActive.canPauseTraining, false);
  assert.equal(pausedTrainingViewerActive.canResumeTraining, true);
  assert.equal(pausedTrainingViewerActive.trainingActiveInBackground, false);

  const readOnlyFlags = computeControlFlags("readonly", false, true);
  assert.equal(readOnlyFlags.canStart, false);
  assert.equal(readOnlyFlags.canPauseTraining, false);
  assert.equal(readOnlyFlags.canStopSave, false);
  assert.equal(readOnlyFlags.canReset, false);
});
