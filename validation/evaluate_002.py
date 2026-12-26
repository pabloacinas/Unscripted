"""Independent holdout evaluator for Unscripted Iteration 002 (WorldV2)."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median, stdev
from struct import pack
from time import monotonic, process_time
from typing import Any, Callable

import numpy as np

from validation.audit_002 import check_holdout_commitment, check_piloto_001_intact
from validation.freeze_002 import sha256_file
from world.v2 import ACTION_NAMES, OBS_NAMES_V2, WORLD_REVISION_V2, WorldV2

ROOT = Path(__file__).resolve().parents[1]
RNG_INFERENCE_KEY = 99
ACTION_COUNT = len(ACTION_NAMES)


def derived_random_seed(replica_id: str, case_id: str, world_seed: int, masked: bool = False) -> int:
    tag = "masked" if masked else "uniform"
    key = f"unscripted/iter002/v2/{tag}/{replica_id}/{case_id}/{world_seed}"
    return int.from_bytes(hashlib.sha256(key.encode("ascii")).digest()[:16], "big")


def _action_mask_from_obs_v2(obs: np.ndarray) -> np.ndarray:
    """Purely local viability mask matching WorldV2 immediate preconditions."""
    # Indices in OBS_NAMES_V2:
    # 7..10 blocked_n/e/s/w, 1 energy, 14 food_can_gather, 20 enemy0_can_melee,
    # 33,40,47 ally{0,1,2}_can_give, 48 can_eat, 49 can_rest
    mask = np.zeros((4, ACTION_COUNT), dtype=bool)
    mask[:, 0] = True  # wait always legal
    for a in range(4):
        has_energy = obs[a, 1] > 0.0
        if has_energy:
            for d in range(4):
                mask[a, 1 + d] = obs[a, 7 + d] < 0.5
        mask[a, 5] = obs[a, 14] > 0.5
        mask[a, 6] = obs[a, 48] > 0.5
        mask[a, 7] = obs[a, 49] > 0.5
        mask[a, 8] = obs[a, 20] > 0.5
        mask[a, 9] = (obs[a, 33] > 0.5) or (obs[a, 40] > 0.5) or (obs[a, 47] > 0.5)
    return mask


def _softmax(logits: np.ndarray, tau: float) -> np.ndarray:
    scaled = logits / max(float(tau), 1e-6)
    shifted = scaled - np.max(scaled, axis=-1, keepdims=True)
    exps = np.exp(shifted)
    return exps / np.sum(exps, axis=-1, keepdims=True)


class StandalonePolicyV2:
    """Independent NumPy forward-pass runner for verifying frozen v2 champion directories."""

    def __init__(self, params: dict[str, np.ndarray], manifest: dict):
        self.params = params
        self.manifest = manifest
        self.architecture = manifest.get("architecture", "mlp_v2")
        self.selection_rule = manifest.get("selection_rule", "boltzmann_seeded")
        self.temperature = float(manifest.get("temperature", 0.30))
        self.action_masking = bool(manifest.get("action_masking", False))
        self._prev_h2 = np.zeros((4, 16), dtype=np.float32)

    def reset_state(self) -> None:
        h2_dim = int(self.params["b2"].shape[1])
        self._prev_h2 = np.zeros((4, h2_dim), dtype=np.float32)

    def act(self, obs: np.ndarray, *, world_seed: int, tick: int) -> np.ndarray:
        p = self.params
        x1 = (obs[:, None, :] @ p["W1"])[:, 0, :] + p["b1"]
        if "Wr" in p:
            x1 = x1 + (self._prev_h2[:, None, :] @ p["Wr"])[:, 0, :]
        h1 = np.tanh(x1)
        h2 = np.tanh((h1[:, None, :] @ p["W2"])[:, 0, :] + p["b2"])
        self._prev_h2 = h2.astype(np.float32, copy=False)
        logits = (h2[:, None, :] @ p["W3"])[:, 0, :] + p["b3"]

        if self.action_masking:
            mask = _action_mask_from_obs_v2(obs)
            logits = np.where(mask, logits, -1e9)

        if self.selection_rule == "argmax_first" or self.temperature <= 0.0:
            return np.argmax(logits, axis=1).astype(np.int32)

        probs = _softmax(logits, self.temperature)
        seq = np.random.SeedSequence(int(world_seed) & 0xFFFFFFFF, spawn_key=(RNG_INFERENCE_KEY, int(tick)))
        rng = np.random.Generator(np.random.PCG64(seq))
        actions = np.zeros(4, dtype=np.int32)
        for i in range(4):
            pr = probs[i].astype(np.float64)
            pr = pr / pr.sum()
            actions[i] = int(rng.choice(ACTION_COUNT, p=pr))
        return actions


def load_champion_policy(model_dir: Path) -> tuple[Any, dict, str]:
    """Load a frozen v2 champion using learning.v2_policy if available, else StandalonePolicyV2."""
    model_dir = Path(model_dir).resolve()
    manifest_path = model_dir / "manifest.json"
    params_path = model_dir / "params.npz"
    if not manifest_path.is_file() or not params_path.is_file():
        raise FileNotFoundError(f"Incomplete champion directory: {model_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = sha256_file(params_path)
    expected_sha = manifest.get("params_sha256")
    if expected_sha and actual_sha != expected_sha:
        raise ValueError(f"params_sha256 mismatch in {model_dir}: {actual_sha} != {expected_sha}")

    try:
        from learning.v2_policy import load_team_v2  # type: ignore

        policy, loaded_meta = load_team_v2(model_dir)
        return policy, loaded_meta, actual_sha
    except ImportError:
        with np.load(params_path, allow_pickle=False) as z:
            params = {k: z[k].astype(np.float32, copy=True) for k in z.files}
        return StandalonePolicyV2(params, manifest), manifest, actual_sha


def make_random_chooser(episode_seed: int, *, masked: bool = False) -> Callable[[np.ndarray, int], np.ndarray]:
    def _choose(obs: np.ndarray, tick: int) -> np.ndarray:
        seq = np.random.SeedSequence([int(episode_seed), int(tick)])
        rng = np.random.Generator(np.random.PCG64(seq))
        if not masked:
            return rng.integers(0, ACTION_COUNT, size=4, dtype=np.int32)
        mask = _action_mask_from_obs_v2(obs)
        out = np.zeros(4, dtype=np.int32)
        for a in range(4):
            valid = np.flatnonzero(mask[a])
            out[a] = int(valid[rng.integers(0, len(valid))]) if len(valid) else 0
        return out

    return _choose


def run_single_episode(
    *,
    replica_id: str,
    arm: str,
    case: dict,
    cooperation: bool,
    policy: Any = None,
    model_sha256: str | None = None,
    masked_random: bool = False,
    verify_replay: bool = True,
) -> dict:
    """Execute one deterministic WorldV2 episode and optionally verify action replay parity."""
    seed = int(case["seed"])
    scenario_id = str(case["scenario_id"])
    difficulty = str(case["difficulty"])
    waves_target = int(case.get("waves_target", 10))
    max_steps = int(case.get("max_steps", waves_target * 30))

    comp_seed = None
    if policy is None:
        comp_seed = derived_random_seed(replica_id, case["case_id"], seed, masked=masked_random)
        chooser = make_random_chooser(comp_seed, masked=masked_random)
    else:
        if hasattr(policy, "reset_state"):
            policy.reset_state()

        def chooser(obs: np.ndarray, tick: int) -> np.ndarray:
            return np.asarray(policy.act(obs, world_seed=seed, tick=tick), dtype=np.int32)

    world = WorldV2(
        seed,
        cooperation=cooperation,
        scenario_id=scenario_id,
        difficulty=difficulty,
        waves_target=waves_target,
        max_steps=max_steps,
    )
    digest = hashlib.sha256()
    raw_actions_log: list[list[int]] = []

    while not world.done:
        obs = world.observe()
        acts = chooser(obs, world.tick)
        row = [int(x) for x in acts]
        digest.update(pack("<4i", *row))
        raw_actions_log.append(row)
        world.step(row, record_events=False)

    metrics = world.metrics()
    actions_sha = digest.hexdigest()

    replay_verified = False
    if verify_replay:
        w_rep = WorldV2(
            seed,
            cooperation=cooperation,
            scenario_id=scenario_id,
            difficulty=difficulty,
            waves_target=waves_target,
            max_steps=max_steps,
        )
        rep_digest = hashlib.sha256()
        for row in raw_actions_log:
            rep_digest.update(pack("<4i", *row))
            w_rep.step(row, record_events=False)
        if rep_digest.hexdigest() != actions_sha or w_rep.metrics() != metrics:
            raise AssertionError(f"Replay mismatch on {replica_id}/{arm}/{case['case_id']}")
        replay_verified = True

    total_live = metrics["total_live_ticks"]
    no_effect_rate = (metrics["total_invalid_actions"] / total_live) if total_live > 0 else 0.0

    return {
        "replica": replica_id,
        "arm": arm,
        "case_id": case["case_id"],
        "group": case["group"],
        "scenario_id": scenario_id,
        "difficulty": difficulty,
        "waves_target": waves_target,
        "max_steps": max_steps,
        "seed": seed,
        "cooperation": cooperation,
        "world_revision": WORLD_REVISION_V2,
        "model_sha256": model_sha256,
        "comparator_seed": comp_seed,
        "valid": True,
        "replay_verified": replay_verified,
        "actions_sha256": actions_sha,
        "steps": metrics["steps"],
        "end_reason": metrics["end_reason"],
        "won": metrics["won"],
        "waves_cleared": metrics["waves_cleared"],
        "wave_fraction": metrics["wave_fraction"],
        "all_alive_steps": metrics["all_alive_steps"],
        "alive_end": metrics["alive_end"],
        "final_hp_normalized": metrics["final_hp_normalized"],
        "first_death_tick": metrics["first_death_tick"],
        "death_causes": metrics["death_causes"],
        "total_live_ticks": total_live,
        "total_invalid_actions": metrics["total_invalid_actions"],
        "no_effect_rate": no_effect_rate,
        "total_gathered": metrics["total_gathered"],
        "total_eaten": metrics["total_eaten"],
        "total_kills": metrics["total_kills"],
        "total_enemy_damage": metrics["total_enemy_damage"],
        "transfer_attempts": metrics["transfer_attempts"],
        "transfer_units": metrics["transfer_units"],
        "needful_transfers": metrics["needful_transfers"],
        "interaction_matrix_4x4": metrics["interaction_matrix_4x4"],
        "actions_attempted": metrics["actions_attempted"],
        "actions_applied": metrics["actions_applied"],
    }


def _sign_test_one_sided_positive(deltas: list[float]) -> float:
    """Exact unilateral sign test H1: P(delta > 0) > 0.5. Ties count as non-positive."""
    n = len(deltas)
    if n == 0:
        return 1.0
    pos = sum(1 for d in deltas if d > 0.0)
    return sum(math.comb(n, k) for k in range(pos, n + 1)) / (2**n)


def _paired_bootstrap_ci(deltas: list[float], *, n_boot: int = 2000, seed: int = 2026002) -> list[float] | None:
    if not deltas:
        return None
    if len(deltas) == 1:
        return [deltas[0], deltas[0]]
    rng = np.random.Generator(np.random.PCG64(seed))
    arr = np.asarray(deltas, dtype=np.float64)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return [float(lo), float(hi)]


def summarize_group(planned_count: int, episodes: list[dict]) -> dict:
    valid = len(episodes)
    missing = planned_count - valid
    wins = sum(1 for e in episodes if e["won"])
    death_totals = {"enemy": 0, "hunger": 0, "other": 0}
    mat = [[0] * 4 for _ in range(4)]
    for e in episodes:
        for k in death_totals:
            death_totals[k] += int(e["death_causes"].get(k, 0))
        for i in range(4):
            for j in range(4):
                mat[i][j] += int(e["interaction_matrix_4x4"][i][j])

    waves = [e["waves_cleared"] for e in episodes]
    total_live = sum(e["total_live_ticks"] for e in episodes)
    total_inv = sum(e["total_invalid_actions"] for e in episodes)
    t_att = sum(e["transfer_attempts"] for e in episodes)
    t_eff = sum(e["transfer_units"] for e in episodes)
    t_need = sum(e["needful_transfers"] for e in episodes)

    return {
        "planned": planned_count,
        "valid": valid,
        "missing": missing,
        "wins": wins,
        "win_rate": (wins / valid) if valid else None,
        "win_rate_bounds": [wins / planned_count, (wins + missing) / planned_count] if planned_count else [0.0, 0.0],
        "mean_waves": mean(waves) if valid else None,
        "std_waves": stdev(waves) if valid >= 2 else 0.0,
        "ci95_waves_bootstrap": _paired_bootstrap_ci([float(w) for w in waves]),
        "max_waves": max(waves) if valid else None,
        "mean_survivors": mean(e["alive_end"] for e in episodes) if valid else None,
        "mean_all_alive_steps": mean(e["all_alive_steps"] for e in episodes) if valid else None,
        "mean_duration": mean(e["steps"] for e in episodes) if valid else None,
        "no_effect_rate": (total_inv / total_live) if total_live > 0 else None,
        "death_causes": death_totals,
        "transfer_attempts": t_att,
        "transfer_units": t_eff,
        "needful_transfers": t_need,
        "needful_ratio": (t_need / t_eff) if t_eff > 0 else None,
        "interaction_matrix_4x4": mat,
    }


def paired_contrast(left_eps: dict[str, dict], right_eps: dict[str, dict], case_ids: list[str]) -> dict:
    common = [cid for cid in case_ids if cid in left_eps and cid in right_eps]
    if not common:
        return {"planned_pairs": len(case_ids), "valid_pairs": 0, "mean_delta_waves": None}
    dw = [left_eps[c]["waves_cleared"] - right_eps[c]["waves_cleared"] for c in common]
    ds = [left_eps[c]["alive_end"] - right_eps[c]["alive_end"] for c in common]
    dn = [left_eps[c]["no_effect_rate"] - right_eps[c]["no_effect_rate"] for c in common]
    return {
        "planned_pairs": len(case_ids),
        "valid_pairs": len(common),
        "mean_delta_waves": mean(dw),
        "ci95_delta_waves": _paired_bootstrap_ci([float(x) for x in dw]),
        "mean_delta_survivors": mean(ds),
        "mean_delta_no_effect": mean(dn),
    }


def evaluate_candidates(
    *,
    cases: list[dict],
    replicas: list[dict],
    out_dir: Path | None = None,
    verify_replay: bool = True,
) -> dict:
    """Evaluate all mandatory comparators across replicas on the provided cases."""
    t_cpu0 = process_time()
    t_wall0 = monotonic()
    episodes: list[dict] = []

    groups: dict[str, list[dict]] = {}
    for c in cases:
        groups.setdefault(c["group"], []).append(c)
    group_order = [*sorted(groups.keys()), "all"]

    summaries: dict[str, dict] = {}
    contrasts: dict[str, dict] = {}
    primary_deltas: list[float] = []
    coop_ablation_deltas: list[float] = []
    coop_needful_ok = 0
    coop_above_random = 0

    for rep in replicas:
        rid = str(rep["replica_id"])
        arm_specs: list[tuple[str, Any, bool, str | None, bool]] = []
        arm_specs.append(("random_uniform", None, True, None, False))

        has_masking = False
        g0_pol, _, g0_sha = load_champion_policy(Path(rep["g0_model"]))
        sel_pol, sel_meta, sel_sha = load_champion_policy(Path(rep["selected_model"]))
        has_masking = bool(sel_meta.get("action_masking", False))
        if has_masking:
            arm_specs.append(("random_masked", None, True, None, True))
        arm_specs.append(("g0", g0_pol, True, g0_sha, False))
        arm_specs.append(("selected", sel_pol, True, sel_sha, False))
        arm_specs.append(("ablation", sel_pol, False, sel_sha, False))

        if rep.get("nocoop_model"):
            nc_pol, _, nc_sha = load_champion_policy(Path(rep["nocoop_model"]))
            arm_specs.append(("nocoop", nc_pol, False, nc_sha, False))

        by_arm: dict[str, dict[str, dict]] = {}
        for arm_name, pol, coop, sha, is_masked in arm_specs:
            arm_map: dict[str, dict] = {}
            for case in cases:
                ep = run_single_episode(
                    replica_id=rid,
                    arm=arm_name,
                    case=case,
                    cooperation=coop,
                    policy=pol,
                    model_sha256=sha,
                    masked_random=is_masked,
                    verify_replay=verify_replay,
                )
                episodes.append(ep)
                arm_map[case["case_id"]] = ep
            by_arm[arm_name] = arm_map

        summaries[rid] = {}
        contrasts[rid] = {}
        for gname in group_order:
            gcases = cases if gname == "all" else groups[gname]
            gids = [c["case_id"] for c in gcases]
            summaries[rid][gname] = {
                arm_name: summarize_group(len(gids), [by_arm[arm_name][cid] for cid in gids if cid in by_arm[arm_name]])
                for arm_name in by_arm
            }
            c_map = {
                "selected_minus_random_uniform": paired_contrast(by_arm["selected"], by_arm["random_uniform"], gids),
                "selected_minus_g0": paired_contrast(by_arm["selected"], by_arm["g0"], gids),
                "selected_minus_ablation": paired_contrast(by_arm["selected"], by_arm["ablation"], gids),
            }
            if "random_masked" in by_arm:
                c_map["selected_minus_random_masked"] = paired_contrast(by_arm["selected"], by_arm["random_masked"], gids)
            if "nocoop" in by_arm:
                c_map["nocoop_minus_ablation"] = paired_contrast(by_arm["nocoop"], by_arm["ablation"], gids)
            contrasts[rid][gname] = c_map

        base_key = "known_base_normal" if "known_base_normal" in groups else "all"
        pd = contrasts[rid][base_key]["selected_minus_random_uniform"]["mean_delta_waves"]
        if pd is not None:
            primary_deltas.append(float(pd))
        ad = contrasts[rid]["all"]["selected_minus_ablation"]["mean_delta_waves"]
        if ad is not None:
            coop_ablation_deltas.append(float(ad))

        s_sel = summaries[rid]["all"]["selected"]
        s_rnd = summaries[rid]["all"]["random_uniform"]
        if s_sel["transfer_units"] > s_rnd["transfer_units"]:
            coop_above_random += 1
        if (s_sel["needful_ratio"] or 0.0) > (s_rnd["needful_ratio"] or 0.0):
            coop_needful_ok += 1

    n_rep = len(replicas)
    primary_mean = mean(primary_deltas) if primary_deltas else None
    primary_pos = sum(1 for d in primary_deltas if d > 0.0)
    sign_p = _sign_test_one_sided_positive(primary_deltas)
    confirmatory_pass = (n_rep == 5) and (primary_pos == 5) and (primary_mean is not None and primary_mean >= 0.5)

    coop_c1 = coop_above_random > (n_rep / 2)
    coop_c2 = coop_needful_ok > (n_rep / 2)
    coop_c3 = sum(1 for d in coop_ablation_deltas if d > 0.0) > (n_rep / 2)
    coop_c4 = bool(coop_ablation_deltas) and (mean(coop_ablation_deltas) > 0.0)

    results = {
        "schema_version": 2,
        "world_revision": WORLD_REVISION_V2,
        "replica_count": n_rep,
        "case_count": len(cases),
        "total_episodes": len(episodes),
        "cpu_seconds": process_time() - t_cpu0,
        "wall_seconds": monotonic() - t_wall0,
        "summaries": summaries,
        "contrasts": contrasts,
        "primary_test": {
            "contrast": "selected_minus_random_uniform",
            "group": "known_base_normal" if "known_base_normal" in groups else "all",
            "deltas_by_replica": primary_deltas,
            "positive_replicas": primary_pos,
            "mean_delta_waves": primary_mean,
            "median_delta_waves": median(primary_deltas) if primary_deltas else None,
            "min_delta_waves": min(primary_deltas) if primary_deltas else None,
            "max_delta_waves": max(primary_deltas) if primary_deltas else None,
            "exact_sign_test_p_one_sided": sign_p,
            "confirmatory_criterion_met": confirmatory_pass,
        },
        "cooperation_assessment": {
            "C1_above_random_majority": coop_c1,
            "C2_higher_needful_ratio_majority": coop_c2,
            "C3_positive_ablation_majority": coop_c3,
            "C4_positive_mean_ablation_delta": coop_c4,
            "learned_cooperation_demonstrated": coop_c1 and coop_c2 and coop_c3 and coop_c4,
            "ablation_deltas_by_replica": coop_ablation_deltas,
        },
    }

    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        ep_path = out_dir / "episodios.jsonl"
        ep_lines = "\n".join(json.dumps(e, ensure_ascii=False, allow_nan=False) for e in episodes) + "\n"
        ep_path.write_text(ep_lines, encoding="utf-8")
        results["episodes_sha256"] = sha256_file(ep_path)
        res_path = out_dir / "resultados.json"
        res_path.write_text(json.dumps(results, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent holdout evaluator for Unscripted v2.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--cases", type=Path, required=True, help="Path to holdout_002_cases.json")
    parser.add_argument("--manifest", type=Path, required=True, help="JSON listing replicas with g0_model, selected_model, optional nocoop_model")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for episodios.jsonl and resultados.json")
    parser.add_argument("--skip-commitment-check", action="store_true", help="Only for synthetic temp test cases")
    args = parser.parse_args(argv)

    if not args.skip_commitment_check:
        piloto = check_piloto_001_intact(args.root)
        if not piloto["ok"]:
            raise RuntimeError(f"piloto-001 integrity failed: {piloto['errors']}")
        holdout = check_holdout_commitment(args.root)
        if not holdout["ok"]:
            raise RuntimeError(f"holdout_002 commitment check failed: {holdout['errors']}")

    cases = json.loads(args.cases.read_text(encoding="utf-8"))["cases"]
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    results = evaluate_candidates(cases=cases, replicas=manifest["replicas"], out_dir=args.out, verify_replay=True)
    print(f"Evaluated {results['total_episodes']} episodes across {results['replica_count']} replica(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
