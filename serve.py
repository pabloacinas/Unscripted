"""Lanzador del servidor local FastAPI + Uvicorn para Unscripted (solo loopback 127.0.0.1)."""

from __future__ import annotations

import argparse
import socket
import threading
import time
import webbrowser
from pathlib import Path

import uvicorn

from server.app import create_app

BASE = Path(__file__).resolve().parent


def _pick_free_port(preferred: int) -> int:
    if preferred != 0:
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _open_browser_when_ready(url: str, host: str, port: int) -> None:
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.3):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.15)
    webbrowser.open(url)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inicia el servidor local de Unscripted (Iteración 002).")
    parser.add_argument("run", type=Path, nargs="?", default=None, help="Argumento opcional heredado (ignorado en v2).")
    parser.add_argument("--port", type=int, default=8765, help="Puerto local en 127.0.0.1 (0 elige uno libre).")
    parser.add_argument("--open", action="store_true", help="Abrir automáticamente el navegador al arrancar.")
    parser.add_argument("--log-level", type=str, default="warning", choices=("critical", "error", "warning", "info", "debug"))
    args = parser.parse_args()

    host = "127.0.0.1"
    port = _pick_free_port(args.port)
    url = f"http://{host}:{port}/"

    print(f"Unscripted (Iteración 002) iniciando en {url}", flush=True)
    print(url, flush=True)

    if args.open:
        threading.Thread(target=_open_browser_when_ready, args=(url, host, port), daemon=True).start()

    application = create_app(BASE)
    config = uvicorn.Config(
        application,
        host=host,
        port=port,
        log_level=args.log_level,
        access_log=False,
    )
    srv = uvicorn.Server(config)
    try:
        srv.run()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
