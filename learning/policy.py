"""Four independent neural policies with a common tensor layout."""

from dataclasses import dataclass
from math import sqrt
from types import MappingProxyType
from typing import Mapping

import numpy as np
from numpy.typing import NDArray

from world import ACTION_NAMES, OBS_NAMES

AGENTS = 4
HIDDEN_SIZES = (32, 16)
RNG_VERSION = 1
INITIALIZE, TOURNAMENT, MUTATE = range(3)
FloatArray = NDArray[np.float32]
PARAMETER_SHAPES = {
    "W1": (AGENTS, len(OBS_NAMES), HIDDEN_SIZES[0]),
    "b1": (AGENTS, HIDDEN_SIZES[0]),
    "W2": (AGENTS, *HIDDEN_SIZES),
    "b2": (AGENTS, HIDDEN_SIZES[1]),
    "W3": (AGENTS, HIDDEN_SIZES[1], len(ACTION_NAMES)),
    "b3": (AGENTS, len(ACTION_NAMES)),
}


@dataclass(frozen=True, slots=True)
class Decision:
    actions: NDArray[np.int32]
    h1: FloatArray
    h2: FloatArray
    logits: FloatArray


class TeamPolicy:
    def __init__(self, parameters: Mapping[str, FloatArray]):
        if set(parameters) != set(PARAMETER_SHAPES):
            raise ValueError("unexpected set of policy parameters")
        tensors = {}
        for name, shape in PARAMETER_SHAPES.items():
            value = parameters[name]
            if not isinstance(value, np.ndarray) or value.dtype != np.float32 or value.shape != shape:
                raise ValueError(f"{name} must be a float32 array with shape {shape}")
            if not np.isfinite(value).all():
                raise ValueError(f"{name} contains non-finite parameters")
            tensors[name] = value.copy(order="C")
            tensors[name].setflags(write=False)
        self.parameters = MappingProxyType(tensors)

    def act(self, obs: FloatArray) -> NDArray[np.int32]:
        _, _, logits = self._forward(obs)
        return logits.argmax(axis=1).astype(np.int32)

    def decide(self, obs: FloatArray) -> Decision:
        h1, h2, logits = self._forward(obs)
        return Decision(logits.argmax(axis=1).astype(np.int32), h1, h2, logits)

    def _forward(self, obs: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        shape = (AGENTS, len(OBS_NAMES))
        if not isinstance(obs, np.ndarray) or obs.dtype != np.float32 or obs.shape != shape:
            raise ValueError(f"observations must be a float32 array with shape {shape}")
        if not np.isfinite(obs).all():
            raise ValueError("observations contain non-finite values")
        p = self.parameters
        h1 = np.tanh((obs[:, None, :] @ p["W1"])[:, 0, :] + p["b1"])
        h2 = np.tanh((h1[:, None, :] @ p["W2"])[:, 0, :] + p["b2"])
        logits = (h2[:, None, :] @ p["W3"])[:, 0, :] + p["b3"]
        return h1, h2, logits


def evolution_rng(seed: int, purpose: int, generation: int, candidate: int, *indices: int):
    sequence = np.random.SeedSequence(
        seed, spawn_key=(RNG_VERSION, purpose, generation, candidate, *indices)
    )
    return np.random.Generator(np.random.PCG64(sequence))


def initial_team(seed: int, candidate: int) -> TeamPolicy:
    parameters = {name: np.zeros(shape, dtype=np.float32) for name, shape in PARAMETER_SHAPES.items()}
    for agent in range(AGENTS):
        rng = evolution_rng(seed, INITIALIZE, 0, candidate, agent)
        for name in ("W1", "W2", "W3"):
            _, fan_in, fan_out = PARAMETER_SHAPES[name]
            limit = sqrt(6.0 / (fan_in + fan_out))
            parameters[name][agent] = rng.uniform(-limit, limit, (fan_in, fan_out))
    return TeamPolicy(parameters)


def mutate_team(
    parent: TeamPolicy,
    seed: int,
    generation: int,
    candidate: int,
    probability: float,
    deviation: float,
) -> TeamPolicy:
    parameters = {name: values.copy() for name, values in parent.parameters.items()}
    for agent in range(AGENTS):
        rng = evolution_rng(seed, MUTATE, generation, candidate, agent)
        for values in parameters.values():
            weights = values[agent]
            mutated = rng.random(weights.shape) < probability
            noise = rng.normal(0.0, deviation, size=np.count_nonzero(mutated))
            weights[mutated] = np.clip(weights[mutated] + noise, -5.0, 5.0)
    return TeamPolicy(parameters)
