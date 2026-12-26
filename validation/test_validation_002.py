"""Unit and integration tests for Unscripted v2 validation suite."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from validation.audit_002 import (
    audit_experiment_dir,
    audit_world_v2_integrity,
    check_holdout_commitment,
    check_piloto_001_intact,
    run_full_audit,
)
from validation.evaluate_002 import (
    _sign_test_one_sided_positive,
    evaluate_candidates,
)
from validation.freeze_002 import freeze_experiment, sha256_file, verify_freeze
from world.v2 import ACTION_NAMES

ROOT = Path(__file__).resolve().parents[1]


def _make_synthetic_champion(model_dir: Path, *, seed: int, action_masking: bool = False, selection_rule: str = "boltzmann_seeded", elman: bool = False) -> str:
    model_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.Generator(np.random.PCG64(seed))
    params = {
        "W1": rng.normal(0.0, 0.1, (4, 53, 32)).astype(np.float32),
        "b1": np.zeros((4, 32), dtype=np.float32),
        "W2": rng.normal(0.0, 0.1, (4, 32, 16)).astype(np.float32),
        "b2": np.zeros((4, 16), dtype=np.float32),
        "W3": rng.normal(0.0, 0.1, (4, 16, 10)).astype(np.float32),
        "b3": np.zeros((4, 10), dtype=np.float32),
    }
    if elman:
        params["Wr"] = rng.normal(0.0, 0.05, (4, 16, 32)).astype(np.float32)
    params_path = model_dir / "params.npz"
    np.savez(params_path, **params)
    sha = sha256_file(params_path)
    manifest = {
        "format_version": 2,
        "world_revision": "v2",
        "architecture": "elman_v2" if elman else "mlp_v2",
        "selection_rule": selection_rule,
        "temperature": 0.30 if selection_rule == "boltzmann_seeded" else 0.0,
        "action_masking": action_masking,
        "params_sha256": sha,
    }
    (model_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return sha


def _make_synthetic_experiment(exp_dir: Path, *, seed: int = 123, extra_config_seeds: list[int] | None = None) -> str:
    exp_dir.mkdir(parents=True, exist_ok=True)
    champ_dir = exp_dir / "champions" / "gen-0000"
    champ_sha = _make_synthetic_champion(champ_dir, seed=seed)

    cfg = {
        "world_revision": "v2",
        "evolution_seed": 12,
        "train_seeds": extra_config_seeds if extra_config_seeds is not None else [10, 11, 12, 13],
        "validation_seeds": [20, 21],
    }
    (exp_dir / "config.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "id": exp_dir.name,
        "world_revision": "v2",
        "status": "completed",
        "generationsCompleted": 1,
        "generationsPlanned": 1,
    }
    (exp_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    metric_row = {
        "gen": 0,
        "train": {
            "fitnessMean": 0.41,
            "fitnessBest": 0.55,
            "fitnessStd": 0.05,
            "wavesMean": 5.25,
            "wavesBest": 6.0,
            "winRate": 0.0,
            "survivorsMean": 0.5,
            "durationMean": 180.0,
            "validEpisodes": 8,
            "plannedEpisodes": 8,
        },
        "eval": {
            "fitnessMean": 0.45,
            "wavesMean": 5.5,
            "wavesBest": 6,
            "wins": 0,
            "winRate": 0.0,
            "winRateBounds": [0.0, 0.0],
            "survivorsMean": 0.5,
            "allAliveStepsMean": 90.0,
            "durationMean": 185.0,
            "validEpisodes": 2,
            "plannedEpisodes": 2,
        },
        "randomBaseline": {
            "wavesMean": 5.0,
            "winRate": 0.0,
            "survivorsMean": 0.0,
            "durationMean": 170.0,
            "invalidRate": 0.35,
        },
        "diversity": {
            "genotypicL2": 4.0,
            "ratioG0": 1.0,
            "uniqueGenomesPct": 100.0,
            "phenotypicEntropyBits": 2.2,
        },
        "actionFreq": {
            "names": list(ACTION_NAMES),
            "attempted": [10, 10, 10, 10, 10, 10, 10, 10, 10, 10],
            "applied": [10, 9, 9, 9, 9, 4, 3, 5, 2, 1],
            "invalidRate": 0.39,
        },
        "deathCauses": {"enemy": 6, "hunger": 2, "other": 0, "meanFirstDeathTick": 120.0},
        "sharedFood": {"attempts": 10, "effective": 1, "units": 1, "needful": 1, "successRate": 0.1},
        "interactionMatrix4x4": [[0, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
        "cpuSeconds": 0.5,
        "wallSeconds": 0.6,
        "stepsCumulative": 1000,
        "stepsPerSecond": 2000.0,
        "championModelPath": "champions/gen-0000",
        "championSha256": champ_sha,
    }
    (exp_dir / "metrics.jsonl").write_text(json.dumps(metric_row) + "\n", encoding="utf-8")
    (exp_dir / "events_highlights.jsonl").write_text(
        json.dumps({"type": "record", "gen": 0, "waves": 6}) + "\n", encoding="utf-8"
    )

    ckpt_dir = exp_dir / "checkpoints" / "gen-0000"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    pop_p = ckpt_dir / "population.npz"
    np.savez(pop_p, W1=np.zeros((2, 4, 53, 32), dtype=np.float32))
    rng_p = ckpt_dir / "rng_state.json"
    rng_p.write_text(json.dumps({"cursor": 0}) + "\n", encoding="utf-8")
    state_p = ckpt_dir / "state.json"
    state_p.write_text(json.dumps({"generation": 0}) + "\n", encoding="utf-8")
    latest = {
        "generation": 0,
        "checkpoint_dir": "checkpoints/gen-0000",
        "population_sha256": sha256_file(pop_p),
        "state_sha256": sha256_file(state_p),
    }
    (exp_dir / "checkpoints" / "latest.json").write_text(json.dumps(latest, indent=2) + "\n", encoding="utf-8")
    return champ_sha


class TestValidation002(unittest.TestCase):
    def test_piloto_001_remains_100_percent_intact(self):
        res = check_piloto_001_intact(ROOT)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["checked_files"], 79)

    def test_holdout_002_commitment_and_disjointness(self):
        res = check_holdout_commitment(ROOT)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["total_cases"], 40)
        self.assertEqual(res["overlap_count"], 0)
        self.assertEqual(
            res["counts"],
            {
                "known_base_normal": 16,
                "gen_sparse_normal": 8,
                "gen_rush_normal": 8,
                "gen_base_hard": 8,
            },
        )
        # Double-check commitment file itself contains no seed numbers from cases file
        commit_text = (ROOT / "validation" / "holdout_002.commitment.json").read_text(encoding="utf-8")
        cases = json.loads((ROOT / "validation" / "holdout_002_cases.json").read_text(encoding="utf-8"))["cases"]
        for c in cases:
            self.assertNotIn(str(c["seed"]), commit_text)

    def test_world_v2_anti_cheat_and_integrity(self):
        res = audit_world_v2_integrity(ROOT)
        self.assertTrue(res["ok"], res["errors"])
        for check_name, passed in res["checks"].items():
            self.assertTrue(passed, f"check failed: {check_name}")

    def test_freeze_and_audit_synthetic_experiment_in_tempdir(self):
        with tempfile.TemporaryDirectory() as tmp:
            exp_dir = Path(tmp) / "exp-synth-001"
            _make_synthetic_experiment(exp_dir)

            freeze_doc = freeze_experiment(exp_dir, root=ROOT)
            self.assertEqual(freeze_doc["schema_version"], 2)
            self.assertIn("config.json", freeze_doc["files"])
            self.assertIn("metrics.jsonl", freeze_doc["files"])
            self.assertIn("world/v2.py", freeze_doc["source_sha256"])

            v_ok = verify_freeze(exp_dir)
            self.assertTrue(v_ok["ok"], v_ok["mismatches"])

            audit_ok = audit_experiment_dir(exp_dir, root=ROOT, require_freeze=True)
            self.assertTrue(audit_ok["ok"], audit_ok["errors"])
            self.assertTrue(audit_ok["checkpoint_ok"])
            self.assertEqual(audit_ok["champions_checked"], 1)

            # Tamper metrics.jsonl -> verify_freeze and audit must fail
            (exp_dir / "metrics.jsonl").write_text("{}\n", encoding="utf-8")
            self.assertFalse(verify_freeze(exp_dir)["ok"])
            self.assertFalse(audit_experiment_dir(exp_dir, root=ROOT, require_freeze=True)["ok"])

    def test_audit_detects_holdout_seed_leakage(self):
        holdout_cases = json.loads((ROOT / "validation" / "holdout_002_cases.json").read_text(encoding="utf-8"))["cases"]
        leaked_seed = int(holdout_cases[0]["seed"])
        with tempfile.TemporaryDirectory() as tmp:
            exp_dir = Path(tmp) / "exp-leak"
            _make_synthetic_experiment(exp_dir, extra_config_seeds=[10, leaked_seed])
            freeze_experiment(exp_dir, root=ROOT)
            audit = audit_experiment_dir(exp_dir, root=ROOT, require_freeze=True, check_holdout_leakage=True)
            self.assertFalse(audit["ok"])
            self.assertTrue(any("holdout_002" in e for e in audit["errors"]))

    def test_evaluate_002_comparators_and_reproducibility(self):
        # Strictly technical seeds 1..4 (never touches holdout_002_cases.json)
        synth_cases = [
            {"case_id": "base-0", "group": "known_base_normal", "scenario_id": "base", "difficulty": "normal", "waves_target": 10, "max_steps": 300, "seed": 1},
            {"case_id": "rush-0", "group": "gen_rush_normal", "scenario_id": "rush", "difficulty": "normal", "waves_target": 10, "max_steps": 300, "seed": 2},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            g0_dir = tpath / "g0"
            sel_dir = tpath / "sel"
            nc_dir = tpath / "nocoop"
            _make_synthetic_champion(g0_dir, seed=101, action_masking=False)
            _make_synthetic_champion(sel_dir, seed=202, action_masking=True)  # triggers random_masked
            _make_synthetic_champion(nc_dir, seed=303, elman=True, selection_rule="argmax_first")

            replicas = [
                {
                    "replica_id": "r1",
                    "g0_model": str(g0_dir),
                    "selected_model": str(sel_dir),
                    "nocoop_model": str(nc_dir),
                }
            ]
            out1 = tpath / "out1"
            out2 = tpath / "out2"
            res1 = evaluate_candidates(cases=synth_cases, replicas=replicas, out_dir=out1, verify_replay=True)
            res2 = evaluate_candidates(cases=synth_cases, replicas=replicas, out_dir=out2, verify_replay=True)

            # 6 arms (random_uniform, random_masked, g0, selected, ablation, nocoop) * 2 cases = 12 episodes
            self.assertEqual(res1["total_episodes"], 12)
            self.assertEqual(res1["episodes_sha256"], res2["episodes_sha256"])
            self.assertIn("random_masked", res1["summaries"]["r1"]["all"])
            self.assertIn("nocoop_minus_ablation", res1["contrasts"]["r1"]["all"])
            self.assertIn("selected_minus_random_masked", res1["contrasts"]["r1"]["all"])

    def test_sign_test_exact_values(self):
        self.assertAlmostEqual(_sign_test_one_sided_positive([1.0, 0.5, 0.2, 0.1, 0.8]), 1 / 32)
        self.assertAlmostEqual(_sign_test_one_sided_positive([1.0, 0.0, 0.2, 0.1, 0.8]), 6 / 32)

    def test_full_audit_helper(self):
        rep = run_full_audit(ROOT, exp_dirs=[])
        self.assertTrue(rep["ok"], rep)


if __name__ == "__main__":
    unittest.main()
