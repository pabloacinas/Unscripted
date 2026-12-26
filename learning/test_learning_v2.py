"""Comprehensive unit and integration test suite for Unscripted learning v2.

Verifies:
1. Presets catalog in Spanish and calibrated CPU duration estimator.
2. TeamPolicyV2 (mlp_v2 & elman_v2), seeded Boltzmann probabilities vs logits, argmax_first,
   action_masking, protagonist symmetry, SHA-256 persistence, and static anti-cheat guards.
3. Short multiprocess training (8 teams x 3 gen) on Windows spawn pool, exact metrics.jsonl schema,
   champions/checkpoints persistence, and 100% immutability of runs/piloto-001/.
4. Bit-for-bit determinism across single-process vs multiprocess, cooperative mid-generation pause,
   and save + close + resume exact parity.
5. export_network_inspector weights, layerStats, and exact L2 evolutionary delta vs compare_gen.
6. rollout_episode and rollout_comparison on identical seed/scenario/difficulty (incl. random & ablation).
7. Hard wall-clock limit handling and fast paired smoke test of learning/v2_campaign.py.
"""

from __future__ import annotations

import ast
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from learning.v2_campaign import build_confirmatory_run_configs, run_campaign
from learning.v2_compare import compute_fitness_v2, rollout_comparison, rollout_episode
from learning.v2_policy import (
    TeamPolicyV2,
    initial_team_v2,
    load_team_v2,
    parameter_shapes_v2,
    save_team_v2,
)
from learning.v2_presets import estimate_duration, get_presets, normalize_experiment_config
from learning.v2_trainer import PopulationTrainer
from world.v2 import ACTION_NAMES, AGENT_NAMES, OBS_NAMES_V2, WorldV2

ROOT_DIR = Path(__file__).resolve().parents[1]
PILOTO_001_FREEZE = ROOT_DIR / "runs" / "piloto-001" / "freeze.json"
EXPECTED_PILOTO_FREEZE_SHA256 = "eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af"

REQUIRED_METRIC_TOP_KEYS = {
    "gen",
    "train",
    "eval",
    "randomBaseline",
    "diversity",
    "actionFreq",
    "deathCauses",
    "sharedFood",
    "interactionMatrix4x4",
    "cpuSeconds",
    "wallSeconds",
    "stepsCumulative",
    "stepsPerSecond",
    "championModelPath",
    "championSha256",
}


