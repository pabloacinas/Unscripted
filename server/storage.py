"""Gestión atómica de almacenamiento, descubrimiento, informes y exportación de runs/exp-*."""

from __future__ import annotations

import datetime as dt
from decimal import Decimal, ROUND_HALF_UP
import io
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from server import pilot001

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_exp_id(exp_id: str) -> str:
    if not exp_id or not _SAFE_ID_RE.match(exp_id) or ".." in exp_id:
        raise ValueError("Identificador de experimento no válido")
    return exp_id


def make_experiment_id(name: str, runs_dir: Path) -> str:
    slug = _SLUG_RE.sub("-", (name or "experimento").strip().lower()).strip("-")[:28] or "experimento"
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    base_id = f"exp-{stamp}-{slug}"
    candidate = base_id
    idx = 2
    while (runs_dir / candidate).exists():
        candidate = f"{base_id}-{idx}"
        idx += 1
    return candidate


def write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def read_json(path: Path, default: Any = None) -> Any:
    if not path.is_file():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()


def resolve_exp_dir(runs_dir: Path, exp_id: str) -> Path:
    validate_exp_id(exp_id)
    if exp_id == "piloto-001":
        raise PermissionError("piloto-001 es un archivo histórico de solo lectura")
    exp_dir = (runs_dir / exp_id).resolve()
    runs_resolved = runs_dir.resolve()
    if runs_resolved not in exp_dir.parents:
        raise ValueError("Ruta de experimento fuera de runs/")
    return exp_dir


def list_champion_generations(exp_dir: Path) -> list[int]:
    cdir = exp_dir / "champions"
    if not cdir.is_dir():
        return []
    gens: list[int] = []
    for child in cdir.iterdir():
        if child.is_dir() and child.name.startswith("gen-"):
            try:
                g = int(child.name.split("-", 1)[1])
                if (child / "params.npz").is_file():
                    gens.append(g)
            except ValueError:
                continue
    gens.sort()
    return gens


def has_resumable_checkpoint(exp_dir: Path) -> bool:
    latest = read_json(exp_dir / "checkpoints" / "latest.json")
    if not isinstance(latest, dict):
        return False
    ck_rel = latest.get("checkpoint_dir")
    if not ck_rel:
        return False
    ck_dir = exp_dir / "checkpoints" / ck_rel
    if not ck_dir.is_dir():
        ck_dir = exp_dir / ck_rel
    return (ck_dir / "population.npz").is_file() and (ck_dir / "state.json").is_file()


def normalize_manifest_summary(exp_dir: Path, runtime_status: str | None = None) -> dict[str, Any] | None:
    manifest = read_json(exp_dir / "manifest.json")
    if not isinstance(manifest, dict):
        return None
    config = read_json(exp_dir / "config.json", {}) or {}
    gens_completed = int(manifest.get("generationsCompleted", manifest.get("generations_completed", 0)))
    gens_planned = int(manifest.get("generationsPlanned", manifest.get("generations_planned", config.get("generations", 40))))
    status = runtime_status or str(manifest.get("status", "created"))
    resumable = bool(manifest.get("resumable", has_resumable_checkpoint(exp_dir))) and status != "completed"
    if has_resumable_checkpoint(exp_dir) and gens_completed < gens_planned:
        resumable = True
    percent = round(min(100.0, (gens_completed / gens_planned * 100.0) if gens_planned > 0 else 0.0), 1)
    return {
        "id": manifest.get("id", exp_dir.name),
        "name": manifest.get("name", exp_dir.name),
        "runKind": manifest.get("run_kind", manifest.get("runKind", "interactive")),
        "createdAt": manifest.get("createdAt", manifest.get("created_at", "")),
        "updatedAt": manifest.get("updatedAt", manifest.get("updated_at", "")),
        "status": status,
        "readOnly": False,
        "isPilot001": False,
        "resumable": resumable,
        "worldRevision": manifest.get("world_revision", manifest.get("worldRevision", "v2")),
        "generationsCompleted": gens_completed,
        "generationsPlanned": gens_planned,
        "frozen": (exp_dir / "freeze.json").is_file(),
        "bestHistoricalGen": manifest.get("bestHistoricalGen"),
        "bestWaves": manifest.get("bestWaves", manifest.get("best_waves", 0)),
        "winRate": manifest.get("winRate", manifest.get("win_rate", 0.0)),
        "config": config,
        "progress": {
            "generationsCompleted": gens_completed,
            "generationsPlanned": gens_planned,
            "percent": percent,
        },
    }


