"""Multiprocess evolutionary trainer v2 with atomic checkpoints, exact resume, and zero reward-hacking.

Implements the frozen contract in docs/ARQUITECTURA_002.md (§3.2, §4, §5):
- Windows-safe spawn multiprocessing pool with single-thread BLAS guards and clean close().
- Continuous ecological fitness_v2 (0 direct reward for give_food) + lexicographic (wins, fitness_mean) priority.
- Protected elitism, protagonist-level modular crossover (55%), linear BLX crossover (20%),
  multiscale mutation (focused 1-2 protagonists + gentle team fine-tuning), and adaptive diversity immigrants.
- Atomic persistence (temp file + os.replace) for manifest.json, config.json, checkpoints, and champions.
- Hard wall-clock and CPU time caps, cooperative mid-generation pause/stop, and bit-for-bit exact resume.
- Strictly derives training and validation seeds from experiment seed without ever reading holdout files.
"""

from __future__ import annotations

import os

for _blas_env in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_blas_env, "1")

from collections.abc import Callable, Mapping
import datetime as dt
from hashlib import sha256
from io import BytesIO
import json
import math
import multiprocessing as mp
from pathlib import Path
import threading
import time
from typing import Any

import numpy as np

from world.v2 import (
    ACTION_NAMES,
    AGENT_NAMES,
    OBS_NAMES_V2,
    WORLD_REVISION_V2,
    WorldV2,
)

from .v2_compare import compute_fitness_v2, evaluate_random_fast
from .v2_policy import (
    ACT_DIM_V2,
    AGENTS,
    RNG_CROSSOVER,
    RNG_IMMIGRANT,
    RNG_MUTATE,
    RNG_SCHEDULE,
    RNG_TOURNAMENT,
    RNG_VERSION_V2,
    TeamPolicyV2,
    atomic_write_bytes,
    atomic_write_json,
    crossover_blx_v2,
    crossover_modular_v2,
    initial_team_v2,
    load_team_v2,
    mutate_parameters_v2,
    parameter_shapes_v2,
    save_team_v2,
)
from .v2_presets import normalize_experiment_config


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str:
    h = sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_v2_source_hashes() -> dict[str, str]:
    learning_dir = Path(__file__).resolve().parent
    root_dir = learning_dir.parent
    hashes: dict[str, str] = {}
    world_v2 = root_dir / "world" / "v2.py"
    if world_v2.is_file():
        hashes["world/v2.py"] = _sha256_file(world_v2)
    for fp in sorted(learning_dir.glob("v2_*.py")):
        if fp.is_file() and not fp.name.startswith("test_"):
            hashes[f"learning/{fp.name}"] = _sha256_file(fp)
    return hashes


