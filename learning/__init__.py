"""Public learning API. Policy modules load lazily so the CLI can set CPU limits."""

from importlib import import_module

_EXPORTS = {
    "Decision": "policy",
    "TeamPolicy": "policy",
    "load_team": "artifacts",
    "Budget": "evaluation",
    "EpisodeResult": "evaluation",
    "Evaluation": "evaluation",
    "ScenarioCase": "evaluation",
    "action_bytes": "evaluation",
    "evaluate_team": "evaluation",
    "RunSummary": "training",
    "TrainConfig": "training",
    "TrainManifest": "training",
    "train": "training",
}

__all__ = list(_EXPORTS)


def __getattr__(name):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{module_name}", __name__), name)
    globals()[name] = value
    return value