def list_experiments(runs_dir: Path, active_states: dict[str, str] | None = None) -> list[dict[str, Any]]:
    active_states = active_states or {}
    items: list[dict[str, Any]] = []
    if runs_dir.is_dir():
        for child in runs_dir.iterdir():
            if not child.is_dir() or child.name == "piloto-001":
                continue
            if not (child / "manifest.json").is_file():
                continue
            item = normalize_manifest_summary(child, runtime_status=active_states.get(child.name))
            if item is not None:
                items.append(item)
    items.sort(key=lambda x: str(x.get("updatedAt", "")), reverse=True)
    p1 = pilot001.get_experiment_summary(runs_dir)
    if p1 is not None:
        p1.pop("mtime", None)
        items.append(p1)
    return items


def list_experiment_episodes(exp_dir: Path) -> list[dict[str, Any]]:
    episodes: list[dict[str, Any]] = []
    replays_dir = exp_dir / "replays"
    if replays_dir.is_dir():
        for fp in sorted(replays_dir.glob("*.json")):
            ep_id = fp.stem
            episodes.append(
                {
                    "episodeId": ep_id,
                    "label": ep_id.replace("-", " ").replace("_", " ").title(),
                    "saved": True,
                    "source": "replay",
                }
            )
    for g in list_champion_generations(exp_dir):
        ep_id = f"gen-{g:04d}"
        if not any(e["episodeId"] == ep_id for e in episodes):
            episodes.append(
                {
                    "episodeId": ep_id,
                    "label": f"Campeón · Generación {g}",
                    "generation": g,
                    "saved": False,
                    "source": "replay",
                }
            )
    return episodes


