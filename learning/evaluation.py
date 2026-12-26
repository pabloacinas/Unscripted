"""Headless episodes, work limits, scoring and reproducible action records."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from hashlib import sha256
from math import isfinite
from time import monotonic, process_time

import numpy as np

from world import ACTION_NAMES, MAX_STEPS, World

from .policy import AGENTS, TeamPolicy

GIVE_FOOD = ACTION_NAMES.index("give_food")


@dataclass(frozen=True, slots=True)
class ScenarioCase:
    scenario_id: str
    seed: int
    cooperation: bool = True
    max_steps: int = MAX_STEPS

    def __post_init__(self):
        if not isinstance(self.scenario_id, str) or not self.scenario_id:
            raise ValueError("scenario_id must be a non-empty string")
        if type(self.seed) is not int or not 0 <= self.seed < 2**32:
            raise ValueError("world seed must be an unsigned 32-bit integer")
        if type(self.cooperation) is not bool:
            raise ValueError("cooperation must be a boolean")
        if type(self.max_steps) is not int or not 1 <= self.max_steps <= MAX_STEPS:
            raise ValueError(f"case horizon must be between 1 and {MAX_STEPS}")


@dataclass(slots=True)
class Budget:
    max_steps: int
    max_cpu_seconds: float
    max_wall_seconds: float
    steps: int = field(init=False, default=0)
    _cpu_start: float = field(init=False, default_factory=process_time)
    _wall_start: float = field(init=False, default_factory=monotonic)

    def __post_init__(self):
        if type(self.max_steps) is not int or self.max_steps < 1:
            raise ValueError("budget max_steps must be a positive integer")
        for value in (self.max_cpu_seconds, self.max_wall_seconds):
            if type(value) not in (int, float) or not isfinite(value) or value <= 0:
                raise ValueError("time limits must be positive finite numbers")

    @property
    def cpu_seconds(self) -> float:
        return process_time() - self._cpu_start

    @property
    def wall_seconds(self) -> float:
        return monotonic() - self._wall_start

    def stop_reason(self) -> str | None:
        if self.steps >= self.max_steps:
            return "step_limit"
        if self.cpu_seconds >= self.max_cpu_seconds:
            return "cpu_limit"
        if self.wall_seconds >= self.max_wall_seconds:
            return "wall_limit"
        return None


@dataclass(frozen=True, slots=True)
class EpisodeResult:
    scenario_id: str
    seed: int
    cooperation: bool
    max_steps: int
    steps: int
    end_reason: str
    won: bool
    waves_cleared: int
    wave_fraction: float
    all_alive_steps: int
    alive_end: int
    final_hp_normalized: tuple[float, ...]
    auxiliary_score: float
    actions_sha256: str
    first_death_step: int | None
    actions_attempted: tuple[tuple[int, ...], ...]
    actions_applied: tuple[tuple[int, ...], ...]
    transfer_attempts: int
    transfer_units: int
    transfer_units_by_agent: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Evaluation:
    episodes: tuple[EpisodeResult, ...]
    completed: bool
    stop_reason: str | None = None


def action_bytes(actions: Sequence[int] | np.ndarray) -> bytes:
    """Canonical little-endian int32 bytes for four raw policy indices at one tick."""
    indices = np.asarray(actions)
    if indices.shape != (AGENTS,) or not np.issubdtype(indices.dtype, np.integer):
        raise ValueError("expected four integer action indices")
    if np.any(indices < 0) or np.any(indices >= len(ACTION_NAMES)):
        raise ValueError("action index out of range")
    return indices.astype("<i4", copy=False).tobytes()


def evaluate_team(team: TeamPolicy, cases: Sequence[ScenarioCase], *,
                  budget: Budget | None = None) -> Evaluation:
    if not cases:
        raise ValueError("evaluation requires at least one case")
    episodes = []
    try:
        for case in cases:
            result, stop_reason = _evaluate_episode(team, case, budget)
            if result is None:
                return Evaluation(tuple(episodes), False, stop_reason)
            episodes.append(result)
    except KeyboardInterrupt:
        return Evaluation(tuple(episodes), False, "interrupted")
    return Evaluation(tuple(episodes), True)


def _evaluate_episode(team: TeamPolicy, case: ScenarioCase,
                      budget: Budget | None) -> tuple[EpisodeResult | None, str | None]:
    world = World(case.seed, cooperation=case.cooperation, scenario_id=case.scenario_id)
    digest = sha256()
    shape = (AGENTS, len(ACTION_NAMES))
    attempted = [[0] * shape[1] for _ in range(shape[0])]
    applied = [[0] * shape[1] for _ in range(shape[0])]
    transfer_units = [0] * AGENTS
    first_death_step = None

    for step in range(1, case.max_steps + 1):
        if budget is not None and (reason := budget.stop_reason()) is not None:
            return None, reason
        indices = team.act(world.observe())
        packed_actions = action_bytes(indices)
        if budget is not None and (reason := budget.stop_reason()) is not None:
            return None, reason
        world.step(indices)
        if budget is not None:
            budget.steps += 1
        digest.update(packed_actions)

        state = world.snapshot()
        for agent in state["agents"]:
            index = agent["action"]
            if index is None:
                continue
            agent_id = agent["id"]
            attempted[agent_id][index] += 1
            if agent["decision"]["resolution"] == "applied":
                applied[agent_id][index] += 1

        for event in state["events"]:
            if event["type"] == "give":
                transfer_units[event["actor"]["id"]] += event["payload"]["amount"]
            if (first_death_step is None and event["type"] == "death"
                    and event["target"]["type"] == "agent"):
                first_death_step = step

        if world.done:
            break

    metrics = world.metrics()
    progress = (metrics["waves_cleared"] + metrics["wave_fraction"]) / 10
    survival = metrics["all_alive_steps"] / case.max_steps
    final_hp = tuple(metrics["final_hp_normalized"])
    health = sum(final_hp) / AGENTS
    result = EpisodeResult(
        scenario_id=case.scenario_id, seed=case.seed, cooperation=case.cooperation,
        max_steps=case.max_steps, steps=metrics["steps"],
        end_reason=metrics["end_reason"] or "case_limit", won=metrics["won"],
        waves_cleared=metrics["waves_cleared"], wave_fraction=metrics["wave_fraction"],
        all_alive_steps=metrics["all_alive_steps"], alive_end=metrics["alive_end"],
        final_hp_normalized=final_hp,
        auxiliary_score=0.60 * progress + 0.30 * survival + 0.10 * health,
        actions_sha256=digest.hexdigest(), first_death_step=first_death_step,
        actions_attempted=tuple(tuple(row) for row in attempted),
        actions_applied=tuple(tuple(row) for row in applied),
        transfer_attempts=sum(row[GIVE_FOOD] for row in attempted),
        transfer_units=sum(transfer_units), transfer_units_by_agent=tuple(transfer_units),
    )
    return result, None
