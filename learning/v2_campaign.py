"""CLI executor for the Phase 4 confirmatory paired campaign (5 replicas: coop vs nocoop).

Frozen confirmatory protocol (docs/PROTOCOLO_002.md §3.1 & docs/ARQUITECTURA_002.md §3.2):
- 5 independent paired replicas (r1..r5), each launching two arms from the EXACT SAME G0 initial
  neural population and training/validation seed schedule:
  * runs/exp-confirm-r{1..5}-coop/   (cooperation=True)
  * runs/exp-confirm-r{1..5}-nocoop/ (cooperation=False)
- Default confirmatory parameters: populationSize=48, generations=100, trainEpisodes=4, valEpisodes=12,
  scenarioId="base", difficulty="normal", wavesTarget=10, architecture="mlp_v2",
  selectionRule="boltzmann_seeded", temperature=0.30, actionMasking=False.
- Supports automatic checkpoint resume, standalone Markdown report generation, and exporting
  validation_candidates_002.json for Sentinel's independent holdout evaluation in Phase 5.
- Never reads or touches validation/holdout_002* or runs/piloto-001/.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import datetime as dt
import json
from pathlib import Path
import time
from typing import Any

from .v2_policy import atomic_write_bytes, atomic_write_json
from .v2_presets import default_worker_count
from .v2_trainer import PopulationTrainer

ROOT_DIR = Path(__file__).resolve().parents[1]

# Fixed public replica evolution seeds (>= 20_000_000, disjoint from 0..99 and piloto-001)
CONFIRM_REPLICA_SEEDS: dict[int, int] = {
    1: 20_260_201,
    2: 20_260_202,
    3: 20_260_203,
    4: 20_260_204,
    5: 20_260_205,
}


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _select_best_validation_row(metrics_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Select historical validation champion strictly by (wins, wavesMean, survivorsMean, fitnessMean, -gen)."""
    if not metrics_rows:
        raise ValueError("metrics_rows must not be empty")
    return max(
        metrics_rows,
        key=lambda row: (
            int((row.get("eval") or {}).get("wins", 0)),
            float((row.get("eval") or {}).get("wavesMean", 0.0)),
            float((row.get("eval") or {}).get("survivorsMean", 0.0)),
            float((row.get("eval") or {}).get("fitnessMean", 0.0)),
            -int(row.get("gen", 0)),
        ),
    )


def write_standalone_report(exp_dir: Path) -> Path:
    """Write a factual Markdown report derived solely from real metrics.jsonl rows."""
    exp_dir = Path(exp_dir).resolve()
    manifest = json.loads((exp_dir / "manifest.json").read_text(encoding="utf-8"))
    config = json.loads((exp_dir / "config.json").read_text(encoding="utf-8"))
    metrics_path = exp_dir / "metrics.jsonl"
    rows = [
        json.loads(ln)
        for ln in (metrics_path.read_text(encoding="utf-8").splitlines() if metrics_path.is_file() else [])
        if ln.strip()
    ]

    lines = [
        f"# Informe experimental — {manifest.get('name', exp_dir.name)}",
        "",
        f"- **Experimento:** `{exp_dir.name}` (`run_kind={manifest.get('run_kind', 'confirmatorio')}`)",
        f"- **Generado (UTC):** `{_utc_now_iso()}`",
        f"- **Estado:** `{manifest.get('status')}` ({len(rows)}/{config.get('generations')} generaciones)",
        f"- **Semilla evolutiva:** `{config.get('evolutionSeed', config.get('seed'))}`",
        f"- **Cooperación (`give_food`):** `{'Activada' if config.get('cooperation') else 'Desactivada'}`",
        f"- **Arquitectura y decisión:** `{config.get('architecture')}` · `{config.get('selectionRule')}` (τ={config.get('temperature')}, máscara={config.get('actionMasking')})",
        "",
    ]

    if rows:
        g0 = rows[0]
        glast = rows[-1]
        gbest = _select_best_validation_row(rows)
        rb = glast.get("randomBaseline") or {}
        lines.extend(
            [
                "## Resumen cuantitativo (validación interna)",
                "",
                f"| Indicador | Gen 0 | Mejor validación (`G{gbest['gen']}`) | Última (`G{glast['gen']}`) | Azar uniforme |",
                "| --- | ---: | ---: | ---: | ---: |",
                f"| Oleadas medias | {g0['eval']['wavesMean']:.3f} | {gbest['eval']['wavesMean']:.3f} | {glast['eval']['wavesMean']:.3f} | {rb.get('wavesMean', 0.0):.3f} |",
                f"| Victorias (`W10/4`) | {g0['eval']['wins']}/{g0['eval']['validEpisodes']} | {gbest['eval']['wins']}/{gbest['eval']['validEpisodes']} | {glast['eval']['wins']}/{glast['eval']['validEpisodes']} | {rb.get('winRate', 0.0) * 100:.1f}% |",
                f"| Supervivientes finales | {g0['eval']['survivorsMean']:.3f} | {gbest['eval']['survivorsMean']:.3f} | {glast['eval']['survivorsMean']:.3f} | {rb.get('survivorsMean', 0.0):.3f} |",
                f"| Fitness v2 medio | {g0['eval']['fitnessMean']:.4f} | {gbest['eval']['fitnessMean']:.4f} | {glast['eval']['fitnessMean']:.4f} | N/D |",
                f"| Tasa sin efecto (`invalidRate`) | {g0['actionFreq']['invalidRate'] * 100:.1f}% | {gbest['actionFreq']['invalidRate'] * 100:.1f}% | {glast['actionFreq']['invalidRate'] * 100:.1f}% | {rb.get('invalidRate', 0.0) * 100:.1f}% |",
                "",
            ]
        )

    report_path = exp_dir / "report.md"
    atomic_write_bytes(report_path, ("\n".join(lines) + "\n").encode("utf-8"))
    return report_path


