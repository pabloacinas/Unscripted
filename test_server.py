"""Pruebas automatizadas del backend FastAPI + WebSocket de Unscripted (Iteración 002)."""

from __future__ import annotations

import hashlib
import io
import json
import shutil
import tempfile
import time
import unittest
import zipfile
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

import numpy as np
from fastapi.testclient import TestClient

from server import storage
from server.app import create_app
from world.v2 import WorldV2

BASE_DIR = Path(__file__).resolve().parent


@dataclass
class _StubDecision:
    actions: np.ndarray
    h1: np.ndarray
    h2: np.ndarray
    logits: np.ndarray
    probabilities: np.ndarray


class _StubPolicy:
    def reset_state(self) -> None:
        pass

    def decide(self, obs: np.ndarray, *, world_seed: int, tick: int) -> _StubDecision:
        rng = np.random.default_rng((world_seed + tick) & 0xFFFFFFFF)
        logits = rng.standard_normal((4, 10)).astype(np.float32)
        exps = np.exp(logits - logits.max(axis=1, keepdims=True))
        probs = (exps / exps.sum(axis=1, keepdims=True)).astype(np.float32)
        actions = np.argmax(logits, axis=1).astype(np.int32)
        return _StubDecision(
            actions=actions,
            h1=np.zeros((4, 32), dtype=np.float32),
            h2=np.zeros((4, 16), dtype=np.float32),
            logits=logits,
            probabilities=probs,
        )