def _append_jsonl_flushed(path: Path, row: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(dict(row), ensure_ascii=False, allow_nan=False) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    out: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s:
            out.append(json.loads(s))
    return out


def _worker_init() -> None:
    """Force single-threaded BLAS inside each spawned Windows worker process."""
    for var in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[var] = "1"


def _evaluate_candidate_task(
    task: tuple[
        int,
        dict[str, np.ndarray],
        tuple[str, str, float, bool],
        list[dict[str, Any]],
        str,
    ],
) -> tuple[int, list[dict[str, Any]], list[float], float]:
    """Stateless deterministic evaluation of one candidate team across K episode cases."""
    t_cpu0 = time.process_time()
    cand_idx, params_dict, policy_spec, cases, fitness_profile = task
    arch, sel_rule, temperature, action_masking = policy_spec
    policy = TeamPolicyV2(
        params_dict,
        architecture=arch,
        selection_rule=sel_rule,
        temperature=temperature if sel_rule == "boltzmann_seeded" else 0.0,
        action_masking=action_masking,
    )

    ep_metrics: list[dict[str, Any]] = []
    ep_fitness: list[float] = []
    for c in cases:
        policy.reset_state()
        wseed = int(c["seed"])
        world = WorldV2(
            seed=wseed,
            cooperation=bool(c["cooperation"]),
            scenario_id=str(c["scenario_id"]),
            difficulty=str(c["difficulty"]),
            waves_target=int(c["waves_target"]),
            max_steps=c.get("max_steps"),
        )
        while not world.done:
            tick = world.tick
            obs = world.observe()
            act = policy.act(obs, world_seed=wseed, tick=tick)
            world.step(act, record_events=False)
        m = world.metrics()
        ep_metrics.append(m)
        ep_fitness.append(compute_fitness_v2(m, profile=fitness_profile))

    cpu_elapsed = max(0.0, time.process_time() - t_cpu0)
    return cand_idx, ep_metrics, ep_fitness, cpu_elapsed


def _derive_validation_seeds(evolution_seed: int, count: int) -> list[int]:
    """Derive deterministic uint32 validation seeds (>= 10_000) solely from evolution_seed."""
    seq = np.random.SeedSequence(int(evolution_seed), spawn_key=(RNG_VERSION_V2, RNG_SCHEDULE, 0))
    rng = np.random.Generator(np.random.PCG64(seq))
    chosen: list[int] = []
    seen: set[int] = set()
    while len(chosen) < count:
        cand = int(rng.integers(10_000, 2**32 - 1, dtype=np.uint64))
        if cand not in seen:
            seen.add(cand)
            chosen.append(cand)
    return chosen


def _derive_train_seeds_for_gen(evolution_seed: int, gen: int, count: int, excluded: set[int]) -> list[int]:
    """Derive deterministic uint32 training seeds for generation `gen`, disjoint from validation seeds."""
    seq = np.random.SeedSequence(int(evolution_seed), spawn_key=(RNG_VERSION_V2, RNG_SCHEDULE, 1, int(gen)))
    rng = np.random.Generator(np.random.PCG64(seq))
    chosen: list[int] = []
    seen: set[int] = set()
    while len(chosen) < count:
        cand = int(rng.integers(10_000, 2**32 - 1, dtype=np.uint64))
        if cand not in excluded and cand not in seen:
            seen.add(cand)
            chosen.append(cand)
    return chosen


class PopulationTrainer:
    """Evolutionary multi-agent trainer v2 with Windows multiprocess evaluation and exact resume."""

    def __init__(
        self,
        exp_dir: Path,
        config: dict[str, Any],
        *,
        evolution_seed: int,
        validation_seeds: list[int],
        population: list[TeamPolicyV2],
        evo_rng: np.random.Generator,
        generation: int,
        random_baseline: dict[str, Any],
        g0_diversity_l2: float | None = None,
        steps_cumulative: int = 0,
        cpu_seconds_cumulative: float = 0.0,
        wall_seconds_cumulative: float = 0.0,
        best_waves_ever: int = 0,
        victories_ever: int = 0,
        record_waves: int = -1,
        first_coop_recorded: bool = False,
        first_victory_recorded: bool = False,
        stopped_highlight_recorded: bool = False,
        best_historical_gen: int | None = None,
        best_historical_key: list[float] | None = None,
        lineage: list[dict[str, Any]] | None = None,
        trainer_state: str = "ready",
        stop_reason: str | None = None,
    ):
        self.exp_dir = Path(exp_dir).resolve()
        self.config = dict(config)
        self.evolution_seed = int(evolution_seed)
        self.validation_seeds = [int(s) for s in validation_seeds]
        self._val_seed_set = set(self.validation_seeds)

        self.population = list(population)
        self.evo_rng = evo_rng
        self.generation = int(generation)
        self.generations_planned = int(self.config["generations"])
        self.population_size = int(self.config["populationSize"])
        self.train_episodes = int(self.config["trainEpisodes"])
        self.val_episodes = int(self.config["valEpisodes"])
        self.waves_target = int(self.config["wavesTarget"])
        self.cooperation = bool(self.config["cooperation"])
        self.scenario_id = str(self.config["scenarioId"])
        self.difficulty = str(self.config["difficulty"])
        self.architecture = str(self.config["architecture"])
        self.selection_rule = str(self.config["selectionRule"])
        self.temperature = float(self.config["temperature"]) if self.selection_rule == "boltzmann_seeded" else 0.0
        self.action_masking = bool(self.config["actionMasking"])
        self.fitness_profile = str(self.config["fitnessProfile"])
        self.elites = int(self.config["elites"])
        self.tournament_size = int(self.config["tournamentSize"])
        self.modular_crossover_rate = float(self.config["modularCrossoverRate"])
        self.blx_crossover_rate = float(self.config["blxCrossoverRate"])
        self.mutation_rate = float(self.config["mutationRate"])
        self.mutation_sigma = float(self.config["mutationSigma"])
        self.team_mutation_prob = float(self.config["teamMutationProb"])
        self.team_mutation_sigma = float(self.config["teamMutationSigma"])
        self.base_immigrants = int(self.config["immigrants"])
        self.workers = int(self.config["workers"])
        self.checkpoint_interval = int(self.config["checkpointInterval"])
        self.max_wall_seconds = float(self.config["maxWallSeconds"])
        self.max_cpu_seconds = float(self.config["maxCpuSeconds"])

        self.random_baseline = dict(random_baseline)
        self.g0_diversity_l2 = g0_diversity_l2
        self.steps_cumulative = int(steps_cumulative)
        self.cpu_seconds_cumulative = float(cpu_seconds_cumulative)
        self.wall_seconds_cumulative = float(wall_seconds_cumulative)
        self.last_steps_per_second = 0.0
        self.best_waves_ever = int(best_waves_ever)
        self.victories_ever = int(victories_ever)
        self.record_waves = int(record_waves)
        self.first_coop_recorded = bool(first_coop_recorded)
        self.first_victory_recorded = bool(first_victory_recorded)
        self.stopped_highlight_recorded = bool(stopped_highlight_recorded)
        self.best_historical_gen = best_historical_gen
        self.best_historical_key = list(best_historical_key) if best_historical_key is not None else None
        self.lineage: list[dict[str, Any]] = list(lineage) if lineage is not None else [
            {"slot": i, "origin": "init_g0", "parents": []} for i in range(self.population_size)
        ]

        self._state = trainer_state
        self.stop_reason = stop_reason
        self._pool: Any = None
        self._closed = False
        self._live_lock = threading.RLock()
        self._live_cursor = 0
        first_train_seed = _derive_train_seeds_for_gen(
            self.evolution_seed, self.generation, 1, self._val_seed_set
        )[0]
        self._live_snapshot: tuple[str, TeamPolicyV2, dict[str, Any]] = (
            f"Equipo #1 · Gen {self.generation}",
            self.population[0].copy(),
            self._make_case(first_train_seed),
        )

    def _make_case(self, seed: int) -> dict[str, Any]:
        return {
            "seed": int(seed),
            "scenario_id": self.scenario_id,
            "difficulty": self.difficulty,
            "waves_target": self.waves_target,
            "cooperation": self.cooperation,
            "max_steps": self.waves_target * 30,
        }

    @property
    def val_cases(self) -> list[dict[str, Any]]:
        return [self._make_case(s) for s in self.validation_seeds]

    def _train_cases_for_gen(self, gen: int) -> list[dict[str, Any]]:
        seeds = _derive_train_seeds_for_gen(
            self.evolution_seed,
            gen,
            self.train_episodes,
            self._val_seed_set,
        )
        return [self._make_case(s) for s in seeds]

    @classmethod
    def create(cls, exp_dir: Path, config: Mapping[str, Any] | None = None) -> "PopulationTrainer":
        """Create and persist a brand-new v2 experiment directory with G0 population and baseline."""
        exp_dir = Path(exp_dir).resolve()
        exp_dir.mkdir(parents=True, exist_ok=True)

        existing_cfg: dict[str, Any] = {}
        cfg_path = exp_dir / "config.json"
        if cfg_path.is_file():
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing_cfg = loaded

        merged_raw = {**existing_cfg, **dict(config or {})}
        preset_id = merged_raw.get("presetId") or merged_raw.get("preset_id")
        norm = normalize_experiment_config(merged_raw, preset_id=preset_id)

        if norm["seed"] is None:
            evolution_seed = 100_000 + (int.from_bytes(os.urandom(4), "little") % 2_000_000_000)
        else:
            evolution_seed = int(norm["seed"])
        norm["seed"] = evolution_seed
        norm["evolutionSeed"] = evolution_seed
        norm["worldRevision"] = WORLD_REVISION_V2

        val_seeds = _derive_validation_seeds(evolution_seed, norm["valEpisodes"])
        norm["validationSeeds"] = val_seeds
        norm["fitnessFormula"] = {
            "profile": norm["fitnessProfile"],
            "directGiveFoodReward": 0.0,
            "priority": ["wins", "fitness_v2_mean"],
            "historicalChampionRule": [
                "val_wins",
                "val_waves_mean",
                "val_alive_end_mean",
                "val_fitness_mean",
                "-generation",
            ],
        }
        source_hashes = _collect_v2_source_hashes()
        norm["sourceSha256"] = source_hashes

        pop = [
            initial_team_v2(
                evolution_seed,
                candidate_id=i,
                architecture=norm["architecture"],
                selection_rule=norm["selectionRule"],
                temperature=norm["temperature"] if norm["selectionRule"] == "boltzmann_seeded" else 0.30,
                action_masking=norm["actionMasking"],
            )
            for i in range(norm["populationSize"])
        ]

        evo_seq = np.random.SeedSequence(
            evolution_seed,
            spawn_key=(RNG_VERSION_V2, RNG_TOURNAMENT, RNG_CROSSOVER, RNG_MUTATE, RNG_IMMIGRANT),
        )
        evo_rng = np.random.Generator(np.random.PCG64(evo_seq))

        val_cases = [
            {
                "seed": s,
                "scenario_id": norm["scenarioId"],
                "difficulty": norm["difficulty"],
                "waves_target": norm["wavesTarget"],
                "cooperation": norm["cooperation"],
                "max_steps": norm["wavesTarget"] * 30,
            }
            for s in val_seeds
        ]
        random_baseline = evaluate_random_fast(
            val_cases,
            masked=False,
            fitness_profile=norm["fitnessProfile"],
        )
        if norm["actionMasking"]:
            masked_base = evaluate_random_fast(
                val_cases,
                masked=True,
                fitness_profile=norm["fitnessProfile"],
            )
            random_baseline["maskedWavesMean"] = masked_base["wavesMean"]
            random_baseline["maskedWinRate"] = masked_base["winRate"]
            random_baseline["maskedInvalidRate"] = masked_base["invalidRate"]

        atomic_write_json(cfg_path, norm)

        now = _utc_now_iso()
        manifest_path = exp_dir / "manifest.json"
        existing_manifest: dict[str, Any] = {}
        if manifest_path.is_file():
            m_loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(m_loaded, dict):
                existing_manifest = m_loaded

        manifest = {
            "id": existing_manifest.get("id", exp_dir.name),
            "name": existing_manifest.get("name", norm["name"]),
            "run_kind": existing_manifest.get("run_kind", norm["runKind"]),
            "createdAt": existing_manifest.get("createdAt", now),
            "updatedAt": now,
            "status": existing_manifest.get("status", "created"),
            "world_revision": WORLD_REVISION_V2,
            "bestWaves": 0,
            "winRate": 0.0,
            "generationsCompleted": 0,
            "generationsPlanned": norm["generations"],
            "bestHistoricalGen": None,
            "resumable": True,
            "source_sha256": source_hashes,
        }
        atomic_write_json(manifest_path, manifest)

        trainer = cls(
            exp_dir,
            norm,
            evolution_seed=evolution_seed,
            validation_seeds=val_seeds,
            population=pop,
            evo_rng=evo_rng,
            generation=0,
            random_baseline=random_baseline,
            trainer_state="ready",
        )
        trainer.save_checkpoint()
        return trainer

    @classmethod
    def resume(cls, exp_dir: Path) -> "PopulationTrainer":
        """Resume an existing experiment from checkpoints/latest.json with bit-exact RNG and population."""
        exp_dir = Path(exp_dir).resolve()
        cfg_path = exp_dir / "config.json"
        latest_path = exp_dir / "checkpoints" / "latest.json"
        if not cfg_path.is_file():
            raise FileNotFoundError(f"Missing config.json in {exp_dir}")
        if not latest_path.is_file():
            raise FileNotFoundError(f"Missing checkpoints/latest.json in {exp_dir}")

        raw_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        norm = normalize_experiment_config(raw_cfg, preset_id=raw_cfg.get("presetId"))
        evolution_seed = int(raw_cfg.get("evolutionSeed") or raw_cfg.get("seed"))
        norm["seed"] = evolution_seed
        norm["evolutionSeed"] = evolution_seed
        val_seeds = [
            int(s)
            for s in (raw_cfg.get("validationSeeds") or _derive_validation_seeds(evolution_seed, norm["valEpisodes"]))
        ]
        norm["validationSeeds"] = val_seeds

        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        ckpt_rel = str(latest["checkpoint_dir"])
        ckpt_dir = exp_dir / ckpt_rel
        if not ckpt_dir.is_dir():
            ckpt_dir = exp_dir / "checkpoints" / ckpt_rel
        if not ckpt_dir.is_dir():
            raise FileNotFoundError(f"Checkpoint directory not found: {ckpt_rel}")

        pop_path = ckpt_dir / "population.npz"
        rng_path = ckpt_dir / "rng_state.json"
        state_path = ckpt_dir / "state.json"
        for req in (pop_path, rng_path, state_path):
            if not req.is_file():
                raise FileNotFoundError(f"Missing checkpoint artifact: {req}")

        if "population_sha256" in latest and _sha256_file(pop_path) != latest["population_sha256"]:
            raise ValueError(f"Corrupted checkpoint population.npz in {ckpt_dir}")
        if "state_sha256" in latest and _sha256_file(state_path) != latest["state_sha256"]:
            raise ValueError(f"Corrupted checkpoint state.json in {ckpt_dir}")

        state_doc = json.loads(state_path.read_text(encoding="utf-8"))
        rng_doc = json.loads(rng_path.read_text(encoding="utf-8"))

        arch = norm["architecture"]
        sel_rule = norm["selectionRule"]
        temp = norm["temperature"] if sel_rule == "boltzmann_seeded" else 0.0
        masking = norm["actionMasking"]
        expected_keys = tuple(parameter_shapes_v2(arch).keys())

        with np.load(pop_path, allow_pickle=False) as archive:
            stacked = {k: archive[k] for k in expected_keys}

        pop_count = int(stacked["W1"].shape[0])
        norm["populationSize"] = pop_count
        population: list[TeamPolicyV2] = []
        for idx in range(pop_count):
            params_i = {k: stacked[k][idx].astype(np.float32, copy=True) for k in expected_keys}
            population.append(
                TeamPolicyV2(
                    params_i,
                    architecture=arch,
                    selection_rule=sel_rule,
                    temperature=temp if sel_rule == "boltzmann_seeded" else 0.0,
                    action_masking=masking,
                )
            )

        bit_gen = np.random.PCG64()
        bit_gen.state = rng_doc["bit_generator_state"]
        evo_rng = np.random.Generator(bit_gen)

        gen = int(state_doc["generation"])

        # Reconcile metrics.jsonl in case an abrupt power loss occurred aftercheckpoint `gen`
        metrics_path = exp_dir / "metrics.jsonl"
        if metrics_path.is_file():
            existing_rows = _read_jsonl(metrics_path)
            if len(existing_rows) > gen:
                trimmed = "".join(
                    json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n"
                    for r in existing_rows[:gen]
                )
                atomic_write_bytes(metrics_path, trimmed.encode("utf-8"))

        random_baseline = state_doc.get("random_baseline")
        if not isinstance(random_baseline, dict):
            val_cases = [
                {
                    "seed": s,
                    "scenario_id": norm["scenarioId"],
                    "difficulty": norm["difficulty"],
                    "waves_target": norm["wavesTarget"],
                    "cooperation": norm["cooperation"],
                    "max_steps": norm["wavesTarget"] * 30,
                }
                for s in val_seeds
            ]
            random_baseline = evaluate_random_fast(
                val_cases,
                masked=False,
                fitness_profile=norm["fitnessProfile"],
            )

        resumed_state = "completed" if gen >= norm["generations"] else "ready"
        return cls(
            exp_dir,
            norm,
            evolution_seed=evolution_seed,
            validation_seeds=val_seeds,
            population=population,
            evo_rng=evo_rng,
            generation=gen,
            random_baseline=random_baseline,
            g0_diversity_l2=state_doc.get("g0_diversity_l2"),
            steps_cumulative=int(state_doc.get("steps_cumulative", 0)),
            cpu_seconds_cumulative=float(state_doc.get("cpu_seconds_cumulative", 0.0)),
            wall_seconds_cumulative=float(state_doc.get("wall_seconds_cumulative", 0.0)),
            best_waves_ever=int(state_doc.get("best_waves_ever", 0)),
            victories_ever=int(state_doc.get("victories_ever", 0)),
            record_waves=int(state_doc.get("record_waves", -1)),
            first_coop_recorded=bool(state_doc.get("first_coop_recorded", False)),
            first_victory_recorded=bool(state_doc.get("first_victory_recorded", False)),
            stopped_highlight_recorded=bool(state_doc.get("stopped_highlight_recorded", False)),
            best_historical_gen=state_doc.get("best_historical_gen"),
            best_historical_key=state_doc.get("best_historical_key"),
            lineage=state_doc.get("lineage"),
            trainer_state=resumed_state,
            stop_reason=state_doc.get("stop_reason"),
        )

    def _ensure_pool(self) -> Any:
        if self.workers <= 1:
            return None
        if self._pool is None:
            ctx = mp.get_context("spawn")
            self._pool = ctx.Pool(processes=self.workers, initializer=_worker_init)
        return self._pool

    def _terminate_pool(self) -> None:
        if self._pool is not None:
            try:
                self._pool.terminate()
                self._pool.join()
            except Exception:
                pass
            finally:
                self._pool = None

    def close(self) -> None:
        """Cleanly shut down worker pool and release OS handles on Windows."""
        self._closed = True
        if self._pool is not None:
            pool = self._pool
            self._pool = None
            try:
                pool.close()
                pool.join()
            except Exception:
                try:
                    pool.terminate()
                    pool.join()
                except Exception:
                    pass

    def __enter__(self) -> "PopulationTrainer":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def get_status(self) -> dict[str, Any]:
        return {
            "state": self._state,
            "generation": self.generation,
            "generationsPlanned": self.generations_planned,
            "elapsedSeconds": round(self.wall_seconds_cumulative, 3),
            "cpuSeconds": round(self.cpu_seconds_cumulative, 3),
            "stepsCumulative": self.steps_cumulative,
            "stepsPerSecond": round(self.last_steps_per_second, 1),
            "bestWavesEver": self.best_waves_ever,
            "victoriesEver": self.victories_ever,
            "bestHistoricalGen": self.best_historical_gen,
            "stopReason": self.stop_reason,
        }

    def sample_live_policy(self) -> tuple[str, TeamPolicyV2, dict[str, Any]]:
        """Thread-safe sample of a real active team and training seed from the current generation."""
        with self._live_lock:
            idx = self._live_cursor % len(self.population)
            self._live_cursor += 1
            train_cases = self._train_cases_for_gen(self.generation)
            case = dict(train_cases[idx % len(train_cases)])
            pol = self.population[idx].copy()
            label = f"Equipo #{idx + 1} · Gen {self.generation}"
            self._live_snapshot = (label, pol, case)
            return label, pol.copy(), dict(case)

    def get_best_team_policy(self, generation: int | None = None) -> tuple[str, TeamPolicyV2, dict[str, Any]]:
        """Load the saved champion of a specific generation (or historical best validation champion)."""
        target_gen = generation
        if target_gen is None:
            if self.best_historical_gen is not None:
                target_gen = self.best_historical_gen
            elif self.generation > 0:
                target_gen = self.generation - 1

        if target_gen is not None:
            champ_dir = self.exp_dir / "champions" / f"gen-{int(target_gen):04d}"
            if champ_dir.is_dir():
                pol, _ = load_team_v2(champ_dir)
                return f"Campeón · Gen {int(target_gen)}", pol, dict(self.val_cases[0])

        return f"Equipo inicial · Gen {self.generation}", self.population[0].copy(), dict(self.val_cases[0])

    def _compute_population_diversity(self, attempted_counts: list[int]) -> dict[str, float]:
        vecs32 = [team.flat_vector() for team in self.population]
        mat64 = np.vstack([v.astype(np.float64) for v in vecs32])
        p_count = len(vecs32)

        unique_hashes = {sha256(v.tobytes()).hexdigest() for v in vecs32}
        pair_dists: list[np.ndarray] = []
        for i in range(p_count - 1):
            pair_dists.append(np.linalg.norm(mat64[i + 1 :] - mat64[i], axis=1))
        genotypic_l2 = float(np.concatenate(pair_dists).mean()) if pair_dists else 0.0

        if self.g0_diversity_l2 is None:
            self.g0_diversity_l2 = genotypic_l2 if genotypic_l2 > 1e-12 else 1.0
        denom = self.g0_diversity_l2 if (self.g0_diversity_l2 and self.g0_diversity_l2 > 1e-12) else 1.0
        ratio_g0 = genotypic_l2 / denom

        total_att = sum(attempted_counts)
        if total_att > 0:
            entropy = -sum(
                (c / total_att) * math.log2(c / total_att)
                for c in attempted_counts
                if c > 0
            )
        else:
            entropy = 0.0

        return {
            "genotypicL2": round(genotypic_l2, 4),
            "ratioG0": round(ratio_g0, 4),
            "uniqueGenomesPct": round(100.0 * len(unique_hashes) / max(1, p_count), 2),
            "phenotypicEntropyBits": round(entropy, 4),
        }

    def _record_highlight(self, kind: str, generation: int, message: str, **extra: Any) -> None:
        payload = {
            "kind": kind,
            "generation": int(generation),
            "message": message,
            "episodeId": f"gen-{int(generation):04d}",
            "timestamp": _utc_now_iso(),
            **extra,
        }
        _append_jsonl_flushed(self.exp_dir / "events_highlights.jsonl", payload)

    def _tournament_pick(self, rank_by_idx: list[int]) -> int:
        k = min(self.tournament_size, self.population_size)
        contenders = self.evo_rng.choice(self.population_size, size=k, replace=False)
        # Lower rank index (0 = best) wins
        best_c = int(contenders[0])
        best_r = rank_by_idx[best_c]
        for c in contenders[1:]:
            ci = int(c)
            if rank_by_idx[ci] < best_r:
                best_c = ci
                best_r = rank_by_idx[ci]
        return best_c

    def _breed_next_generation(
        self,
        sorted_indices: list[int],
        next_gen_idx: int,
        diversity_ratio_g0: float,
    ) -> tuple[list[TeamPolicyV2], list[dict[str, Any]]]:
        """Produce generation `next_gen_idx` via elitism, modular/BLX crossover, multiscale mutation, and immigrants."""
        rank_by_idx = [0] * self.population_size
        for rank_pos, cand_idx in enumerate(sorted_indices):
            rank_by_idx[cand_idx] = rank_pos

        next_pop: list[TeamPolicyV2] = []
        next_lineage: list[dict[str, Any]] = []
        seen_elite_hashes: set[str] = set()

        # 1. Protected unique elites
        for cand_idx in sorted_indices:
            if len(next_pop) >= self.elites:
                break
            pol = self.population[cand_idx]
            h = sha256(pol.flat_vector().tobytes()).hexdigest()
            if h not in seen_elite_hashes:
                seen_elite_hashes.add(h)
                next_pop.append(pol.copy())
                next_lineage.append({"slot": len(next_pop) - 1, "origin": "elite", "parents": [cand_idx]})

        # Fill remaining elite slots if population had exact duplicates
        for cand_idx in sorted_indices:
            if len(next_pop) >= self.elites:
                break
            next_pop.append(self.population[cand_idx].copy())
            next_lineage.append({"slot": len(next_pop) - 1, "origin": "elite_dup", "parents": [cand_idx]})

        # 2. Adaptive diversity immigrants (boosted to up to 4 when ratioG0 < 0.35)
        n_immigrants = self.base_immigrants
        if diversity_ratio_g0 < 0.35 and self.base_immigrants > 0:
            n_immigrants = max(n_immigrants, min(4, max(0, self.population_size - len(next_pop) - 2)))
        n_immigrants = min(n_immigrants, max(0, self.population_size - len(next_pop)))

        offspring_target = self.population_size - len(next_pop) - n_immigrants

        # 3. Tournament selection + Modular (55%) / BLX (20%) / Clone (25%) + Multiscale mutation
        for _ in range(offspring_target):
            pa_idx = self._tournament_pick(rank_by_idx)
            u_cross = float(self.evo_rng.random())
            if u_cross < self.modular_crossover_rate:
                pb_idx = self._tournament_pick(rank_by_idx)
                if pb_idx == pa_idx:
                    pb_idx = sorted_indices[1] if sorted_indices[0] == pa_idx else sorted_indices[0]
                child_params = crossover_modular_v2(
                    self.population[pa_idx],
                    self.population[pb_idx],
                    self.evo_rng,
                )
                origin = "modular_crossover"
                parents = [pa_idx, pb_idx]
            elif u_cross < (self.modular_crossover_rate + self.blx_crossover_rate):
                pb_idx = self._tournament_pick(rank_by_idx)
                if pb_idx == pa_idx:
                    pb_idx = sorted_indices[1] if sorted_indices[0] == pa_idx else sorted_indices[0]
                child_params = crossover_blx_v2(
                    self.population[pa_idx],
                    self.population[pb_idx],
                    self.evo_rng,
                )
                origin = "blx_crossover"
                parents = [pa_idx, pb_idx]
            else:
                child_params = self.population[pa_idx].parameter_dict()
                origin = "clone_mutated"
                parents = [pa_idx]

            focused = bool(self.evo_rng.random() < 0.65)
            mutated_params = mutate_parameters_v2(
                child_params,
                self.evo_rng,
                focused=focused,
                prob=self.mutation_rate if focused else self.team_mutation_prob,
                sigma=self.mutation_sigma if focused else self.team_mutation_sigma,
            )
            child_policy = TeamPolicyV2(
                mutated_params,
                architecture=self.architecture,
                selection_rule=self.selection_rule,
                temperature=self.temperature if self.selection_rule == "boltzmann_seeded" else 0.0,
                action_masking=self.action_masking,
            )
            next_pop.append(child_policy)
            next_lineage.append(
                {
                    "slot": len(next_pop) - 1,
                    "origin": f"{origin}_{'focused' if focused else 'team'}",
                    "parents": parents,
                }
            )

        # 4. Fresh Glorot immigrants drawn from self.evo_rng
        for imm_i in range(n_immigrants):
            imm_team = initial_team_v2(
                self.evo_rng,
                candidate_id=imm_i,
                architecture=self.architecture,
                selection_rule=self.selection_rule,
                temperature=self.temperature if self.selection_rule == "boltzmann_seeded" else 0.30,
                action_masking=self.action_masking,
            )
            next_pop.append(imm_team)
            next_lineage.append({"slot": len(next_pop) - 1, "origin": "immigrant", "parents": []})

        assert len(next_pop) == self.population_size
        return next_pop, next_lineage

    def _sync_manifest(self, status: str, last_win_rate: float | None = None) -> None:
        manifest_path = self.exp_dir / "manifest.json"
        doc: dict[str, Any] = {}
        if manifest_path.is_file():
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                doc = loaded
        now = _utc_now_iso()
        doc.setdefault("id", self.exp_dir.name)
        doc.setdefault("name", self.config.get("name", self.exp_dir.name))
        doc.setdefault("run_kind", self.config.get("runKind", "interactive"))
        doc.setdefault("createdAt", now)
        doc["updatedAt"] = now
        doc["status"] = status
        doc["world_revision"] = WORLD_REVISION_V2
        doc["bestWaves"] = self.best_waves_ever
        if last_win_rate is not None:
            doc["winRate"] = round(float(last_win_rate), 4)
        else:
            doc.setdefault("winRate", 0.0)
        doc["generationsCompleted"] = self.generation
        doc["generationsPlanned"] = self.generations_planned
        doc["bestHistoricalGen"] = self.best_historical_gen
        doc["resumable"] = status != "completed" and self.generation < self.generations_planned
        doc.setdefault("source_sha256", _collect_v2_source_hashes())
        atomic_write_json(manifest_path, doc)

    def save_checkpoint(self) -> dict[str, Any]:
        """Atomically persist full population float32 tensors, PCG64 RNG state, and trainer state."""
        ckpt_rel = f"checkpoints/gen-{self.generation:04d}"
        ckpt_dir = self.exp_dir / ckpt_rel
        ckpt_dir.mkdir(parents=True, exist_ok=True)

        keys = tuple(parameter_shapes_v2(self.architecture).keys())
        stacked = {
            k: np.stack([team.parameters[k] for team in self.population], axis=0).astype(np.float32, copy=False)
            for k in keys
        }
        pop_buf = BytesIO()
        np.savez(pop_buf, **stacked)
        pop_bytes = pop_buf.getvalue()
        pop_sha = sha256(pop_bytes).hexdigest()
        atomic_write_bytes(ckpt_dir / "population.npz", pop_bytes)

        rng_doc = {
            "rng_version": RNG_VERSION_V2,
            "evolution_seed": self.evolution_seed,
            "schedule_cursor": self.generation,
            "bit_generator_state": self.evo_rng.bit_generator.state,
        }
        atomic_write_json(ckpt_dir / "rng_state.json", rng_doc)

        state_doc = {
            "generation": self.generation,
            "generations_planned": self.generations_planned,
            "g0_diversity_l2": self.g0_diversity_l2,
            "steps_cumulative": self.steps_cumulative,
            "cpu_seconds_cumulative": round(self.cpu_seconds_cumulative, 6),
            "wall_seconds_cumulative": round(self.wall_seconds_cumulative, 6),
            "best_waves_ever": self.best_waves_ever,
            "victories_ever": self.victories_ever,
            "record_waves": self.record_waves,
            "first_coop_recorded": self.first_coop_recorded,
            "first_victory_recorded": self.first_victory_recorded,
            "stopped_highlight_recorded": self.stopped_highlight_recorded,
            "best_historical_gen": self.best_historical_gen,
            "best_historical_key": self.best_historical_key,
            "random_baseline": self.random_baseline,
            "lineage": self.lineage,
            "trainer_state": self._state,
            "stop_reason": self.stop_reason,
            "saved_at": _utc_now_iso(),
        }
        state_bytes = (json.dumps(state_doc, indent=2, allow_nan=False, ensure_ascii=False) + "\n").encode("utf-8")
        state_sha = sha256(state_bytes).hexdigest()
        atomic_write_bytes(ckpt_dir / "state.json", state_bytes)

        latest_doc = {
            "generation": self.generation,
            "checkpoint_dir": ckpt_rel,
            "population_sha256": pop_sha,
            "state_sha256": state_sha,
            "updatedAt": _utc_now_iso(),
        }
        atomic_write_json(self.exp_dir / "checkpoints" / "latest.json", latest_doc)
        return latest_doc

    def run_next_generation(
        self,
        *,
        on_candidate_done: Callable[[dict[str, Any]], None] | None = None,
        should_pause_or_stop: Callable[[], str | None] | None = None,
    ) -> dict[str, Any] | None:
        """Evaluate current population, validate champion, persist artifacts, and breed next generation.

        Returns the completed generation metric record (matching metrics.jsonl) or None if paused/stopped.
        """
        if self._closed:
            raise RuntimeError("PopulationTrainer is already closed")

        if self.generation >= self.generations_planned:
            self._state = "completed"
            return None

        if self.wall_seconds_cumulative >= self.max_wall_seconds:
            self._state = "stopped"
            self.stop_reason = f"Límite de tiempo real alcanzado ({self.max_wall_seconds:.0f} s)"
            if not self.stopped_highlight_recorded:
                self.stopped_highlight_recorded = True
                self._record_highlight("stopped", self.generation, self.stop_reason)
            return None

        if self.cpu_seconds_cumulative >= self.max_cpu_seconds:
            self._state = "stopped"
            self.stop_reason = f"Límite de tiempo de CPU alcanzado ({self.max_cpu_seconds:.0f} s)"
            if not self.stopped_highlight_recorded:
                self.stopped_highlight_recorded = True
                self._record_highlight("stopped", self.generation, self.stop_reason)
            return None

        if should_pause_or_stop is not None:
            sig0 = should_pause_or_stop()
            if sig0:
                self._state = "paused" if sig0 == "pause" else "stopped"
                if sig0 == "stop" and not self.stopped_highlight_recorded:
                    self.stopped_highlight_recorded = True
                    self.stop_reason = "Detenido por el usuario"
                    self._record_highlight("stopped", self.generation, "Entrenamiento detenido y guardado por el usuario.")
                return None

        self._state = "running"
        gen = self.generation
        t_wall0 = time.monotonic()
        t_driver_cpu0 = time.process_time()

        train_cases = self._train_cases_for_gen(gen)
        policy_spec = (self.architecture, self.selection_rule, self.temperature, self.action_masking)
        tasks = [
            (
                idx,
                self.population[idx].parameter_dict(),
                policy_spec,
                train_cases,
                self.fitness_profile,
            )
            for idx in range(self.population_size)
        ]

        results_by_idx: dict[int, tuple[list[dict[str, Any]], list[float], float]] = {}
        gen_steps_so_far = 0
        workers_cpu_total = 0.0

        pool = self._ensure_pool()
        if pool is None:
            for task in tasks:
                if should_pause_or_stop is not None:
                    sig = should_pause_or_stop()
                    if sig:
                        self._state = "paused" if sig == "pause" else "stopped"
                        if sig == "stop" and not self.stopped_highlight_recorded:
                            self.stopped_highlight_recorded = True
                            self.stop_reason = "Detenido por el usuario"
                            self._record_highlight("stopped", gen, "Entrenamiento detenido y guardado por el usuario.")
                        return None

                c_idx, ep_metrics, ep_fits, w_cpu = _evaluate_candidate_task(task)
                results_by_idx[c_idx] = (ep_metrics, ep_fits, w_cpu)
                workers_cpu_total += w_cpu
                gen_steps_so_far += sum(int(m["steps"]) for m in ep_metrics)
                with self._live_lock:
                    self._live_snapshot = (
                        f"Equipo #{c_idx + 1} · Gen {gen}",
                        self.population[c_idx].copy(),
                        dict(train_cases[c_idx % len(train_cases)]),
                    )
                if on_candidate_done is not None:
                    dt_wall = max(1e-4, time.monotonic() - t_wall0)
                    on_candidate_done(
                        {
                            "generation": gen,
                            "candidateIndex": c_idx,
                            "evaluationsDone": len(results_by_idx),
                            "evaluationsTotal": self.population_size,
                            "stepsPerSecond": round(gen_steps_so_far / dt_wall, 1),
                        }
                    )
        else:
            interrupted_sig: str | None = None
            iterator = pool.imap_unordered(_evaluate_candidate_task, tasks, chunksize=1)
            for c_idx, ep_metrics, ep_fits, w_cpu in iterator:
                results_by_idx[c_idx] = (ep_metrics, ep_fits, w_cpu)
                workers_cpu_total += w_cpu
                gen_steps_so_far += sum(int(m["steps"]) for m in ep_metrics)
                with self._live_lock:
                    self._live_snapshot = (
                        f"Equipo #{c_idx + 1} · Gen {gen}",
                        self.population[c_idx].copy(),
                        dict(train_cases[c_idx % len(train_cases)]),
                    )
                if on_candidate_done is not None:
                    dt_wall = max(1e-4, time.monotonic() - t_wall0)
                    on_candidate_done(
                        {
                            "generation": gen,
                            "candidateIndex": c_idx,
                            "evaluationsDone": len(results_by_idx),
                            "evaluationsTotal": self.population_size,
                            "stepsPerSecond": round(gen_steps_so_far / dt_wall, 1),
                        }
                    )
                if should_pause_or_stop is not None:
                    sig = should_pause_or_stop()
                    if sig:
                        interrupted_sig = sig
                        break

            if interrupted_sig is not None:
                self._terminate_pool()
                self._state = "paused" if interrupted_sig == "pause" else "stopped"
                if interrupted_sig == "stop" and not self.stopped_highlight_recorded:
                    self.stopped_highlight_recorded = True
                    self.stop_reason = "Detenido por el usuario"
                    self._record_highlight("stopped", gen, "Entrenamiento detenido y guardado por el usuario.")
                return None

        # Aggregate training metrics & rank candidates lexicographically by (wins, fitness_mean, waves_mean, survivors_mean, -idx)
        cand_scores: list[tuple[tuple[int, float, float, float, int], int]] = []
        cand_fitness_means: list[float] = []
        train_waves_all: list[int] = []
        train_survivors_all: list[int] = []
        train_all_alive_all: list[int] = []
        train_steps_all: list[int] = []
        train_wins_total = 0
        train_attempted_totals = [0] * ACT_DIM_V2

        for idx in range(self.population_size):
            ep_metrics, ep_fits, _ = results_by_idx[idx]
            k_eps = float(len(ep_metrics))
            wins_i = sum(1 for m in ep_metrics if m["won"])
            fit_mean_i = sum(ep_fits) / k_eps
            waves_mean_i = sum(float(m["waves_cleared"]) for m in ep_metrics) / k_eps
            surv_mean_i = sum(float(m["alive_end"]) for m in ep_metrics) / k_eps

            cand_fitness_means.append(fit_mean_i)
            cand_scores.append(((wins_i, fit_mean_i, waves_mean_i, surv_mean_i, -idx), idx))

            train_wins_total += wins_i
            for m in ep_metrics:
                train_waves_all.append(int(m["waves_cleared"]))
                train_survivors_all.append(int(m["alive_end"]))
                train_all_alive_all.append(int(m["all_alive_steps"]))
                train_steps_all.append(int(m["steps"]))
                for a_row in m["actions_attempted"]:
                    for act_i in range(ACT_DIM_V2):
                        train_attempted_totals[act_i] += int(a_row[act_i])

        cand_scores.sort(reverse=True)
        sorted_indices = [idx for _key, idx in cand_scores]
        champ_idx = sorted_indices[0]
        champ_policy = self.population[champ_idx]

        # Evaluate generation champion on independent fixed validation cases
        val_cases = self.val_cases
        _, val_metrics, val_fits, val_cpu = _evaluate_candidate_task(
            (champ_idx, champ_policy.parameter_dict(), policy_spec, val_cases, self.fitness_profile)
        )
        workers_cpu_total += val_cpu

        val_steps = sum(int(m["steps"]) for m in val_metrics)
        gen_total_steps = gen_steps_so_far + val_steps

        # Save generation champion model atomically with SHA-256
        val_n = float(len(val_metrics))
        val_wins = sum(1 for m in val_metrics if m["won"])
        val_waves_list = [int(m["waves_cleared"]) for m in val_metrics]
        val_waves_mean = sum(val_waves_list) / val_n
        val_waves_best = max(val_waves_list)
        val_surv_mean = sum(float(m["alive_end"]) for m in val_metrics) / val_n
        val_all_alive_mean = sum(float(m["all_alive_steps"]) for m in val_metrics) / val_n
        val_dur_mean = val_steps / val_n
        val_fit_mean = sum(val_fits) / val_n
        val_fit_best = max(val_fits)
        val_fit_std = float(np.std(np.asarray(val_fits, dtype=np.float64)))
        val_win_rate = val_wins / val_n

        champ_rel_path = f"champions/gen-{gen:04d}"
        champ_dir = self.exp_dir / champ_rel_path
        champ_manifest = save_team_v2(
            champ_dir,
            champ_policy,
            metadata={
                "experiment_id": self.exp_dir.name,
                "generation": gen,
                "candidate_index": champ_idx,
                "cooperation_trained": self.cooperation,
                "scenario_id": self.scenario_id,
                "difficulty": self.difficulty,
                "waves_target": self.waves_target,
                "val_waves_mean": round(val_waves_mean, 4),
                "val_wins": val_wins,
                "val_fitness_mean": round(val_fit_mean, 6),
            },
        )
        champ_sha = str(champ_manifest["params_sha256"])

        # Update historical champion strictly using validation lexicographic rule
        hist_key = [float(val_wins), float(val_waves_mean), float(val_surv_mean), float(val_fit_mean), float(-gen)]
        if self.best_historical_key is None or hist_key > self.best_historical_key:
            self.best_historical_key = hist_key
            self.best_historical_gen = gen

        # Validation telemetry: action frequencies, death causes, food transfers, 4x4 interaction matrix
        eval_attempted = [0] * ACT_DIM_V2
        eval_applied = [0] * ACT_DIM_V2
        eval_live_ticks = 0
        eval_invalid_ticks = 0
        death_enemy = 0
        death_hunger = 0
        death_other = 0
        first_death_ticks: list[float] = []
        shared_attempts = 0
        shared_units = 0
        shared_needful = 0
        interaction_4x4 = [[0] * AGENTS for _ in range(AGENTS)]

        for m in val_metrics:
            eval_live_ticks += int(m["total_live_ticks"])
            eval_invalid_ticks += int(m["total_invalid_actions"])
            dc = m["death_causes"]
            death_enemy += int(dc.get("enemy", 0))
            death_hunger += int(dc.get("hunger", 0))
            death_other += int(dc.get("other", 0))
            fdt = m["first_death_tick"]
            first_death_ticks.append(float(m["steps"] if fdt is None else fdt))

            shared_attempts += int(m["transfer_attempts"])
            shared_units += int(m["transfer_units"])
            shared_needful += int(m["needful_transfers"])

            mat_m = m["interaction_matrix_4x4"]
            for r_i in range(AGENTS):
                for c_i in range(AGENTS):
                    interaction_4x4[r_i][c_i] += int(mat_m[r_i][c_i])

            for ag_i in range(AGENTS):
                att_row = m["actions_attempted"][ag_i]
                app_row = m["actions_applied"][ag_i]
                for act_i in range(ACT_DIM_V2):
                    eval_attempted[act_i] += int(att_row[act_i])
                    eval_applied[act_i] += int(app_row[act_i])

        eval_invalid_rate = eval_invalid_ticks / float(max(1, eval_live_ticks))
        diversity_stats = self._compute_population_diversity(train_attempted_totals)

        # Update cumulative runtime & compute stats
        gen_wall = max(1e-5, time.monotonic() - t_wall0)
        driver_cpu = max(0.0, time.process_time() - t_driver_cpu0)
        # In single-process mode workers_cpu_total is already part of driver_cpu; in pool mode add both
        gen_cpu = driver_cpu if pool is None else (driver_cpu + workers_cpu_total)

        self.steps_cumulative += gen_total_steps
        self.wall_seconds_cumulative += gen_wall
        self.cpu_seconds_cumulative += gen_cpu
        self.last_steps_per_second = gen_total_steps / gen_wall

        train_planned = self.population_size * self.train_episodes
        train_valid = len(train_waves_all)
        train_fit_arr = np.asarray(cand_fitness_means, dtype=np.float64)

        self.best_waves_ever = max(self.best_waves_ever, val_waves_best)
        self.victories_ever += val_wins

        metric_row: dict[str, Any] = {
            "gen": gen,
            "train": {
                "fitnessMean": round(float(train_fit_arr.mean()), 6),
                "fitnessBest": round(float(train_fit_arr.max()), 6),
                "fitnessStd": round(float(train_fit_arr.std()), 6),
                "wavesMean": round(sum(train_waves_all) / float(max(1, train_valid)), 4),
                "wavesBest": float(max(train_waves_all) if train_waves_all else 0),
                "wins": train_wins_total,
                "winRate": round(train_wins_total / float(max(1, train_valid)), 4),
                "winRateBounds": [
                    round(train_wins_total / float(train_planned), 4),
                    round((train_wins_total + (train_planned - train_valid)) / float(train_planned), 4),
                ],
                "survivorsMean": round(sum(train_survivors_all) / float(max(1, train_valid)), 4),
                "allAliveStepsMean": round(sum(train_all_alive_all) / float(max(1, train_valid)), 2),
                "durationMean": round(sum(train_steps_all) / float(max(1, train_valid)), 2),
                "validEpisodes": train_valid,
                "plannedEpisodes": train_planned,
            },
            "eval": {
                "fitnessMean": round(val_fit_mean, 6),
                "fitnessBest": round(val_fit_best, 6),
                "fitnessStd": round(val_fit_std, 6),
                "wavesMean": round(val_waves_mean, 4),
                "wavesBest": int(val_waves_best),
                "wins": int(val_wins),
                "winRate": round(val_win_rate, 4),
                "winRateBounds": [round(val_win_rate, 4), round(val_win_rate, 4)],
                "survivorsMean": round(val_surv_mean, 4),
                "allAliveStepsMean": round(val_all_alive_mean, 2),
                "durationMean": round(val_dur_mean, 2),
                "validEpisodes": len(val_metrics),
                "plannedEpisodes": self.val_episodes,
            },
            "randomBaseline": dict(self.random_baseline),
            "diversity": diversity_stats,
            "actionFreq": {
                "names": list(ACTION_NAMES),
                "attempted": eval_attempted,
                "applied": eval_applied,
                "invalidRate": round(eval_invalid_rate, 4),
            },
            "deathCauses": {
                "enemy": death_enemy,
                "hunger": death_hunger,
                "other": death_other,
                "meanFirstDeathTick": round(sum(first_death_ticks) / float(max(1, len(first_death_ticks))), 2),
            },
            "sharedFood": {
                "attempts": shared_attempts,
                "effective": shared_units,
                "units": shared_units,
                "needful": shared_needful,
                "successRate": round(shared_units / float(shared_attempts), 4) if shared_attempts > 0 else 0.0,
            },
            "interactionMatrix4x4": interaction_4x4,
            "cpuSeconds": round(self.cpu_seconds_cumulative, 3),
            "wallSeconds": round(self.wall_seconds_cumulative, 3),
            "stepsCumulative": int(self.steps_cumulative),
            "stepsPerSecond": round(self.last_steps_per_second, 1),
            "championModelPath": champ_rel_path,
            "championSha256": champ_sha,
        }

        _append_jsonl_flushed(self.exp_dir / "metrics.jsonl", metric_row)

        # Record real milestones in events_highlights.jsonl
        if val_waves_best > self.record_waves:
            self.record_waves = val_waves_best
            self._record_highlight(
                "record",
                gen,
                f"Nuevo récord en validación: {val_waves_best} oleadas completadas (media {val_waves_mean:.2f}).",
                wavesBest=val_waves_best,
                wavesMean=round(val_waves_mean, 4),
            )
        if shared_units > 0 and not self.first_coop_recorded:
            self.first_coop_recorded = True
            self._record_highlight(
                "first_coop",
                gen,
                f"Primera transferencia efectiva de alimento en validación ({shared_units} entregas, {shared_needful} ante necesidad).",
                effective=shared_units,
                needful=shared_needful,
            )
        if val_wins > 0 and not self.first_victory_recorded:
            self.first_victory_recorded = True
            self._record_highlight(
                "first_victory",
                gen,
                f"Primera victoria completa en validación ({val_wins}/{len(val_metrics)} episodios con los 4 protagonistas vivos).",
                wins=val_wins,
            )

        # Breed next generation if more generations remain, advancing cursor deterministically
        next_gen = gen + 1
        if next_gen < self.generations_planned:
            self.population, self.lineage = self._breed_next_generation(
                sorted_indices,
                next_gen,
                diversity_stats["ratioG0"],
            )
        self.generation = next_gen

        # Check completion, hard time caps, and periodic checkpoint schedule
        if self.generation >= self.generations_planned:
            self._state = "completed"
            self.save_checkpoint()
            self._sync_manifest("completed", last_win_rate=val_win_rate)
        elif self.wall_seconds_cumulative >= self.max_wall_seconds:
            self._state = "stopped"
            self.stop_reason = (
                f"Límite de tiempo real alcanzado ({self.wall_seconds_cumulative:.1f}s / {self.max_wall_seconds:.0f}s)"
            )
            if not self.stopped_highlight_recorded:
                self.stopped_highlight_recorded = True
                self._record_highlight("stopped", gen, self.stop_reason)
            self.save_checkpoint()
            self._sync_manifest("stopped", last_win_rate=val_win_rate)
        elif self.cpu_seconds_cumulative >= self.max_cpu_seconds:
            self._state = "stopped"
            self.stop_reason = (
                f"Límite de tiempo de CPU alcanzado ({self.cpu_seconds_cumulative:.1f}s / {self.max_cpu_seconds:.0f}s)"
            )
            if not self.stopped_highlight_recorded:
                self.stopped_highlight_recorded = True
                self._record_highlight("stopped", gen, self.stop_reason)
            self.save_checkpoint()
            self._sync_manifest("stopped", last_win_rate=val_win_rate)
        else:
            if self.generation % self.checkpoint_interval == 0:
                self.save_checkpoint()
            self._sync_manifest("running", last_win_rate=val_win_rate)

        return metric_row

    def export_network_inspector(
        self,
        generation: int,
        agent_id: int,
        compare_gen: int = 0,
    ) -> dict[str, Any]:
        """Export exact weights, per-layer statistics, and L2 evolutionary delta vs compare_gen for one protagonist."""
        if not 0 <= int(agent_id) < AGENTS:
            raise ValueError(f"agent_id must be in 0..{AGENTS - 1}")
        aid = int(agent_id)
        req_gen = int(generation)
        cmp_gen = int(compare_gen)

        champ_dir = self.exp_dir / "champions" / f"gen-{req_gen:04d}"
        if not (champ_dir / "params.npz").is_file():
            avail = sorted(
                int(p.name.split("-")[1])
                for p in (self.exp_dir / "champions").glob("gen-*")
                if p.is_dir() and (p / "params.npz").is_file()
            ) if (self.exp_dir / "champions").is_dir() else []
            if not avail:
                raise FileNotFoundError(f"No saved champions in {self.exp_dir}")
            req_gen = min(avail, key=lambda g: abs(g - req_gen))
            champ_dir = self.exp_dir / "champions" / f"gen-{req_gen:04d}"

        team, manifest = load_team_v2(champ_dir)
        ordered_keys = tuple(parameter_shapes_v2(team.architecture).keys())

        weights: dict[str, Any] = {}
        layer_stats: dict[str, dict[str, Any]] = {}
        for k in ordered_keys:
            sub = team.parameters[k][aid]
            weights[k] = np.round(sub.astype(np.float64), 5).tolist()
            sub64 = sub.astype(np.float64)
            layer_stats[k] = {
                "layer": k,
                "shape": list(sub.shape),
                "mean": round(float(np.mean(sub64)), 5),
                "std": round(float(np.std(sub64)), 5),
                "meanAbs": round(float(np.mean(np.abs(sub64))), 5),
                "maxAbs": round(float(np.max(np.abs(sub64))), 5),
                "l2Norm": round(float(np.linalg.norm(sub64)), 5),
            }

        delta_info: dict[str, Any] | None = None
        cmp_dir = self.exp_dir / "champions" / f"gen-{cmp_gen:04d}"
        if (cmp_dir / "params.npz").is_file():
            cmp_team, _ = load_team_v2(cmp_dir)
            per_layer_l2: dict[str, float] = {}
            flat_diffs: list[np.ndarray] = []
            for k in ordered_keys:
                if k not in cmp_team.parameters:
                    continue
                diff = team.parameters[k][aid].astype(np.float64) - cmp_team.parameters[k][aid].astype(np.float64)
                per_layer_l2[k] = round(float(np.linalg.norm(diff)), 5)
                flat_diffs.append(diff.ravel())

            all_diff = np.concatenate(flat_diffs) if flat_diffs else np.zeros(1, dtype=np.float64)
            total_l2 = round(float(np.linalg.norm(all_diff)), 5)
            max_abs_delta = round(float(np.max(np.abs(all_diff))), 5)
            changed_frac = round(float(np.mean(np.abs(all_diff) > 1e-6)), 5)
            delta_info = {
                "compareGen": cmp_gen,
                "totalL2": total_l2,
                "maxAbsDelta": max_abs_delta,
                "changedFraction": changed_frac,
                **{f"{k}_l2": v for k, v in per_layer_l2.items()},
                "perLayerL2": per_layer_l2,
            }

        return {
            "experimentId": self.exp_dir.name,
            "generation": req_gen,
            "compareGen": cmp_gen,
            "agentId": aid,
            "agentName": AGENT_NAMES[aid],
            "obsNames": list(OBS_NAMES_V2),
            "actionNames": list(ACTION_NAMES),
            "architecture": team.architecture,
            "outputKind": "logits",
            "samplingMode": manifest.get("selection_rule", team.selection_rule),
            "temperature": float(team.temperature) if team.selection_rule == "boltzmann_seeded" else 0.0,
            "actionMasking": bool(team.action_masking),
            "weights": weights,
            "layerStats": layer_stats,
            "deltaFromCompare": delta_info,
        }
