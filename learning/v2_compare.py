"""Deterministic v2 episode rollouts, fitness_v2 scoring, and side-by-side synchronized comparisons.

Supports TeamPolicyV2, uniform random ("random"), and sensory-masked random ("random_masked")
over identical WorldV2 initial conditions without touching any v1 files or holdout data.
"""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
import json
from pathlib import Path
import struct
from typing import Any

import numpy as np

from world.v2 import (
    ACTION_NAMES,
    AGENT_NAMES,
    DEFAULT_WAVES_TARGET,
    HEIGHT,
    OBS_NAMES_V2,
    WIDTH,
    WORLD_REVISION_V2,
    WorldV2,
)

from .v2_policy import (
    ACT_DIM_V2,
    AGENTS,
    RNG_RANDOM_BASELINE,
    TeamPolicyV2,
    load_team_v2,
    valid_mask_from_obs_v2,
)


def compute_fitness_v2(metrics: Mapping[str, Any], *, profile: str = "ecological_v2") -> float:
    """Continuous ecological team fitness with ZERO direct reward for give_food (anti-reward-hacking)."""
    waves_target = max(1.0, float(metrics["waves_target"]))
    max_steps = max(1.0, float(metrics["max_steps"]))

    progress = (float(metrics["waves_cleared"]) + float(metrics["wave_fraction"])) / waves_target
    individual_survival = sum(float(t) for t in metrics["alive_ticks_by_agent"]) / (4.0 * max_steps)
    squad_cohesion = float(metrics["all_alive_steps"]) / max_steps
    end_survivors = float(metrics["alive_end"]) / 4.0

    if profile == "strict_waves_v2":
        return (
            0.55 * progress
            + 0.20 * individual_survival
            + 0.15 * squad_cohesion
            + 0.10 * end_survivors
        )

    final_hp = sum(float(h) for h in metrics["final_hp_normalized"]) / 4.0
    gathered_term = min(1.0, float(metrics["total_gathered"]) / 16.0)
    eaten_term = min(1.0, float(metrics["total_eaten"]) / 16.0)
    metabolic_vitality = 0.5 * (gathered_term + eaten_term)
    active_defense = min(1.0, float(metrics["total_enemy_damage"]) / 180.0)
    live_ticks = max(1.0, float(metrics["total_live_ticks"]))
    invalid_rate = float(metrics["total_invalid_actions"]) / live_ticks

    return (
        0.40 * progress
        + 0.22 * individual_survival
        + 0.15 * squad_cohesion
        + 0.10 * end_survivors
        + 0.05 * final_hp
        + 0.05 * metabolic_vitality
        + 0.05 * active_defense
        - 0.04 * invalid_rate
    )


def random_actions_v2(
    obs: np.ndarray,
    *,
    world_seed: int,
    tick: int,
    masked: bool = False,
) -> np.ndarray:
    """Deterministic uniform random actions (or masked random actions) for a given (world_seed, tick)."""
    seed_nonneg = int(world_seed) if int(world_seed) >= 0 else (int(world_seed) & 0xFFFFFFFF)
    seq = np.random.SeedSequence(seed_nonneg, spawn_key=(RNG_RANDOM_BASELINE, int(tick)))
    rng = np.random.Generator(np.random.PCG64(seq))
    if not masked:
        return rng.integers(0, ACT_DIM_V2, size=AGENTS, dtype=np.int32)

    mask = valid_mask_from_obs_v2(obs)
    u = rng.random(AGENTS)
    actions = np.zeros(AGENTS, dtype=np.int32)
    for agent in range(AGENTS):
        valid_idx = np.nonzero(mask[agent])[0]
        pick = min(len(valid_idx) - 1, int(u[agent] * len(valid_idx)))
        actions[agent] = int(valid_idx[pick])
    return actions


