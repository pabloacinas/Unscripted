"""Predefined UI experiment profiles, advanced parameter schema, and CPU duration estimator (v2).

Designed for non-technical users in plain Spanish while preserving exact contract compatibility
with server/ (/api/presets, /api/estimate) and PopulationTrainer.
"""

from __future__ import annotations

from collections.abc import Mapping
from math import isfinite
from numbers import Integral, Real
import os
from typing import Any

from world.v2 import DEFAULT_WAVES_TARGET, DIFFICULTIES, SCENARIOS, WAVE_TICKS

ARCHITECTURES = ("mlp_v2", "elman_v2")
SELECTION_RULES = ("boltzmann_seeded", "argmax_first")
FITNESS_PROFILES = ("ecological_v2", "strict_waves_v2")
_FITNESS_ALIASES = {
    "fitness_v2": "ecological_v2",
    "ecological": "ecological_v2",
    "strict_waves": "strict_waves_v2",
}

# Calibrated on Intel Core i7-10750H (6C/12T, Windows, Python 3.11.5, WorldV2 fast path)
_CALIBRATED_STEPS_PER_SEC_8W = 29_500.0
_POOL_STARTUP_SECONDS_WIN = 1.8


def default_worker_count(fast_mode: bool = False) -> int:
    """Choose safe worker count leaving CPU headroom for FastAPI and 60 FPS Canvas UI."""
    logical = os.cpu_count() or 6
    if fast_mode:
        return max(2, min(10, logical - 2))
    if logical >= 12:
        return 8
    if logical >= 8:
        return 6
    return max(1, logical - 2)


def _base_preset_configs() -> dict[str, dict[str, Any]]:
    workers = default_worker_count(fast_mode=False)
    return {
        "fast": {
            "presetId": "fast",
            "populationSize": 32,
            "generations": 40,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "seed": None,
            "trainEpisodes": 4,
            "valEpisodes": 6,
            "architecture": "mlp_v2",
            "selectionRule": "boltzmann_seeded",
            "temperature": 0.30,
            "actionMasking": False,
            "fitnessProfile": "ecological_v2",
            "elites": 3,
            "tournamentSize": 3,
            "modularCrossoverRate": 0.55,
            "blxCrossoverRate": 0.20,
            "mutationRate": 0.08,
            "mutationSigma": 0.08,
            "teamMutationProb": 0.03,
            "teamMutationSigma": 0.045,
            "immigrants": 2,
            "workers": workers,
            "checkpointInterval": 10,
            "maxWallSeconds": 180.0,
            "maxCpuSeconds": 900.0,
        },
        "standard": {
            "presetId": "standard",
            "populationSize": 48,
            "generations": 120,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "seed": None,
            "trainEpisodes": 4,
            "valEpisodes": 8,
            "architecture": "mlp_v2",
            "selectionRule": "boltzmann_seeded",
            "temperature": 0.30,
            "actionMasking": False,
            "fitnessProfile": "ecological_v2",
            "elites": 4,
            "tournamentSize": 3,
            "modularCrossoverRate": 0.55,
            "blxCrossoverRate": 0.20,
            "mutationRate": 0.08,
            "mutationSigma": 0.08,
            "teamMutationProb": 0.03,
            "teamMutationSigma": 0.045,
            "immigrants": 2,
            "workers": workers,
            "checkpointInterval": 10,
            "maxWallSeconds": 600.0,
            "maxCpuSeconds": 3600.0,
        },
        "extended": {
            "presetId": "extended",
            "populationSize": 64,
            "generations": 300,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "seed": None,
            "trainEpisodes": 4,
            "valEpisodes": 12,
            "architecture": "mlp_v2",
            "selectionRule": "boltzmann_seeded",
            "temperature": 0.30,
            "actionMasking": False,
            "fitnessProfile": "ecological_v2",
            "elites": 4,
            "tournamentSize": 3,
            "modularCrossoverRate": 0.55,
            "blxCrossoverRate": 0.20,
            "mutationRate": 0.08,
            "mutationSigma": 0.08,
            "teamMutationProb": 0.03,
            "teamMutationSigma": 0.045,
            "immigrants": 2,
            "workers": workers,
            "checkpointInterval": 10,
            "maxWallSeconds": 1800.0,
            "maxCpuSeconds": 12000.0,
        },
        "custom": {
            "presetId": "custom",
            "populationSize": 48,
            "generations": 100,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "seed": None,
            "trainEpisodes": 4,
            "valEpisodes": 8,
            "architecture": "mlp_v2",
            "selectionRule": "boltzmann_seeded",
            "temperature": 0.30,
            "actionMasking": False,
            "fitnessProfile": "ecological_v2",
            "elites": 4,
            "tournamentSize": 3,
            "modularCrossoverRate": 0.55,
            "blxCrossoverRate": 0.20,
            "mutationRate": 0.08,
            "mutationSigma": 0.08,
            "teamMutationProb": 0.03,
            "teamMutationSigma": 0.045,
            "immigrants": 2,
            "workers": workers,
            "checkpointInterval": 10,
            "maxWallSeconds": 1200.0,
            "maxCpuSeconds": 7200.0,
        },
    }


