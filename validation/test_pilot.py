"""Technical-only checks independent of the pilot cases and learner."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from validation.freeze_pilot import freeze
from validation.pilot_analysis import (
    audit_snapshots, champion_rank, paired_waves, random_actions, random_seed, summarize,
)
from world import ACTION_NAMES, OBS_NAMES, World


WAIT = [0] * 4


class Rules(unittest.TestCase):
    def test_schedule_and_scenario_differences(self):
        for scenario, food, first_foes in (("base", 24, 1), ("sparse", 12, 1), ("rush", 24, 2)):
            with self.subTest(scenario=scenario):
                world = World(21, scenario_id=scenario)
                self.assertEqual(len(world.snapshot()["resources"]), food)
                for _ in range(9):
                    world.step(WAIT)
                self.assertEqual(world.phase, "preparation")
                self.assertFalse(world.enemies)
                world.step(WAIT)
                self.assertEqual(world.phase, "attack")
                self.assertEqual(len(world.enemies), first_foes)
                for _ in range(20):
                    world.step(WAIT)
                self.assertEqual(world.metrics()["waves_cleared"], 1)
                self.assertEqual(world.metrics()["wave_fraction"], 0)
                self.assertEqual(world.phase, "preparation")
                self.assertFalse(world.enemies)

    def test_boundary_extinction_preserves_29_of_30(self):
        for boundary in (30, 60, 300):
            with self.subTest(boundary=boundary):
                world = World(22)
                world.tick, world.waves = boundary - 1, boundary // 30 - 1
                for agent in world.agents:
                    agent.update(hunger=99, hp=1)
                world.step(WAIT)
                metrics = world.metrics()
                self.assertEqual(metrics["end_reason"], "extinction")
                self.assertEqual(metrics["waves_cleared"], boundary // 30 - 1)
                self.assertEqual(metrics["wave_fraction"], 29 / 30)
                self.assertEqual((metrics["alive_end"], metrics["all_alive_steps"], metrics["won"]), (0, 0, False))
                self.assertEqual([event["type"] for event in world.events].count("death"), 4)
                self.assertNotIn("wave_end", [event["type"] for event in world.events])
                self.assertFalse(world.observe().any())

    def test_final_partial_death_closes_wave_but_loses(self):
        for deaths, win in ((0, True), (1, False), (3, False)):
            with self.subTest(deaths=deaths):
                world = World(23)
                world.tick, world.waves = 299, 9
                for agent in world.agents[:deaths]:
                    agent.update(hunger=99, hp=1)
                world.step(WAIT)
                self.assertEqual(world.metrics()["end_reason"], "horizon")
                self.assertEqual(world.metrics()["wave_fraction"], 0)
                self.assertEqual(world.metrics()["waves_cleared"], 10)
                self.assertEqual(world.metrics()["alive_end"], 4 - deaths)
                self.assertIs(world.metrics()["won"], win)

    def test_target_is_selected_before_movement(self):
        world = World(24)
        world.agents[0].update(x=5, y=5)
        world.agents[1].update(x=6, y=5)
        world.agents[2].update(x=5, y=7)
        world.agents[3].update(x=9, y=9)
        world.step([0, 2, 0, 0])
        self.assertEqual(world.agents[1]["x"], 7)
        world.agents[1]["x"] = 6
        world.step([9, 2, 0, 0])
        self.assertEqual(world.agents[1]["x"], 7)
        self.assertEqual([agent["food"] for agent in world.agents], [0, 2, 1, 1])

    def test_ablation_only_changes_transfer(self):
        worlds = [World(25, enabled) for enabled in (True, False)]
        for world in worlds:
            world.agents[0].update(x=5, y=5)
            world.agents[1].update(x=6, y=5)
            world.agents[2].update(x=9, y=8)
            world.agents[3].update(x=10, y=8)
            world.step(WAIT)
        self.assertEqual(worlds[0].snapshot(), worlds[1].snapshot())
        np.testing.assert_array_equal(worlds[0].observe(), worlds[1].observe())
        for world in worlds:
            world.step([9, 0, 0, 0])
        enabled, disabled = [world.snapshot() for world in worlds]
        self.assertEqual([event["type"] for event in enabled["events"]], ["give_attempt", "give"])
        self.assertEqual(disabled["events"], enabled["events"][:1])
        self.assertEqual(disabled["agents"][0]["decision"]["reason"], "disabled")
        self.assertEqual([agent["food"] for agent in enabled["agents"]], [0, 2, 1, 1])
        self.assertEqual([agent["food"] for agent in disabled["agents"]], [1, 1, 1, 1])
        for frame in (enabled, disabled):
            frame.pop("events")
            for agent in frame["agents"]:
                agent.pop("food")
                agent.pop("decision")
        self.assertEqual(enabled, disabled)

    def test_conflict_priority_rotates_without_retargeting(self):
        for prior in (0, 1):
            with self.subTest(prior=prior):
                world = World(26)
                world.tick = prior
                for agent in world.agents:
                    agent.update(x=5, y=5)
                world.resources = [
                    dict(id=0, kind="berries", x=5, y=5, quantity=1),
                    dict(id=1, kind="berries", x=6, y=5, quantity=3),
                ]
                world.step([5, 5, 0, 0])
                gather = [event for event in world.events if event["type"] == "gather"]
                self.assertEqual([event["actor"]["id"] for event in gather], [prior])
                self.assertEqual([(item["id"], item["quantity"]) for item in world.resources], [(1, 3)])

    def test_replay_and_snapshot_reconstruction(self):
        for scenario in ("base", "sparse", "rush"):
            with self.subTest(scenario=scenario):
                left, right = World(27, scenario_id=scenario), World(27, scenario_id=scenario)
                seed = random_seed(28, scenario, 27)
                frames = [left.snapshot()]
                while not left.done:
                    obs = left.observe()
                    self.assertEqual(obs.shape, (4, len(OBS_NAMES)))
                    self.assertEqual(obs.dtype, np.float32)
                    self.assertTrue(np.all(np.isfinite(obs) & (np.abs(obs) <= 1)))
                    self.assertEqual(len(ACTION_NAMES), 10)
                    np.testing.assert_array_equal(obs, right.observe())
                    actions = random_actions(seed, left.tick)
                    left.step(actions)
                    right.step(actions.tolist())
                    frames.append(left.snapshot())
                    self.assertEqual(frames[-1], right.snapshot())
                derived = audit_snapshots(frames)
                self.assertEqual({name: derived[name] for name in left.metrics()}, left.metrics())
                frames[-1]["events"][-1]["payload"]["won"] = not derived["won"]
                with self.assertRaisesRegex(ValueError, "end payload"):
                    audit_snapshots(frames)


class Analysis(unittest.TestCase):
    def test_coverage_bounds_and_pairing(self):
        win = {"won": True, "waves_cleared": 10, "alive_end": 4}
        loss = {"won": False, "waves_cleared": 3, "alive_end": 1}
        planned = (29, 30, 31, 32)
        left = {29: win, 30: loss}
        right = {29: loss, 31: loss}
        self.assertEqual(summarize(planned, left)["win_rate_bounds"], [0.25, 0.75])
        self.assertEqual(summarize(planned, {})["win_rate"], None)
        self.assertEqual(paired_waves(planned, left, right),
                         {"planned_pairs": 4, "valid_pairs": 1, "mean_delta_waves": 7})
        with self.assertRaises(ValueError):
            paired_waves(planned, left, {33: loss})

    def test_champion_tie_and_completeness(self):
        episode = dict(steps=300, end_reason="horizon", won=False, waves_cleared=10,
                       wave_fraction=0, all_alive_steps=200, alive_end=3,
                       final_hp_normalized=[1, 1, 0.5, 0])
        self.assertGreater(champion_rank(0, [episode] * 4), champion_rank(1, [episode] * 4))
        with self.assertRaises(ValueError):
            champion_rank(0, [episode] * 3)

    def test_uniform_comparator_repeatability(self):
        seed = random_seed(34, "base", 35)
        self.assertNotEqual(seed, random_seed(34, "rush", 35))
        self.assertNotEqual(seed, random_seed(36, "base", 35))
        first = random_actions(seed, 0)
        np.testing.assert_array_equal(first, random_actions(seed, 0))
        draws = np.array([random_actions(seed, tick) for tick in range(100)])
        self.assertEqual(draws.shape, (100, 4))
        self.assertEqual(set(draws.flatten()), set(range(10)))


    def test_evaluator_metrics_digest_and_budget(self):
        from hashlib import sha256
        from struct import pack

        from learning.evaluation import Budget, ScenarioCase, evaluate_team

        class Actions:
            def __init__(self):
                self.chosen = []

            def act(self, _observation):
                indices = random_actions(random_seed(38, "base", 39), len(self.chosen))
                self.chosen.append(indices.tolist())
                return indices

        policy = Actions()
        case = ScenarioCase("base", 39)
        evaluation = evaluate_team(policy, [case])
        self.assertTrue(evaluation.completed)
        episode, = evaluation.episodes

        world = World(39)
        frames = [world.snapshot()]
        for indices in policy.chosen:
            world.step(indices)
            frames.append(world.snapshot())
        observed = audit_snapshots(frames)
        for key in ("won", "waves_cleared", "wave_fraction", "all_alive_steps", "alive_end", "end_reason"):
            self.assertEqual(getattr(episode, key), observed[key])
        self.assertEqual(episode.first_death_step, observed["first_death_tick"])
        self.assertEqual(episode.transfer_attempts, observed["give_attempts"])
        self.assertEqual(episode.transfer_units, observed["food_given"])
        self.assertEqual(episode.actions_sha256,
                         sha256(b"".join(pack("<4i", *row) for row in policy.chosen)).hexdigest())

        budget = Budget(1, 120, 180)
        interrupted = evaluate_team(Actions(), [case], budget=budget)
        self.assertFalse(interrupted.completed)
        self.assertEqual(interrupted.stop_reason, "step_limit")
        self.assertEqual(interrupted.episodes, ())
        self.assertEqual(budget.steps, 1)

    def test_custody_refuses_shared_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaisesRegex(ValueError, "outside"):
                freeze(root / "Shared" / "inside", validation_dir=root / "Shared" / "Project" / "validation")


if __name__ == "__main__":
    unittest.main()
