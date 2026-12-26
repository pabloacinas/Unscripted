import json
import random
import unittest

import numpy as np

from world.v2 import (
    ACTION_NAMES,
    AGENT_NAMES,
    DIFFICULTIES,
    OBS_NAMES_V2,
    SCENARIOS,
    WORLD_REVISION_V2,
    WorldV2,
)


class WorldV2Tests(unittest.TestCase):
    def test_determinism_and_fast_path_equivalence(self):
        for scenario in SCENARIOS:
            for difficulty in DIFFICULTIES:
                a = WorldV2(42, cooperation=True, scenario_id=scenario, difficulty=difficulty, waves_target=5)
                b = WorldV2(42, cooperation=True, scenario_id=scenario, difficulty=difficulty, waves_target=5)
                rng = random.Random(19)
                while not a.done:
                    obs_a = a.observe()
                    obs_b = b.observe()
                    self.assertEqual(obs_a.shape, (4, 53))
                    self.assertEqual(obs_a.dtype, np.float32)
                    self.assertTrue(np.all(np.isfinite(obs_a)))
                    self.assertTrue(np.all(obs_a >= -1.0) and np.all(obs_a <= 1.0))
                    np.testing.assert_array_equal(obs_a, obs_b)
                    actions = rng.choices(range(len(ACTION_NAMES)), k=4)
                    a.step(actions, record_events=True)
                    b.step(np.array(actions, dtype=np.int32), record_events=False)
                    json.dumps(a.snapshot(), allow_nan=False)
                self.assertEqual(a.metrics(), b.metrics())

    def test_rng_isolation_between_base_and_rush(self):
        base = WorldV2(12345, scenario_id="base", difficulty="normal")
        rush = WorldV2(12345, scenario_id="rush", difficulty="normal")
        self.assertEqual(
            [(a["x"], a["y"], a["name"]) for a in base.agents],
            [(a["x"], a["y"], a["name"]) for a in rush.agents],
        )
        self.assertEqual(base.resources, rush.resources)

    def test_symmetric_protagonists(self):
        w = WorldV2(77)
        self.assertEqual(tuple(a["name"] for a in w.agents), AGENT_NAMES)
        for a in w.agents:
            self.assertEqual((a["hp"], a["energy"], a["hunger"], a["food"], a["alive"]), (100, 100, 0, 1, True))

    def test_transfer_telemetry_and_needful_flag(self):
        for enabled in (False, True):
            w = WorldV2(9, cooperation=enabled)
            w.agents[1]["x"] = w.agents[0]["x"]
            w.agents[1]["y"] = w.agents[0]["y"]
            w.agents[1]["hunger"] = 60
            w.step([9, 0, 0, 0])
            m = w.metrics()
            self.assertEqual(m["transfer_attempts"], 1)
            self.assertEqual(m["transfer_units"], 1 if enabled else 0)
            self.assertEqual(m["needful_transfers"], 1 if enabled else 0)
            self.assertEqual(m["interaction_matrix_4x4"][0][1], 1 if enabled else 0)

    def test_proprioception_and_death_causes(self):
        w = WorldV2(11, waves_target=1)
        w.agents[0]["x"], w.agents[0]["y"] = 0, 0
        w.step([1, 0, 0, 0])  # Alpha hits north wall -> boundary failure
        obs = w.observe()
        self.assertEqual(obs[0, OBS_NAMES_V2.index("last_action_failed")], 1.0)
        self.assertEqual(obs[0, OBS_NAMES_V2.index("last_move_dy")], 0.0)

        w.agents[1]["hunger"] = 99
        w.agents[1]["hp"] = 1
        w.step([0, 0, 0, 0])
        self.assertFalse(w.agents[1]["alive"])
        self.assertEqual(w.metrics()["death_causes"]["hunger"], 1)
        self.assertEqual(w.snapshot()["agents"][1]["stats"]["deathCause"], "hunger")
        self.assertEqual(w.revision, WORLD_REVISION_V2)

    def test_atomic_invalid_actions(self):
        w = WorldV2(3)
        before = w.snapshot()
        with self.assertRaises(ValueError):
            w.step([0, 1, 2, 99])
        self.assertEqual(before, w.snapshot())


if __name__ == "__main__":
    unittest.main()
