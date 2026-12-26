"""Tests limited to synthetic manifests and local scenario seeds 0–99."""

from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from world import ACTION_NAMES, OBS_NAMES, World

from . import Budget, ScenarioCase, TrainConfig, action_bytes, evaluate_team, load_team, train
from .__main__ import _read_manifest
from .artifacts import save_team
from .policy import PARAMETER_SHAPES, TeamPolicy, initial_team, mutate_team

ROOT = Path(__file__).resolve().parents[1]
OBS = {"obs_names": OBS_NAMES, "action_names": ACTION_NAMES}


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def replay_digest(team: TeamPolicy, case: dict) -> tuple[str, dict]:
    world = World(case["seed"], cooperation=case["cooperation"], scenario_id=case["scenario_id"])
    digest = sha256()
    for _ in range(case["max_steps"]):
        decision = team.decide(world.observe())
        digest.update(struct.pack("<4i", *decision.actions.tolist()))
        world.step(decision.actions)
        if world.done:
            break
    return digest.hexdigest(), world.metrics()


class TeamPolicyTests(unittest.TestCase):
    def test_policies_are_independent_and_act_matches_decide(self):
        team = initial_team(17, 0)
        obs = World(18).observe()
        decision = team.decide(obs)
        changed = obs.copy()
        changed[2] += np.float32(0.1)
        altered = team.decide(changed)
        unchanged_agents = [0, 1, 3]
        for layer in ("h1", "h2", "logits"):
            np.testing.assert_array_equal(getattr(decision, layer)[unchanged_agents],
                                          getattr(altered, layer)[unchanged_agents])
        self.assertFalse(np.array_equal(decision.logits[2], altered.logits[2]))
        np.testing.assert_array_equal(team.act(obs), decision.actions)
        self.assertEqual(decision.h1.shape, (4, 32))
        self.assertEqual(decision.h2.shape, (4, 16))
        self.assertEqual(decision.logits.shape, (4, 10))
        self.assertEqual(decision.actions.dtype, np.int32)
        self.assertFalse(np.array_equal(team.parameters["W1"][0], team.parameters["W1"][1]))

    def test_exact_ties_choose_lowest_index_and_inputs_are_validated(self):
        team = TeamPolicy({key: np.zeros(shape, np.float32) for key, shape in PARAMETER_SHAPES.items()})
        obs = World(18).observe()
        np.testing.assert_array_equal(team.act(obs), np.zeros(4, np.int32))
        with self.assertRaises(ValueError):
            team.act(obs.astype(np.float64))
        with self.assertRaises(ValueError):
            team.decide(obs[:3])
        obs[0, 0] = np.nan
        with self.assertRaises(ValueError):
            team.act(obs)

    def test_mutation_is_reproducible_without_modifying_parent(self):
        parent = initial_team(20, 1)
        before = parent.parameters["W1"].copy()
        child = mutate_team(parent, 20, 1, 6, 0.1, 0.1)
        repeat = mutate_team(parent, 20, 1, 6, 0.1, 0.1)
        np.testing.assert_array_equal(before, parent.parameters["W1"])
        for name in PARAMETER_SHAPES:
            np.testing.assert_array_equal(child.parameters[name], repeat.parameters[name])
        self.assertFalse(np.array_equal(child.parameters["W1"], before))

    def test_model_round_trip_rejects_order_and_digest_mismatch(self):
        team = initial_team(21, 0)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "model"
            save_team(path, team, generation=0, candidate_id=0)
            obs = World(22).observe()
            loaded = load_team(path, **OBS)
            np.testing.assert_array_equal(team.decide(obs).logits, loaded.decide(obs).logits)
            with self.assertRaisesRegex(ValueError, "ordering"):
                load_team(path, obs_names=OBS_NAMES[::-1], action_names=ACTION_NAMES)
            params_path = path / "params.npz"
            params_path.write_bytes(params_path.read_bytes() + b"bad")
            with self.assertRaisesRegex(ValueError, "digest"):
                load_team(path, **OBS)


