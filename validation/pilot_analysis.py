"""Frozen comparison and independent summaries for the exploratory pilot."""
import hashlib
from statistics import mean

import numpy as np


SCENARIOS = {"base": 0, "sparse": 1, "rush": 2}
HORIZON = 300
ACTION_COUNT = 10


def random_seed(replica_seed, scenario, world_seed):
    key = f"unscripted/pilot/v1/uniform/{replica_seed}/{SCENARIOS[scenario]}/{world_seed}"
    return int.from_bytes(hashlib.sha256(key.encode("ascii")).digest()[:16], "big")


def random_actions(episode_seed, observed_tick):
    seed = np.random.SeedSequence([episode_seed, observed_tick])
    generator = np.random.Generator(np.random.PCG64(seed))
    return generator.integers(0, ACTION_COUNT, size=4, dtype=np.int32)


def auxiliary(record):
    progress = (record["waves_cleared"] + record["wave_fraction"]) / 10
    survival = record["all_alive_steps"] / HORIZON
    health = sum(record["final_hp_normalized"]) / 4
    return 0.60 * progress + 0.30 * survival + 0.10 * health


def champion_rank(generation, records):
    if len(records) != 4 or any(row["end_reason"] not in ("extinction", "horizon") for row in records):
        raise ValueError("champion ranking requires the four completed validation cases")
    return sum(row["won"] for row in records), mean(map(auxiliary, records)), -generation


def audit_snapshots(frames):
    """Derive episode quantities from post-step World snapshots, including tick 0."""
    if len(frames) < 2 or not frames[-1]["done"]:
        raise ValueError("a complete episode with an initial frame is required")
    cleared = 0
    all_alive = 0
    live_ids = set(range(4))
    first_death = None
    attempts = 0
    transfers = 0
    food_given = 0
    terminal = None

    for tick, frame in enumerate(frames):
        if frame["tick"] != tick or frame["done"] != (tick == len(frames) - 1):
            raise ValueError("ticks or terminal marker inconsistent")
        agents = frame["agents"]
        if [agent["id"] for agent in agents] != list(range(4)):
            raise ValueError("unexpected protagonist order")
        if any(agent["alive"] != (agent["hp"] > 0) or not 0 <= agent["hp"] <= 100 for agent in agents):
            raise ValueError("health and life markers inconsistent")
        now_alive = {agent["id"] for agent in agents if agent["alive"]}
        if tick == 0:
            if now_alive != live_ids or frame["events"] or frame["wavesCompleted"] != 0:
                raise ValueError("invalid initial frame")
            continue

        deaths = []
        wave_events = []
        end_events = []
        for event in frame["events"]:
            kind = event["type"]
            if kind == "death" and event["target"]["type"] == "agent":
                deaths.append(event["target"]["id"])
            elif kind == "wave_end":
                wave_events.append(event["payload"]["wave"])
            elif kind == "end":
                end_events.append(event["payload"])
            elif kind == "give_attempt":
                attempts += 1
            elif kind == "give":
                transfers += 1
                food_given += event["payload"]["amount"]

        if len(deaths) != len(set(deaths)) or set(deaths) != live_ids - now_alive or not now_alive <= live_ids:
            raise ValueError("death events disagree with protagonist states")
        if deaths and first_death is None:
            first_death = tick
        live_ids = now_alive
        all_alive += len(live_ids) == 4

        expected_waves = [cleared + 1] if tick % 30 == 0 and live_ids else []
        if wave_events != expected_waves:
            raise ValueError("wave closure disagrees with time and survivor states")
        cleared += len(expected_waves)
        if frame["wavesCompleted"] != cleared:
            raise ValueError("completed wave counter disagrees with events")
        if bool(end_events) != frame["done"] or len(end_events) > 1:
            raise ValueError("end event disagrees with terminal marker")
        if frame["done"]:
            terminal = end_events[0]

    tick = frames[-1]["tick"]
    if tick > HORIZON or (live_ids and tick != HORIZON):
        raise ValueError("unexpected terminal tick")
    wave_steps = tick - 30 * cleared
    if not live_ids and tick % 30 == 0:
        wave_steps = 29
    metrics = {
        "steps": tick,
        "end_reason": "horizon" if live_ids else "extinction",
        "won": cleared == 10 and len(live_ids) == 4,
        "waves_cleared": cleared,
        "wave_fraction": wave_steps / 30,
        "all_alive_steps": all_alive,
        "alive_end": len(live_ids),
        "final_hp_normalized": [agent["hp"] / 100 for agent in frames[-1]["agents"]],
    }
    if terminal != metrics:
        raise ValueError("end payload disagrees with independently derived metrics")
    return metrics | {
        "first_death_tick": first_death,
        "give_attempts": attempts,
        "give_effective": transfers,
        "food_given": food_given,
    }


def summarize(planned_cases, observed):
    planned = tuple(planned_cases)
    if not planned or len(set(planned)) != len(planned) or not observed.keys() <= set(planned):
        raise ValueError("invalid plan or unexpected cases")
    episodes = list(observed.values())
    valid = len(episodes)
    wins = sum(row["won"] for row in episodes)
    return {
        "planned": len(planned),
        "valid": valid,
        "wins": wins,
        "win_rate": wins / valid if valid else None,
        "win_rate_bounds": [wins / len(planned), (wins + len(planned) - valid) / len(planned)],
        "mean_waves": mean(row["waves_cleared"] for row in episodes) if valid else None,
        "mean_alive_end": mean(row["alive_end"] for row in episodes) if valid else None,
    }


def paired_waves(planned_cases, left, right):
    planned = tuple(planned_cases)
    if not planned or len(set(planned)) != len(planned) or not (left.keys() | right.keys()) <= set(planned):
        raise ValueError("invalid plan or unexpected cases")
    pairs = [case for case in planned if case in left and case in right]
    difference = mean(left[case]["waves_cleared"] - right[case]["waves_cleared"] for case in pairs) if pairs else None
    return {"planned_pairs": len(planned), "valid_pairs": len(pairs), "mean_delta_waves": difference}
