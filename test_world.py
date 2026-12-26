import unittest
import random
import json
import numpy as np
from world import World, MAX_STEPS


class Rules(unittest.TestCase):
    def test_replay(self):
        for scenario in ("base","rush","sparse"):
            a,b = World(7,True,scenario), World(7,True,scenario)
            rng = random.Random(5)
            initial = a.snapshot()
            while not a.done:
                obs = a.observe()
                self.assertEqual(obs.shape,(4,36))
                self.assertTrue(np.all(np.abs(obs)<=1))
                np.testing.assert_array_equal(obs,b.observe())
                actions = rng.choices(range(10),k=4)
                a.step(actions)
                b.step(np.array(actions,dtype=np.int32))
                self.assertEqual(a.snapshot(),b.snapshot())
                json.dumps(a.snapshot(),allow_nan=False)
            self.assertEqual(initial["agents"][0]["hunger"],0)
            self.assertLessEqual(a.tick,MAX_STEPS)
            with self.assertRaises(RuntimeError):
                a.step([0]*4)

    def test_transfer(self):
        for enabled in (False,True):
            w = World(1,enabled)
            w.agents[1].update(x=w.agents[0]["x"],y=w.agents[0]["y"])
            w.step([9,0,0,0])
            self.assertEqual([a["food"] for a in w.agents],[0,2,1,1] if enabled else [1]*4)
            self.assertEqual(len(w.events),1+enabled)

    def test_final_resolution(self):
        for deaths in (0,1,4):
            w = World(0)
            w.tick,w.waves = 299,9
            for a in w.agents[:deaths]:
                a.update(hunger=99,hp=1)
            w.step([0]*4)
            self.assertTrue(w.done)
            self.assertEqual(w.metrics()["won"],deaths==0)
            self.assertEqual(w.waves,9 if deaths==4 else 10)
            self.assertFalse(w.observe()[:deaths].any())

    def test_invalid_is_atomic(self):
        w = World(2)
        before = w.snapshot()
        with self.assertRaises(ValueError):
            w.step([0,2,3,10])
        self.assertEqual(before,w.snapshot())

    def test_attack_and_gather(self):
        w = World(3)
        a = w.agents[0]
        w.resources = [dict(x=a["x"],y=a["y"],quantity=1,id=0)]
        w.step([5,0,0,0])
        self.assertEqual((a["food"],w.resources),(2,[]))
        w.enemies = [dict(x=a["x"],y=a["y"],hp=12,id=1)]
        w.step([8,0,0,0])
        self.assertEqual((a["hp"],w.enemies),(100,[]))

