"""Puente dinámico entre server/ y los módulos learning/v2_*.py implementados por Darwin.

Permite que el backend cargue los módulos de Darwin en cuanto estén presentes en disco
sin acoplarse a archivos v1 congelados, ofreciendo valores por defecto coherentes
para /api/presets y /api/estimate si learning/v2_presets.py aún no se ha importado.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
from typing import Any

from world.v2 import ACTION_NAMES, DIFFICULTIES, OBS_NAMES_V2, SCENARIOS, WorldV2


def _try_import(module_name: str):
    try:
        return importlib.import_module(module_name)
    except ImportError:
        return None


def _add_ui_aliases(cfg: dict[str, Any]) -> dict[str, Any]:
    out = dict(cfg)
    alias_pairs = [
        ("populationSize", "population_size"),
        ("wavesTarget", "waves_target"),
        ("scenarioId", "scenario_id"),
        ("selectionRule", "selection_rule"),
        ("mutationRate", "mutation_rate"),
        ("mutationSigma", "mutation_sigma"),
        ("elites", "elitism"),
        ("fitnessProfile", "fitness_mode"),
        ("maxWallSeconds", "max_wall_seconds"),
        ("maxCpuSeconds", "max_cpu_seconds"),
        ("trainEpisodes", "train_episodes"),
        ("valEpisodes", "val_episodes"),
    ]
    for camel, snake in alias_pairs:
        if camel in out and snake not in out:
            out[snake] = out[camel]
        elif snake in out and camel not in out:
            out[camel] = out[snake]
    return out


def get_presets_catalog() -> dict[str, Any]:
    mod = _try_import("learning.v2_presets")
    if mod is not None and hasattr(mod, "get_presets"):
        catalog = mod.get_presets()
        if isinstance(catalog, dict) and isinstance(catalog.get("presets"), list):
            presets_out = []
            for p in catalog["presets"]:
                pc = dict(p)
                if isinstance(pc.get("config"), dict):
                    pc["config"] = _add_ui_aliases(pc["config"])
                presets_out.append(pc)
            catalog = {**catalog, "presets": presets_out}
        return catalog

    return {
        "presets": [
            {
                "id": "fast",
                "label": "Experimento rápido",
                "description": "Ideal para ver las primeras generaciones evolucionar en menos de un minuto.",
                "estimatedSeconds": 45,
                "estimationBasis": "Referencia i7-10750H (8 procesos)",
                "config": {
                    "generations": 40,
                    "populationSize": 32,
                    "wavesTarget": 10,
                    "cooperation": True,
                    "scenarioId": "base",
                    "difficulty": "normal",
                    "trainEpisodesPerGen": 4,
                    "valEpisodesPerGen": 6,
                    "architecture": "mlp_v2",
                    "selectionRule": "boltzmann_seeded",
                    "temperature": 0.30,
                    "actionMasking": False,
                    "eliteCount": 3,
                    "mutationRate": 0.08,
                    "mutationSigma": 0.12,
                    "maxWallSeconds": 180,
                    "maxCpuSeconds": 900,
                    "checkpointEvery": 10,
                    "workers": min(8, max(2, (os.cpu_count() or 4) - 2)),
                },
            },
            {
                "id": "standard",
                "label": "Experimento estándar",
                "description": "Equilibrio recomendado entre tiempo de ejecución y capacidad de aprendizaje.",
                "estimatedSeconds": 190,
                "estimationBasis": "Referencia i7-10750H (8 procesos)",
                "config": {
                    "generations": 120,
                    "populationSize": 48,
                    "wavesTarget": 10,
                    "cooperation": True,
                    "scenarioId": "base",
                    "difficulty": "normal",
                    "trainEpisodesPerGen": 4,
                    "valEpisodesPerGen": 8,
                    "architecture": "mlp_v2",
                    "selectionRule": "boltzmann_seeded",
                    "temperature": 0.30,
                    "actionMasking": False,
                    "eliteCount": 4,
                    "mutationRate": 0.08,
                    "mutationSigma": 0.12,
                    "maxWallSeconds": 600,
                    "maxCpuSeconds": 3600,
                    "checkpointEvery": 10,
                    "workers": min(8, max(2, (os.cpu_count() or 4) - 2)),
                },
            },
            {
                "id": "extended",
                "label": "Experimento prolongado",
                "description": "Entrenamiento profundo con población amplia y mayor estabilidad en validación.",
                "estimatedSeconds": 580,
                "estimationBasis": "Referencia i7-10750H (8 procesos)",
                "config": {
                    "generations": 300,
                    "populationSize": 64,
                    "wavesTarget": 10,
                    "cooperation": True,
                    "scenarioId": "base",
                    "difficulty": "normal",
                    "trainEpisodesPerGen": 4,
                    "valEpisodesPerGen": 12,
                    "architecture": "mlp_v2",
                    "selectionRule": "boltzmann_seeded",
                    "temperature": 0.30,
                    "actionMasking": False,
                    "eliteCount": 4,
                    "mutationRate": 0.08,
                    "mutationSigma": 0.12,
                    "maxWallSeconds": 1800,
                    "maxCpuSeconds": 12000,
                    "checkpointEvery": 10,
                    "workers": min(8, max(2, (os.cpu_count() or 4) - 2)),
                },
            },
        ],
        "scenarios": [
            {"id": "base", "label": "Estándar", "description": "Distribución equilibrada de alimentos y oleadas progresivas."},
            {"id": "sparse", "label": "Escasez", "description": "La mitad de fuentes de alimento; obliga a gestionar mejor cada ración."},
            {"id": "rush", "label": "Asedio", "description": "Un depredador adicional desde la primera oleada."},
        ],
        "difficulties": [
            {"id": "easy", "label": "Accesible", "description": "Depredadores más débiles y mayor abundancia de bayas."},
            {"id": "normal", "label": "Normal", "description": "Equilibrio estándar de supervivencia (referencia del proyecto)."},
            {"id": "hard", "label": "Exigente", "description": "Depredadores más resistentes y agresivos con menos alimento."},
        ],
        "advancedSchema": [
            {"key": "architecture", "label": "Arquitectura neuronal", "type": "select", "options": ["mlp_v2", "elman_v2"], "default": "mlp_v2", "help": "mlp_v2 responde al estado actual; elman_v2 añade memoria corta del paso anterior."},
            {"key": "selectionRule", "label": "Modo de decisión", "type": "select", "options": ["boltzmann_seeded", "argmax_first"], "default": "boltzmann_seeded", "help": "boltzmann_seeded convierte puntuaciones en probabilidades reproducibles; argmax_first elige siempre la puntuación más alta."},
            {"key": "temperature", "label": "Temperatura de exploración", "type": "number", "min": 0.05, "max": 2.0, "step": 0.05, "default": 0.30, "help": "Controla cuánto explora el personaje en modo probabilístico."},
            {"key": "mutationRate", "label": "Tasa de mutación", "type": "number", "min": 0.01, "max": 0.5, "step": 0.01, "default": 0.08, "help": "Fracción de pesos que cambian en cada descendiente."},
            {"key": "mutationSigma", "label": "Intensidad de mutación", "type": "number", "min": 0.01, "max": 0.5, "step": 0.01, "default": 0.12, "help": "Magnitud media de los cambios en los pesos."},
            {"key": "eliteCount", "label": "Elitismo", "type": "integer", "min": 1, "max": 12, "step": 1, "default": 4, "help": "Número de mejores equipos que pasan intactos a la siguiente generación."},
            {"key": "maxWallSeconds", "label": "Límite de tiempo (segundos)", "type": "integer", "min": 30, "max": 7200, "step": 30, "default": 600, "help": "Detiene y guarda automáticamente al alcanzar este tiempo real."},
            {"key": "workers", "label": "Procesos en CPU", "type": "integer", "min": 1, "max": 12, "step": 1, "default": 8, "help": "Procesos paralelos dedicados a evaluar equipos."},
        ],
    }


def estimate_duration(config: dict[str, Any], measured_steps_per_sec: float | None = None) -> dict[str, Any]:
    mod = _try_import("learning.v2_presets")
    if mod is not None and hasattr(mod, "estimate_duration"):
        return mod.estimate_duration(config, measured_steps_per_sec=measured_steps_per_sec)

    gens = max(1, int(config.get("generations", 40)))
    pop = max(4, int(config.get("populationSize", config.get("population_size", 32))))
    waves = max(1, int(config.get("wavesTarget", config.get("waves_target", 10))))
    train_eps = max(1, int(config.get("trainEpisodesPerGen", config.get("train_episodes_per_gen", 4))))
    val_eps = max(1, int(config.get("valEpisodesPerGen", config.get("val_episodes_per_gen", 6))))
    avg_steps = min(waves * 30, int(waves * 22))
    total_steps = gens * (pop * train_eps + val_eps) * avg_steps
    sps = float(measured_steps_per_sec) if measured_steps_per_sec and measured_steps_per_sec > 500 else 28000.0
    est = max(2.0, total_steps / sps)
    return {
        "estimatedSeconds": round(est, 1),
        "rangeSeconds": [round(est * 0.78, 1), round(est * 1.28, 1)],
        "confident": measured_steps_per_sec is not None,
        "note": (
            f"Estimación calibrada con el rendimiento medido ({int(sps):,} pasos/s)."
            if measured_steps_per_sec is not None
            else "Estimación orientativa basada en el perfil de referencia en CPU."
        ),
    }


def get_trainer_class():
    mod = _try_import("learning.v2_trainer")
    if mod is None or not hasattr(mod, "PopulationTrainer"):
        raise RuntimeError("El módulo learning/v2_trainer.py aún no está disponible.")
    return mod.PopulationTrainer


def load_team_v2(model_dir: Path):
    mod = _try_import("learning.v2_policy")
    if mod is None or not hasattr(mod, "load_team_v2"):
        raise RuntimeError("El módulo learning/v2_policy.py aún no está disponible.")
    return mod.load_team_v2(model_dir)


def rollout_episode(policy_or_random, case: dict[str, Any], *, include_neural: bool = True, inspect_agent_id: int | None = None, random_seed_offset: int = 0) -> dict[str, Any]:
    mod = _try_import("learning.v2_compare")
    if mod is not None and hasattr(mod, "rollout_episode"):
        return mod.rollout_episode(
            policy_or_random,
            case,
            include_neural=include_neural,
            inspect_agent_id=inspect_agent_id,
            random_seed_offset=random_seed_offset,
        )
    raise RuntimeError("El módulo learning/v2_compare.py aún no está disponible.")


def rollout_comparison(left_spec: dict[str, Any], right_spec: dict[str, Any], case: dict[str, Any]) -> dict[str, Any]:
    mod = _try_import("learning.v2_compare")
    if mod is not None and hasattr(mod, "rollout_comparison"):
        return mod.rollout_comparison(left_spec, right_spec, case)
    raise RuntimeError("El módulo learning/v2_compare.py aún no está disponible.")


def sanitize_experiment_config(raw: dict[str, Any], preset_id: str | None = None) -> dict[str, Any]:
    mod = _try_import("learning.v2_presets")
    if mod is not None and hasattr(mod, "normalize_experiment_config"):
        adapted = dict(raw or {})
        if "elitism" in adapted and "elites" not in adapted:
            adapted["elites"] = adapted["elitism"]
        if "fitness_mode" in adapted and "fitnessProfile" not in adapted:
            adapted["fitnessProfile"] = adapted["fitness_mode"]
        cfg = mod.normalize_experiment_config(adapted, preset_id=preset_id)
        if cfg.get("seed") is None:
            cfg["seed"] = int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF
        return cfg

    presets = {p["id"]: p["config"] for p in get_presets_catalog().get("presets", [])}
    base = dict(presets.get(preset_id or "standard", presets.get("fast", {})))
    base.update({k: v for k, v in (raw or {}).items() if v is not None})

    # Normalize camelCase / snake_case into canonical camelCase keys (and keep snake_case aliases if Darwin reads either)
    generations = max(1, min(500, int(base.get("generations", 40))))
    population_size = max(8, min(128, int(base.get("populationSize", base.get("population_size", 32)))))
    waves_target = max(1, min(30, int(base.get("wavesTarget", base.get("waves_target", 10)))))
    cooperation = bool(base.get("cooperation", True))
    scenario_id = str(base.get("scenarioId", base.get("scenario_id", "base")))
    if scenario_id not in SCENARIOS:
        scenario_id = "base"
    difficulty = str(base.get("difficulty", "normal"))
    if difficulty not in DIFFICULTIES:
        difficulty = "normal"

    seed_val = base.get("seed")
    if seed_val in ("", None):
        seed_int = int.from_bytes(os.urandom(4), "little") & 0x7FFFFFFF
    else:
        seed_int = int(seed_val) & 0xFFFFFFFF

    architecture = str(base.get("architecture", "mlp_v2"))
    if architecture not in ("mlp_v2", "elman_v2"):
        architecture = "mlp_v2"
    selection_rule = str(base.get("selectionRule", base.get("selection_rule", "boltzmann_seeded")))
    if selection_rule not in ("boltzmann_seeded", "argmax_first"):
        selection_rule = "boltzmann_seeded"

    temperature = float(base.get("temperature", 0.30))
    temperature = max(0.05, min(5.0, temperature)) if selection_rule == "boltzmann_seeded" else 0.0
    action_masking = bool(base.get("actionMasking", base.get("action_masking", False)))
    train_eps = max(1, min(16, int(base.get("trainEpisodesPerGen", base.get("train_episodes_per_gen", 4)))))
    val_eps = max(2, min(24, int(base.get("valEpisodesPerGen", base.get("val_episodes_per_gen", 8)))))
    elite_count = max(1, min(population_size // 2, int(base.get("eliteCount", base.get("elite_count", 4)))))
    mutation_rate = max(0.005, min(0.8, float(base.get("mutationRate", base.get("mutation_rate", 0.08)))))
    mutation_sigma = max(0.005, min(1.0, float(base.get("mutationSigma", base.get("mutation_sigma", 0.12)))))
    max_wall = max(30, min(14400, int(base.get("maxWallSeconds", base.get("max_wall_seconds", 600)))))
    max_cpu = max(60, min(86400, int(base.get("maxCpuSeconds", base.get("max_cpu_seconds", 3600)))))
    checkpoint_every = max(1, min(100, int(base.get("checkpointEvery", base.get("checkpoint_every", 10)))))
    max_logical = max(1, os.cpu_count() or 4)
    workers = max(1, min(max_logical, int(base.get("workers", min(8, max(2, max_logical - 2))))))

    return {
        "presetId": preset_id or base.get("presetId", "custom"),
        "generations": generations,
        "populationSize": population_size,
        "wavesTarget": waves_target,
        "cooperation": cooperation,
        "scenarioId": scenario_id,
        "difficulty": difficulty,
        "seed": seed_int,
        "trainEpisodesPerGen": train_eps,
        "valEpisodesPerGen": val_eps,
        "architecture": architecture,
        "selectionRule": selection_rule,
        "temperature": temperature,
        "actionMasking": action_masking,
        "eliteCount": elite_count,
        "mutationRate": mutation_rate,
        "mutationSigma": mutation_sigma,
        "maxWallSeconds": max_wall,
        "maxCpuSeconds": max_cpu,
        "checkpointEvery": checkpoint_every,
        "workers": workers,
    }


def make_live_frame_payload(
    world: WorldV2,
    *,
    source: str,
    replay_kind: str | None,
    replay_reason: str | None,
    team_label: str,
    generation: int,
    decision: Any = None,
    obs: Any = None,
    inspect_agent_id: int | None = None,
    include_neural: bool = True,
) -> dict[str, Any]:
    snap = world.snapshot()
    if decision is not None and obs is not None and include_neural:
        for agent in snap["agents"]:
            aid = agent["id"]
            if inspect_agent_id is not None and aid != inspect_agent_id:
                continue
            if agent.get("decision") is not None:
                probs = None
                if getattr(decision, "probabilities", None) is not None:
                    probs = [round(float(x), 5) for x in decision.probabilities[aid]]
                agent["decision"]["neural"] = {
                    "input": [round(float(x), 4) for x in obs[aid]],
                    "layers": [
                        [round(float(x), 4) for x in decision.h1[aid]],
                        [round(float(x), 4) for x in decision.h2[aid]],
                    ],
                    "output": [round(float(x), 4) for x in decision.logits[aid]],
                    "probabilities": probs,
                }
    return {
        "type": "sim_frame",
        "source": source,
        "replayKind": replay_kind,
        "replayReason": replay_reason,
        "teamLabel": team_label,
        "generation": generation,
        "seed": str(world.seed),
        "scenarioId": world.scenario_id,
        "difficulty": world.difficulty,
        "width": snap["width"],
        "height": snap["height"],
        "wavesTarget": snap["wavesTarget"],
        "actionNames": list(ACTION_NAMES),
        "obsNames": list(OBS_NAMES_V2),
        "frame": {
            "tick": snap["tick"],
            "wave": snap["wave"],
            "phase": snap["phase"],
            "wavesCompleted": snap["wavesCompleted"],
            "done": snap["done"],
            "agents": snap["agents"],
            "enemies": snap["enemies"],
            "resources": snap["resources"],
            "events": snap["events"],
        },
    }