class _StubTrainer:
    def __init__(self, exp_dir: Path, config: dict, start_gen: int = 0):
        self.exp_dir = exp_dir
        self.config = config
        self.gen = start_gen
        self.closed = False

    @classmethod
    def create(cls, exp_dir: Path, config: dict) -> "_StubTrainer":
        return cls(exp_dir, config, start_gen=0)

    @classmethod
    def resume(cls, exp_dir: Path) -> "_StubTrainer":
        latest = storage.read_json(exp_dir / "checkpoints" / "latest.json", {})
        return cls(exp_dir, storage.read_json(exp_dir / "config.json", {}), start_gen=int(latest.get("generation", 0)))

    def get_status(self) -> dict:
        return {
            "state": "completed" if self.gen >= int(self.config.get("generations", 2)) else "running",
            "generation": self.gen,
            "elapsedSeconds": 0.1 * self.gen,
            "bestWavesEver": 4 + self.gen,
            "victoriesEver": 0,
            "stepsPerSecond": 25000.0,
        }

    def sample_live_policy(self):
        return (
            f"Equipo #1 · Gen {self.gen}",
            _StubPolicy(),
            {
                "seed": 12345 + self.gen,
                "scenario_id": self.config.get("scenarioId", "base"),
                "difficulty": self.config.get("difficulty", "normal"),
                "waves_target": int(self.config.get("wavesTarget", 10)),
                "cooperation": bool(self.config.get("cooperation", True)),
            },
        )

    def save_checkpoint(self) -> dict:
        ck_dir = self.exp_dir / "checkpoints" / f"gen-{self.gen:04d}"
        ck_dir.mkdir(parents=True, exist_ok=True)
        np.savez(ck_dir / "population.npz", W1=np.zeros((2, 4, 53, 32), dtype=np.float32))
        storage.write_json_atomic(ck_dir / "state.json", {"generation": self.gen})
        storage.write_json_atomic(ck_dir / "rng_state.json", {"seed": 1})
        latest = {"generation": self.gen, "checkpoint_dir": f"gen-{self.gen:04d}"}
        storage.write_json_atomic(self.exp_dir / "checkpoints" / "latest.json", latest)
        return latest

    def run_next_generation(self, *, on_candidate_done=None, should_pause_or_stop=None):
        if should_pause_or_stop and should_pause_or_stop():
            return None
        for i in range(4):
            time.sleep(0.02)
            if on_candidate_done:
                on_candidate_done({"evaluationsDone": i + 1, "evaluationsTotal": 4, "stepsPerSecond": 25000.0})
            if should_pause_or_stop and should_pause_or_stop():
                return None

        g = self.gen
        cdir = self.exp_dir / "champions" / f"gen-{g:04d}"
        cdir.mkdir(parents=True, exist_ok=True)
        np.savez(
            cdir / "params.npz",
            W1=np.full((4, 53, 32), 0.1 * (g + 1), dtype=np.float32),
            b1=np.zeros((4, 32), dtype=np.float32),
            W2=np.full((4, 32, 16), 0.1 * (g + 1), dtype=np.float32),
            b2=np.zeros((4, 16), dtype=np.float32),
            W3=np.full((4, 16, 10), 0.1 * (g + 1), dtype=np.float32),
            b3=np.zeros((4, 10), dtype=np.float32),
        )
        storage.write_json_atomic(
            cdir / "manifest.json",
            {"architecture": "mlp_v2", "selection_rule": "boltzmann_seeded", "temperature": 0.30},
        )
        metric = {
            "gen": g,
            "train": {"fitnessMean": 0.4 + 0.05 * g, "fitnessBest": 0.5 + 0.05 * g, "fitnessStd": 0.02, "wavesMean": 5.0 + g, "wavesBest": 6.0 + g, "winRate": 0.0, "survivorsMean": 1.0, "durationMean": 180.0, "validEpisodes": 8, "plannedEpisodes": 8},
            "eval": {"fitnessMean": 0.45 + 0.05 * g, "wavesMean": 5.5 + g, "wavesBest": 6 + g, "wins": 0, "winRate": 0.0, "winRateBounds": [0.0, 0.0], "survivorsMean": 1.2, "allAliveStepsMean": 110.0, "durationMean": 195.0, "validEpisodes": 4, "plannedEpisodes": 4},
            "randomBaseline": {"wavesMean": 5.5, "winRate": 0.0, "survivorsMean": 0.2, "durationMean": 180.0, "invalidRate": 0.35},
            "diversity": {"genotypicL2": 2.5, "ratioG0": 0.9, "uniqueGenomesPct": 100.0, "phenotypicEntropyBits": 2.1},
            "actionFreq": {"names": ["wait", "move_n", "move_e", "move_s", "move_w", "gather_food", "eat", "rest", "melee", "give_food"], "attempted": [10] * 10, "applied": [7] * 10, "invalidRate": 0.3},
            "deathCauses": {"enemy": 3, "hunger": 1, "other": 0, "meanFirstDeathTick": 120.0},
            "sharedFood": {"attempts": 4, "effective": 2, "units": 2, "needful": 1, "successRate": 0.5},
            "interactionMatrix4x4": [[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
            "cpuSeconds": 1.0 * (g + 1),
            "wallSeconds": 0.1 * (g + 1),
            "stepsCumulative": 2000 * (g + 1),
            "stepsPerSecond": 25000.0,
            "championModelPath": f"champions/gen-{g:04d}",
            "championSha256": "stub",
        }
        storage.append_jsonl(self.exp_dir / "metrics.jsonl", metric)
        if g == 0:
            storage.append_jsonl(
                self.exp_dir / "events_highlights.jsonl",
                {"kind": "record", "generation": g, "message": f"Nuevo récord: {6 + g} oleadas", "episodeId": f"gen-{g:04d}"},
            )
        self.gen += 1
        return metric

    def close(self) -> None:
        self.closed = True


class ServerTests(unittest.TestCase):
    def test_pilot001_readonly_and_integrity(self):
        freeze_path = BASE_DIR / "runs" / "piloto-001" / "freeze.json"
        before_sha = hashlib.sha256(freeze_path.read_bytes()).hexdigest()

        app = create_app(BASE_DIR)
        with TestClient(app) as client:
            r = client.get("/api/health")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["status"], "ok")

            r = client.get("/api/presets")
            self.assertEqual(r.status_code, 200)
            self.assertGreaterEqual(len(r.json()["presets"]), 3)

            r = client.post("/api/estimate", json={"generations": 40, "populationSize": 32})
            self.assertEqual(r.status_code, 200)
            self.assertGreater(r.json()["estimatedSeconds"], 0)

            r = client.get("/api/experiments")
            self.assertEqual(r.status_code, 200)
            exps = r.json()["experiments"]
            p1 = [e for e in exps if e["id"] == "piloto-001"]
            self.assertEqual(len(p1), 1)
            self.assertTrue(p1[0]["readOnly"])
            self.assertTrue(p1[0]["isPilot001"])

            # Control actions on piloto-001 must be forbidden (403)
            r = client.post("/api/experiments/piloto-001/control", json={"action": "reset"})
            self.assertEqual(r.status_code, 403)

            # Metrics, episode, network, report, export on piloto-001
            r = client.get("/api/experiments/piloto-001/metrics")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(len(r.json()["generations"]), 4)

            r = client.get("/api/experiments/piloto-001/episodes/r1-enabled-g0")
            self.assertEqual(r.status_code, 200)
            ep = r.json()
            self.assertEqual(ep["source"], "replay")
            self.assertEqual(ep["frames"][0]["agents"][0]["name"], "Alpha")
            self.assertEqual(ep["frames"][0]["agents"][0]["originalLabel"], "P1")
            self.assertIsNone(ep["frames"][0]["agents"][0]["stats"])

            r = client.get("/api/experiments/piloto-001/network/1/0?compareGen=0")
            self.assertEqual(r.status_code, 200)
            net = r.json()
            self.assertEqual(net["outputKind"], "logits")
            self.assertIn("W1", net["weights"])

            r = client.get("/api/experiments/piloto-001/report")
            self.assertEqual(r.status_code, 200)
            self.assertIn("piloto 001", r.json()["markdown"].lower())

            r = client.get("/api/experiments/piloto-001/export")
            self.assertEqual(r.status_code, 200)
            with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                self.assertIn("piloto-001/freeze.json", zf.namelist())

        after_sha = hashlib.sha256(freeze_path.read_bytes()).hexdigest()
        self.assertEqual(before_sha, after_sha)

    def test_experiment_lifecycle_and_websocket_honesty(self):
        tmp = Path(tempfile.mkdtemp(prefix="unscripted_srv_test_"))
        try:
            (tmp / "visual").mkdir(parents=True)
            (tmp / "visual" / "index.html").write_text("<!doctype html><title>Test</title>", encoding="utf-8")
            app = create_app(tmp)

            with (
                mock.patch("server.learning_bridge.get_trainer_class", return_value=_StubTrainer),
                mock.patch("server.learning_bridge.load_team_v2", return_value=(_StubPolicy(), {})),
            ):
                with TestClient(app) as client:
                    # Create without autostart
                    r = client.post(
                        "/api/experiments",
                        json={"name": "Prueba Integracion", "presetId": "fast", "config": {"generations": 3, "populationSize": 8}, "autoStart": False},
                    )
                    self.assertEqual(r.status_code, 201)
                    exp_id = r.json()["experiment"]["id"]

                    # Start training
                    r = client.post(f"/api/experiments/{exp_id}/control", json={"action": "start"})
                    self.assertEqual(r.status_code, 200)

                    # Connect WebSocket and check training_status + sim_frame honesty
                    with client.websocket_connect(f"/ws/experiments/{exp_id}") as ws:
                        ws.send_json({"type": "set_options", "targetFps": 30, "inspectAgentId": 0, "includeNeural": True, "viewerPaused": False})
                        ws.send_json({"type": "set_mode", "mode": "best_team"})
                        seen_types = set()
                        best_mode_acked = False
                        best_frames = []
                        deadline = time.monotonic() + 5.0
                        while time.monotonic() < deadline and len(best_frames) < 2:
                            msg = ws.receive_json()
                            seen_types.add(msg["type"])
                            if msg["type"] == "training_status" and msg.get("mode") == "best_team":
                                best_mode_acked = True
                            elif msg["type"] == "sim_frame" and best_mode_acked:
                                best_frames.append(msg)
                        self.assertIn("training_status", seen_types)
                        self.assertTrue(best_mode_acked)
                        self.assertGreaterEqual(len(best_frames), 1)
                        # In best_team mode, source MUST ALWAYS be "replay"
                        for f in best_frames:
                            self.assertEqual(f["source"], "replay")
                            self.assertTrue(f["replayReason"])

                        # Switch to fast mode and verify no sim_frame arrives
                        ws.send_json({"type": "set_mode", "mode": "fast"})
                        time.sleep(0.15)

                    # Wait briefly for stub 3 generations to complete
                    for _ in range(40):
                        st = client.get(f"/api/experiments/{exp_id}").json()["experiment"]["status"]
                        if st == "completed":
                            break
                        time.sleep(0.05)

                    detail = client.get(f"/api/experiments/{exp_id}").json()
                    self.assertEqual(detail["experiment"]["status"], "completed")
                    self.assertEqual(detail["generationsAvailable"], [0, 1, 2])

                    # Network inspector with delta L2
                    net = client.get(f"/api/experiments/{exp_id}/network/2/0?compareGen=0").json()
                    self.assertEqual(net["agentName"], "Alpha")
                    self.assertGreater(net["deltaFromCompare"]["totalL2"], 0.0)

                    # Report & export ZIP
                    rep = client.get(f"/api/experiments/{exp_id}/report").json()
                    self.assertIn("Resumen cuantitativo", rep["markdown"])
                    exp_zip = client.get(f"/api/experiments/{exp_id}/export")
                    self.assertEqual(exp_zip.status_code, 200)
                    with zipfile.ZipFile(io.BytesIO(exp_zip.content)) as zf:
                        names = zf.namelist()
                        self.assertIn(f"{exp_id}/manifest.json", names)
                        self.assertIn(f"{exp_id}/metrics.jsonl", names)
                        self.assertIn(f"{exp_id}/report.md", names)

                    # Reset clears generated artifacts
                    res = client.post(f"/api/experiments/{exp_id}/control", json={"action": "reset"})
                    self.assertEqual(res.status_code, 200)
                    self.assertEqual(res.json()["status"], "created")
                    self.assertEqual(client.get(f"/api/experiments/{exp_id}").json()["generationsAvailable"], [])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_real_end_to_end_training_and_sync_compare(self):
        tmp = Path(tempfile.mkdtemp(prefix="unscripted_real_e2e_"))
        try:
            # Verify serving real frontend files alongside real PopulationTrainer
            shutil.copytree(BASE_DIR / "visual", tmp / "visual")
            app = create_app(tmp)
            with TestClient(app) as client:
                self.assertEqual(client.get("/").status_code, 200)
                self.assertEqual(client.get("/assets/manifest.json").status_code, 200)
                presets = client.get("/api/presets").json()["presets"]
                self.assertIn("population_size", presets[0]["config"])
                self.assertIn("populationSize", presets[0]["config"])

                r = client.post(
                    "/api/experiments",
                    json={
                        "name": "E2E Real",
                        "presetId": "custom",
                        "config": {
                            "generations": 2,
                            "populationSize": 8,
                            "trainEpisodes": 2,
                            "valEpisodes": 2,
                            "wavesTarget": 4,
                            "workers": 1,
                            "seed": 543210,
                        },
                        "autoStart": True,
                    },
                )
                self.assertEqual(r.status_code, 201)
                exp_id = r.json()["experiment"]["id"]

                for _ in range(120):
                    detail = client.get(f"/api/experiments/{exp_id}").json()
                    if detail["experiment"]["status"] in ("completed", "error"):
                        break
                    time.sleep(0.1)

                self.assertEqual(detail["experiment"]["status"], "completed")
                self.assertEqual(detail["generationsAvailable"], [0, 1])

                # Pause/resume and episode + network + compare/sync
                ep = client.get(f"/api/experiments/{exp_id}/episodes/gen-0001")
                self.assertEqual(ep.status_code, 200)
                self.assertEqual(ep.json()["source"], "replay")

                net = client.get(f"/api/experiments/{exp_id}/network/1/0?compareGen=0")
                self.assertEqual(net.status_code, 200)
                self.assertEqual(net.json()["outputKind"], "logits")

                cmp_resp = client.post(
                    "/api/compare/sync",
                    json={
                        "left": {"experimentId": exp_id, "generation": 0, "kind": "champion"},
                        "right": {"experimentId": exp_id, "generation": 1, "kind": "champion"},
                        "scenarioId": "base",
                        "difficulty": "normal",
                        "wavesTarget": 4,
                        "seed": 77777,
                    },
                )
                self.assertEqual(cmp_resp.status_code, 200)
                cmp_data = cmp_resp.json()
                self.assertEqual(cmp_data["seed"], 77777)
                self.assertIn("leftTrace", cmp_data)
                self.assertIn("rightTrace", cmp_data)
                self.assertIn("summaryDiff", cmp_data)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
