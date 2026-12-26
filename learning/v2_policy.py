"""Neural team policies v2 (MLP and Elman recurrent), seeded Boltzmann sampling, and atomic persistence.

Guarantees:
- Zero hardcoded behavioral rules or preassigned roles.
- Complete symmetry across Alpha, Beta, Gamma, and Delta (4 independent networks, no shared weights).
- 100% bit-for-bit deterministic Boltzmann inference via PCG64(SeedSequence(world_seed, spawn_key=(RNG_INFERENCE, tick))).
- Distinguishes raw neural scores (logits) from real action probabilities (softmax(logits / tau)).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from math import isfinite, sqrt
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import MappingProxyType
from typing import Any

import numpy as np
from numpy.typing import NDArray

from world.v2 import ACTION_NAMES, AGENT_NAMES, OBS_NAMES_V2, WORLD_REVISION_V2

AGENTS = len(AGENT_NAMES)  # 4: Alpha, Beta, Gamma, Delta
OBS_DIM_V2 = len(OBS_NAMES_V2)  # 53
ACT_DIM_V2 = len(ACTION_NAMES)  # 10
HIDDEN_SIZES_V2 = (32, 16)

ARCHITECTURES_V2 = ("mlp_v2", "elman_v2")
SELECTION_RULES_V2 = ("boltzmann_seeded", "argmax_first")
MODEL_FORMAT_V2 = 2

RNG_VERSION_V2 = 2
RNG_INIT = 201
RNG_TOURNAMENT = 202
RNG_CROSSOVER = 203
RNG_MUTATE = 204
RNG_IMMIGRANT = 205
RNG_SCHEDULE = 206
RNG_INFERENCE = 207
RNG_RANDOM_BASELINE = 208

FloatArray = NDArray[np.float32]


def parameter_shapes_v2(architecture: str = "mlp_v2") -> dict[str, tuple[int, ...]]:
    """Return canonical float32 parameter tensor shapes for all 4 protagonists."""
    if architecture not in ARCHITECTURES_V2:
        raise ValueError(f"Unsupported architecture: {architecture}")
    shapes: dict[str, tuple[int, ...]] = {
        "W1": (AGENTS, OBS_DIM_V2, HIDDEN_SIZES_V2[0]),
        "b1": (AGENTS, HIDDEN_SIZES_V2[0]),
        "W2": (AGENTS, HIDDEN_SIZES_V2[0], HIDDEN_SIZES_V2[1]),
        "b2": (AGENTS, HIDDEN_SIZES_V2[1]),
        "W3": (AGENTS, HIDDEN_SIZES_V2[1], ACT_DIM_V2),
        "b3": (AGENTS, ACT_DIM_V2),
    }
    if architecture == "elman_v2":
        shapes["Wr"] = (AGENTS, HIDDEN_SIZES_V2[1], HIDDEN_SIZES_V2[0])
    return shapes


def valid_mask_from_obs_v2(obs: FloatArray) -> NDArray[np.bool_]:
    """Derive physically affordable actions solely from local sensory channels in obs_v2.

    Used ONLY when action_masking=True (optional advanced mode) or by the random_masked comparator.
    Action 0 (wait) is always physically valid.
    """
    mask = np.zeros((AGENTS, ACT_DIM_V2), dtype=np.bool_)
    mask[:, 0] = True  # wait
    has_move_energy = obs[:, 1] > 0.005  # energy >= 1 (normalized by 100)
    mask[:, 1] = (obs[:, 7] < 0.5) & has_move_energy   # not blocked_n
    mask[:, 2] = (obs[:, 8] < 0.5) & has_move_energy   # not blocked_e
    mask[:, 3] = (obs[:, 9] < 0.5) & has_move_energy   # not blocked_s
    mask[:, 4] = (obs[:, 10] < 0.5) & has_move_energy  # not blocked_w
    mask[:, 5] = obs[:, 14] > 0.5  # food_can_gather
    mask[:, 6] = obs[:, 48] > 0.5  # can_eat
    mask[:, 7] = obs[:, 49] > 0.5  # can_rest
    mask[:, 8] = obs[:, 20] > 0.5  # enemy0_can_melee
    mask[:, 9] = (obs[:, 33] > 0.5) | (obs[:, 40] > 0.5) | (obs[:, 47] > 0.5)  # any ally_can_give
    return mask


@dataclass(frozen=True, slots=True)
class DecisionV2:
    actions: NDArray[np.int32]
    h1: FloatArray
    h2: FloatArray
    logits: FloatArray
    probabilities: FloatArray | None


class TeamPolicyV2:
    """Four independent neural networks controlling Alpha, Beta, Gamma, and Delta."""

    def __init__(
        self,
        parameters: Mapping[str, FloatArray],
        *,
        architecture: str = "mlp_v2",
        selection_rule: str = "boltzmann_seeded",
        temperature: float = 0.30,
        action_masking: bool = False,
    ):
        if architecture not in ARCHITECTURES_V2:
            raise ValueError(f"architecture must be one of {ARCHITECTURES_V2}")
        if selection_rule not in SELECTION_RULES_V2:
            raise ValueError(f"selection_rule must be one of {SELECTION_RULES_V2}")
        if not isinstance(action_masking, bool):
            raise ValueError("action_masking must be a boolean")
        if selection_rule == "boltzmann_seeded":
            if isinstance(temperature, bool) or not isfinite(float(temperature)) or float(temperature) <= 0.0:
                raise ValueError("temperature must be a positive finite float for boltzmann_seeded")
            temp_val = float(temperature)
        else:
            temp_val = 0.0 if temperature is None else float(temperature)

        expected_shapes = parameter_shapes_v2(architecture)
        if set(parameters) != set(expected_shapes):
            raise ValueError(
                f"unexpected policy parameter keys for {architecture}: got {sorted(parameters)}, expected {sorted(expected_shapes)}"
            )

        tensors: dict[str, FloatArray] = {}
        for name, shape in expected_shapes.items():
            value = parameters[name]
            if not isinstance(value, np.ndarray) or value.dtype != np.float32 or value.shape != shape:
                raise ValueError(f"{name} must be a float32 ndarray with shape {shape}")
            if not np.isfinite(value).all():
                raise ValueError(f"{name} contains non-finite values")
            arr = value.copy(order="C")
            arr.setflags(write=False)
            tensors[name] = arr

        self.architecture = architecture
        self.selection_rule = selection_rule
        self.temperature = temp_val
        self.action_masking = action_masking
        self.parameters = MappingProxyType(tensors)
        self._h2_prev = np.zeros((AGENTS, HIDDEN_SIZES_V2[1]), dtype=np.float32)

    def reset_state(self) -> None:
        """Reset short-term recurrent hidden state at episode start."""
        self._h2_prev.fill(0.0)

    def copy(self) -> "TeamPolicyV2":
        """Return an independent TeamPolicyV2 with clean recurrent state."""
        return TeamPolicyV2(
            self.parameters,
            architecture=self.architecture,
            selection_rule=self.selection_rule,
            temperature=self.temperature if self.selection_rule == "boltzmann_seeded" else 0.0,
            action_masking=self.action_masking,
        )

    def parameter_dict(self) -> dict[str, FloatArray]:
        """Return mutable C-contiguous copies of all parameter tensors."""
        return {name: arr.copy(order="C") for name, arr in self.parameters.items()}

    def flat_vector(self) -> FloatArray:
        """Concatenate all parameters in canonical key order into a 1D float32 vector."""
        ordered_keys = tuple(parameter_shapes_v2(self.architecture).keys())
        return np.concatenate([self.parameters[k].ravel() for k in ordered_keys]).astype(np.float32, copy=False)

    def act(
        self,
        obs: FloatArray,
        *,
        world_seed: int | None = None,
        tick: int | None = None,
    ) -> NDArray[np.int32]:
        """Compute joint action indices int32[4] for Alpha..Delta."""
        _, _, logits = self._forward(obs)
        actions, _ = self._select_actions(obs, logits, world_seed=world_seed, tick=tick, need_probs=False)
        return actions

    def decide(
        self,
        obs: FloatArray,
        *,
        world_seed: int | None = None,
        tick: int | None = None,
    ) -> DecisionV2:
        """Compute full neural activations, raw logits, real probabilities (if Boltzmann), and selected actions."""
        h1, h2, logits = self._forward(obs)
        actions, probs = self._select_actions(obs, logits, world_seed=world_seed, tick=tick, need_probs=True)
        return DecisionV2(actions=actions, h1=h1, h2=h2, logits=logits, probabilities=probs)

    def _forward(self, obs: FloatArray) -> tuple[FloatArray, FloatArray, FloatArray]:
        expected_shape = (AGENTS, OBS_DIM_V2)
        if not isinstance(obs, np.ndarray) or obs.dtype != np.float32 or obs.shape != expected_shape:
            raise ValueError(f"observations must be a float32 array with shape {expected_shape}")
        if not np.isfinite(obs).all():
            raise ValueError("observations contain non-finite values")

        p = self.parameters
        pre_h1 = (obs[:, None, :] @ p["W1"])[:, 0, :] + p["b1"]
        if self.architecture == "elman_v2":
            pre_h1 = pre_h1 + (self._h2_prev[:, None, :] @ p["Wr"])[:, 0, :]
        h1 = np.tanh(pre_h1).astype(np.float32, copy=False)
        h2 = np.tanh((h1[:, None, :] @ p["W2"])[:, 0, :] + p["b2"]).astype(np.float32, copy=False)
        logits = ((h2[:, None, :] @ p["W3"])[:, 0, :] + p["b3"]).astype(np.float32, copy=False)
        if self.architecture == "elman_v2":
            self._h2_prev = h2.copy()
        return h1, h2, logits

    def _select_actions(
        self,
        obs: FloatArray,
        logits: FloatArray,
        *,
        world_seed: int | None,
        tick: int | None,
        need_probs: bool,
    ) -> tuple[NDArray[np.int32], FloatArray | None]:
        mask = valid_mask_from_obs_v2(obs) if self.action_masking else None

        if self.selection_rule == "argmax_first":
            if mask is not None:
                eff_logits = np.where(mask, logits, np.float32(-np.inf))
                actions = eff_logits.argmax(axis=1).astype(np.int32)
            else:
                actions = logits.argmax(axis=1).astype(np.int32)
            return actions, None

        # boltzmann_seeded
        if world_seed is None or tick is None:
            raise ValueError("boltzmann_seeded requires integer world_seed and tick")
        seed_nonneg = int(world_seed) if int(world_seed) >= 0 else (int(world_seed) & 0xFFFFFFFF)
        tick_nonneg = int(tick)
        if tick_nonneg < 0:
            raise ValueError("tick must be non-negative")

        scaled = logits.astype(np.float64) / self.temperature
        if mask is not None:
            scaled = np.where(mask, scaled, -np.inf)
        shifted = scaled - np.max(scaled, axis=1, keepdims=True)
        exp_vals = np.exp(shifted)
        if mask is not None:
            exp_vals = np.where(mask, exp_vals, 0.0)
        probs64 = exp_vals / np.sum(exp_vals, axis=1, keepdims=True)

        cdf = np.cumsum(probs64, axis=1)
        # Ensure numerical closure at 1.0 on the last valid action so u < 1.0 never spills into a zero-prob slot
        if mask is not None:
            for row_idx in range(AGENTS):
                last_valid = int(np.nonzero(mask[row_idx])[0][-1])
                cdf[row_idx, last_valid:] = 1.0
        else:
            cdf[:, -1] = 1.0

        seq = np.random.SeedSequence(seed_nonneg, spawn_key=(RNG_INFERENCE, tick_nonneg))
        rng = np.random.Generator(np.random.PCG64(seq))
        u = rng.random(AGENTS)
        actions = np.argmax(cdf > u[:, None], axis=1).astype(np.int32)
        probs32 = probs64.astype(np.float32) if need_probs else None
        return actions, probs32


def initial_team_v2(
    seed_or_rng: int | np.random.Generator,
    candidate_id: int = 0,
    *,
    architecture: str = "mlp_v2",
    selection_rule: str = "boltzmann_seeded",
    temperature: float = 0.30,
    action_masking: bool = False,
) -> TeamPolicyV2:
    """Initialize 4 independent symmetric protagonist networks using Glorot uniform weights."""
    shapes = parameter_shapes_v2(architecture)
    params = {name: np.zeros(shape, dtype=np.float32) for name, shape in shapes.items()}
    weight_keys = ("W1", "W2", "W3", "Wr") if architecture == "elman_v2" else ("W1", "W2", "W3")

    for agent in range(AGENTS):
        if isinstance(seed_or_rng, np.random.Generator):
            rng = seed_or_rng
        else:
            seq = np.random.SeedSequence(
                int(seed_or_rng),
                spawn_key=(RNG_VERSION_V2, RNG_INIT, 0, int(candidate_id), agent),
            )
            rng = np.random.Generator(np.random.PCG64(seq))
        for name in weight_keys:
            _, fan_in, fan_out = shapes[name]
            scale = 0.5 if name == "Wr" else 1.0
            limit = scale * sqrt(6.0 / (fan_in + fan_out))
            params[name][agent] = rng.uniform(-limit, limit, size=(fan_in, fan_out)).astype(np.float32)

    return TeamPolicyV2(
        params,
        architecture=architecture,
        selection_rule=selection_rule,
        temperature=temperature,
        action_masking=action_masking,
    )


def crossover_modular_v2(
    parent_a: TeamPolicyV2,
    parent_b: TeamPolicyV2,
    rng: np.random.Generator,
) -> dict[str, FloatArray]:
    """Protagonist-level modular crossover: each protagonist inherits a complete intact network from A or B."""
    child = parent_a.parameter_dict()
    choose_b = rng.random(AGENTS) < 0.5
    # Guarantee real recombination (at least 1 protagonist from A and 1 from B)
    if bool(np.all(choose_b)) or not bool(np.any(choose_b)):
        forced = int(rng.integers(0, AGENTS))
        choose_b[forced] = not choose_b[forced]
    for agent in range(AGENTS):
        if choose_b[agent]:
            for name in child:
                child[name][agent] = parent_b.parameters[name][agent].copy()
    return child


def crossover_blx_v2(
    parent_a: TeamPolicyV2,
    parent_b: TeamPolicyV2,
    rng: np.random.Generator,
    *,
    alpha_low: float = 0.2,
    alpha_high: float = 0.8,
) -> dict[str, FloatArray]:
    """Linear weight interpolation crossover between two parent teams."""
    child: dict[str, FloatArray] = {}
    alpha = float(rng.uniform(alpha_low, alpha_high))
    for name, val_a in parent_a.parameters.items():
        val_b = parent_b.parameters[name]
        blended = alpha * val_a + (1.0 - alpha) * val_b
        child[name] = np.clip(blended, -5.0, 5.0).astype(np.float32)
    return child


def mutate_parameters_v2(
    params: dict[str, FloatArray],
    rng: np.random.Generator,
    *,
    focused: bool,
    prob: float,
    sigma: float,
    clip_limit: float = 5.0,
) -> dict[str, FloatArray]:
    """Apply either focused 1-2 protagonist mutation or gentle team-wide fine-tuning mutation."""
    out = {k: v.copy() for k, v in params.items()}
    if focused:
        n_focus = int(rng.integers(1, 3))  # 1 or 2 protagonists
        target_agents = [int(i) for i in rng.choice(AGENTS, size=n_focus, replace=False)]
    else:
        target_agents = [0, 1, 2, 3]

    for agent in target_agents:
        for arr in out.values():
            w = arr[agent]
            mask = rng.random(w.shape) < prob
            count = int(np.count_nonzero(mask))
            if count > 0:
                noise = rng.normal(0.0, sigma, size=count).astype(np.float32)
                w[mask] = np.clip(w[mask] + noise, -clip_limit, clip_limit).astype(np.float32)
    return out


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes atomically via same-directory temporary file + os.replace."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="wb",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        tmp_path = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp_path, path)
    finally:
        tmp_path.unlink(missing_ok=True)


def atomic_write_json(path: Path, value: Any) -> None:
    """Serialize strict JSON (no NaN/Inf) atomically to disk."""
    text = json.dumps(value, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
    atomic_write_bytes(path, text.encode("utf-8"))


def _model_contract_v2(team: TeamPolicyV2) -> dict[str, Any]:
    return {
        "format_version": MODEL_FORMAT_V2,
        "world_revision": WORLD_REVISION_V2,
        "agent_names": list(AGENT_NAMES),
        "obs_names": list(OBS_NAMES_V2),
        "action_names": list(ACTION_NAMES),
        "architecture": team.architecture,
        "hidden_sizes": list(HIDDEN_SIZES_V2),
        "hidden_activation": "tanh",
        "output_activation": "linear",
        "output_kind": "logits",
        "selection_rule": team.selection_rule,
        "temperature": team.temperature,
        "action_masking": team.action_masking,
        "parameter_shapes": {k: list(v.shape) for k, v in team.parameters.items()},
    }


def save_team_v2(directory: Path, team: TeamPolicyV2, metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Atomically save TeamPolicyV2 weights (params.npz) and verified SHA-256 manifest (manifest.json)."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    buf = BytesIO()
    np.savez(buf, **team.parameters)
    npz_bytes = buf.getvalue()
    params_digest = sha256(npz_bytes).hexdigest()

    params_path = directory / "params.npz"
    atomic_write_bytes(params_path, npz_bytes)

    contract = _model_contract_v2(team)
    extra = {k: v for k, v in (metadata or {}).items() if k not in contract and k != "params_sha256"}
    manifest = {
        **contract,
        **extra,
        "params_sha256": params_digest,
    }
    atomic_write_json(directory / "manifest.json", manifest)
    return manifest


def load_team_v2(directory: Path) -> tuple[TeamPolicyV2, dict[str, Any]]:
    """Load and cryptographically verify a saved v2 model directory."""
    directory = Path(directory)
    manifest_path = directory / "manifest.json"
    params_path = directory / "params.npz"
    if not manifest_path.is_file() or not params_path.is_file():
        raise FileNotFoundError(f"Missing model files in {directory}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("format_version") != MODEL_FORMAT_V2:
        raise ValueError(f"{directory}: incompatible model format_version")
    if manifest.get("world_revision") != WORLD_REVISION_V2:
        raise ValueError(f"{directory}: incompatible world_revision {manifest.get('world_revision')}")
    if "obs_names" in manifest and manifest.get("obs_names") != list(OBS_NAMES_V2):
        raise ValueError(f"{directory}: obs_names mismatch")
    if "action_names" in manifest and manifest.get("action_names") != list(ACTION_NAMES):
        raise ValueError(f"{directory}: action_names mismatch")

    blob = params_path.read_bytes()
    actual_sha = sha256(blob).hexdigest()
    if actual_sha != manifest.get("params_sha256"):
        raise ValueError(f"{directory}: params.npz SHA-256 digest mismatch")

    architecture = str(manifest["architecture"])
    selection_rule = str(manifest["selection_rule"])
    temperature = float(manifest.get("temperature", 0.30))
    action_masking = bool(manifest.get("action_masking", False))

    with np.load(BytesIO(blob), allow_pickle=False) as archive:
        tensors = {name: archive[name] for name in archive.files}

    team = TeamPolicyV2(
        tensors,
        architecture=architecture,
        selection_rule=selection_rule,
        temperature=temperature if selection_rule == "boltzmann_seeded" else 0.0,
        action_masking=action_masking,
    )
    return team, manifest