def generate_report_markdown(exp_dir: Path) -> dict[str, Any]:
    manifest = read_json(exp_dir / "manifest.json", {}) or {}
    config = read_json(exp_dir / "config.json", {}) or {}
    metrics = read_jsonl(exp_dir / "metrics.jsonl")
    highlights = read_jsonl(exp_dir / "events_highlights.jsonl")
    now = utc_now_iso()

    exp_id = manifest.get("id", exp_dir.name)
    name = manifest.get("name", exp_id)
    status = manifest.get("status", "created")
    gens_done = len(metrics)
    gens_planned = int(manifest.get("generationsPlanned", config.get("generations", 0)))

    lines = [
        f"# Informe científico — {name}",
        "",
        f"- **Identificador:** `{exp_id}`",
        f"- **Fecha de generación del informe:** `{now}`",
        f"- **Estado del experimento:** `{status}` ({gens_done}/{gens_planned} generaciones completadas)",
        f"- **Motor de simulación:** `world/{manifest.get('world_revision', 'v2')}` (protagonistas simétricos Alpha, Beta, Gamma y Delta)",
        f"- **Escenario y dificultad:** `{config.get('scenarioId', config.get('scenario_id', 'base'))}` / `{config.get('difficulty', 'normal')}` · Objetivo `{config.get('wavesTarget', config.get('waves_target', 10))}` oleadas",
        f"- **Cooperación (transferencia de alimento):** `{'Activada' if config.get('cooperation', True) else 'Desactivada'}`",
        f"- **Población y arquitectura:** `{config.get('populationSize', config.get('population_size', 48))}` equipos · `{config.get('architecture', 'mlp_v2')}` · selección `{config.get('selectionRule', config.get('selection_rule', 'boltzmann_seeded'))}`",
        "",
    ]

    snapshot: dict[str, Any] = {
        "generationsCompleted": gens_done,
        "generationsPlanned": gens_planned,
        "status": status,
    }

    if not metrics:
        lines.extend(
            [
                "## Resultados",
                "",
                "Todavía no hay generaciones completadas registradas en `metrics.jsonl`.",
                "Inicia o continúa el entrenamiento para generar evidencias reales.",
                "",
            ]
        )
    else:
        first = metrics[0]
        last = metrics[-1]
        best_row = max(
            metrics,
            key=lambda m: (
                float((m.get("eval") or {}).get("wins", 0)),
                float((m.get("eval") or {}).get("wavesMean", 0.0)),
                float((m.get("eval") or {}).get("survivorsMean", 0.0)),
                float((m.get("eval") or {}).get("fitnessMean", 0.0)),
            ),
        )
        rb = last.get("randomBaseline") or first.get("randomBaseline") or {}
        best_eval = best_row.get("eval") or {}
        first_eval = first.get("eval") or {}
        last_eval = last.get("eval") or {}
        last_train = last.get("train") or {}
        last_div = last.get("diversity") or {}
        last_act = last.get("actionFreq") or {}
        last_deaths = last.get("deathCauses") or {}
        last_shared = last.get("sharedFood") or {}

        snapshot.update(
            {
                "bestGeneration": best_row.get("gen"),
                "bestEvalWavesMean": best_eval.get("wavesMean"),
                "bestEvalWavesMax": best_eval.get("wavesBest"),
                "bestEvalWinRate": best_eval.get("winRate"),
                "g0EvalWavesMean": first_eval.get("wavesMean"),
                "lastEvalWavesMean": last_eval.get("wavesMean"),
                "randomWavesMean": rb.get("wavesMean"),
                "lastInvalidRate": last_act.get("invalidRate"),
            }
        )

        def _fmt(val: Any, digits: int = 3) -> str:
            if val is None:
                return "N/D"
            if isinstance(val, (int, float)):
                quant = Decimal("1") if digits <= 0 else Decimal(f"1e-{digits}")
                rounded = Decimal(str(val)).quantize(quant, rounding=ROUND_HALF_UP)
                return f"{rounded:.{digits}f}".replace(".", ",")
            return str(val)

        def _fmt_pct(val: Any, digits: int = 1) -> str:
            if val is None:
                return "N/D"
            if isinstance(val, (int, float)):
                quant = Decimal("1") if digits <= 0 else Decimal(f"1e-{digits}")
                scaled = Decimal(str(val)) * Decimal("100")
                rounded = scaled.quantize(quant, rounding=ROUND_HALF_UP)
                return f"{rounded:.{digits}f}".replace(".", ",")
            return str(val)

        lines.extend(
            [
                "## Resumen cuantitativo (datos reales de `metrics.jsonl`)",
                "",
                "| Métrica | Gen 0 (inicial) | Última gen (`G" + str(last.get("gen", 0)) + "`) | Mejor validación (`G" + str(best_row.get("gen", 0)) + "`) | Línea base azar |",
                "| --- | ---: | ---: | ---: | ---: |",
                f"| Oleadas medias (evaluación) | {_fmt(first_eval.get('wavesMean'), 2)} | {_fmt(last_eval.get('wavesMean'), 2)} | {_fmt(best_eval.get('wavesMean'), 2)} | {_fmt(rb.get('wavesMean'), 2)} |",
                f"| Mejor oleada alcanzada | {_fmt(first_eval.get('wavesBest'), 1)} | {_fmt(last_eval.get('wavesBest'), 1)} | {_fmt(best_eval.get('wavesBest'), 1)} | N/D |",
                f"| Tasa de victorias | {_fmt_pct(first_eval.get('winRate') or 0, 1)} % | {_fmt_pct(last_eval.get('winRate') or 0, 1)} % | {_fmt_pct(best_eval.get('winRate') or 0, 1)} % | {_fmt_pct(rb.get('winRate') or 0, 1)} % |",
                f"| Supervivientes al final | {_fmt(first_eval.get('survivorsMean'), 2)} | {_fmt(last_eval.get('survivorsMean'), 2)} | {_fmt(best_eval.get('survivorsMean'), 2)} | {_fmt(rb.get('survivorsMean'), 2)} |",
                f"| Fitness medio (evaluación) | {_fmt(first_eval.get('fitnessMean'), 4)} | {_fmt(last_eval.get('fitnessMean'), 4)} | {_fmt(best_eval.get('fitnessMean'), 4)} | N/D |",
                "",
                "## Dinámica de entrenamiento, acciones y supervivencia",
                "",
                f"- **Última generación entrenamiento:** fitness medio `{_fmt(last_train.get('fitnessMean'), 4)}`, mejor `{_fmt(last_train.get('fitnessBest'), 4)}`, oleadas medias `{_fmt(last_train.get('wavesMean'), 2)}`.",
                f"- **Acciones sin efecto (`invalidRate`):** `{_fmt_pct(last_act.get('invalidRate') or 0, 1)} %` frente a `{_fmt_pct(rb.get('invalidRate') or 0, 1)} %` en política aleatoria.",
                f"- **Diversidad poblacional:** distancia genotípica L2 `{_fmt(last_div.get('genotypicL2'), 3)}` (`ratioG0 = {_fmt(last_div.get('ratioG0'), 2)}`), genomas únicos `{_fmt(last_div.get('uniqueGenomesPct'), 1)} %`.",
                f"- **Causas de muerte acumuladas en la última evaluación:** depredadores `{last_deaths.get('enemy', 0)}`, hambre `{last_deaths.get('hunger', 0)}`, otras `{last_deaths.get('other', 0)}`.",
                f"- **Recursos compartidos (última evaluación):** `{last_shared.get('effective', 0)}` entregas efectivas de `{last_shared.get('attempts', 0)}` intentos (`{last_shared.get('needful', 0)}` ante necesidad real del receptor).",
                f"- **Rendimiento en CPU:** `{_fmt(last.get('stepsPerSecond'), 0)}` pasos/s, pasos acumulados `{last.get('stepsCumulative', 0)}`.",
                "",
                "> Nota de rigor científico: las métricas anteriores reflejan únicamente validación interna del experimento. La eficacia científica definitiva y la atribución de cooperación aprendida requieren evaluación independiente sobre casos reservados vírgenes.",
                "",
            ]
        )

    if highlights:
        lines.extend(["## Hitos registrados", ""])
        for h in highlights[-20:]:
            lines.append(f"- **Gen {h.get('generation', '?')} (`{h.get('kind', 'evento')}`):** {h.get('message', '')}")
        lines.append("")

    markdown = "\n".join(lines)
    try:
        if not (exp_dir / "freeze.json").exists():
            write_text_atomic(exp_dir / "report.md", markdown)
    except OSError:
        pass
    return {
        "experimentId": exp_id,
        "readOnly": False,
        "markdown": markdown,
        "generatedAt": now,
        "metricsSnapshot": snapshot,
    }