def evaluate_random_fast(
    cases: list[dict[str, Any]],
    *,
    masked: bool = False,
    fitness_profile: str = "ecological_v2",
) -> dict[str, Any]:
    """Fast headless evaluation of uniform or masked random policy over validation cases."""
    if not cases:
        raise ValueError("cases must not be empty")
    waves_list: list[int] = []
    wins = 0
    survivors_list: list[int] = []
    steps_list: list[int] = []
    fitness_list: list[float] = []
    total_invalid = 0
    total_live = 0

    for case in cases:
        c = normalize_case_v2(case)
        world = WorldV2(
            seed=c["seed"],
            cooperation=c["cooperation"],
            scenario_id=c["scenario_id"],
            difficulty=c["difficulty"],
            waves_target=c["waves_target"],
            max_steps=c["max_steps"],
        )
        wseed = c["seed"]
        while not world.done:
            tick = world.tick
            obs = world.observe()
            act = random_actions_v2(obs, world_seed=wseed, tick=tick, masked=masked)
            world.step(act, record_events=False)
        m = world.metrics()
        waves_list.append(int(m["waves_cleared"]))
        if m["won"]:
            wins += 1
        survivors_list.append(int(m["alive_end"]))
        steps_list.append(int(m["steps"]))
        fitness_list.append(compute_fitness_v2(m, profile=fitness_profile))
        total_invalid += int(m["total_invalid_actions"])
        total_live += int(m["total_live_ticks"])

    n = float(len(cases))
    return {
        "wavesMean": round(sum(waves_list) / n, 4),
        "winRate": round(wins / n, 4),
        "survivorsMean": round(sum(survivors_list) / n, 4),
        "durationMean": round(sum(steps_list) / n, 2),
        "fitnessMean": round(sum(fitness_list) / n, 4),
        "invalidRate": round(total_invalid / max(1, total_live), 4),
    }


