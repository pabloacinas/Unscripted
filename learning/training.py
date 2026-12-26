"""Deterministic population evolution and per-generation artifact publication."""

from collections.abc import Mapping, Sequence
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from hashlib import sha256
from io import StringIO
import json
from math import isfinite
import os
from pathlib import Path
import platform
from statistics import mean
from tempfile import TemporaryDirectory

import numpy as np

import world

from .artifacts import save_team, write_json
from .evaluation import Budget, Evaluation, ScenarioCase, evaluate_team
from .policy import HIDDEN_SIZES, RNG_VERSION, TOURNAMENT, TeamPolicy, evolution_rng, initial_team, mutate_team

TrainManifest = Mapping[int, Sequence[ScenarioCase]]
THREAD_ENV = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
)


@dataclass(frozen=True, slots=True)
class TrainConfig:
    evolution_seed: int
    population_size: int = 8
    elites: int = 2
    tournament_size: int = 3
    mutation_probability: float = 0.10
    mutation_deviation: float = 0.10
    max_generations: int = 4
    max_steps: int = 50_000
    max_cpu_seconds: float = 120
    max_wall_seconds: float = 180

    def __post_init__(self):
        if type(self.evolution_seed) is not int or not 0 <= self.evolution_seed < 2**64:
            raise ValueError("evolution_seed must be an unsigned 64-bit integer")
        if type(self.population_size) is not int or self.population_size < 2:
            raise ValueError("population_size must be at least two")
        if type(self.elites) is not int or not 1 <= self.elites < self.population_size:
            raise ValueError("elites must be positive and smaller than population_size")
        if type(self.tournament_size) is not int or not 2 <= self.tournament_size <= self.population_size:
            raise ValueError("tournament_size must be between two and population_size")
        if type(self.max_generations) is not int or self.max_generations < 1:
            raise ValueError("max_generations must be a positive integer")
        if not isfinite(self.mutation_probability) or not 0 <= self.mutation_probability <= 1:
            raise ValueError("mutation_probability must be in [0, 1]")
        if not isfinite(self.mutation_deviation) or self.mutation_deviation <= 0:
            raise ValueError("mutation_deviation must be positive and finite")


@dataclass(frozen=True, slots=True)
class RunSummary:
    status: str
    stop_reason: str
    generations_completed: int
    steps: int
    cpu_seconds: float
    wall_seconds: float
    selected_generation: int | None
    selected_model_path: str | None


@dataclass(frozen=True, slots=True)
class Candidate:
    candidate_id: int
    team: TeamPolicy
    parent_id: int | None
    origin: str


def _validate_cases(config: TrainConfig, train_manifest: TrainManifest,
                    dev_cases: Sequence[ScenarioCase]) -> None:
    if set(train_manifest) != set(range(config.max_generations)):
        raise ValueError("training manifest must contain every generation exactly once from 0")
    if not dev_cases or any(not cases for cases in train_manifest.values()):
        raise ValueError("training and validation case lists must be non-empty")
    training = [case for cases in train_manifest.values() for case in cases]
    cases = [*training, *dev_cases]
    if len({case.seed for case in cases}) != len(cases):
        raise ValueError("training and validation seeds must be unique and disjoint")
    if len({case.cooperation for case in cases}) != 1:
        raise ValueError("a training run must use the same cooperation setting for every case")


def _evaluation_record(evaluation: Evaluation) -> dict:
    episodes = evaluation.episodes
    score = None
    if evaluation.completed:
        wins = sum(episode.won for episode in episodes)
        score = {
            "wins": wins,
            "win_rate": wins / len(episodes),
            "auxiliary_mean": mean(episode.auxiliary_score for episode in episodes),
            "waves_cleared_mean": mean(episode.waves_cleared for episode in episodes),
            "alive_end_mean": mean(episode.alive_end for episode in episodes),
            "all_alive_steps_mean": mean(episode.all_alive_steps for episode in episodes),
            "transfer_attempts_mean": mean(episode.transfer_attempts for episode in episodes),
            "transfer_units_mean": mean(episode.transfer_units for episode in episodes),
        }
    return {
        "completed": evaluation.completed,
        "stop_reason": evaluation.stop_reason,
        "score": score,
        "episodes": [asdict(episode) for episode in episodes],
    }


def _fitness_key(score: dict, tiebreak: int) -> tuple[int, float, int]:
    return -score["wins"], -score["auxiliary_mean"], tiebreak


def _evaluate_generation(population: list[Candidate], record: dict, cases: Sequence[ScenarioCase],
                         dev_cases: Sequence[ScenarioCase], budget: Budget
                         ) -> tuple[list[Candidate], str | None]:
    candidates = record["candidates"]
    for candidate in population:
        candidate_record = {
            "candidate_id": candidate.candidate_id,
            "parent_id": candidate.parent_id,
            "parent_generation": record["generation"] - 1 if candidate.parent_id is not None else None,
            "origin": candidate.origin,
            "rank": None,
            "training": None,
        }
        candidates.append(candidate_record)
        evaluation = evaluate_team(candidate.team, cases, budget=budget)
        candidate_record["training"] = _evaluation_record(evaluation)
        if not evaluation.completed:
            return [], evaluation.stop_reason

    by_score = sorted(candidates, key=lambda row: _fitness_key(row["training"]["score"], row["candidate_id"]))
    champion_id = by_score[0]["candidate_id"]
    validation = evaluate_team(population[champion_id].team, dev_cases, budget=budget)
    record["validation"] = _evaluation_record(validation)
    if not validation.completed:
        return [], validation.stop_reason

    for rank, row in enumerate(by_score, start=1):
        row["rank"] = rank
    record["champion_id"] = champion_id
    return [population[row["candidate_id"]] for row in by_score], None