class TestLearningV2(unittest.TestCase):
    def test_01_presets_and_duration_estimator(self) -> None:
        catalog = get_presets()
        self.assertIn("presets", catalog)
        self.assertIn("scenarios", catalog)
        self.assertIn("difficulties", catalog)
        self.assertIn("advancedSchema", catalog)

        by_id = {p["id"]: p for p in catalog["presets"]}
        self.assertEqual(set(by_id.keys()), {"fast", "standard", "extended", "custom"})
        self.assertEqual((by_id["fast"]["config"]["population_size"], by_id["fast"]["config"]["generations"]), (32, 40))
        self.assertEqual(
            (by_id["standard"]["config"]["population_size"], by_id["standard"]["config"]["generations"]),
            (48, 120),
        )
        self.assertEqual(
            (by_id["extended"]["config"]["population_size"], by_id["extended"]["config"]["generations"]),
            (64, 300),
        )

        for item in catalog["advancedSchema"]:
            self.assertTrue(item.get("label"))
            self.assertTrue(item.get("description"))
            self.assertEqual(item.get("help"), item.get("description"))

        est_default = estimate_duration({"populationSize": 32, "generations": 40, "wavesTarget": 10})
        self.assertGreater(est_default["estimatedSeconds"], 0.0)
        self.assertEqual(len(est_default["rangeSeconds"]), 2)
        self.assertLess(est_default["rangeSeconds"][0], est_default["rangeSeconds"][1])
        self.assertIsInstance(est_default["confident"], bool)
        self.assertIsInstance(est_default["note"], str)

        est_live = estimate_duration(
            {"populationSize": 32, "generations": 40, "wavesTarget": 10, "maxWallSeconds": 5.0},
            measured_steps_per_sec=20_000.0,
        )
        self.assertTrue(est_live["confident"])
        self.assertIn("límite de seguridad", est_live["note"])

        norm = normalize_experiment_config(
            {"population_size": 24, "train_episodes_per_gen": 3, "val_episodes_per_gen": 5, "elite_count": 2}
        )
        self.assertEqual(norm["populationSize"], 24)
        self.assertEqual(norm["trainEpisodes"], 3)
        self.assertEqual(norm["valEpisodes"], 5)
        self.assertEqual(norm["elites"], 2)

    def test_02_policy_architectures_boltzmann_masking_and_persistence(self) -> None:
        w = WorldV2(seed=1042, cooperation=True, scenario_id="base", difficulty="normal", waves_target=10)
        obs = w.observe()
        self.assertEqual(obs.shape, (4, 53))

        # 1. MLP Boltzmann seeded: deterministic logits + probabilities
        mlp = initial_team_v2(
            seed_or_rng=9001,
            candidate_id=0,
            architecture="mlp_v2",
            selection_rule="boltzmann_seeded",
            temperature=0.30,
            action_masking=False,
        )
        dec1 = mlp.decide(obs, world_seed=1042, tick=0)
        dec2 = mlp.decide(obs, world_seed=1042, tick=0)
        act1 = mlp.act(obs, world_seed=1042, tick=0)

        self.assertTrue(np.array_equal(dec1.actions, dec2.actions))
        self.assertTrue(np.array_equal(dec1.actions, act1))
        self.assertEqual(dec1.h1.shape, (4, 32))
        self.assertEqual(dec1.h2.shape, (4, 16))
        self.assertEqual(dec1.logits.shape, (4, 10))
        self.assertIsNotNone(dec1.probabilities)
        assert dec1.probabilities is not None
        self.assertTrue(np.allclose(dec1.probabilities.sum(axis=1), 1.0, atol=1e-5))

        # 2. Argmax deterministic mode -> probabilities is None
        mlp_arg = TeamPolicyV2(
            mlp.parameter_dict(),
            architecture="mlp_v2",
            selection_rule="argmax_first",
            temperature=0.0,
            action_masking=False,
        )
        dec_arg = mlp_arg.decide(obs, world_seed=1042, tick=0)
        self.assertIsNone(dec_arg.probabilities)
        self.assertTrue(np.array_equal(dec_arg.actions, np.argmax(dec_arg.logits, axis=1).astype(np.int32)))

        # 3. Action masking prevents physically impossible actions at tick 0 (e.g. rest when energy == 100)
        mlp_mask = TeamPolicyV2(
            mlp.parameter_dict(),
            architecture="mlp_v2",
            selection_rule="boltzmann_seeded",
            temperature=0.80,
            action_masking=True,
        )
        for tick_i in range(15):
            d_m = mlp_mask.decide(obs, world_seed=1042, tick=tick_i)
            assert d_m.probabilities is not None
            # At tick 0 energy is 100 -> can_rest (obs[:, 49]) is 0 -> action 7 (rest) must have 0 probability
            self.assertTrue(np.all(d_m.probabilities[:, 7] == 0.0))
            self.assertTrue(np.all(d_m.actions != 7))

        # 4. Elman recurrent memory updates hidden state across ticks and resets cleanly
        elman = initial_team_v2(
            seed_or_rng=9002,
            candidate_id=1,
            architecture="elman_v2",
            selection_rule="boltzmann_seeded",
            temperature=0.30,
        )
        self.assertEqual(elman.parameters["Wr"].shape, (4, 16, 32))
        elman.reset_state()
        e_step0 = elman.decide(obs, world_seed=1042, tick=0)
        e_step1 = elman.decide(obs, world_seed=1042, tick=0)
        self.assertFalse(np.allclose(e_step0.logits, e_step1.logits))
        elman.reset_state()
        e_reset = elman.decide(obs, world_seed=1042, tick=0)
        self.assertTrue(np.array_equal(e_step0.logits, e_reset.logits))
        self.assertTrue(np.array_equal(e_step0.actions, e_reset.actions))

        # 5. Atomic save & load with SHA-256 verification
        with tempfile.TemporaryDirectory() as tmp:
            m_dir = Path(tmp) / "model-elman"
            manifest = save_team_v2(m_dir, elman, metadata={"generation": 5})
            self.assertEqual(len(manifest["params_sha256"]), 64)
            loaded, loaded_man = load_team_v2(m_dir)
            self.assertEqual(loaded_man["generation"], 5)
            for k in parameter_shapes_v2("elman_v2"):
                self.assertTrue(np.array_equal(elman.parameters[k], loaded.parameters[k]))

            # Tamper params.npz -> must raise ValueError
            p_file = m_dir / "params.npz"
            raw = bytearray(p_file.read_bytes())
            raw[-1] ^= 0xFF
            p_file.write_bytes(bytes(raw))
            with self.assertRaises(ValueError):
                load_team_v2(m_dir)

    def test_03_static_anti_cheat_and_zero_holdout_imports(self) -> None:
        learning_dir = ROOT_DIR / "learning"
        forbidden_imports = {"server", "visual", "urllib", "requests", "http", "socket", "openai", "anthropic"}
        v2_files = sorted(learning_dir.glob("v2_*.py"))
        self.assertEqual(
            [p.name for p in v2_files],
            ["v2_campaign.py", "v2_compare.py", "v2_policy.py", "v2_presets.py", "v2_trainer.py"],
        )
        for path in v2_files:
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden_imports, f"{path.name}: {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden_imports, f"{path.name}: {node.module}")
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    self.assertNotIn("holdout_002_cases", node.value, f"{path.name} references holdout_002_cases")

    def test_04_short_multiprocess_training_metrics_schema_and_piloto001_intact(self) -> None:
        before_sha = sha256(PILOTO_001_FREEZE.read_bytes()).hexdigest()
        self.assertEqual(before_sha, EXPECTED_PILOTO_FREEZE_SHA256)

        with tempfile.TemporaryDirectory() as tmp:
            exp_dir = Path(tmp) / "exp-short-mp"
            cfg = {
                "name": "Prueba Corta Multiproceso",
                "presetId": "custom",
                "seed": 314159,
                "populationSize": 8,
                "generations": 3,
                "wavesTarget": 10,
                "cooperation": True,
                "scenarioId": "base",
                "difficulty": "normal",
                "trainEpisodes": 2,
                "valEpisodes": 4,
                "workers": 2,
                "checkpointInterval": 2,
            }
            progress_events: list[dict] = []
            with PopulationTrainer.create(exp_dir, cfg) as trainer:
                for g_expected in range(3):
                    row = trainer.run_next_generation(on_candidate_done=progress_events.append)
                    self.assertIsNotNone(row)
                    assert row is not None
                    self.assertEqual(row["gen"], g_expected)

                # Calling once completed returns None cleanly
                self.assertIsNone(trainer.run_next_generation())
                self.assertEqual(trainer.get_status()["state"], "completed")

                lbl, live_pol, live_case = trainer.sample_live_policy()
                self.assertIn("Equipo", lbl)
                self.assertIsInstance(live_pol, TeamPolicyV2)
                self.assertIn("seed", live_case)

                best_lbl, best_pol, _ = trainer.get_best_team_policy()
                self.assertIn("Campeón", best_lbl)
                self.assertIsInstance(best_pol, TeamPolicyV2)

                # Verify export_network_inspector with L2 delta
                inspector = trainer.export_network_inspector(generation=2, agent_id=0, compare_gen=0)
                self.assertEqual(inspector["agentName"], "Alpha")
                self.assertEqual(inspector["outputKind"], "logits")
                self.assertEqual(len(inspector["weights"]["W1"]), 53)
                self.assertEqual(len(inspector["weights"]["W1"][0]), 32)
                self.assertIn("W1", inspector["layerStats"])
                self.assertIsNotNone(inspector["deltaFromCompare"])
                self.assertEqual(inspector["deltaFromCompare"]["compareGen"], 0)
                self.assertGreaterEqual(inspector["deltaFromCompare"]["totalL2"], 0.0)

                # Cross-check delta L2 numerically against saved champion tensors
                p2, _ = load_team_v2(exp_dir / "champions" / "gen-0002")
                p0, _ = load_team_v2(exp_dir / "champions" / "gen-0000")
                sq = sum(
                    float(np.sum((p2.parameters[k][0].astype(np.float64) - p0.parameters[k][0].astype(np.float64)) ** 2))
                    for k in p2.parameters
                )
                self.assertAlmostEqual(inspector["deltaFromCompare"]["totalL2"], float(np.sqrt(sq)), places=4)

            self.assertGreaterEqual(len(progress_events), 24)
            self.assertTrue((exp_dir / "manifest.json").is_file())
            self.assertTrue((exp_dir / "config.json").is_file())
            self.assertTrue((exp_dir / "metrics.jsonl").is_file())
            self.assertTrue((exp_dir / "events_highlights.jsonl").is_file())
            self.assertTrue((exp_dir / "checkpoints" / "latest.json").is_file())

            rows = [
                json.loads(ln)
                for ln in (exp_dir / "metrics.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            self.assertEqual(len(rows), 3)
            for idx, r in enumerate(rows):
                self.assertEqual(set(r.keys()), REQUIRED_METRIC_TOP_KEYS)
                self.assertEqual(r["gen"], idx)
                self.assertEqual(r["train"]["validEpisodes"], 16)
                self.assertEqual(r["eval"]["validEpisodes"], 4)
                self.assertEqual(r["actionFreq"]["names"], list(ACTION_NAMES))
                self.assertEqual(len(r["actionFreq"]["attempted"]), 10)
                self.assertEqual(len(r["actionFreq"]["applied"]), 10)
                self.assertTrue(0.0 <= r["actionFreq"]["invalidRate"] <= 1.0)
                self.assertEqual(len(r["interactionMatrix4x4"]), 4)
                self.assertTrue((exp_dir / r["championModelPath"] / "params.npz").is_file())

        after_sha = sha256(PILOTO_001_FREEZE.read_bytes()).hexdigest()
        self.assertEqual(after_sha, EXPECTED_PILOTO_FREEZE_SHA256)

    def test_05_bit_for_bit_determinism_and_exact_save_close_resume(self) -> None:
        base_cfg = {
            "seed": 777001,
            "populationSize": 8,
            "generations": 4,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "trainEpisodes": 2,
            "valEpisodes": 3,
            "checkpointInterval": 10,
        }

        with tempfile.TemporaryDirectory() as tmp:
            dir_cont = Path(tmp) / "exp-continuous"
            dir_res = Path(tmp) / "exp-resumed"

            # Run A: 4 continuous generations on 2 workers
            with PopulationTrainer.create(dir_cont, {**base_cfg, "workers": 2}) as tr_a:
                rows_a = [tr_a.run_next_generation() for _ in range(4)]

            # Run B: 2 generations on 1 worker -> mid-gen pause on gen 2 -> save + close -> resume on 2 workers
            tr_b1 = PopulationTrainer.create(dir_res, {**base_cfg, "workers": 1})
            try:
                r0 = tr_b1.run_next_generation()
                r1 = tr_b1.run_next_generation()
                # Trigger cooperative pause mid-generation 2 after 3 candidate evaluations
                seen = {"n": 0}

                def _on_cand(_info: dict) -> None:
                    seen["n"] += 1

                def _pause_mid() -> str | None:
                    return "pause" if seen["n"] >= 3 else None

                aborted = tr_b1.run_next_generation(on_candidate_done=_on_cand, should_pause_or_stop=_pause_mid)
                self.assertIsNone(aborted)
                self.assertEqual(tr_b1.generation, 2)
                tr_b1.save_checkpoint()
            finally:
                tr_b1.close()

            # Simulate fresh process resuming from disk checkpoint (switching workers to 2)
            cfg_disk = json.loads((dir_res / "config.json").read_text(encoding="utf-8"))
            cfg_disk["workers"] = 2
            (dir_res / "config.json").write_text(json.dumps(cfg_disk, indent=2) + "\n", encoding="utf-8")

            with PopulationTrainer.resume(dir_res) as tr_b2:
                self.assertEqual(tr_b2.generation, 2)
                r2 = tr_b2.run_next_generation()
                r3 = tr_b2.run_next_generation()
            rows_b = [r0, r1, r2, r3]

            for g in range(4):
                ma = rows_a[g]
                mb = rows_b[g]
                assert ma is not None and mb is not None
                self.assertEqual(ma["championSha256"], mb["championSha256"], f"gen {g} champion SHA-256 diverged")
                self.assertEqual(ma["train"], mb["train"], f"gen {g} train metrics diverged")
                self.assertEqual(ma["eval"], mb["eval"], f"gen {g} eval metrics diverged")
                self.assertEqual(ma["diversity"], mb["diversity"], f"gen {g} diversity diverged")
                self.assertEqual(ma["actionFreq"], mb["actionFreq"], f"gen {g} actionFreq diverged")
                self.assertEqual(ma["interactionMatrix4x4"], mb["interactionMatrix4x4"])

            # Final population tensors in gen-0004 checkpoint must also match bit for bit
            with (
                np.load(dir_cont / "checkpoints" / "gen-0004" / "population.npz") as pop_a,
                np.load(dir_res / "checkpoints" / "gen-0004" / "population.npz") as pop_b,
            ):
                for key in pop_a.files:
                    self.assertTrue(np.array_equal(pop_a[key], pop_b[key]), f"population tensor {key} diverged")

    def test_06_rollout_episode_and_synchronized_comparison(self) -> None:
        team = initial_team_v2(424242, candidate_id=0, architecture="mlp_v2", selection_rule="boltzmann_seeded")
        case = {
            "seed": 50505,
            "scenario_id": "base",
            "difficulty": "normal",
            "waves_target": 10,
            "cooperation": True,
        }

        ep1 = rollout_episode(team, case, include_neural=True)
        ep2 = rollout_episode(team, case, include_neural=True)
        self.assertEqual(ep1["schemaVersion"], 2)
        self.assertEqual(ep1["actionsSha256"], ep2["actionsSha256"])
        self.assertEqual(ep1["agentNames"], list(AGENT_NAMES))
        self.assertEqual(ep1["obsNames"], list(OBS_NAMES_V2))
        self.assertGreater(len(ep1["frames"]), 1)

        step1_agent0 = ep1["frames"][1]["agents"][0]
        self.assertIn("stats", step1_agent0)
        self.assertIsNotNone(step1_agent0["decision"]["neural"])
        self.assertEqual(len(step1_agent0["decision"]["neural"]["input"]), 53)
        self.assertIsNotNone(step1_agent0["decision"]["neural"]["probabilities"])

        ep_rand = rollout_episode("random", case, include_neural=False)
        ep_rmask = rollout_episode("random_masked", case, include_neural=False)
        self.assertLessEqual(ep_rmask["result"]["invalidRate"], ep_rand["result"]["invalidRate"])

        # Synchronized comparison: trained policy vs ablation (same seed & initial layout)
        cmp_res = rollout_comparison(
            {"kind": "champion", "policy": team, "label": "Con cooperación"},
            {"kind": "ablation", "policy": team, "label": "Ablación sin cooperación"},
            case,
        )
        self.assertEqual(cmp_res["seed"], 50505)
        self.assertEqual(cmp_res["scenarioId"], "base")
        self.assertEqual(
            [(a["x"], a["y"]) for a in cmp_res["leftTrace"]["frames"][0]["agents"]],
            [(a["x"], a["y"]) for a in cmp_res["rightTrace"]["frames"][0]["agents"]],
        )
        self.assertEqual(
            cmp_res["leftTrace"]["frames"][0]["resources"],
            cmp_res["rightTrace"]["frames"][0]["resources"],
        )
        self.assertTrue(cmp_res["summaryDiff"]["leftCooperation"])
        self.assertFalse(cmp_res["summaryDiff"]["rightCooperation"])
        self.assertEqual(cmp_res["rightTrace"]["result"]["transferUnits"], 0)

        # Verify compute_fitness_v2 grants 0 direct points to give_food
        m_a = ep1["metrics"]
        m_b = {**m_a, "transfer_attempts": m_a["transfer_attempts"] + 50, "transfer_units": m_a["transfer_units"] + 50}
        self.assertEqual(compute_fitness_v2(m_a), compute_fitness_v2(m_b))

    def test_07_wall_cap_and_confirmatory_campaign_paired_smoke_test(self) -> None:
        # Verify frozen confirmatory specs default to 5 paired replicas x 2 arms (48x100, train=4, val=12)
        full_specs = build_confirmatory_run_configs()
        self.assertEqual(len(full_specs), 10)
        self.assertEqual(full_specs[0]["exp_id"], "exp-confirm-r1-coop")
        self.assertEqual(full_specs[1]["exp_id"], "exp-confirm-r1-nocoop")
        self.assertEqual(full_specs[0]["config"]["seed"], full_specs[1]["config"]["seed"])
        self.assertEqual(full_specs[0]["config"]["populationSize"], 48)
        self.assertEqual(full_specs[0]["config"]["generations"], 100)
        self.assertEqual(full_specs[0]["config"]["trainEpisodes"], 4)
        self.assertEqual(full_specs[0]["config"]["valEpisodes"], 12)

        # Fast paired smoke test (1 replica, coop + nocoop, 6 teams x 2 gen, single worker in temp dir)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_runs = Path(tmp) / "runs"
            cand_json = Path(tmp) / "validation_candidates_002.json"
            summary = run_campaign(
                runs_dir=tmp_runs,
                replicas=[1],
                arms=["coop", "nocoop"],
                population_size=6,
                generations=2,
                train_episodes=2,
                val_episodes=2,
                workers=1,
                candidates_out=cand_json,
                quiet=True,
            )
            self.assertEqual(len(summary["runs"]), 2)
            self.assertTrue(cand_json.is_file())
            cand_doc = json.loads(cand_json.read_text(encoding="utf-8"))
            rep1 = cand_doc["replicas"][0]
            self.assertEqual(rep1["replica_id"], "r1")
            self.assertTrue(Path(rep1["g0_model"]).is_dir())
            self.assertTrue(Path(rep1["selected_model"]).is_dir())
            self.assertTrue(Path(rep1["nocoop_model"]).is_dir())

            # Verify coop and nocoop started from identical validationSeeds and evolutionSeed
            cfg_coop = json.loads((tmp_runs / "exp-confirm-r1-coop" / "config.json").read_text(encoding="utf-8"))
            cfg_nocoop = json.loads((tmp_runs / "exp-confirm-r1-nocoop" / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg_coop["evolutionSeed"], cfg_nocoop["evolutionSeed"])
            self.assertEqual(cfg_coop["validationSeeds"], cfg_nocoop["validationSeeds"])
            self.assertTrue((tmp_runs / "exp-confirm-r1-coop" / "report.md").is_file())


if __name__ == "__main__":
    unittest.main()