def normalize_case_v2(case: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize snake_case or camelCase episode case dict."""
    if "seed" not in case or case["seed"] is None:
        raise ValueError("case requires an integer seed")
    seed = int(case["seed"])
    if not 0 <= seed < 2**32:
        seed = seed & 0xFFFFFFFF
    scenario_id = str(case.get("scenario_id") or case.get("scenarioId") or "base")
    difficulty = str(case.get("difficulty") or "normal")
    waves_target = int(case.get("waves_target") or case.get("wavesTarget") or DEFAULT_WAVES_TARGET)
    cooperation = bool(case["cooperation"]) if "cooperation" in case else True
    raw_max_steps = case.get("max_steps", case.get("maxSteps"))
    max_steps = None if raw_max_steps is None else int(raw_max_steps)
    return {
        "seed": seed,
        "scenario_id": scenario_id,
        "difficulty": difficulty,
        "waves_target": waves_target,
        "cooperation": cooperation,
        "max_steps": max_steps,
    }


def rollout_episode(
    policy_or_random: TeamPolicyV2 | str,
    case: Mapping[str, Any],
    *,
    include_neural: bool = True,
    inspect_agent_id: int | None = None,
    random_seed_offset: int = 0,
) -> dict[str, Any]:
    """Execute a deterministic WorldV2 episode returning schemaVersion 2 trace, metrics, and actionsSha256."""
    if isinstance(policy_or_random, TeamPolicyV2):
        policy: TeamPolicyV2 | None = policy_or_random.copy()
        policy.reset_state()
        policy_kind = "neural"
        masked_random = False
    elif policy_or_random == "random":
        policy = None
        policy_kind = "random"
        masked_random = False
    elif policy_or_random == "random_masked":
        policy = None
        policy_kind = "random_masked"
        masked_random = True
    else:
        raise ValueError("policy_or_random must be a TeamPolicyV2, 'random', or 'random_masked'")

    c = normalize_case_v2(case)
    seed = c["seed"]
    eff_seed = (seed + int(random_seed_offset)) & 0xFFFFFFFF

    world = WorldV2(
        seed=seed,
        cooperation=c["cooperation"],
        scenario_id=c["scenario_id"],
        difficulty=c["difficulty"],
        waves_target=c["waves_target"],
        max_steps=c["max_steps"],
    )

    frame0 = world.snapshot()
    frame0["rawActions"] = None
    frames: list[dict[str, Any]] = [frame0]
    all_raw_actions: list[list[int]] = []
    digest = sha256()

    while not world.done:
        obs_tick = world.tick
        obs = world.observe()
        if policy is not None:
            decision = policy.decide(obs, world_seed=eff_seed, tick=obs_tick)
            actions_arr = decision.actions
        else:
            decision = None
            actions_arr = random_actions_v2(obs, world_seed=eff_seed, tick=obs_tick, masked=masked_random)

        raw_actions = [int(a) for a in actions_arr.tolist()]
        digest.update(struct.pack("<4i", *raw_actions))
        all_raw_actions.append(raw_actions)

        world.step(raw_actions, record_events=True)
        snap = world.snapshot()
        snap["rawActions"] = raw_actions

        if decision is not None and include_neural:
            for agent_snap in snap["agents"]:
                aid = agent_snap["id"]
                dec_obj = agent_snap.get("decision")
                if dec_obj is None:
                    continue
                if inspect_agent_id is not None and aid != inspect_agent_id:
                    continue
                dec_obj["neural"] = {
                    "input": obs[aid].tolist(),
                    "layers": [
                        decision.h1[aid].tolist(),
                        decision.h2[aid].tolist(),
                    ],
                    "output": decision.logits[aid].tolist(),
                    "outputKind": "logits",
                    "probabilities": (
                        decision.probabilities[aid].tolist()
                        if decision.probabilities is not None
                        else None
                    ),
                }

        frames.append(snap)

    m = world.metrics()
    fitness = compute_fitness_v2(m)
    live_ticks = max(1, int(m["total_live_ticks"]))

    result = {
        "status": "finished",
        "terminalTick": m["steps"],
        "steps": m["steps"],
        "terminationReason": m["end_reason"],
        "wavesCompleted": m["waves_cleared"],
        "wavesReached": m["waves_cleared"],
        "waves": m["waves_cleared"],
        "wavesTarget": m["waves_target"],
        "waveFraction": m["wave_fraction"],
        "survivors": m["alive_end"],
        "allAliveSteps": m["all_alive_steps"],
        "victory": m["won"],
        "won": m["won"],
        "fitnessV2": round(fitness, 6),
        "totalGathered": m["total_gathered"],
        "totalEaten": m["total_eaten"],
        "totalKills": m["total_kills"],
        "totalEnemyDamage": m["total_enemy_damage"],
        "transferAttempts": m["transfer_attempts"],
        "transferUnits": m["transfer_units"],
        "needfulTransfers": m["needful_transfers"],
        "totalInvalidActions": m["total_invalid_actions"],
        "totalLiveTicks": m["total_live_ticks"],
        "invalidRate": round(m["total_invalid_actions"] / float(live_ticks), 6),
        "deathCauses": m["death_causes"],
        "firstDeathTick": m["first_death_tick"],
        "interactionMatrix4x4": m["interaction_matrix_4x4"],
    }

    return {
        "schemaVersion": 2,
        "source": "replay",
        "worldRevision": WORLD_REVISION_V2,
        "seed": seed,
        "scenarioId": c["scenario_id"],
        "difficulty": c["difficulty"],
        "episodeMeta": {
            "seed": seed,
            "scenarioId": c["scenario_id"],
            "difficulty": c["difficulty"],
            "wavesTarget": c["waves_target"],
            "cooperation": c["cooperation"],
            "maxSteps": world.max_steps,
            "policyKind": policy_kind,
            "architecture": policy.architecture if policy is not None else None,
            "selectionRule": policy.selection_rule if policy is not None else policy_kind,
            "temperature": policy.temperature if (policy is not None and policy.selection_rule == "boltzmann_seeded") else None,
            "actionMasking": policy.action_masking if policy is not None else masked_random,
        },
        "width": WIDTH,
        "height": HEIGHT,
        "wavesTarget": c["waves_target"],
        "agentNames": list(AGENT_NAMES),
        "actionNames": list(ACTION_NAMES),
        "obsNames": list(OBS_NAMES_V2),
        "frames": frames,
        "rawActions": all_raw_actions,
        "result": result,
        "metrics": m,
        "actionsSha256": digest.hexdigest(),
    }


def _resolve_comparison_side(
    spec: Mapping[str, Any] | TeamPolicyV2 | str,
    base_cooperation: bool,
) -> tuple[TeamPolicyV2 | str, str, bool]:
    """Resolve a comparison side specification into (policy_or_random, label, effective_cooperation)."""
    if isinstance(spec, TeamPolicyV2):
        return spec, f"Política ({spec.architecture})", base_cooperation
    if isinstance(spec, str):
        if spec not in ("random", "random_masked"):
            raise ValueError(f"Unsupported string policy spec: {spec}")
        lbl = "Azar enmascarado" if spec == "random_masked" else "Decisiones al azar"
        return spec, lbl, base_cooperation
    if not isinstance(spec, Mapping):
        raise ValueError("side spec must be a dict, TeamPolicyV2, or 'random'/'random_masked'")

    kind = str(spec.get("kind") or "champion").strip()
    eff_coop = bool(spec["cooperation"]) if "cooperation" in spec else (False if kind == "ablation" else base_cooperation)

    if kind == "random" or spec.get("policy") == "random":
        return "random", str(spec.get("label") or "Decisiones al azar"), eff_coop
    if kind == "random_masked" or spec.get("policy") == "random_masked":
        return "random_masked", str(spec.get("label") or "Azar enmascarado"), eff_coop

    if isinstance(spec.get("policy"), TeamPolicyV2):
        pol: TeamPolicyV2 = spec["policy"]
        default_lbl = f"Modelo ({pol.architecture})" + (" · Sin cooperación" if kind == "ablation" else "")
        return pol, str(spec.get("label") or default_lbl), eff_coop

    model_dir_raw = spec.get("modelDir") or spec.get("model_dir")
    if model_dir_raw is not None:
        model_dir = Path(model_dir_raw)
        pol, manifest = load_team_v2(model_dir)
        gen_num = manifest.get("generation", "?")
        default_lbl = f"Generación {gen_num}" + (" · Sin cooperación" if kind == "ablation" else "")
        return pol, str(spec.get("label") or default_lbl), eff_coop

    exp_dir_raw = spec.get("expDir") or spec.get("exp_dir")
    exp_id = spec.get("experimentId") or spec.get("experiment_id")
    if exp_dir_raw is not None:
        exp_dir = Path(exp_dir_raw)
    elif exp_id is not None:
        runs_root = Path(spec.get("runsRoot") or (Path(__file__).resolve().parents[1] / "runs"))
        cand_dir = runs_root / str(exp_id)
        if not cand_dir.is_dir() and not str(exp_id).startswith("exp-"):
            cand_dir = runs_root / f"exp-{exp_id}"
        exp_dir = cand_dir
    else:
        raise ValueError("Comparison spec requires 'policy', 'modelDir', 'expDir', 'experimentId', or kind='random'")

    gen_raw = spec.get("generation")
    if gen_raw is None:
        manifest_path = exp_dir / "manifest.json"
        if manifest_path.is_file():
            exp_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            gen = exp_manifest.get("bestHistoricalGen")
            if gen is None:
                completed = int(exp_manifest.get("generationsCompleted", 1))
                gen = max(0, completed - 1)
        else:
            champ_dirs = sorted((exp_dir / "champions").glob("gen-*"))
            if not champ_dirs:
                raise FileNotFoundError(f"No champions found in {exp_dir}")
            gen = int(champ_dirs[-1].name.split("-")[-1])
    else:
        gen = int(gen_raw)

    champ_dir = exp_dir / "champions" / f"gen-{gen:04d}"
    pol, _ = load_team_v2(champ_dir)
    suffix = " · Ablación (sin cooperación)" if kind == "ablation" else ""
    default_lbl = f"Generación {gen}{suffix}"
    return pol, str(spec.get("label") or default_lbl), eff_coop


def rollout_comparison(
    left_spec: Mapping[str, Any] | TeamPolicyV2 | str,
    right_spec: Mapping[str, Any] | TeamPolicyV2 | str,
    case: Mapping[str, Any],
) -> dict[str, Any]:
    """Run two policies/comparators on the EXACT same case (seed, scenario_id, difficulty, waves_target)."""
    c = normalize_case_v2(case)
    base_coop = c["cooperation"]

    left_policy, left_label, left_coop = _resolve_comparison_side(left_spec, base_coop)
    right_policy, right_label, right_coop = _resolve_comparison_side(right_spec, base_coop)

    include_neural = bool(case.get("include_neural", case.get("includeNeural", True)))
    inspect_agent_id = case.get("inspect_agent_id", case.get("inspectAgentId"))

    left_case = {**c, "cooperation": left_coop}
    right_case = {**c, "cooperation": right_coop}

    left_trace = rollout_episode(
        left_policy,
        left_case,
        include_neural=include_neural,
        inspect_agent_id=inspect_agent_id,
    )
    right_trace = rollout_episode(
        right_policy,
        right_case,
        include_neural=include_neural,
        inspect_agent_id=inspect_agent_id,
    )

    left_trace["sideLabel"] = left_label
    right_trace["sideLabel"] = right_label

    lr = left_trace["result"]
    rr = right_trace["result"]

    summary_diff = {
        "leftLabel": left_label,
        "rightLabel": right_label,
        "leftCooperation": left_coop,
        "rightCooperation": right_coop,
        "wavesLeft": lr["wavesCompleted"],
        "wavesRight": rr["wavesCompleted"],
        "wavesDelta": rr["wavesCompleted"] - lr["wavesCompleted"],
        "survivorsLeft": lr["survivors"],
        "survivorsRight": rr["survivors"],
        "survivorsDelta": rr["survivors"] - lr["survivors"],
        "ticksLeft": lr["terminalTick"],
        "ticksRight": rr["terminalTick"],
        "ticksDelta": rr["terminalTick"] - lr["terminalTick"],
        "fitnessLeft": lr["fitnessV2"],
        "fitnessRight": rr["fitnessV2"],
        "fitnessDelta": round(rr["fitnessV2"] - lr["fitnessV2"], 6),
        "gatheredLeft": lr["totalGathered"],
        "gatheredRight": rr["totalGathered"],
        "gatheredDelta": rr["totalGathered"] - lr["totalGathered"],
        "eatenLeft": lr["totalEaten"],
        "eatenRight": rr["totalEaten"],
        "eatenDelta": rr["totalEaten"] - lr["totalEaten"],
        "killsLeft": lr["totalKills"],
        "killsRight": rr["totalKills"],
        "killsDelta": rr["totalKills"] - lr["totalKills"],
        "transfersLeft": lr["transferUnits"],
        "transfersRight": rr["transferUnits"],
        "transfersDelta": rr["transferUnits"] - lr["transferUnits"],
        "needfulTransfersLeft": lr["needfulTransfers"],
        "needfulTransfersRight": rr["needfulTransfers"],
        "needfulTransfersDelta": rr["needfulTransfers"] - lr["needfulTransfers"],
        "invalidRateLeft": lr["invalidRate"],
        "invalidRateRight": rr["invalidRate"],
        "invalidRateDelta": round(rr["invalidRate"] - lr["invalidRate"], 6),
        "leftVictory": lr["victory"],
        "rightVictory": rr["victory"],
        "identicalActions": left_trace["actionsSha256"] == right_trace["actionsSha256"],
    }

    return {
        "seed": c["seed"],
        "scenarioId": c["scenario_id"],
        "difficulty": c["difficulty"],
        "wavesTarget": c["waves_target"],
        "leftTrace": left_trace,
        "rightTrace": right_trace,
        "summaryDiff": summary_diff,
    }
