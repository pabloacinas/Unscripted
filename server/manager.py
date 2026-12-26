"""Gestor de experimentos, entrenamiento en segundo plano y streaming WebSocket desacoplado."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from server import learning_bridge, pilot001, storage
from world.v2 import ACTION_NAMES, AGENT_NAMES, OBS_NAMES_V2, WorldV2

VALID_MODES = ("live", "best_team", "fast", "auto")


@dataclass(eq=False)
class Subscriber:
    websocket: WebSocket
    exp_id: str
    queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=48))
    mode: str = "live"
    target_fps: float = 10.0
    inspect_agent_id: int = 0
    include_neural: bool = True
    viewer_paused: bool = False
    closed: bool = False


class _ActiveSession:
    def __init__(self, exp_id: str, exp_dir: Path, config: dict[str, Any], trainer: Any):
        self.exp_id = exp_id
        self.exp_dir = exp_dir
        self.config = config
        self.trainer = trainer
        self.state = "running"  # running | paused | saving | completed | stopped | error
        self.control_signal: str | None = None  # None | "pause" | "stop"
        self.thread: threading.Thread | None = None
        self.started_monotonic = time.monotonic()
        self.elapsed_base = float(trainer.get_status().get("elapsedSeconds", 0.0)) if hasattr(trainer, "get_status") else 0.0
        self.generation = int(trainer.get_status().get("generation", 0)) if hasattr(trainer, "get_status") else 0
        self.generations_planned = int(config.get("generations", 40))
        self.evaluations_done = 0
        self.evaluations_total = int(config.get("populationSize", 32))
        self.best_waves_ever = int(trainer.get_status().get("bestWavesEver", 0)) if hasattr(trainer, "get_status") else 0
        self.victories_ever = int(trainer.get_status().get("victoriesEver", 0)) if hasattr(trainer, "get_status") else 0
        self.steps_per_second = float(trainer.get_status().get("stepsPerSecond", 0.0)) if hasattr(trainer, "get_status") else 0.0
        self.eta_seconds: float | None = None
        self.error_message: str | None = None
        self.lock = threading.Lock()
        self.last_status_emit = 0.0
        self.latest_metric: dict[str, Any] | None = None
        self.generation_version = 0


class ExperimentManager:
    def __init__(self, base_dir: Path):
        self.base_dir = base_dir.resolve()
        self.runs_dir = self.base_dir / "runs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._session: _ActiveSession | None = None
        self._subscribers: dict[str, set[Subscriber]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None
        self.measured_steps_per_sec: float | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def active_experiment_id(self) -> str | None:
        with self._lock:
            if self._session is not None and self._session.state in ("running", "saving"):
                return self._session.exp_id
            return None

    def _active_states_map(self) -> dict[str, str]:
        with self._lock:
            if self._session is not None:
                return {self._session.exp_id: self._session.state}
            return {}

    def list_experiments(self) -> list[dict[str, Any]]:
        return storage.list_experiments(self.runs_dir, active_states=self._active_states_map())

    def _independent_results(self, exp_dir: Path) -> dict[str, Any] | None:
        """Only published aggregates, matched to a frozen campaign candidate."""
        if not (exp_dir / "freeze.json").is_file():
            return None
        index = storage.read_json(self.runs_dir / "validation_candidates_002.json", {}) or {}
        for replica in index.get("replicas", []):
            for arm, group in (("coop", "selected"), ("nocoop", "nocoop")):
                if replica.get(f"{arm}_experiment_id") != exp_dir.name:
                    continue
                published = storage.read_json(self.base_dir / "validation/results_002.json", {}) or {}
                row = published.get("summaries", {}).get(replica["replica_id"], {}).get("all", {}).get(group)
                if row:
                    return {"generation": replica[f"{group}_generation"], "mean": row["mean_waves"],
                            "wins": row["wins"], "valid": row["valid"]}
        return None

    def get_experiment_detail(self, exp_id: str) -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            return pilot001.get_experiment_detail(self.runs_dir)
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")
        summary = storage.normalize_manifest_summary(exp_dir, runtime_status=self._active_states_map().get(exp_id))
        with self._lock:
            session = self._session if self._session and self._session.exp_id == exp_id else None
        return {
            "training": self._build_status_payload(session) if session else None,
            "experiment": summary,
            "independent": self._independent_results(exp_dir),
            "generationsAvailable": storage.list_champion_generations(exp_dir),
            "milestones": storage.read_jsonl(exp_dir / "events_highlights.jsonl"),
            "episodes": storage.list_experiment_episodes(exp_dir),
        }

    def create_experiment(self, name: str, preset_id: str | None, raw_config: dict[str, Any], auto_start: bool = False) -> dict[str, Any]:
        config = learning_bridge.sanitize_experiment_config(raw_config, preset_id=preset_id)
        exp_id = storage.make_experiment_id(name or "Experimento", self.runs_dir)
        exp_dir = self.runs_dir / exp_id
        exp_dir.mkdir(parents=True, exist_ok=True)
        now = storage.utc_now_iso()
        manifest = {
            "id": exp_id,
            "name": (name or exp_id).strip()[:80],
            "run_kind": "interactive",
            "createdAt": now,
            "updatedAt": now,
            "status": "created",
            "world_revision": "v2",
            "bestWaves": 0,
            "winRate": 0.0,
            "generationsCompleted": 0,
            "generationsPlanned": config["generations"],
            "resumable": False,
        }
        storage.write_json_atomic(exp_dir / "config.json", config)
        storage.write_json_atomic(exp_dir / "manifest.json", manifest)

        if auto_start:
            self.control_experiment(exp_id, "start")

        summary = storage.normalize_manifest_summary(exp_dir, runtime_status=self._active_states_map().get(exp_id))
        assert summary is not None
        return summary

    def _emit_to_exp(self, exp_id: str, message: dict[str, Any]) -> None:
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        with self._lock:
            subs = list(self._subscribers.get(exp_id, set()))
        if not subs:
            return

        def _enqueue():
            for sub in subs:
                if sub.closed:
                    continue
                if sub.queue.full():
                    try:
                        sub.queue.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                try:
                    sub.queue.put_nowait(message)
                except asyncio.QueueFull:
                    pass

        try:
            loop.call_soon_threadsafe(_enqueue)
        except RuntimeError:
            pass

    def _build_status_payload(self, session: _ActiveSession, mode: str = "live", viewer_paused: bool = False) -> dict[str, Any]:
        with session.lock:
            elapsed = session.elapsed_base + (
                time.monotonic() - session.started_monotonic if session.state == "running" else 0.0
            )
            return {
                "type": "training_status",
                "experimentId": session.exp_id,
                "state": session.state,
                "generation": session.generation,
                "generationsPlanned": session.generations_planned,
                "evaluationsDone": session.evaluations_done,
                "evaluationsTotal": session.evaluations_total,
                "elapsedSeconds": round(elapsed, 2),
                "etaSeconds": round(session.eta_seconds, 1) if session.eta_seconds is not None else None,
                "bestWavesEver": session.best_waves_ever,
                "victoriesEver": session.victories_ever,
                "mode": mode,
                "stepsPerSecond": round(session.steps_per_second, 1),
                "viewerPaused": viewer_paused,
                "error": session.error_message,
            }

    def _update_manifest_status(self, exp_dir: Path, status: str, **updates: Any) -> None:
        manifest = storage.read_json(exp_dir / "manifest.json", {}) or {}
        manifest["status"] = status
        manifest["updatedAt"] = storage.utc_now_iso()
        for k, v in updates.items():
            manifest[k] = v
        manifest["resumable"] = storage.has_resumable_checkpoint(exp_dir) and status != "completed"
        storage.write_json_atomic(exp_dir / "manifest.json", manifest)

    def _training_loop(self, session: _ActiveSession) -> None:
        exp_id = session.exp_id
        exp_dir = session.exp_dir
        prev_highlights = len(storage.read_jsonl(exp_dir / "events_highlights.jsonl"))
        try:
            self._update_manifest_status(exp_dir, "running")
            self._emit_to_exp(exp_id, self._build_status_payload(session))

            while True:
                with session.lock:
                    if session.control_signal is not None:
                        break
                    if session.generation >= session.generations_planned:
                        session.state = "completed"
                        break
                    session.evaluations_done = 0

                def _on_candidate(info: dict[str, Any]) -> None:
                    now = time.monotonic()
                    emit = False
                    with session.lock:
                        session.evaluations_done = int(info.get("evaluationsDone", info.get("done", session.evaluations_done + 1)))
                        if "evaluationsTotal" in info:
                            session.evaluations_total = int(info["evaluationsTotal"])
                        if "stepsPerSecond" in info and info["stepsPerSecond"]:
                            session.steps_per_second = float(info["stepsPerSecond"])
                            self.measured_steps_per_sec = session.steps_per_second
                        if now - session.last_status_emit >= 0.45:
                            session.last_status_emit = now
                            emit = True
                    if emit:
                        self._emit_to_exp(exp_id, self._build_status_payload(session))

                def _should_pause_or_stop() -> str | None:
                    with session.lock:
                        return session.control_signal

                metric = session.trainer.run_next_generation(
                    on_candidate_done=_on_candidate,
                    should_pause_or_stop=_should_pause_or_stop,
                )

                if metric is None:
                    # Cooperative pause or stop interrupted mid-generation
                    break

                # Generation completed
                gen_num = int(metric.get("gen", session.generation))
                ev = metric.get("eval") or {}
                eval_waves_best = int(round(float(ev.get("wavesBest", 0))))
                eval_wins = int(ev.get("wins", 0))
                eval_win_rate = float(ev.get("winRate", 0.0))
                sps = float(metric.get("stepsPerSecond", 0.0) or 0.0)

                with session.lock:
                    session.generation = gen_num + 1
                    session.evaluations_done = session.evaluations_total
                    session.best_waves_ever = max(session.best_waves_ever, eval_waves_best)
                    session.victories_ever += eval_wins
                    if sps > 0:
                        session.steps_per_second = sps
                        self.measured_steps_per_sec = sps
                    session.latest_metric = metric
                    session.generation_version += 1
                    elapsed = session.elapsed_base + (time.monotonic() - session.started_monotonic)
                    remaining = max(0, session.generations_planned - session.generation)
                    if session.generation > 0 and remaining > 0:
                        session.eta_seconds = (elapsed / session.generation) * remaining
                    else:
                        session.eta_seconds = 0.0

                self._update_manifest_status(
                    exp_dir,
                    "running",
                    generationsCompleted=session.generation,
                    bestWaves=session.best_waves_ever,
                    winRate=round(eval_win_rate, 4),
                )
                self._emit_to_exp(exp_id, {"type": "generation_complete", "metric": metric})

                # Emit any newly recorded milestones
                highlights = storage.read_jsonl(exp_dir / "events_highlights.jsonl")
                if len(highlights) > prev_highlights:
                    for h in highlights[prev_highlights:]:
                        self._emit_to_exp(
                            exp_id,
                            {
                                "type": "milestone",
                                "kind": h.get("kind", "milestone"),
                                "generation": h.get("generation", gen_num),
                                "message": h.get("message", ""),
                                "episodeId": h.get("episodeId"),
                            },
                        )
                    prev_highlights = len(highlights)

                self._emit_to_exp(exp_id, self._build_status_payload(session))

                # Check trainer internal stop (e.g. wall/CPU limit reached)
                t_status = session.trainer.get_status() if hasattr(session.trainer, "get_status") else {}
                if t_status.get("state") in ("completed", "stopped"):
                    with session.lock:
                        session.state = str(t_status["state"])
                    break

            # Finalize loop exit: save checkpoint cleanly
            with session.lock:
                sig = session.control_signal
                if sig == "pause":
                    session.state = "saving"
                elif sig == "stop":
                    session.state = "saving"
                elif session.generation >= session.generations_planned:
                    session.state = "completed"
                elif session.state == "running":
                    session.state = "stopped"
            self._emit_to_exp(exp_id, self._build_status_payload(session))

            try:
                session.trainer.save_checkpoint()
            except Exception:
                pass

            final_state = "paused" if sig == "pause" else ("stopped" if sig == "stop" else session.state)
            with session.lock:
                session.elapsed_base += time.monotonic() - session.started_monotonic
                session.state = final_state
                session.control_signal = None

            self._update_manifest_status(
                exp_dir,
                final_state,
                generationsCompleted=session.generation,
                bestWaves=session.best_waves_ever,
            )
            storage.generate_report_markdown(exp_dir)
            self._emit_to_exp(exp_id, self._build_status_payload(session))
        except Exception as exc:
            with session.lock:
                session.state = "error"
                session.error_message = str(exc)
            self._update_manifest_status(exp_dir, "error", error=str(exc))
            self._emit_to_exp(exp_id, {"type": "error", "message": f"Error durante el entrenamiento: {exc}"})
            self._emit_to_exp(exp_id, self._build_status_payload(session))
        finally:
            try:
                session.trainer.close()
            except Exception:
                pass

    def _start_or_resume_session(self, exp_id: str, exp_dir: Path) -> _ActiveSession:
        with self._lock:
            if self._session is not None and self._session.thread is not None and self._session.thread.is_alive():
                if self._session.exp_id == exp_id:
                    return self._session
                raise RuntimeError(
                    f"Ya hay un entrenamiento activo ({self._session.exp_id}). Páusalo o detenlo antes de iniciar otro."
                )

            config = storage.read_json(exp_dir / "config.json")
            if not isinstance(config, dict):
                raise FileNotFoundError(f"config.json no encontrado para {exp_id}")

            TrainerCls = learning_bridge.get_trainer_class()
            if storage.has_resumable_checkpoint(exp_dir):
                trainer = TrainerCls.resume(exp_dir)
            else:
                trainer = TrainerCls.create(exp_dir, config)

            session = _ActiveSession(exp_id, exp_dir, config, trainer)
            self._session = session
            t = threading.Thread(target=self._training_loop, args=(session,), name=f"unscripted-train-{exp_id}", daemon=True)
            session.thread = t
            t.start()
            return session

    def control_experiment(self, exp_id: str, action: str) -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            raise PermissionError("Piloto 001 es un archivo histórico de solo lectura y no puede modificarse.")
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")

        if action in ("start", "resume_training"):
            session = self._start_or_resume_session(exp_id, exp_dir)
            summary = storage.normalize_manifest_summary(exp_dir, runtime_status=session.state)
            return {"status": session.state, "checkpointSaved": False, "experiment": summary}

        if action in ("pause_training", "stop_and_save"):
            sig = "pause" if action == "pause_training" else "stop"
            target_status = "paused" if action == "pause_training" else "stopped"
            session = None
            with self._lock:
                if self._session is not None and self._session.exp_id == exp_id:
                    session = self._session
                    with session.lock:
                        session.control_signal = sig
            if session is not None and session.thread is not None and session.thread.is_alive():
                session.thread.join(timeout=20.0)
            else:
                self._update_manifest_status(exp_dir, target_status)
            ck_saved = storage.has_resumable_checkpoint(exp_dir)
            summary = storage.normalize_manifest_summary(exp_dir, runtime_status=self._active_states_map().get(exp_id))
            return {"status": summary["status"] if summary else target_status, "checkpointSaved": ck_saved, "experiment": summary}

        if action == "reset":
            with self._lock:
                if self._session is not None and self._session.exp_id == exp_id:
                    with self._session.lock:
                        self._session.control_signal = "stop"
                    if self._session.thread is not None and self._session.thread.is_alive():
                        self._session.thread.join(timeout=20.0)
                    self._session = None

            for sub_name in ("checkpoints", "champions", "replays"):
                sub = exp_dir / sub_name
                if sub.is_dir():
                    shutil.rmtree(sub, ignore_errors=True)
            for fn in ("metrics.jsonl", "events_highlights.jsonl", "report.md", "freeze.json"):
                fp = exp_dir / fn
                if fp.is_file():
                    fp.unlink()
            self._update_manifest_status(
                exp_dir,
                "created",
                generationsCompleted=0,
                bestWaves=0,
                winRate=0.0,
                resumable=False,
            )
            summary = storage.normalize_manifest_summary(exp_dir)
            return {"status": "created", "checkpointSaved": False, "experiment": summary}

        raise ValueError(f"Acción de control desconocida: {action}")

    def get_metrics(self, exp_id: str) -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            return pilot001.get_metrics(self.runs_dir)
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")
        manifest = storage.read_json(exp_dir / "manifest.json", {}) or {}
        config = storage.read_json(exp_dir / "config.json", {}) or {}
        rows = storage.read_jsonl(exp_dir / "metrics.jsonl")
        rb = rows[-1].get("randomBaseline") if rows else None
        return {
            "experimentId": exp_id,
            "readOnly": False,
            "worldRevision": manifest.get("world_revision", "v2"),
            "generations": rows,
            "randomBaseline": rb,
            "metadata": {
                "name": manifest.get("name", exp_id),
                "status": self._active_states_map().get(exp_id, manifest.get("status", "created")),
                "config": config,
            },
        }

    def get_episode(self, exp_id: str, ep_id: str) -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            return pilot001.get_episode(self.runs_dir, ep_id)
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")

        # 1. Saved replay file
        safe_ep = storage.validate_exp_id(ep_id)
        saved_fp = exp_dir / "replays" / f"{safe_ep}.json"
        if saved_fp.is_file():
            data = storage.read_json(saved_fp)
            data["source"] = "replay"
            return data

        # 2. On-demand rollout from saved champion (e.g. gen-0010 or best)
        gens = storage.list_champion_generations(exp_dir)
        if not gens:
            raise FileNotFoundError(f"Episodio no encontrado y aún no hay campeones guardados: {ep_id}")
        if safe_ep == "best":
            gen = self._pick_best_generation(exp_dir, gens)
        elif safe_ep.startswith("gen-"):
            gen = int(safe_ep.split("-", 1)[1])
        else:
            raise FileNotFoundError(f"Episodio no encontrado: {ep_id}")

        champ_dir = exp_dir / "champions" / f"gen-{gen:04d}"
        if not champ_dir.is_dir():
            raise FileNotFoundError(f"Campeón de generación {gen} no encontrado")
        policy, _meta = learning_bridge.load_team_v2(champ_dir)
        config = storage.read_json(exp_dir / "config.json", {}) or {}
        case = {
            "seed": (int(config.get("seed", 1001)) + 100003) & 0xFFFFFFFF,
            "scenario_id": config.get("scenarioId", "base"),
            "difficulty": config.get("difficulty", "normal"),
            "waves_target": int(config.get("wavesTarget", 10)),
            "cooperation": bool(config.get("cooperation", True)),
        }
        trace = learning_bridge.rollout_episode(policy, case, include_neural=True)
        trace["source"] = "replay"
        trace["replayKind"] = "best_team"
        trace["replayReason"] = f"Repetición del campeón guardado (Generación {gen})"
        trace.setdefault("episodeMeta", {})
        trace["episodeMeta"].update(
            {
                "experimentId": exp_id,
                "episodeId": safe_ep,
                "generation": gen,
                "label": f"Campeón · Generación {gen}",
            }
        )
        return trace

    def _pick_best_generation(self, exp_dir: Path, available_gens: list[int]) -> int:
        rows = storage.read_jsonl(exp_dir / "metrics.jsonl")
        avail = set(available_gens)
        valid_rows = [r for r in rows if isinstance(r.get("gen"), int) and r["gen"] in avail]
        if valid_rows:
            best = max(
                valid_rows,
                key=lambda m: (
                    float((m.get("eval") or {}).get("wins", 0)),
                    float((m.get("eval") or {}).get("wavesMean", 0.0)),
                    float((m.get("eval") or {}).get("survivorsMean", 0.0)),
                    float((m.get("eval") or {}).get("fitnessMean", 0.0)),
                    -int(m.get("gen", 0)),
                ),
            )
            return int(best["gen"])
        return available_gens[-1]

    def get_network(self, exp_id: str, gen: int, agent_id: int, compare_gen: int = 0, run_id: str = "r1-enabled") -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if not 0 <= agent_id <= 3:
            raise ValueError("agent_id debe estar entre 0 y 3")
        if exp_id == "piloto-001":
            return pilot001.get_network(self.runs_dir, gen, agent_id, compare_gen=compare_gen, run_id=run_id)

        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")

        with self._lock:
            if self._session is not None and self._session.exp_id == exp_id and hasattr(self._session.trainer, "export_network_inspector"):
                try:
                    return self._session.trainer.export_network_inspector(gen, agent_id, compare_gen=compare_gen)
                except Exception:
                    pass

        champ_dir = exp_dir / "champions" / f"gen-{gen:04d}"
        if not (champ_dir / "params.npz").is_file():
            gens = storage.list_champion_generations(exp_dir)
            if not gens:
                raise FileNotFoundError("Todavía no hay modelos campeones guardados para inspeccionar.")
            gen = min(gens, key=lambda g: abs(g - gen))
            champ_dir = exp_dir / "champions" / f"gen-{gen:04d}"

        meta = storage.read_json(champ_dir / "manifest.json", {}) or {}
        with np.load(champ_dir / "params.npz") as data:
            params = {k: np.array(data[k], dtype=np.float32) for k in data.files}

        weights: dict[str, Any] = {}
        layer_stats: list[dict[str, Any]] = []
        for k, arr in params.items():
            sub = arr[agent_id] if arr.ndim >= 2 and arr.shape[0] == 4 else arr
            weights[k] = np.round(sub, 5).tolist()
            if k.upper().startswith("W"):
                layer_stats.append(
                    {
                        "layer": k,
                        "shape": list(sub.shape),
                        "meanAbs": round(float(np.mean(np.abs(sub))), 5),
                        "maxAbs": round(float(np.max(np.abs(sub))), 5),
                        "l2Norm": round(float(np.linalg.norm(sub)), 5),
                    }
                )

        delta_info = None
        cmp_dir = exp_dir / "champions" / f"gen-{compare_gen:04d}"
        if (cmp_dir / "params.npz").is_file():
            with np.load(cmp_dir / "params.npz") as cdata:
                per_layer: dict[str, float] = {}
                sq_sum = 0.0
                for k, arr in params.items():
                    if k not in cdata.files:
                        continue
                    a = arr[agent_id] if arr.ndim >= 2 and arr.shape[0] == 4 else arr
                    b_raw = np.array(cdata[k], dtype=np.float32)
                    b = b_raw[agent_id] if b_raw.ndim >= 2 and b_raw.shape[0] == 4 else b_raw
                    if a.shape == b.shape:
                        diff = a - b
                        per_layer[k] = round(float(np.linalg.norm(diff)), 5)
                        sq_sum += float(np.sum(diff * diff))
                delta_info = {
                    "compareGen": compare_gen,
                    "totalL2": round(float(np.sqrt(sq_sum)), 5),
                    "perLayerL2": per_layer,
                }

        config = storage.read_json(exp_dir / "config.json", {}) or {}
        return {
            "experimentId": exp_id,
            "generation": gen,
            "compareGen": compare_gen,
            "agentId": agent_id,
            "agentName": AGENT_NAMES[agent_id],
            "architecture": meta.get("architecture", config.get("architecture", "mlp_v2")),
            "outputKind": "logits",
            "samplingMode": meta.get("selection_rule", meta.get("selectionRule", config.get("selectionRule", "boltzmann_seeded"))),
            "temperature": float(meta.get("temperature", config.get("temperature", 0.30))),
            "weights": weights,
            "layerStats": layer_stats,
            "deltaFromCompare": delta_info,
        }

    def compare_sync(self, payload: dict[str, Any]) -> dict[str, Any]:
        left_in = payload.get("left") or {}
        right_in = payload.get("right") or {}
        scenario_id = str(payload.get("scenarioId", "base"))
        difficulty = str(payload.get("difficulty", "normal"))
        waves_target = max(1, min(30, int(payload.get("wavesTarget", 10))))
        seed_raw = payload.get("seed")
        seed = (int(seed_raw) & 0xFFFFFFFF) if seed_raw not in (None, "") else 424242

        def _resolve_side(spec: dict[str, Any]) -> dict[str, Any]:
            kind = str(spec.get("kind", "champion"))
            if kind in ("random", "random_masked"):
                return {
                    "kind": kind,
                    "label": "Política aleatoria (enmascarada)" if kind == "random_masked" else "Política aleatoria uniforme",
                    "policy": kind,
                    "cooperation": bool(spec.get("cooperation", True)),
                }
            exp_id = str(spec.get("experimentId", ""))
            storage.validate_exp_id(exp_id)
            if exp_id == "piloto-001":
                raise ValueError("La comparación sincronizada en vivo usa modelos v2; consulta Piloto 001 en Simulaciones anteriores.")
            exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
            gens = storage.list_champion_generations(exp_dir)
            if not gens:
                raise FileNotFoundError(f"El experimento {exp_id} aún no tiene campeones guardados.")
            req_gen = spec.get("generation")
            if req_gen == "best" or req_gen is None:
                gen = self._pick_best_generation(exp_dir, gens)
            else:
                gen = int(req_gen)
                if gen not in gens:
                    gen = min(gens, key=lambda g: abs(g - gen))
            champ_dir = exp_dir / "champions" / f"gen-{gen:04d}"
            policy, _meta = learning_bridge.load_team_v2(champ_dir)
            cfg = storage.read_json(exp_dir / "config.json", {}) or {}
            coop = False if kind == "ablation" else bool(spec.get("cooperation", cfg.get("cooperation", True)))
            manifest = storage.read_json(exp_dir / "manifest.json", {}) or {}
            exp_name = manifest.get("name", exp_id)
            label = f"{exp_name} · Gen {gen}" + (" (ablación sin cooperación)" if kind == "ablation" else "")
            return {
                "kind": kind,
                "experimentId": exp_id,
                "generation": gen,
                "label": label,
                "policy": policy,
                "cooperation": coop,
            }

        left_resolved = _resolve_side(left_in)
        right_resolved = _resolve_side(right_in)
        case = {
            "seed": seed,
            "scenario_id": scenario_id,
            "difficulty": difficulty,
            "waves_target": waves_target,
            "cooperation": bool(payload.get("cooperation", True)),
        }
        return learning_bridge.rollout_comparison(left_resolved, right_resolved, case)

    def get_report(self, exp_id: str) -> dict[str, Any]:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            return pilot001.get_report(self.base_dir)
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")
        return storage.generate_report_markdown(exp_dir)

    def build_export_zip(self, exp_id: str) -> bytes:
        storage.validate_exp_id(exp_id)
        if exp_id == "piloto-001":
            return pilot001.build_export_zip(self.base_dir)
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            raise FileNotFoundError(f"Experimento no encontrado: {exp_id}")
        return storage.build_experiment_export_zip(exp_dir)

    # --- WebSocket streaming ---

    def _pick_policy_for_viewer(self, exp_id: str, mode: str) -> tuple[str, str | None, str | None, str, int, Any, dict[str, Any]] | None:
        """Devuelve (source, replay_kind, replay_reason, team_label, generation, policy, case).

        Regla estricta de honestidad:
        - source == "live" SOLO cuando hay un entrenamiento ACTIVO (state == "running") y mode == "live".
        - En cualquier otro caso (entrenamiento pausado/detenido/terminado, best_team o auto),
          source es SIEMPRE "replay" con motivo explícito.
        """
        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        config = storage.read_json(exp_dir / "config.json", {}) or {}
        default_case = {
            "seed": (int(config.get("seed", 1001)) + int(time.time() * 10) % 10000) & 0xFFFFFFFF,
            "scenario_id": config.get("scenarioId", "base"),
            "difficulty": config.get("difficulty", "normal"),
            "waves_target": int(config.get("wavesTarget", 10)),
            "cooperation": bool(config.get("cooperation", True)),
        }

        with self._lock:
            session = self._session if (self._session is not None and self._session.exp_id == exp_id) else None

        if mode == "live" and session is not None and session.state == "running":
            try:
                team_label, policy, case = session.trainer.sample_live_policy()
                return ("live", None, None, team_label, session.generation, policy, case)
            except Exception:
                pass

        # Replay path (best_team, auto, or live while training is paused/stopped/completed)
        gens = storage.list_champion_generations(exp_dir)
        if not gens:
            if session is not None and hasattr(session.trainer, "sample_live_policy"):
                try:
                    team_label, policy, case = session.trainer.sample_live_policy()
                    is_running = session.state == "running"
                    return (
                        "live" if (mode == "live" and is_running) else "replay",
                        None if (mode == "live" and is_running) else "initial_population",
                        None if (mode == "live" and is_running) else "Muestra de la población inicial (entrenamiento en pausa o preparando Gen 0)",
                        team_label,
                        session.generation,
                        policy,
                        case,
                    )
                except Exception:
                    return None
            return None

        if mode == "auto":
            highlights = storage.read_jsonl(exp_dir / "events_highlights.jsonl")
            for h in reversed(highlights):
                kind = h.get("kind")
                hgen = h.get("generation")
                if kind in ("first_victory", "first_coop", "record") and isinstance(hgen, int) and hgen in gens:
                    champ_dir = exp_dir / "champions" / f"gen-{hgen:04d}"
                    policy, _ = learning_bridge.load_team_v2(champ_dir)
                    rk = f"milestone_{kind.replace('first_', '')}"
                    return (
                        "replay",
                        rk,
                        h.get("message") or f"Acontecimiento destacado (Generación {hgen})",
                        f"Equipo destacado · Gen {hgen}",
                        hgen,
                        policy,
                        default_case,
                    )

        best_gen = gens[-1] if mode == "best_team" else self._pick_best_generation(exp_dir, gens)
        champ_dir = exp_dir / "champions" / f"gen-{best_gen:04d}"
        policy, _ = learning_bridge.load_team_v2(champ_dir)
        if mode == "live":
            reason = f"Entrenamiento no activo: repetición del mejor equipo guardado (Generación {best_gen})"
        elif mode == "auto":
            reason = f"Modo automático: repetición del mejor equipo (Generación {best_gen})"
        else:
            reason = f"Repetición del mejor equipo (Generación {best_gen})"
        return (
            "replay",
            "best_team",
            reason,
            f"Mejor equipo · Gen {best_gen}",
            best_gen,
            policy,
            default_case,
        )

    async def handle_websocket(self, websocket: WebSocket, exp_id: str) -> None:
        await websocket.accept()
        try:
            storage.validate_exp_id(exp_id)
        except ValueError as exc:
            await websocket.send_json({"type": "error", "message": str(exc)})
            await websocket.close()
            return

        if exp_id == "piloto-001":
            await websocket.send_json(
                {
                    "type": "training_status",
                    "experimentId": "piloto-001",
                    "state": "completed",
                    "generation": 4,
                    "generationsPlanned": 4,
                    "evaluationsDone": 8,
                    "evaluationsTotal": 8,
                    "elapsedSeconds": 0.0,
                    "etaSeconds": 0.0,
                    "bestWavesEver": 6,
                    "victoriesEver": 0,
                    "mode": "best_team",
                    "stepsPerSecond": 0.0,
                    "viewerPaused": False,
                    "readOnly": True,
                }
            )
            try:
                while True:
                    await websocket.receive_text()
            except Exception:
                return

        exp_dir = storage.resolve_exp_dir(self.runs_dir, exp_id)
        if not (exp_dir / "manifest.json").is_file():
            await websocket.send_json({"type": "error", "message": f"Experimento no encontrado: {exp_id}"})
            await websocket.close()
            return

        sub = Subscriber(websocket=websocket, exp_id=exp_id)
        with self._lock:
            self._subscribers.setdefault(exp_id, set()).add(sub)

        # Send initial status immediately
        await self._send_initial_status(sub, exp_dir)

        reader = asyncio.create_task(self._ws_reader(sub))
        sender = asyncio.create_task(self._ws_sender(sub))
        viewer = asyncio.create_task(self._ws_viewer(sub))
        try:
            await asyncio.wait({reader, sender, viewer}, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:
            pass
        finally:
            sub.closed = True
            for task in (reader, sender, viewer):
                if not task.done():
                    task.cancel()
            await asyncio.gather(reader, sender, viewer, return_exceptions=True)
            with self._lock:
                s = self._subscribers.get(exp_id)
                if s is not None:
                    s.discard(sub)

    async def _send_initial_status(self, sub: Subscriber, exp_dir: Path) -> None:
        with self._lock:
            session = self._session if (self._session is not None and self._session.exp_id == sub.exp_id) else None
        if session is not None:
            payload = self._build_status_payload(session, mode=sub.mode, viewer_paused=sub.viewer_paused)
        else:
            summary = storage.normalize_manifest_summary(exp_dir) or {}
            payload = {
                "type": "training_status",
                "experimentId": sub.exp_id,
                "state": summary.get("status", "created"),
                "generation": int(summary.get("generationsCompleted", 0)),
                "generationsPlanned": int(summary.get("generationsPlanned", 40)),
                "evaluationsDone": 0,
                "evaluationsTotal": int((summary.get("config") or {}).get("populationSize", 32)),
                "elapsedSeconds": 0.0,
                "etaSeconds": None,
                "bestWavesEver": int(summary.get("bestWaves", 0)),
                "victoriesEver": 0,
                "mode": sub.mode,
                "stepsPerSecond": 0.0,
                "viewerPaused": sub.viewer_paused,
            }
        await sub.queue.put(payload)

    def _drain_sim_frames(self, sub: Subscriber) -> None:
        kept: list[dict[str, Any]] = []
        while not sub.queue.empty():
            try:
                item = sub.queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            if item.get("type") != "sim_frame":
                kept.append(item)
        for item in kept:
            try:
                sub.queue.put_nowait(item)
            except asyncio.QueueFull:
                break

    async def _ws_reader(self, sub: Subscriber) -> None:
        try:
            while not sub.closed:
                raw = await sub.websocket.receive_text()
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                mtype = msg.get("type")
                if mtype == "set_mode":
                    mode = str(msg.get("mode", "live"))
                    if mode in VALID_MODES:
                        sub.mode = mode
                        self._drain_sim_frames(sub)
                        await self._send_initial_status(sub, self.runs_dir / sub.exp_id)
                elif mtype == "set_options":
                    if "targetFps" in msg and msg["targetFps"] is not None:
                        sub.target_fps = max(1.0, min(60.0, float(msg["targetFps"])))
                    if "inspectAgentId" in msg and msg["inspectAgentId"] is not None:
                        sub.inspect_agent_id = max(0, min(3, int(msg["inspectAgentId"])))
                    if "includeNeural" in msg:
                        sub.include_neural = bool(msg["includeNeural"])
                    if "viewerPaused" in msg:
                        sub.viewer_paused = bool(msg["viewerPaused"])
                        if sub.viewer_paused:
                            self._drain_sim_frames(sub)
                        await self._send_initial_status(sub, self.runs_dir / sub.exp_id)
        except WebSocketDisconnect:
            sub.closed = True

    async def _ws_sender(self, sub: Subscriber) -> None:
        try:
            while not sub.closed:
                msg = await sub.queue.get()
                await sub.websocket.send_json(msg)
        except (WebSocketDisconnect, RuntimeError):
            sub.closed = True

    async def _ws_viewer(self, sub: Subscriber) -> None:
        world: WorldV2 | None = None
        policy: Any = None
        meta: tuple[str, str | None, str | None, str, int] | None = None
        active_mode: str | None = None

        while not sub.closed:
            if sub.viewer_paused or sub.mode == "fast":
                await asyncio.sleep(0.15)
                continue

            # Reset episode if mode changed, world ended, or live session stopped while showing "live"
            need_reset = world is None or world.done or active_mode != sub.mode
            if not need_reset and meta is not None and meta[0] == "live":
                with self._lock:
                    running = self._session is not None and self._session.exp_id == sub.exp_id and self._session.state == "running"
                if not running:
                    need_reset = True

            if need_reset:
                requested_mode = sub.mode
                picked = await asyncio.to_thread(self._pick_policy_for_viewer, sub.exp_id, requested_mode)
                if picked is None:
                    await asyncio.sleep(0.35)
                    continue
                if sub.mode != requested_mode or sub.viewer_paused or sub.mode == "fast":
                    continue
                source, replay_kind, replay_reason, team_label, gen, policy, case = picked
                policy.reset_state()
                world = WorldV2(
                    seed=int(case["seed"]),
                    cooperation=bool(case.get("cooperation", True)),
                    scenario_id=str(case.get("scenario_id", "base")),
                    difficulty=str(case.get("difficulty", "normal")),
                    waves_target=int(case.get("waves_target", 10)),
                )
                meta = (source, replay_kind, replay_reason, team_label, gen)
                active_mode = requested_mode

                frame_msg = learning_bridge.make_live_frame_payload(
                    world,
                    source=source,
                    replay_kind=replay_kind,
                    replay_reason=replay_reason,
                    team_label=team_label,
                    generation=gen,
                )
                await sub.queue.put(frame_msg)
                await asyncio.sleep(1.0 / sub.target_fps)
                continue

            # Step world 1 tick
            assert world is not None and policy is not None and meta is not None
            obs = world.observe()
            decision = policy.decide(obs, world_seed=world.seed, tick=world.tick)
            world.step(decision.actions.tolist(), record_events=True)
            source, replay_kind, replay_reason, team_label, gen = meta
            frame_msg = learning_bridge.make_live_frame_payload(
                world,
                source=source,
                replay_kind=replay_kind,
                replay_reason=replay_reason,
                team_label=team_label,
                generation=gen,
                decision=decision,
                obs=obs,
                inspect_agent_id=sub.inspect_agent_id,
                include_neural=sub.include_neural,
            )
            await sub.queue.put(frame_msg)
            delay = (1.0 / sub.target_fps) if not world.done else max(0.6, 1.0 / sub.target_fps)
            await asyncio.sleep(delay)

    def shutdown(self) -> None:
        with self._lock:
            session = self._session
            if session is not None:
                with session.lock:
                    session.control_signal = "stop"
        if session is not None and session.thread is not None and session.thread.is_alive():
            session.thread.join(timeout=10.0)