def build_experiment_export_zip(exp_dir: Path) -> bytes:
    exp_id = exp_dir.name
    if not (exp_dir / "report.md").is_file():
        generate_report_markdown(exp_dir)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in ("manifest.json", "config.json", "metrics.jsonl", "events_highlights.jsonl", "report.md", "freeze.json"):
            fp = exp_dir / rel
            if fp.is_file():
                zf.write(fp, arcname=f"{exp_id}/{rel}")

        # Export key champions: gen-0000, best from metrics, and latest
        gens = list_champion_generations(exp_dir)
        selected_gens: set[int] = set()
        if gens:
            selected_gens.add(gens[0])
            selected_gens.add(gens[-1])
        metrics = read_jsonl(exp_dir / "metrics.jsonl")
        if metrics:
            best_row = max(
                metrics,
                key=lambda m: (
                    float((m.get("eval") or {}).get("wins", 0)),
                    float((m.get("eval") or {}).get("wavesMean", 0.0)),
                    float((m.get("eval") or {}).get("fitnessMean", 0.0)),
                ),
            )
            if isinstance(best_row.get("gen"), int):
                selected_gens.add(best_row["gen"])

        for g in sorted(selected_gens):
            cdir = exp_dir / "champions" / f"gen-{g:04d}"
            if cdir.is_dir():
                for fp in sorted(cdir.iterdir()):
                    if fp.is_file():
                        zf.write(fp, arcname=f"{exp_id}/champions/gen-{g:04d}/{fp.name}")

        latest_ck = exp_dir / "checkpoints" / "latest.json"
        if latest_ck.is_file():
            zf.write(latest_ck, arcname=f"{exp_id}/checkpoints/latest.json")
    return buf.getvalue()