def build_confirmatory_run_configs(
    *,
    replicas: Sequence[int] = (1, 2, 3, 4, 5),
    arms: Sequence[str] = ("coop", "nocoop"),
    population_size: int = 48,
    generations: int = 100,
    train_episodes: int = 4,
    val_episodes: int = 12,
    waves_target: int = 10,
    scenario_id: str = "base",
    difficulty: str = "normal",
    architecture: str = "mlp_v2",
    selection_rule: str = "boltzmann_seeded",
    temperature: float = 0.30,
    action_masking: bool = False,
    workers: int | None = None,
    checkpoint_interval: int = 10,
    max_wall_seconds: float = 3600.0,
    max_cpu_seconds: float = 28800.0,
) -> list[dict[str, Any]]:
    """Build deterministic paired run specifications for the confirmatory campaign."""
    eff_workers = default_worker_count(fast_mode=True) if workers is None else int(workers)
    specs: list[dict[str, Any]] = []
    for r in replicas:
        r_int = int(r)
        evo_seed = CONFIRM_REPLICA_SEEDS.get(r_int, 20_260_200 + r_int)
        for arm in arms:
            if arm not in ("coop", "nocoop"):
                raise ValueError(f"Unsupported arm '{arm}', expected 'coop' or 'nocoop'")
            coop_flag = arm == "coop"
            exp_id = f"exp-confirm-r{r_int}-{arm}"
            arm_label = "Con cooperación" if coop_flag else "Sin cooperación"
            specs.append(
                {
                    "replica": r_int,
                    "replica_id": f"r{r_int}",
                    "arm": arm,
                    "exp_id": exp_id,
                    "config": {
                        "name": f"Confirmatorio R{r_int} · {arm_label}",
                        "presetId": "custom",
                        "runKind": "confirmatorio",
                        "seed": evo_seed,
                        "cooperation": coop_flag,
                        "populationSize": int(population_size),
                        "generations": int(generations),
                        "trainEpisodes": int(train_episodes),
                        "valEpisodes": int(val_episodes),
                        "wavesTarget": int(waves_target),
                        "scenarioId": scenario_id,
                        "difficulty": difficulty,
                        "architecture": architecture,
                        "selectionRule": selection_rule,
                        "temperature": float(temperature),
                        "actionMasking": bool(action_masking),
                        "workers": eff_workers,
                        "checkpointInterval": int(checkpoint_interval),
                        "maxWallSeconds": float(max_wall_seconds),
                        "maxCpuSeconds": float(max_cpu_seconds),
                    },
                }
            )
    return specs