def _next_population(config: TrainConfig, ranked: list[Candidate], generation: int) -> list[Candidate]:
    next_population = [
        Candidate(index, parent.team, parent.candidate_id, "elite")
        for index, parent in enumerate(ranked[:config.elites])
    ]
    for candidate_id in range(config.elites, config.population_size):
        rng = evolution_rng(config.evolution_seed, TOURNAMENT, generation, candidate_id)
        tournament = rng.choice(config.population_size, size=config.tournament_size, replace=False)
        parent = ranked[min(tournament)]
        child = mutate_team(parent.team, config.evolution_seed, generation, candidate_id,
                            config.mutation_probability, config.mutation_deviation)
        next_population.append(Candidate(candidate_id, child, parent.candidate_id, "mutation"))
    return next_population


def _run_config(config: TrainConfig, train_manifest: TrainManifest,
                dev_cases: Sequence[ScenarioCase]) -> dict:
    numpy_config = StringIO()
    with redirect_stdout(numpy_config):
        np.show_config()
    sources = {"world/__init__.py": sha256(Path(world.__file__).read_bytes()).hexdigest()}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if not path.name.startswith("test_"):
            sources[f"learning/{path.name}"] = sha256(path.read_bytes()).hexdigest()
    return {
        "schema_version": 1,
        "train_config": asdict(config),
        "world_revision": world.WORLD_REVISION,
        "obs_names": list(world.OBS_NAMES),
        "action_names": list(world.ACTION_NAMES),
        "hidden_sizes": list(HIDDEN_SIZES),
        "evolution_rng": {
            "generator": "PCG64",
            "seed_sequence": "SeedSequence",
            "version": RNG_VERSION,
            "spawn_key": ["version", "purpose", "generation", "candidate", "agent_if_applicable"],
            "purpose": {"initialization": 0, "tournament": 1, "mutation": 2},
        },
        "training": {str(g): [asdict(case) for case in train_manifest[g]]
                     for g in range(config.max_generations)},
        "validation": [asdict(case) for case in dev_cases],
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "thread_environment": {key: os.getenv(key) for key in THREAD_ENV},
            "numpy_configuration": numpy_config.getvalue(),
            "source_sha256": sources,
        },
    }


def _publish_generation(output_dir: Path, record: dict, champion: Candidate) -> None:
    generation = record["generation"]
    directory_name = f"generation-{generation:04d}"
    with TemporaryDirectory(prefix=f".{directory_name}-", dir=output_dir) as temporary:
        staged = Path(temporary) / "publish"
        staged.mkdir()
        manifest = save_team(staged / "model", champion.team, generation=generation,
                             candidate_id=champion.candidate_id)
        record["model_path"] = "model"
        record["params_sha256"] = manifest["params_sha256"]
        write_json(staged / "record.json", record)
        staged.rename(output_dir / directory_name)


def _index_generations(output_dir: Path) -> tuple[list[dict], dict | None]:
    index = []
    best_key = None
    selected = None
    for path in sorted(output_dir.glob("generation-*/record.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        entry = {
            "generation": record["generation"],
            "champion_id": record["champion_id"],
            "model_path": (path.parent / record["model_path"]).relative_to(output_dir).as_posix(),
            "record_path": path.relative_to(output_dir).as_posix(),
        }
        index.append(entry)
        key = _fitness_key(record["validation"]["score"], entry["generation"])
        if best_key is None or key < best_key:
            selected = entry
            best_key = key
    return index, selected


def train(config: TrainConfig, train_manifest: TrainManifest,
          dev_cases: Sequence[ScenarioCase], *, output_dir: Path) -> RunSummary:
    """Train one arm in a new directory. No test cases are used."""
    _validate_cases(config, train_manifest, dev_cases)
    budget = Budget(config.max_steps, config.max_cpu_seconds, config.max_wall_seconds)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True)
    write_json(output_dir / "config.json", _run_config(config, train_manifest, dev_cases))

    stop_reason = "generation_limit"
    status = "completed"
    record = None

    def write_summary() -> RunSummary:
        index, selected = _index_generations(output_dir)
        summary = RunSummary(status, stop_reason, len(index), budget.steps,
                             budget.cpu_seconds, budget.wall_seconds,
                             selected["generation"] if selected is not None else None,
                             selected["model_path"] if selected is not None else None)
        write_json(output_dir / "run.json",
                   {"schema_version": 1, **asdict(summary), "generations": index})
        return summary

    def write_partial() -> None:
        if record is None:
            return
        published = output_dir / f'generation-{record["generation"]:04d}' / "record.json"
        if not published.is_file():
            write_json(output_dir / "incomplete-generation.json", record)

    try:
        ranked = []
        for generation in range(config.max_generations):
            record = {
                "schema_version": 1, "generation": generation, "candidates": [],
                "validation": None, "champion_id": None,
            }
            if generation == 0:
                population = [Candidate(i, initial_team(config.evolution_seed, i), None, "initial")
                              for i in range(config.population_size)]
            else:
                population = _next_population(config, ranked, generation)
            ranked, reason = _evaluate_generation(population, record, train_manifest[generation],
                                                  dev_cases, budget)
            if reason is not None:
                stop_reason = reason
                status = "interrupted" if reason == "interrupted" else "stopped"
                break

            _publish_generation(output_dir, record, ranked[0])
            record = None
    except KeyboardInterrupt:
        status, stop_reason = "interrupted", "interrupted"
    except Exception as error:
        status, stop_reason = "failed", "error"
        write_json(output_dir / "error.json", {"type": type(error).__name__, "message": str(error)})
        write_partial()
        write_summary()
        raise

    write_partial()
    return write_summary()
