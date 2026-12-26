"""Adaptador estrictamente de solo lectura para runs/piloto-001/.

Jamás escribe, modifica ni borra archivos dentro de runs/piloto-001/ ni validation/.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from world.v2 import AGENT_NAMES

_SAFE_EP_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_PILOT_RUN_LABELS = {
    "r1-enabled": "Réplica 1 · Con cooperación",
    "r1-disabled": "Réplica 1 · Sin cooperación",
    "r2-enabled": "Réplica 2 · Con cooperación",
    "r2-disabled": "Réplica 2 · Sin cooperación",
}
_PILOT_MODEL_PATHS = {
    "r1-enabled": ("replica-01", "enabled"),
    "r1-disabled": ("replica-01", "disabled"),
    "r2-enabled": ("replica-02", "enabled"),
    "r2-disabled": ("replica-02", "disabled"),
}


def pilot_dir(runs_dir: Path) -> Path:
    return runs_dir / "piloto-001"


def is_available(runs_dir: Path) -> bool:
    pdir = pilot_dir(runs_dir)
    return (pdir / "data" / "index.json").is_file() and (pdir / "pilot-summary.json").is_file()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def get_experiment_summary(runs_dir: Path) -> dict[str, Any] | None:
    if not is_available(runs_dir):
        return None
    pdir = pilot_dir(runs_dir)
    summary = _read_json(pdir / "pilot-summary.json")
    mtime = (pdir / "freeze.json").stat().st_mtime if (pdir / "freeze.json").is_file() else pdir.stat().st_mtime
    iso_ts = "2026-12-25T23:55:00Z"
    return {
        "id": "piloto-001",
        "name": "Piloto 001 (Archivo histórico)",
        "runKind": "pilot-001",
        "createdAt": iso_ts,
        "updatedAt": iso_ts,
        "status": "completed",
        "readOnly": True,
        "isPilot001": True,
        "resumable": False,
        "worldRevision": "v1",
        "generationsCompleted": 4,
        "generationsPlanned": 4,
        "bestWaves": 6,
        "winRate": 0.0,
        "config": {
            "generations": 4,
            "populationSize": 8,
            "wavesTarget": 10,
            "cooperation": True,
            "scenarioId": "base",
            "difficulty": "normal",
            "architecture": "mlp_v1",
            "selectionRule": "argmax_first",
        },
        "progress": {
            "generationsCompleted": 4,
            "generationsPlanned": 4,
            "percent": 100.0,
            "runsCount": len(summary.get("runs", [])),
        },
        "note": "Experimento histórico congelado (solo lectura). 4 generaciones × 8 equipos, 0 victorias; media 5,0 oleadas frente a 5,875 del azar.",
        "mtime": mtime,
    }


def get_experiment_detail(runs_dir: Path) -> dict[str, Any]:
    summary = get_experiment_summary(runs_dir)
    if summary is None:
        raise FileNotFoundError("runs/piloto-001 no disponible")
    pdir = pilot_dir(runs_dir)
    idx = _read_json(pdir / "data" / "index.json")
    episodes: list[dict[str, Any]] = []
    for run in idx.get("runs", []):
        run_id = run.get("runId", "")
        run_label = _PILOT_RUN_LABELS.get(run_id, run.get("label", run_id))
        for rep in run.get("replays", []):
            ep_id = rep.get("episodeId", "")
            gen = int(rep.get("generation", 0))
            episodes.append(
                {
                    "episodeId": ep_id,
                    "runId": run_id,
                    "label": f"{run_label} · Gen {gen}",
                    "generation": gen,
                    "arm": rep.get("arm"),
                    "caseId": rep.get("caseId"),
                    "split": rep.get("split"),
                    "readOnly": True,
                    "source": "replay",
                }
            )
    milestones = [
        {
            "kind": "historical_archive",
            "generation": 0,
            "message": "Archivo histórico Piloto 001 (P1–P4): 0 victorias en evaluación reservada; referencia de comparación para la Iteración 002.",
            "episodeId": "r1-enabled-g0",
        },
        {
            "kind": "first_coop",
            "generation": 0,
            "message": "Transferencia registrada en r1-enabled-g0 (tick 131, Delta/P4 → Gamma/P3) sin evidencia de cooperación aprendida.",
            "episodeId": "r1-enabled-g0",
        },
    ]
    return {
        "experiment": summary,
        "generationsAvailable": [0, 1, 2, 3],
        "milestones": milestones,
        "episodes": episodes,
    }


def get_metrics(runs_dir: Path) -> dict[str, Any]:
    pdir = pilot_dir(runs_dir)
    if not is_available(runs_dir):
        raise FileNotFoundError("runs/piloto-001 no disponible")
    idx = _read_json(pdir / "data" / "index.json")
    by_gen: dict[int, list[dict[str, Any]]] = {g: [] for g in range(4)}
    raw_series: list[dict[str, Any]] = []
    for run in idx.get("runs", []):
        run_id = run.get("runId", "")
        mfile = pdir / "data" / f"{run_id}-metrics.json"
        if not mfile.is_file():
            continue
        mdata = _read_json(mfile)
        for ser in mdata.get("series", []):
            raw_series.append(
                {
                    "runId": run_id,
                    "label": _PILOT_RUN_LABELS.get(run_id, run_id),
                    "arm": ser.get("arm"),
                    "replicateId": ser.get("replicateId"),
                    "points": ser.get("points", []),
                }
            )
            for pt in ser.get("points", []):
                g = int(pt.get("generation", 0))
                by_gen.setdefault(g, []).append(pt)

    random_baseline = {
        "wavesMean": 5.875,
        "winRate": 0.0,
        "survivorsMean": 0.0,
        "durationMean": None,
        "invalidRate": 0.351,
        "source": "runs/piloto-001/validation (evaluación independiente S03)",
    }

    generations: list[dict[str, Any]] = []
    for g in sorted(by_gen.keys()):
        pts = by_gen[g]
        if not pts:
            continue
        waves_vals = [float(p.get("meanWavesCompleted", 0.0)) for p in pts]
        surv_vals = [float(p.get("meanSurvivors", 0.0)) for p in pts]
        wins_total = sum(int(p.get("wins", 0)) for p in pts)
        valid_total = sum(int(p.get("validEpisodes", 0)) for p in pts)
        planned_total = sum(int(p.get("plannedEpisodes", 0)) for p in pts)
        cpu_vals = [float(p["cpuSecondsCumulative"]) for p in pts if p.get("cpuSecondsCumulative") is not None]
        generations.append(
            {
                "gen": g,
                "train": {
                    "fitnessMean": None,
                    "fitnessBest": None,
                    "fitnessStd": None,
                    "wavesMean": None,
                    "wavesBest": None,
                    "winRate": None,
                    "survivorsMean": None,
                    "durationMean": None,
                    "validEpisodes": None,
                    "plannedEpisodes": None,
                },
                "eval": {
                    "fitnessMean": None,
                    "wavesMean": round(sum(waves_vals) / len(waves_vals), 4),
                    "wavesBest": max(waves_vals),
                    "wins": wins_total,
                    "winRate": round(wins_total / valid_total, 4) if valid_total else 0.0,
                    "winRateBounds": [0.0, 0.0],
                    "survivorsMean": round(sum(surv_vals) / len(surv_vals), 4),
                    "allAliveStepsMean": None,
                    "durationMean": None,
                    "validEpisodes": valid_total,
                    "plannedEpisodes": planned_total,
                },
                "randomBaseline": random_baseline,
                "diversity": None,
                "actionFreq": None,
                "deathCauses": None,
                "sharedFood": None,
                "interactionMatrix4x4": None,
                "cpuSeconds": round(sum(cpu_vals) / len(cpu_vals), 4) if cpu_vals else None,
                "wallSeconds": None,
                "stepsCumulative": None,
                "stepsPerSecond": None,
            }
        )

    return {
        "experimentId": "piloto-001",
        "readOnly": True,
        "worldRevision": "v1",
        "generations": generations,
        "series": raw_series,
        "randomBaseline": random_baseline,
        "metadata": {
            "note": "Métricas agregadas del Piloto 001 (solo lectura). Campos no registrados en v1 se muestran como null sin inventar valores.",
            "holdoutSummary": {
                "selectedWavesMean": 5.0,
                "randomWavesMean": 5.875,
                "selectedVictories": 0,
                "selectedInvalidRate": 0.794,
                "randomInvalidRate": 0.351,
            },
        },
    }


def get_episode(runs_dir: Path, ep_id: str) -> dict[str, Any]:
    if not _SAFE_EP_RE.match(ep_id):
        raise ValueError("Identificador de episodio no válido")
    pdir = pilot_dir(runs_dir)
    path = pdir / "data" / f"{ep_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"Episodio no encontrado en Piloto 001: {ep_id}")
    raw = _read_json(path)
    frames_out: list[dict[str, Any]] = []
    for fr in raw.get("frames", []):
        agents_out = []
        for a in fr.get("agents", []):
            aid = int(a["id"])
            dec = a.get("decision")
            if isinstance(dec, dict):
                dec_copy = dict(dec)
                if isinstance(dec_copy.get("neural"), dict):
                    nc = dict(dec_copy["neural"])
                    nc.setdefault("probabilities", None)
                    dec_copy["neural"] = nc
            else:
                dec_copy = None
            agents_out.append(
                {
                    "id": aid,
                    "name": AGENT_NAMES[aid] if 0 <= aid < 4 else f"P{aid + 1}",
                    "originalLabel": f"P{aid + 1}",
                    "x": a["x"],
                    "y": a["y"],
                    "hp": a["hp"],
                    "energy": a["energy"],
                    "hunger": a["hunger"],
                    "food": a["food"],
                    "alive": a["alive"],
                    "action": a.get("action"),
                    "decision": dec_copy,
                    "stats": None,
                }
            )
        enemies_out = []
        for e in fr.get("enemies", []):
            ec = dict(e)
            ec.setdefault("maxHp", max(10 + 2 * int(fr.get("wave", 1)), int(e.get("hp", 12))))
            enemies_out.append(ec)
        res_out = []
        for r in fr.get("resources", []):
            rc = dict(r)
            rc.setdefault("maxQuantity", 3)
            res_out.append(rc)
        frames_out.append(
            {
                "worldRevision": "v1",
                "tick": fr["tick"],
                "wave": fr["wave"],
                "wavesTarget": 10,
                "phase": fr["phase"],
                "wavesCompleted": fr["wavesCompleted"],
                "done": fr["done"],
                "agents": agents_out,
                "enemies": enemies_out,
                "resources": res_out,
                "events": fr.get("events", []),
                "rawActions": fr.get("rawActions"),
            }
        )

    last_frame = frames_out[-1] if frames_out else {}
    alive_end = sum(1 for a in last_frame.get("agents", []) if a.get("alive"))
    result = {
        "world_revision": "v1",
        "steps": last_frame.get("tick", 0),
        "waves_cleared": last_frame.get("wavesCompleted", 0),
        "waves_target": 10,
        "alive_end": alive_end,
        "won": last_frame.get("wavesCompleted", 0) == 10 and alive_end == 4,
        "end_reason": "extinction" if alive_end == 0 else ("victory" if last_frame.get("wavesCompleted", 0) == 10 and alive_end == 4 else "horizon"),
    }
    run_id = raw.get("runId", "")
    return {
        "schemaVersion": 2,
        "worldRevision": "v1",
        "readOnly": True,
        "isPilot001": True,
        "source": "replay",
        "replayKind": "pilot_001_archive",
        "replayReason": f"Archivo histórico Piloto 001 ({_PILOT_RUN_LABELS.get(run_id, run_id)} · Gen {raw.get('generation', 0)})",
        "episodeMeta": {
            "experimentId": "piloto-001",
            "episodeId": ep_id,
            "runId": run_id,
            "label": f"{_PILOT_RUN_LABELS.get(run_id, run_id)} · Gen {raw.get('generation', 0)}",
            "generation": raw.get("generation", 0),
            "seed": str(raw.get("seed", "")),
            "scenarioId": "base",
            "difficulty": "normal",
            "cooperation": "enabled" in run_id,
            "originalLabels": ["P1", "P2", "P3", "P4"],
            "note": "Estadísticas acumuladas por agente no registradas en Piloto 001.",
        },
        "width": raw.get("width", 15),
        "height": raw.get("height", 11),
        "wavesTarget": 10,
        "actionNames": raw.get("actionNames", []),
        "obsNames": raw.get("obsNames", []),
        "frames": frames_out,
        "result": result,
        "actionsSha256": None,
    }


def _load_v1_params(runs_dir: Path, run_id: str, gen: int) -> dict[str, np.ndarray]:
    rep_dir, arm_dir = _PILOT_MODEL_PATHS.get(run_id, ("replica-01", "enabled"))
    npz_path = pilot_dir(runs_dir) / rep_dir / arm_dir / "learning" / f"generation-{gen:04d}" / "model" / "params.npz"
    if not npz_path.is_file():
        raise FileNotFoundError(f"Modelo v1 no encontrado: {npz_path.name}")
    with np.load(npz_path) as data:
        return {k: np.array(data[k], dtype=np.float32) for k in data.files}


def get_network(runs_dir: Path, gen: int, agent_id: int, compare_gen: int = 0, run_id: str = "r1-enabled") -> dict[str, Any]:
    if not 0 <= agent_id <= 3:
        raise ValueError("agent_id debe estar entre 0 y 3")
    if not 0 <= gen <= 3:
        raise ValueError("En Piloto 001 las generaciones disponibles son 0..3")
    params = _load_v1_params(runs_dir, run_id, gen)
    # v1 params keys: w1, b1, w2, b2, w3, b3 (shape [4, ...])
    key_map = [("W1", "w1"), ("b1", "b1"), ("W2", "w2"), ("b2", "b2"), ("W3", "w3"), ("b3", "b3")]
    weights: dict[str, Any] = {}
    layer_stats: list[dict[str, Any]] = []
    for out_key, src_key in key_map:
        arr = params.get(src_key)
        if arr is None:
            arr = params.get(out_key)
        if arr is None:
            continue
        sub = arr[agent_id]
        weights[out_key] = np.round(sub, 5).tolist()
        if out_key.startswith("W"):
            layer_stats.append(
                {
                    "layer": out_key,
                    "shape": list(sub.shape),
                    "meanAbs": round(float(np.mean(np.abs(sub))), 5),
                    "maxAbs": round(float(np.max(np.abs(sub))), 5),
                    "l2Norm": round(float(np.linalg.norm(sub)), 5),
                }
            )

    delta_info: dict[str, Any] | None = None
    if 0 <= compare_gen <= 3:
        cmp_params = _load_v1_params(runs_dir, run_id, compare_gen)
        per_layer = {}
        sq_sum = 0.0
        for out_key, src_key in key_map:
            a = params.get(src_key, params.get(out_key))
            b = cmp_params.get(src_key, cmp_params.get(out_key))
            if a is not None and b is not None:
                diff = a[agent_id] - b[agent_id]
                norm = float(np.linalg.norm(diff))
                per_layer[out_key] = round(norm, 5)
                sq_sum += float(np.sum(diff * diff))
        delta_info = {
            "compareGen": compare_gen,
            "totalL2": round(float(np.sqrt(sq_sum)), 5),
            "perLayerL2": per_layer,
        }

    return {
        "experimentId": "piloto-001",
        "runId": run_id,
        "readOnly": True,
        "generation": gen,
        "compareGen": compare_gen,
        "agentId": agent_id,
        "agentName": AGENT_NAMES[agent_id],
        "originalLabel": f"P{agent_id + 1}",
        "architecture": "mlp_v1 (36→32→16→10)",
        "outputKind": "logits",
        "samplingMode": "argmax_first",
        "temperature": 0.0,
        "weights": weights,
        "layerStats": layer_stats,
        "deltaFromCompare": delta_info,
    }


def get_report(base_dir: Path) -> dict[str, Any]:
    report_path = base_dir / "validation" / "INFORME_PILOTO.md"
    if not report_path.is_file():
        raise FileNotFoundError("validation/INFORME_PILOTO.md no encontrado")
    md = report_path.read_text(encoding="utf-8")
    return {
        "experimentId": "piloto-001",
        "readOnly": True,
        "markdown": md,
        "generatedAt": "2026-12-25T23:55:19Z",
        "metricsSnapshot": {
            "generationsCompleted": 4,
            "selectedWavesMean": 5.0,
            "randomWavesMean": 5.875,
            "victories": 0,
            "verdict": "APROBADO CON RESERVAS (alcance exploratorio)",
        },
    }


def build_export_zip(base_dir: Path) -> bytes:
    pdir = pilot_dir(base_dir / "runs")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in ("pilot-summary.json", "freeze.json", "input.json"):
            fp = pdir / rel
            if fp.is_file():
                zf.write(fp, arcname=f"piloto-001/{rel}")
        report_fp = base_dir / "validation" / "INFORME_PILOTO.md"
        if report_fp.is_file():
            zf.write(report_fp, arcname="piloto-001/INFORME_PILOTO.md")
        data_dir = pdir / "data"
        if data_dir.is_dir():
            for fp in sorted(data_dir.glob("*-metrics.json")):
                zf.write(fp, arcname=f"piloto-001/data/{fp.name}")
    return buf.getvalue()