class EvaluationTests(unittest.TestCase):
    def test_digest_and_custom_horizon(self):
        case = ScenarioCase("rush", 25, False, 6)
        team = initial_team(24, 0)
        evaluation = evaluate_team(team, [case])
        self.assertTrue(evaluation.completed)
        episode = evaluation.episodes[0]
        self.assertEqual(episode.end_reason, "case_limit")
        self.assertEqual(episode.steps, 6)
        self.assertEqual(episode.all_alive_steps, 6)
        self.assertEqual(episode.transfer_units, 0)
        digest, metrics = replay_digest(team, {
            "seed": 25, "scenario_id": "rush", "cooperation": False, "max_steps": 6,
        })
        self.assertEqual(episode.actions_sha256, digest)
        self.assertEqual(episode.final_hp_normalized, tuple(metrics["final_hp_normalized"]))
        self.assertEqual(action_bytes([0, 1, 2, 9]), struct.pack("<4i", 0, 1, 2, 9))

    def test_budget_counts_partial_steps_and_keeps_only_completed_episodes(self):
        team = initial_team(27, 0)
        cases = [ScenarioCase("base", 28, True, 2), ScenarioCase("sparse", 29, True, 3)]
        budget = Budget(4, 120, 180)
        evaluation = evaluate_team(team, cases, budget=budget)
        self.assertFalse(evaluation.completed)
        self.assertEqual(evaluation.stop_reason, "step_limit")
        self.assertEqual([episode.seed for episode in evaluation.episodes], [28])
        self.assertEqual(budget.steps, 4)

    def test_cpu_and_wall_limits_use_separate_clocks(self):
        budget = Budget(10, 4, 10)
        with patch("learning.evaluation.process_time", return_value=budget._cpu_start + 5):
            self.assertEqual(budget.stop_reason(), "cpu_limit")
        with (patch("learning.evaluation.process_time", return_value=budget._cpu_start),
              patch("learning.evaluation.monotonic", return_value=budget._wall_start + 11)):
            self.assertEqual(budget.stop_reason(), "wall_limit")


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.cases = {
            0: [ScenarioCase("base", 32, True, 3)],
            1: [ScenarioCase("base", 33, True, 3)],
        }
        self.dev = [ScenarioCase("base", 34, True, 3)]

    def test_training_is_repeatable_and_keeps_elites(self):
        config = TrainConfig(31, population_size=4, max_generations=2)
        with TemporaryDirectory() as temp:
            first, second = Path(temp) / "a", Path(temp) / "b"
            summaries = [train(config, self.cases, self.dev, output_dir=path) for path in (first, second)]
            self.assertEqual(summaries[0].selected_model_path, summaries[1].selected_model_path)
            self.assertEqual(summaries[0].steps, 30)
            self.assertEqual(summaries[0].generations_completed, 2)
            records = []
            for generation in range(2):
                relative = f"generation-{generation:04d}/record.json"
                record = read_json(first / relative)
                records.append(record)
                self.assertEqual(record, read_json(second / relative))
                self.assertEqual(len(record["candidates"]), 4)
                self.assertEqual([row["seed"] for row in record["validation"]["episodes"]], [34])
            elite_parents = [row["parent_id"] for row in records[1]["candidates"] if row["origin"] == "elite"]
            expected = sorted(records[0]["candidates"], key=lambda row: row["rank"])[:2]
            self.assertEqual(elite_parents, [row["candidate_id"] for row in expected])
            with self.assertRaises(FileExistsError):
                train(config, self.cases, self.dev, output_dir=first)

    def test_partial_generation_is_excluded_after_budget_cut(self):
        config = TrainConfig(31, population_size=4, max_generations=2, max_steps=17)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "cut"
            summary = train(config, self.cases, self.dev, output_dir=path)
            self.assertEqual(summary.stop_reason, "step_limit")
            self.assertEqual(summary.steps, 17)
            self.assertEqual(summary.generations_completed, 1)
            self.assertEqual(summary.selected_generation, 0)
            self.assertFalse((path / "generation-0001").exists())
            partial = read_json(path / "incomplete-generation.json")
            self.assertEqual(partial["generation"], 1)
            self.assertIsNone(partial["candidates"][0]["rank"])

    def test_cut_during_validation_does_not_publish_a_champion(self):
        config = TrainConfig(31, population_size=4, max_generations=2, max_steps=13)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "cut-validation"
            summary = train(config, self.cases, self.dev, output_dir=path)
            self.assertEqual(summary.steps, 13)
            self.assertIsNone(summary.selected_model_path)
            self.assertEqual(summary.generations_completed, 0)
            partial = read_json(path / "incomplete-generation.json")
            self.assertTrue(all(row["training"]["completed"] for row in partial["candidates"]))
            self.assertFalse(partial["validation"]["completed"])
            self.assertIsNone(partial["champion_id"])


