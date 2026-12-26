"""Versioned model persistence and validation."""

from collections.abc import Sequence
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from world import ACTION_NAMES, OBS_NAMES, WORLD_REVISION

from .policy import HIDDEN_SIZES, TeamPolicy

MODEL_FORMAT = 1
OBSERVATION_VERSION = 1
ACTION_VERSION = 1


def write_json(path: Path, value) -> None:
    with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                            prefix=f".{path.name}.", suffix=".tmp", delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(value, handle, indent=2, allow_nan=False, ensure_ascii=False)
            handle.write("\n")
        except BaseException:
            handle.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _model_contract() -> dict:
    return {
        "format_version": MODEL_FORMAT,
        "world_revision": WORLD_REVISION,
        "observation_version": OBSERVATION_VERSION,
        "action_version": ACTION_VERSION,
        "obs_names": list(OBS_NAMES),
        "action_names": list(ACTION_NAMES),
        "hidden_sizes": list(HIDDEN_SIZES),
        "hidden_activation": "tanh",
        "output_activation": "linear",
        "selection_rule": "argmax_first",
    }


def save_team(path: Path, team: TeamPolicy, *, generation: int, candidate_id: int) -> dict:
    path.mkdir()
    params_path = path / "params.npz"
    np.savez(params_path, **team.parameters)
    manifest = {
        **_model_contract(),
        "generation": generation,
        "candidate_id": candidate_id,
        "params_sha256": sha256(params_path.read_bytes()).hexdigest(),
        "config_path": "../../config.json",
        "record_path": "../record.json",
    }
    write_json(path / "manifest.json", manifest)
    return manifest


def load_team(path: Path, *, obs_names: Sequence[str], action_names: Sequence[str]) -> TeamPolicy:
    """Load a champion directory containing manifest.json and params.npz."""
    path = Path(path)
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError(f"{path}: invalid model manifest")
    for field, expected in _model_contract().items():
        if manifest.get(field) != expected:
            raise ValueError(f"{path}: incompatible model field {field}")
    if list(obs_names) != manifest["obs_names"] or list(action_names) != manifest["action_names"]:
        raise ValueError(f"{path}: observation or action ordering differs from the caller")
    blob = (path / "params.npz").read_bytes()
    if sha256(blob).hexdigest() != manifest.get("params_sha256"):
        raise ValueError(f"{path}: params.npz digest mismatch")
    with np.load(BytesIO(blob), allow_pickle=False) as params:
        return TeamPolicy({name: params[name] for name in params.files})
