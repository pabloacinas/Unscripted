"""Aplicación FastAPI local para Unscripted (Iteración 002)."""

from __future__ import annotations

import asyncio
import mimetypes
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response, WebSocket
from fastapi.responses import FileResponse, JSONResponse

from server import APP_VERSION, learning_bridge
from server.manager import ExperimentManager

# Asegurar MIME types correctos en Windows (especialmente .mjs)
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/png", ".png")
mimetypes.add_type("image/svg+xml", ".svg")


def create_app(base_dir: Path | None = None) -> FastAPI:
    root = (base_dir or Path(__file__).resolve().parent.parent).resolve()
    visual_dir = root / "visual"
    manager = ExperimentManager(root)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        manager.set_loop(asyncio.get_running_loop())
        try:
            yield
        finally:
            manager.shutdown()

    app = FastAPI(title="Unscripted Local Server", version=APP_VERSION, lifespan=lifespan)
    app.state.manager = manager
    app.state.base_dir = root

    @app.middleware("http")
    async def security_and_cache_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/") or request.url.path == "/" or request.url.path.endswith((".html", ".mjs", ".js", ".css")):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    # --- API REST ---

    @app.get("/api/health")
    async def api_health() -> dict[str, Any]:
        logical = os.cpu_count() or 1
        return {
            "status": "ok",
            "version": APP_VERSION,
            "cpuThreads": logical,
            "logicalCores": logical,
            "activeExperimentId": manager.active_experiment_id(),
            "measuredStepsPerSec": manager.measured_steps_per_sec,
        }

    @app.get("/api/presets")
    async def api_presets() -> dict[str, Any]:
        return learning_bridge.get_presets_catalog()

    @app.post("/api/estimate")
    async def api_estimate(payload: dict[str, Any]) -> dict[str, Any]:
        return learning_bridge.estimate_duration(payload or {}, measured_steps_per_sec=manager.measured_steps_per_sec)

    @app.get("/api/experiments")
    async def api_list_experiments() -> dict[str, Any]:
        return {"experiments": manager.list_experiments()}

    @app.post("/api/experiments", status_code=201)
    async def api_create_experiment(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            name = str(payload.get("name") or "Experimento Unscripted")
            preset_id = payload.get("presetId")
            config = payload.get("config") if isinstance(payload.get("config"), dict) else payload
            auto_start = bool(payload.get("autoStart", False))
            exp = manager.create_experiment(name=name, preset_id=preset_id, raw_config=config, auto_start=auto_start)
            return {"experiment": exp}
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}")
    async def api_get_experiment(exp_id: str) -> dict[str, Any]:
        try:
            return manager.get_experiment_detail(exp_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/experiments/{exp_id}/control")
    async def api_control_experiment(exp_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        action = str((payload or {}).get("action", ""))
        try:
            return await asyncio.to_thread(manager.control_experiment, exp_id, action)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}/metrics")
    async def api_get_metrics(exp_id: str) -> dict[str, Any]:
        try:
            return manager.get_metrics(exp_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}/episodes/{ep_id}")
    async def api_get_episode(exp_id: str, ep_id: str) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(manager.get_episode, exp_id, ep_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}/network/{gen}/{agent_id}")
    async def api_get_network(
        exp_id: str,
        gen: int,
        agent_id: int,
        compareGen: int = Query(default=0),
        runId: str = Query(default="r1-enabled"),
    ) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(manager.get_network, exp_id, gen, agent_id, compareGen, runId)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/compare/sync")
    async def api_compare_sync(payload: dict[str, Any]) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(manager.compare_sync, payload or {})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}/report")
    async def api_get_report(exp_id: str) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(manager.get_report, exp_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/experiments/{exp_id}/export")
    async def api_export_experiment(exp_id: str) -> Response:
        try:
            data = await asyncio.to_thread(manager.build_export_zip, exp_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(
            content=data,
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="unscripted-{exp_id}.zip"'},
        )

    # --- WebSocket ---

    @app.websocket("/ws/experiments/{exp_id}")
    async def ws_experiment(websocket: WebSocket, exp_id: str) -> None:
        await manager.handle_websocket(websocket, exp_id)

    # --- Archivos estáticos locales del frontend (visual/) ---

    def _safe_visual_file(rel_path: str) -> Path | None:
        if not rel_path or rel_path.startswith("/") or ".." in rel_path.split("/"):
            return None
        candidate = (visual_dir / rel_path).resolve()
        vis_resolved = visual_dir.resolve()
        if vis_resolved not in candidate.parents and candidate != vis_resolved:
            return None
        if candidate.is_symlink() or not candidate.is_file():
            return None
        # Nunca exponer scripts de herramientas ni pruebas al navegador
        parts = candidate.relative_to(vis_resolved).parts
        if parts and parts[0] in ("tools", "tests"):
            return None
        if candidate.name.startswith("test_"):
            return None
        return candidate

    @app.get("/")
    async def serve_index():
        idx = visual_dir / "index.html"
        if not idx.is_file():
            return JSONResponse({"status": "ok", "message": "Frontend visual/index.html no encontrado"}, status_code=404)
        return FileResponse(idx, media_type="text/html; charset=utf-8")

    @app.get("/{rel_path:path}")
    async def serve_static(rel_path: str):
        if rel_path.startswith("api/") or rel_path.startswith("ws/"):
            raise HTTPException(status_code=404, detail="Ruta no encontrada")
        # Compatibilidad de solo lectura para /data/*.json de piloto-001 si algún componente legado lo pide
        if rel_path.startswith("data/"):
            fname = rel_path[5:]
            if "/" not in fname and "\\" not in fname and fname.endswith(".json"):
                fp = root / "runs" / "piloto-001" / "data" / fname
                if fp.is_file() and not fp.is_symlink():
                    return FileResponse(fp, media_type="application/json; charset=utf-8")
            raise HTTPException(status_code=404, detail="Archivo no encontrado")

        fp = _safe_visual_file(rel_path)
        if fp is None:
            raise HTTPException(status_code=404, detail="Archivo no encontrado")
        media_type, _ = mimetypes.guess_type(str(fp))
        return FileResponse(fp, media_type=media_type or "application/octet-stream")

    return app


app = create_app()