class PilotTests(unittest.TestCase):
    def test_manifest_rejects_bad_schema_and_partition_overlap(self):
        inputs = {"train": list(range(8)), "validation": list(range(7, 11)), "replicas": [12, 13]}
        with TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic.json"
            path.write_text(json.dumps(inputs), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "disjoint"):
                _read_manifest(path)
            inputs["validation"] = list(range(8, 12))
            inputs["replicas"][0] = True
            path.write_text(json.dumps(inputs), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "replicas"):
                _read_manifest(path)

    def test_cli_runs_paired_pilot_and_all_champions_replay(self):
        inputs = {"train": list(range(8)), "validation": list(range(8, 12)), "replicas": [12, 13]}
        with TemporaryDirectory() as temp:
            path = Path(temp)
            manifest_path, output = path / "synthetic.json", path / "smoke"
            manifest_path.write_text(json.dumps(inputs), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-B", "-m", "learning", "--manifest", str(manifest_path),
                 "--output-dir", str(output)],
                cwd=ROOT, capture_output=True, text=True, timeout=760,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = read_json(output / "pilot-summary.json")
            self.assertEqual(report["status"], "completed")
            self.assertEqual(len(report["runs"]), 4)
            self.assertEqual(report["public_manifest_sha256"],
                             sha256(manifest_path.read_bytes()).hexdigest())
            for replica in range(2):
                paired = report["runs"][2*replica:2*replica + 2]
                self.assertEqual([entry["arm"] for entry in paired], ["enabled", "disabled"])
                self.assertTrue(all(entry["evolution_seed"] == inputs["replicas"][replica]
                                    for entry in paired))
            for entry in report["runs"]:
                run_dir = output / entry["directory"]
                context = read_json(run_dir / "config.json")
                manifest = read_json(run_dir / "run.json")
                cooperation = entry["arm"] == "enabled"
                self.assertTrue(all(value == "1" for value in context["environment"]["thread_environment"].values()))
                self.assertEqual([row["generation"] for row in manifest["generations"]], list(range(4)))
                for item in manifest["generations"]:
                    generation = item["generation"]
                    record = read_json(run_dir / item["record_path"])
                    team = load_team(run_dir / item["model_path"], **OBS)
                    self.assertEqual(len(record["candidates"]), 8)
                    train_seeds = inputs["train"][2*generation:2*generation+2]
                    for candidate in record["candidates"]:
                        episodes = candidate["training"]["episodes"]
                        self.assertEqual([row["seed"] for row in episodes], train_seeds)
                    episodes = record["validation"]["episodes"]
                    self.assertEqual([row["seed"] for row in episodes], inputs["validation"])
                    for episode in episodes:
                        self.assertEqual(episode["cooperation"], cooperation)
                        digest, metrics = replay_digest(team, episode)
                        self.assertEqual(digest, episode["actions_sha256"])
                        for name, value in metrics.items():
                            self.assertEqual(episode[name], value)


if __name__ == "__main__":
    unittest.main()