def _pick(raw: Mapping[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in raw and raw[key] is not None:
            return raw[key]
    return default


def _as_int(value: Any, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un entero entre {minimum} y {maximum}")
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if not isinstance(value, Integral):
        raise ValueError(f"{name} debe ser un entero entre {minimum} y {maximum}")
    iv = int(value)
    if not minimum <= iv <= maximum:
        raise ValueError(f"{name} debe estar entre {minimum} y {maximum} (recibido: {iv})")
    return iv


def _as_float(value: Any, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un número entre {minimum} y {maximum}")
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError as exc:
            raise ValueError(f"{name} debe ser un número válido") from exc
    if not isinstance(value, Real) or not isfinite(float(value)):
        raise ValueError(f"{name} debe ser un número finito")
    fv = float(value)
    if not minimum <= fv <= maximum:
        raise ValueError(f"{name} debe estar entre {minimum} y {maximum} (recibido: {fv})")
    return fv


def _as_bool(value: Any, name: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("true", "1", "yes", "si", "sí", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    raise ValueError(f"{name} debe ser booleano (True/False)")


def normalize_experiment_config(
    config: Mapping[str, Any] | None = None,
    *,
    preset_id: str | None = None,
) -> dict[str, Any]:
    """Validate and normalize an experiment config dict (supports camelCase and snake_case)."""
    raw = dict(config or {})
    presets = _base_preset_configs()
    chosen_preset = preset_id or _pick(raw, "presetId", "preset_id", default="standard")
    if chosen_preset not in presets:
        chosen_preset = "custom"
    base = dict(presets[chosen_preset])

    population_size = _as_int(
        _pick(raw, "populationSize", "population_size", default=base["populationSize"]),
        "populationSize",
        4,
        256,
    )
    generations = _as_int(
        _pick(raw, "generations", "max_generations", "generationsPlanned", default=base["generations"]),
        "generations",
        1,
        2000,
    )
    waves_target = _as_int(
        _pick(raw, "wavesTarget", "waves_target", default=base["wavesTarget"]),
        "wavesTarget",
        1,
        30,
    )
    cooperation = _as_bool(
        _pick(raw, "cooperation", default=base["cooperation"]),
        "cooperation",
    )
    scenario_id = str(_pick(raw, "scenarioId", "scenario_id", default=base["scenarioId"])).strip()
    if scenario_id not in SCENARIOS:
        raise ValueError(f"scenarioId desconocido: {scenario_id}")

    difficulty = str(_pick(raw, "difficulty", default=base["difficulty"])).strip()
    if difficulty not in DIFFICULTIES:
        raise ValueError(f"difficulty desconocida: {difficulty}")

    raw_seed = _pick(raw, "seed", "evolutionSeed", "evolution_seed", default=None)
    if raw_seed is None or (isinstance(raw_seed, str) and not raw_seed.strip()):
        seed: int | None = None
    else:
        seed = _as_int(raw_seed, "seed", 0, 2**63 - 1)

    train_episodes = _as_int(
        _pick(
            raw,
            "trainEpisodesPerGen",
            "train_episodes_per_gen",
            "trainEpisodes",
            "train_episodes",
            default=base["trainEpisodes"],
        ),
        "trainEpisodes",
        1,
        32,
    )
    val_episodes = _as_int(
        _pick(
            raw,
            "valEpisodesPerGen",
            "val_episodes_per_gen",
            "valEpisodes",
            "val_episodes",
            default=base["valEpisodes"],
        ),
        "valEpisodes",
        1,
        64,
    )

    architecture = str(_pick(raw, "architecture", default=base["architecture"])).strip()
    if architecture not in ARCHITECTURES:
        raise ValueError(f"architecture desconocida: {architecture}")

    selection_rule = str(_pick(raw, "selectionRule", "selection_rule", default=base["selectionRule"])).strip()
    if selection_rule not in SELECTION_RULES:
        raise ValueError(f"selectionRule desconocida: {selection_rule}")

    raw_temp = _pick(raw, "temperature", default=base["temperature"])
    if selection_rule == "argmax_first" and raw_temp in (0, 0.0, "0", "0.0"):
        temperature = 0.0
    else:
        temperature = _as_float(
            raw_temp,
            "temperature",
            0.02,
            5.0,
        )
    action_masking = _as_bool(
        _pick(raw, "actionMasking", "action_masking", default=base["actionMasking"]),
        "actionMasking",
    )
    raw_fitness = str(
        _pick(raw, "fitnessProfile", "fitness_profile", "fitnessMode", "fitness_mode", default=base["fitnessProfile"])
    ).strip()
    fitness_profile = _FITNESS_ALIASES.get(raw_fitness, raw_fitness)
    if fitness_profile not in FITNESS_PROFILES:
        raise ValueError(f"fitnessProfile desconocido: {fitness_profile}")

    default_elites = min(base["elites"], max(1, population_size - 1))
    if not any(k in raw for k in ("elites", "eliteCount", "elite_count", "elitism")) and population_size != base["populationSize"]:
        default_elites = min(4 if population_size >= 40 else max(1, population_size // 8), population_size - 1)
    elites = _as_int(
        _pick(raw, "eliteCount", "elite_count", "elites", "elitism", default=default_elites),
        "elites",
        1,
        max(1, population_size - 1),
    )

    default_tour = min(base["tournamentSize"], population_size)
    tournament_size = _as_int(
        _pick(raw, "tournamentSize", "tournament_size", default=default_tour),
        "tournamentSize",
        2,
        population_size,
    )

    modular_rate = _as_float(
        _pick(raw, "modularCrossoverRate", "modular_crossover_rate", default=base["modularCrossoverRate"]),
        "modularCrossoverRate",
        0.0,
        1.0,
    )
    blx_rate = _as_float(
        _pick(raw, "blxCrossoverRate", "blx_crossover_rate", default=base["blxCrossoverRate"]),
        "blxCrossoverRate",
        0.0,
        1.0,
    )
    if modular_rate + blx_rate > 1.0:
        blx_rate = round(max(0.0, 1.0 - modular_rate), 4)

    mutation_rate = _as_float(
        _pick(
            raw,
            "mutationRate",
            "mutation_rate",
            "focused_mutation_prob",
            "mutation_probability",
            default=base["mutationRate"],
        ),
        "mutationRate",
        0.001,
        1.0,
    )
    mutation_sigma = _as_float(
        _pick(
            raw,
            "mutationSigma",
            "mutation_sigma",
            "focused_mutation_sigma",
            "mutation_deviation",
            default=base["mutationSigma"],
        ),
        "mutationSigma",
        0.001,
        2.0,
    )
    team_mut_prob = _as_float(
        _pick(raw, "teamMutationProb", "team_mutation_prob", default=min(mutation_rate, base["teamMutationProb"])),
        "teamMutationProb",
        0.001,
        1.0,
    )
    team_mut_sigma = _as_float(
        _pick(raw, "teamMutationSigma", "team_mutation_sigma", default=min(mutation_sigma, base["teamMutationSigma"])),
        "teamMutationSigma",
        0.001,
        2.0,
    )

    max_immigrants = max(0, population_size - elites - 1)
    immigrants = _as_int(
        _pick(raw, "immigrants", default=min(base["immigrants"], max_immigrants)),
        "immigrants",
        0,
        max(0, population_size - elites),
    )

    max_workers = max(1, min(32, (os.cpu_count() or 8) * 2))
    workers = _as_int(
        _pick(raw, "workers", default=base["workers"]),
        "workers",
        1,
        max_workers,
    )
    checkpoint_interval = _as_int(
        _pick(
            raw,
            "checkpointEvery",
            "checkpoint_every",
            "checkpointInterval",
            "checkpoint_interval",
            default=base["checkpointInterval"],
        ),
        "checkpointInterval",
        1,
        200,
    )
    max_wall_seconds = _as_float(
        _pick(raw, "maxWallSeconds", "max_wall_seconds", default=base["maxWallSeconds"]),
        "maxWallSeconds",
        1.0,
        86400.0,
    )
    max_cpu_seconds = _as_float(
        _pick(raw, "maxCpuSeconds", "max_cpu_seconds", default=base["maxCpuSeconds"]),
        "maxCpuSeconds",
        1.0,
        500000.0,
    )

    name = str(_pick(raw, "name", default="Experimento Unscripted")).strip() or "Experimento Unscripted"
    run_kind = str(_pick(raw, "runKind", "run_kind", default="interactive")).strip() or "interactive"

    return {
        "name": name,
        "presetId": chosen_preset,
        "runKind": run_kind,
        "populationSize": population_size,
        "generations": generations,
        "wavesTarget": waves_target,
        "maxStepsPerEpisode": waves_target * WAVE_TICKS,
        "cooperation": cooperation,
        "scenarioId": scenario_id,
        "difficulty": difficulty,
        "seed": seed,
        "trainEpisodes": train_episodes,
        "trainEpisodesPerGen": train_episodes,
        "valEpisodes": val_episodes,
        "valEpisodesPerGen": val_episodes,
        "architecture": architecture,
        "selectionRule": selection_rule,
        "temperature": temperature,
        "actionMasking": action_masking,
        "fitnessProfile": fitness_profile,
        "elites": elites,
        "eliteCount": elites,
        "tournamentSize": tournament_size,
        "modularCrossoverRate": modular_rate,
        "blxCrossoverRate": blx_rate,
        "mutationRate": mutation_rate,
        "mutationSigma": mutation_sigma,
        "teamMutationProb": team_mut_prob,
        "teamMutationSigma": team_mut_sigma,
        "immigrants": immigrants,
        "workers": workers,
        "checkpointInterval": checkpoint_interval,
        "checkpointEvery": checkpoint_interval,
        "maxWallSeconds": max_wall_seconds,
        "maxCpuSeconds": max_cpu_seconds,
    }


def _expected_steps_per_episode(waves_target: int, difficulty: str, generations: int) -> float:
    horizon = float(waves_target * WAVE_TICKS)
    # Early generations die sooner; longer runs and easier difficulties survive closer to horizon.
    diff_factor = {"easy": 0.86, "normal": 0.77, "hard": 0.67}.get(difficulty, 0.77)
    maturity_bonus = min(0.08, max(0.0, (generations - 40) / 3000.0))
    return min(horizon, max(25.0, horizon * (diff_factor + maturity_bonus)))


def _estimated_throughput(workers: int, architecture: str, measured_steps_per_sec: float | None) -> float:
    arch_factor = 0.88 if architecture == "elman_v2" else 1.0
    if measured_steps_per_sec is not None and isfinite(measured_steps_per_sec) and measured_steps_per_sec > 0:
        return float(measured_steps_per_sec) * arch_factor

    logical = os.cpu_count() or 8
    physical_approx = max(2.0, logical * 0.55)
    if workers <= 1:
        single_rate = 11_200.0
        return single_rate * arch_factor
    # Empirical sublinear multiprocess scaling measured on Windows spawn pool
    eff_workers = min(float(workers), physical_approx + 0.35 * max(0.0, workers - physical_approx))
    ref_eff = min(8.0, physical_approx + 0.35 * max(0.0, 8.0 - physical_approx))
    scaled = _CALIBRATED_STEPS_PER_SEC_8W * (eff_workers / max(1.0, ref_eff))
    return max(4_000.0, scaled * arch_factor)


def estimate_duration(
    config: Mapping[str, Any] | None,
    measured_steps_per_sec: float | None = None,
) -> dict[str, Any]:
    """Estimate real wall-clock training duration and confidence interval in seconds."""
    norm = normalize_experiment_config(config)
    pop = norm["populationSize"]
    gens = norm["generations"]
    k_train = norm["trainEpisodes"]
    k_val = norm["valEpisodes"]
    waves = norm["wavesTarget"]
    difficulty = norm["difficulty"]
    workers = norm["workers"]
    arch = norm["architecture"]

    episodes_per_gen = pop * k_train + k_val
    total_episodes = gens * episodes_per_gen + k_val  # includes initial randomBaseline
    mean_ep_steps = _expected_steps_per_episode(waves, difficulty, gens)
    expected_steps = total_episodes * mean_ep_steps

    rate = _estimated_throughput(workers, arch, measured_steps_per_sec)
    startup = _POOL_STARTUP_SECONDS_WIN if workers > 1 else 0.05
    io_overhead = gens * 0.025
    estimated = startup + (expected_steps / rate) + io_overhead

    has_live_measurement = (
        measured_steps_per_sec is not None
        and isfinite(measured_steps_per_sec)
        and measured_steps_per_sec > 0
    )
    in_calibrated_domain = waves <= 20 and gens <= 500 and pop <= 128
    confident = bool(has_live_measurement or ((os.cpu_count() or 0) >= 4 and in_calibrated_domain))

    spread = 0.16 if has_live_measurement else (0.21 if in_calibrated_domain else 0.32)
    low = max(1.0, round(estimated * (1.0 - spread), 1))
    high = max(low + 1.0, round(estimated * (1.0 + spread), 1))
    est_rounded = round(estimated, 1)

    basis_note = (
        f"Cálculo basado en velocidad medida en vivo ({int(round(rate)):,} pasos/s con {workers} procesos)."
        if has_live_measurement
        else f"Estimación calibrada para CPU local ({workers} procesos en segundo plano, ~{int(round(rate)):,} pasos/s)."
    ).replace(",", ".")

    if est_rounded > norm["maxWallSeconds"]:
        limit_s = int(round(norm["maxWallSeconds"]))
        note = (
            f"{basis_note} Atención: la duración prevista supera el límite de seguridad de {limit_s} s; "
            "el entrenamiento guardará el progreso automáticamente al alcanzar ese tope."
        )
    else:
        note = (
            f"{basis_note} Puede variar según cuántas oleadas logren sobrevivir los equipos en generaciones avanzadas."
        )

    return {
        "estimatedSeconds": est_rounded,
        "rangeSeconds": [low, high],
        "confident": confident,
        "note": note,
    }


def get_presets() -> dict[str, Any]:
    """Return full catalog of presets, scenarios, difficulties, and advanced settings schema in Spanish."""
    base_configs = _base_preset_configs()

    preset_meta = [
        (
            "fast",
            "Experimento rápido",
            "Menos de 1 minuto",
            False,
            "Primera toma de contacto (32 equipos durante 40 generaciones). Ideal para comprobar en menos de un minuto "
            "cómo los protagonistas aprenden a alimentarse, defenderse y superar a las decisiones al azar.",
        ),
        (
            "standard",
            "Experimento estándar",
            "Recomendado · ~3 min",
            True,
            "Equilibrio recomendado para observar una evolución clara (48 equipos durante 120 generaciones). "
            "Permite comparar tácticas tempranas y avanzadas en el Laboratorio Científico.",
        ),
        (
            "extended",
            "Experimento prolongado",
            "Investigación · ~10 min",
            False,
            "Búsqueda profunda con población amplia (64 equipos durante 300 generaciones, ampliable a 500). "
            "Explora estrategias colectivas sostenidas, coordinación frente a manadas y posibles victorias completas.",
        ),
        (
            "custom",
            "Configuración personalizada",
            "Ajuste libre",
            False,
            "Adapta libremente el tamaño de la población, las generaciones, el número de oleadas y los parámetros "
            "avanzados del algoritmo evolutivo con guardado automático periódico.",
        ),
    ]

    presets_list = []
    for pid, label, badge, recommended, description in preset_meta:
        cfg = normalize_experiment_config(base_configs[pid], preset_id=pid)
        est = estimate_duration(cfg)
        ui_cfg = {
            "preset_id": pid,
            "population_size": cfg["populationSize"],
            "generations": cfg["generations"],
            "waves_target": cfg["wavesTarget"],
            "cooperation": cfg["cooperation"],
            "scenario_id": cfg["scenarioId"],
            "difficulty": cfg["difficulty"],
            "seed": cfg["seed"],
            "train_episodes_per_gen": cfg["trainEpisodes"],
            "val_episodes_per_gen": cfg["valEpisodes"],
            "architecture": cfg["architecture"],
            "selection_rule": cfg["selectionRule"],
            "temperature": cfg["temperature"],
            "action_masking": cfg["actionMasking"],
            "fitness_profile": cfg["fitnessProfile"],
            "elite_count": cfg["elites"],
            "tournament_size": cfg["tournamentSize"],
            "modular_crossover_rate": cfg["modularCrossoverRate"],
            "blx_crossover_rate": cfg["blxCrossoverRate"],
            "mutation_rate": cfg["mutationRate"],
            "mutation_sigma": cfg["mutationSigma"],
            "team_mutation_prob": cfg["teamMutationProb"],
            "team_mutation_sigma": cfg["teamMutationSigma"],
            "immigrants": cfg["immigrants"],
            "workers": cfg["workers"],
            "checkpoint_every": cfg["checkpointInterval"],
            "max_wall_seconds": int(round(cfg["maxWallSeconds"])),
            "max_cpu_seconds": int(round(cfg["maxCpuSeconds"])),
        }
        presets_list.append(
            {
                "id": pid,
                "label": label,
                "badge": badge,
                "recommended": recommended,
                "editable": pid == "custom",
                "description": description,
                "config": ui_cfg,
                "estimatedSeconds": est["estimatedSeconds"],
                "rangeSeconds": est["rangeSeconds"],
                "estimationBasis": est["note"],
            }
        )

    scenarios = [
        {
            "id": "base",
            "label": "Claro estándar",
            "description": "Equilibrio clásico de supervivencia: bayas repartidas por el claro y oleadas progresivas de lobos desde el perímetro.",
        },
        {
            "id": "sparse",
            "label": "Escasez de recursos",
            "description": "Solo la mitad de arbustos de alimento disponibles. Obliga a explorar todo el mapa y evitar cualquier desperdicio.",
        },
        {
            "id": "rush",
            "label": "Asedio intenso",
            "description": "Misma disposición inicial de bayas que el claro estándar, pero cada oleada lanza un lobo adicional contra el grupo.",
        },
    ]

    difficulties = [
        {
            "id": "easy",
            "label": "Accesible",
            "description": "Más arbustos de comida (28 en claro estándar) y depredadores más débiles. Facilita ver las primeras victorias con los 4 vivos.",
        },
        {
            "id": "normal",
            "label": "Normal (referencia científica)",
            "description": "Balance exacto del Piloto 001 (24 arbustos, dificultad de referencia). Permite medir con rigor cuánto ha mejorado el aprendizaje.",
        },
        {
            "id": "hard",
            "label": "Supervivencia extrema",
            "description": "Menos alimento (20 arbustos) y lobos más resistentes y dañinos. Prueba de resistencia severa para poblaciones entrenadas.",
        },
    ]

    workers_default = default_worker_count(fast_mode=False)
    max_workers = max(2, min(16, os.cpu_count() or 8))

    advanced_schema = [
        {
            "key": "architecture",
            "group": "Red neuronal y decisión",
            "label": "Arquitectura neuronal",
            "type": "select",
            "default": "mlp_v2",
            "options": [
                {
                    "value": "mlp_v2",
                    "label": "Red directa rápida (MLP 53-32-16-10)",
                    "description": "Cuatro cerebros independientes sin pesos compartidos. Muy rápida y transparente de inspeccionar.",
                },
                {
                    "value": "elman_v2",
                    "label": "Red con memoria breve (Elman recurrente)",
                    "description": "Añade una conexión de memoria del instante anterior para recordar movimientos y amenazas recientes.",
                },
            ],
            "description": "Estructura interna del cerebro de Alpha, Beta, Gamma y Delta. Ninguno recibe roles preasignados.",
        },
        {
            "key": "selectionRule",
            "group": "Red neuronal y decisión",
            "label": "Modo de elección de acciones",
            "type": "select",
            "default": "boltzmann_seeded",
            "options": [
                {
                    "value": "boltzmann_seeded",
                    "label": "Probabilístico suavizado reproducible (Boltzmann)",
                    "description": "Convierte las puntuaciones neuronales en probabilidades reales y evita quedarse atascado repitiendo fallos.",
                },
                {
                    "value": "argmax_first",
                    "label": "Determinista rígido (máxima puntuación)",
                    "description": "Elige siempre la acción con puntuación más alta, sin exploración probabilística.",
                },
            ],
            "description": "Cómo transforma cada protagonista las puntuaciones de su red neuronal en una acción concreta.",
        },
        {
            "key": "temperature",
            "group": "Red neuronal y decisión",
            "label": "Temperatura de exploración",
            "type": "number",
            "default": 0.30,
            "min": 0.05,
            "max": 1.50,
            "step": 0.05,
            "description": "Solo aplica al modo Boltzmann. Valores bajos hacen al personaje más decidido; valores altos lo vuelven más explorador.",
        },
        {
            "key": "actionMasking",
            "group": "Red neuronal y decisión",
            "label": "Filtrar acciones físicamente imposibles",
            "type": "boolean",
            "default": False,
            "description": "Desactivado por defecto para mantener pureza experimental frente al azar uniforme. Si se activa, descarta acciones imposibles según los sensores locales y queda registrado en el informe.",
        },
        {
            "key": "fitnessProfile",
            "group": "Selección y evolución",
            "label": "Función de evaluación (fitness)",
            "type": "select",
            "default": "ecological_v2",
            "options": [
                {
                    "value": "ecological_v2",
                    "label": "Supervivencia ecológica continua (recomendada)",
                    "description": "Valora avanzar oleadas, mantener vivos a los 4 compañeros, alimentarse y defenderse, sin regalar puntos artificiales por pasarse comida.",
                },
                {
                    "value": "strict_waves_v2",
                    "label": "Prioridad estricta en oleadas y supervivencia",
                    "description": "Centra casi toda la puntuación únicamente en las oleadas superadas y el tiempo de vida del grupo.",
                },
            ],
            "description": "Criterio con el que se califica qué equipos lo hicieron mejor en cada generación.",
        },
        {
            "key": "elites",
            "group": "Selección y evolución",
            "label": "Equipos élite protegidos",
            "type": "number",
            "default": 4,
            "min": 1,
            "max": 16,
            "step": 1,
            "description": "Cuántos de los mejores equipos pasan intactos a la siguiente generación para no perder los avances logrados.",
        },
        {
            "key": "tournamentSize",
            "group": "Selección y evolución",
            "label": "Tamaño de torneo de selección",
            "type": "number",
            "default": 3,
            "min": 2,
            "max": 8,
            "step": 1,
            "description": "Cuántos candidatos compiten entre sí para ser elegidos padres. Un número mayor aumenta la exigencia selectiva.",
        },
        {
            "key": "modularCrossoverRate",
            "group": "Selección y evolución",
            "label": "Cruce modular entre protagonistas",
            "type": "number",
            "default": 0.55,
            "min": 0.0,
            "max": 0.90,
            "step": 0.05,
            "description": "Proporción de nuevos equipos formados combinando redes completas de supervivientes destacados de dos equipos padres.",
        },
        {
            "key": "mutationRate",
            "group": "Mutación y diversidad",
            "label": "Tasa de mutación neuronal",
            "type": "number",
            "default": 0.08,
            "min": 0.01,
            "max": 0.40,
            "step": 0.01,
            "description": "Fracción de conexiones neuronales que reciben pequeños ajustes aleatorios al crear descendientes.",
        },
        {
            "key": "mutationSigma",
            "group": "Mutación y diversidad",
            "label": "Intensidad de mutación",
            "type": "number",
            "default": 0.08,
            "min": 0.01,
            "max": 0.40,
            "step": 0.01,
            "description": "Magnitud media de los cambios aplicados a los pesos neuronales mutados.",
        },
        {
            "key": "immigrants",
            "group": "Mutación y diversidad",
            "label": "Inmigrantes de diversidad por generación",
            "type": "number",
            "default": 2,
            "min": 0,
            "max": 8,
            "step": 1,
            "description": "Equipos completamente nuevos introducidos en cada generación para aportar ideas frescas y evitar el estancamiento.",
        },
        {
            "key": "trainEpisodes",
            "group": "Evaluación y límites de CPU",
            "label": "Partidas de práctica por equipo",
            "type": "number",
            "default": 4,
            "min": 2,
            "max": 12,
            "step": 1,
            "description": "Cuántos escenarios distintos juega cada equipo en cada generación para medir su rendimiento con menor suerte aleatoria.",
        },
        {
            "key": "valEpisodes",
            "group": "Evaluación y límites de CPU",
            "label": "Partidas independientes de validación",
            "type": "number",
            "default": 8,
            "min": 4,
            "max": 24,
            "step": 2,
            "description": "Partidas fijas separadas del entrenamiento con las que se examina al campeón de cada generación.",
        },
        {
            "key": "workers",
            "group": "Evaluación y límites de CPU",
            "label": "Procesos paralelos de CPU",
            "type": "number",
            "default": workers_default,
            "min": 1,
            "max": max_workers,
            "step": 1,
            "description": "Núcleos utilizados en paralelo para acelerar el entrenamiento dejando margen fluido a la animación visual.",
        },
        {
            "key": "checkpointInterval",
            "group": "Evaluación y límites de CPU",
            "label": "Guardado completo cada N generaciones",
            "type": "number",
            "default": 10,
            "min": 1,
            "max": 50,
            "step": 1,
            "description": "Frecuencia con la que se guarda toda la población en disco para poder cerrar la aplicación y continuar después.",
        },
        {
            "key": "maxWallSeconds",
            "group": "Evaluación y límites de CPU",
            "label": "Límite máximo de tiempo real (segundos)",
            "type": "number",
            "default": 600,
            "min": 30,
            "max": 7200,
            "step": 30,
            "description": "Tope de seguridad en reloj real: si se alcanza, el entrenamiento guarda un punto de recuperación y se detiene limpiamente.",
        },
        {
            "key": "maxCpuSeconds",
            "group": "Evaluación y límites de CPU",
            "label": "Límite máximo de tiempo de CPU (segundos)",
            "type": "number",
            "default": 3600,
            "min": 60,
            "max": 36000,
            "step": 60,
            "description": "Tope acumulado de cálculo sumando todos los núcleos trabajadores.",
        },
    ]

    key_map_ui = {
        "selectionRule": "selection_rule",
        "actionMasking": "action_masking",
        "fitnessProfile": "fitness_profile",
        "elites": "elite_count",
        "tournamentSize": "tournament_size",
        "modularCrossoverRate": "modular_crossover_rate",
        "mutationRate": "mutation_rate",
        "mutationSigma": "mutation_sigma",
        "trainEpisodes": "train_episodes_per_gen",
        "valEpisodes": "val_episodes_per_gen",
        "checkpointInterval": "checkpoint_every",
        "maxWallSeconds": "max_wall_seconds",
        "maxCpuSeconds": "max_cpu_seconds",
    }
    for item in advanced_schema:
        item["key"] = key_map_ui.get(item["key"], item["key"])
        item["help"] = item["description"]

    return {
        "presets": presets_list,
        "scenarios": scenarios,
        "difficulties": difficulties,
        "advancedSchema": advanced_schema,
        "defaults": {
            "wavesTarget": DEFAULT_WAVES_TARGET,
            "workers": workers_default,
        },
    }