def build_candidates_manifest(
    runs_dir: Path,
    *,
    replicas: Sequence[int] = (1, 2, 3, 4, 5),
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Assemble validation_candidates_002.json compatible with validation/evaluate_002.py."""
    runs_dir = Path(runs_dir).resolve()
    entries: list[dict[str, Any]] = []

    for r in replicas:
        r_int = int(r)
        rid = f"r{r_int}"
        coop_dir = runs_dir / f"exp-confirm-r{r_int}-coop"
        nocoop_dir = runs_dir / f"exp-confirm-r{r_int}-nocoop"
        if not (coop_dir / "metrics.jsonl").is_file():
            raise FileNotFoundError(f"Missing completed coop run metrics: {coop_dir / 'metrics.jsonl'}")

        coop_rows = [
            json.loads(ln)
            for ln in (coop_dir / "metrics.jsonl").read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        g0_row = coop_rows[0]
        sel_row = _select_best_validation_row(coop_rows)

        g0_path = (coop_dir / g0_row["championModelPath"]).resolve()
        sel_path = (coop_dir / sel_row["championModelPath"]).resolve()

        item: dict[str, Any] = {
            "replica_id": rid,
            "coop_experiment_id": coop_dir.name,
            "g0_generation": int(g0_row["gen"]),
            "g0_model": str(g0_path),
            "g0_sha256": g0_row["championSha256"],
            "selected_generation": int(sel_row["gen"]),
            "selected_model": str(sel_path),
            "selected_sha256": sel_row["championSha256"],
            "selected_val_waves_mean": sel_row["eval"]["wavesMean"],
            "selected_val_wins": sel_row["eval"]["wins"],
        }

        if (nocoop_dir / "metrics.jsonl").is_file():
            nc_rows = [
                json.loads(ln)
                for ln in (nocoop_dir / "metrics.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip()
            ]
            nc_best = _select_best_validation_row(nc_rows)
            nc_path = (nocoop_dir / nc_best["championModelPath"]).resolve()
            item.update(
                {
                    "nocoop_experiment_id": nocoop_dir.name,
                    "nocoop_generation": int(nc_best["gen"]),
                    "nocoop_model": str(nc_path),
                    "nocoop_sha256": nc_best["championSha256"],
                    "nocoop_val_waves_mean": nc_best["eval"]["wavesMean"],
                    "nocoop_val_wins": nc_best["eval"]["wins"],
                }
            )
        entries.append(item)

    doc = {
        "schema_version": 2,
        "generated_utc": _utc_now_iso(),
        "selection_criterion": [
            "val_wins",
            "val_waves_mean",
            "val_alive_end_mean",
            "val_fitness_mean",
            "-generation",
        ],
        "replicas": entries,
    }
    if out_path is not None:
        atomic_write_json(Path(out_path), doc)
    return doc


def run_campaign(
    *,
    runs_dir: Path | None = None,
    replicas: Sequence[int] = (1, 2, 3, 4, 5),
    arms: Sequence[str] = ("coop", "nocoop"),
    population_size: int = 48,
    generations: int = 100,
    train_episodes: int = 4,
    val_episodes: int = 12,
    waves_target: int = 10,
    scenario_id: str = "base",
    difficulty: str = "normal",
    architecture: str = "mlp_v2",
    selection_rule: str = "boltzmann_seeded",
    temperature: float = 0.30,
    action_masking: bool = False,
    workers: int | None = None,
    checkpoint_interval: int = 10,
    max_wall_seconds: float = 3600.0,
    max_cpu_seconds: float = 28800.0,
    resume_existing: bool = True,
    candidates_out: Path | None = None,
    quiet: bool = False,
) -> dict[str, Any]:
    """Execute (or resume) the paired confirmatory campaign runs sequentially."""
    target_runs_dir = Path(runs_dir).resolve() if runs_dir is not None else (ROOT_DIR / "runs")
    target_runs_dir.mkdir(parents=True, exist_ok=True)

    specs = build_confirmatory_run_configs(
        replicas=replicas,
        arms=arms,
        population_size=population_size,
        generations=generations,
        train_episodes=train_episodes,
        val_episodes=val_episodes,
        waves_target=waves_target,
        scenario_id=scenario_id,
        difficulty=difficulty,
        architecture=architecture,
        selection_rule=selection_rule,
        temperature=temperature,
        action_masking=action_masking,
        workers=workers,
        checkpoint_interval=checkpoint_interval,
        max_wall_seconds=max_wall_seconds,
        max_cpu_seconds=max_cpu_seconds,
    )

    t0 = time.monotonic()
    completed_runs: list[dict[str, Any]] = []

    for idx, spec in enumerate(specs, start=1):
        exp_id = spec["exp_id"]
        exp_dir = target_runs_dir / exp_id
        has_ckpt = (exp_dir / "checkpoints" / "latest.json").is_file()

        if resume_existing and has_ckpt:
            trainer = PopulationTrainer.resume(exp_dir)
        else:
            trainer = PopulationTrainer.create(exp_dir, spec["config"])

        try:
            if not quiet:
                print(
                    f"[{idx}/{len(specs)}] {exp_id} (seed={trainer.evolution_seed}, "
                    f"coop={trainer.cooperation}, gen={trainer.generation}/{trainer.generations_planned}, "
                    f"workers={trainer.workers})",
                    flush=True,
                )
            last_metric: dict[str, Any] | None = None
            while trainer.generation < trainer.generations_planned:
                m = trainer.run_next_generation()
                if m is None:
                    break
                last_metric = m
                if not quiet and ((m["gen"] + 1) % max(1, min(10, generations)) == 0 or m["gen"] == 0):
                    print(
                        f"  gen {m['gen']:03d} | train_waves={m['train']['wavesMean']:.2f} "
                        f"| val_waves={m['eval']['wavesMean']:.2f} (best {m['eval']['wavesBest']}) "
                        f"| sps={m['stepsPerSecond']:.0f}",
                        flush=True,
                    )

            trainer.save_checkpoint()
            write_standalone_report(exp_dir)
            st = trainer.get_status()
            completed_runs.append(
                {
                    "exp_id": exp_id,
                    "exp_dir": str(exp_dir),
                    "replica": spec["replica"],
                    "arm": spec["arm"],
                    "evolution_seed": trainer.evolution_seed,
                    "status": st["state"],
                    "generations_completed": st["generation"],
                    "best_historical_gen": st["bestHistoricalGen"],
                    "best_waves_ever": st["bestWavesEver"],
                    "wall_seconds": st["elapsedSeconds"],
                    "last_eval_waves_mean": last_metric["eval"]["wavesMean"] if last_metric else None,
                }
            )
        finally:
            trainer.close()

    candidates_doc = None
    if "coop" in arms:
        candidates_doc = build_candidates_manifest(
            target_runs_dir,
            replicas=replicas,
            out_path=candidates_out,
        )

    return {
        "runs_dir": str(target_runs_dir),
        "total_wall_seconds": round(time.monotonic() - t0, 3),
        "runs": completed_runs,
        "candidates": candidates_doc,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Execute or resume the Unscripted Iteration 002 paired confirmatory training campaign."
    )
    parser.add_argument("--runs-dir", type=Path, default=ROOT_DIR / "runs", help="Output runs directory")
    parser.add_argument(
        "--replicas",
        type=int,
        nargs="+",
        default=[1, 2, 3, 4, 5],
        help="Replica indices to run (default: 1 2 3 4 5)",
    )
    parser.add_argument(
        "--arms",
        type=str,
        nargs="+",
        choices=["coop", "nocoop"],
        default=["coop", "nocoop"],
        help="Experimental arms per replica (default: coop nocoop)",
    )
    parser.add_argument("--population", type=int, default=48, help="Population size per generation (default: 48)")
    parser.add_argument("--generations", type=int, default=100, help="Generations per run (default: 100)")
    parser.add_argument("--train-episodes", type=int, default=4, help="Training episodes per candidate (default: 4)")
    parser.add_argument("--val-episodes", type=int, default=12, help="Validation episodes per champion (default: 12)")
    parser.add_argument("--workers", type=int, default=None, help="Parallel CPU worker processes")
    parser.add_argument("--checkpoint-every", type=int, default=10, help="Checkpoint interval in generations")
    parser.add_argument("--max-wall-seconds", type=float, default=3600.0, help="Hard wall-clock cap per run")
    parser.add_argument("--max-cpu-seconds", type=float, default=28800.0, help="Hard CPU-time cap per run")
    parser.add_argument(
        "--candidates-out",
        type=Path,
        default=None,
        help="Optional path to write validation_candidates_002.json",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print planned run configurations without training")
    parser.add_argument("--quiet", action="store_true", help="Suppress progress output")
    args = parser.parse_args(argv)

    if args.dry_run:
        specs = build_confirmatory_run_configs(
            replicas=args.replicas,
            arms=args.arms,
            population_size=args.population,
            generations=args.generations,
            train_episodes=args.train_episodes,
            val_episodes=args.val_episodes,
            workers=args.workers,
            checkpoint_interval=args.checkpoint_every,
            max_wall_seconds=args.max_wall_seconds,
            max_cpu_seconds=args.max_cpu_seconds,
        )
        print(json.dumps(specs, indent=2, ensure_ascii=False))
        return 0

    summary = run_campaign(
        runs_dir=args.runs_dir,
        replicas=args.replicas,
        arms=args.arms,
        population_size=args.population,
        generations=args.generations,
        train_episodes=args.train_episodes,
        val_episodes=args.val_episodes,
        workers=args.workers,
        checkpoint_interval=args.checkpoint_every,
        max_wall_seconds=args.max_wall_seconds,
        max_cpu_seconds=args.max_cpu_seconds,
        candidates_out=args.candidates_out,
        quiet=args.quiet,
    )
    if not args.quiet:
        print(
            f"Campaign finished: {len(summary['runs'])} run(s) in {summary['total_wall_seconds']:.1f}s.",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
