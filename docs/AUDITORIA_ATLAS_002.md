# Unscripted — Auditoría de Arquitectura, Motor e Integración (Iteración 002 · Fase 1)

**Autor:** Atlas  
**Fecha:** 2026-12-26  
**Referencia:** `ESPECIFICACION_ITERACION_002.md` (SHA-256 `60D9A51777F2B9900649B68DB7B613BB64D6E0C6B06CDEB2F994EEA1CD08AFA7`)

## 1. Diagnóstico del Piloto 001

### 1.1 Motor de simulación (`world/__init__.py`)
- **Fortalezas:** Determinista, compacto (211 líneas), sin dependencias de políticas ni pantalla, contratos limpios (`World`, `observe()`, `step()`, `metrics()`, `snapshot()`). Las pruebas unitarias (`test_world.py`) validan las tres familias (`base`, `rush`, `sparse`).
- **Limitaciones detectadas para la Iteración 002:**
  1. **Visibilidad sensorial reducida (`radius = 4`):** En un mapa `15×11` (distancia Manhattan máxima 24), cuando un protagonista queda a >4 celdas de recursos o enemigos, el vector de observación correspondiente es completamente nulo, favoreciendo bucles estáticos en políticas deterministas. *(Evaluación pendiente del diagnóstico empírico de Darwin antes de modificar `world`.)*
  2. **Parámetros fijos del escenario:** El número de oleadas (10), el tamaño del mapa (`15×11`), la duración de fases (10 ticks preparación / 20 ataque) y la dificultad están codificados de forma rígida. La Iteración 002 requiere configurar número de oleadas, escenario y dificultad manteniendo compatibilidad total con `piloto-001` (`WORLD_REVISION = "v1"`).
  3. **Rendimiento en evaluación masiva:** `World.snapshot()` usa `deepcopy()` en cada tick cuando el evaluador lo invoca, y el bucle por tick opera en Python puro con listas de diccionarios. Para entrenar 32–64 equipos durante 100–500 generaciones en CPU local (i7-10750H, 6 núcleos / 12 hilos), necesitamos una ruta rápida sin `deepcopy` (y potencialmente paralelización multiproceso o aceleración numérica preservando determinismo exacto).
  4. **Identidad de protagonistas y telemetría de inspector:** Los protagonistas están numerados `0..3` sin nombres estandarizados (`Alpha`, `Beta`, `Gamma`, `Delta`) y el motor no acumula estadísticas por agente (recursos recolectados, enemigos eliminados, daño causado/recibido, recursos compartidos, causas de muerte) necesarias para el inspector detallado y los acontecimientos narrativos en directo.

### 1.2 Servidor y exportación (`serve.py`, `export.py`, `Abrir.cmd`)
- **Limitaciones críticas:**
  1. `serve.py` es un servidor HTTP estático solo lectura que expone únicamente `runs/piloto-001/data/*.json`. No existe API REST ni canal en tiempo real (WebSocket/SSE) para crear, lanzar, pausar, reanudar, detener, guardar o inspeccionar experimentos.
  2. `export.py` exige un diseño cerrado de piloto 001 (4 corridas × 4 generaciones) y falla si ya existe `data/`. No sirve para experimentos interactivos creados por el usuario.
  3. `Abrir.cmd` lanza `python serve.py --port 0 --open`, lo que funciona, pero debe evolucionar hacia un lanzador robusto para la nueva aplicación (con soporte de puerto libre, diagnóstico claro si falta Python y apertura automática del menú principal).
  4. No existe persistencia de estado de entrenamiento en curso (checkpoints reanudables tras cerrar la app) ni modo de observación en directo / mejor equipo / rápido / automático ni servicio de comparación sincronizada de dos generaciones sobre las mismas semillas.

## 2. Entorno local verificado
- **SO:** Windows
- **CPU:** Intel Core i7-10750H (6 núcleos físicos, 12 hilos lógicos)
- **Python:** 3.11.5 (`numpy`, `scipy`, `torch 2.12.0+cpu`, `numba 0.58.1`, `fastapi 0.138.0`, `uvicorn 0.49.0`, `PIL 10.4.0`, `cython`)
- **Node.js:** v24.14.1

## 3. Propuesta preliminar de arquitectura (sujeta a las auditorías de Darwin, Prism y Sentinel)

1. **Compatibilidad estricta con Piloto 001:**
   - `runs/piloto-001/` permanece inmutable (integridad SHA-256 intacta).
   - Se conserva `world.World` v1 para reproducir y auditar el piloto 001, introduciendo `World` v2 (o parámetro explícito `world_revision` / configuración extensible) con:
     - Nombres de protagonistas `Alpha`, `Beta`, `Gamma`, `Delta` (capacidades iniciales idénticas).
     - Parámetros configurables: `waves_target`, `scenario_id`, `difficulty`, `cooperation`.
     - Contadores reales por agente (`gathered`, `kills`, `damage_dealt`, `damage_taken`, `shared_given`, `shared_received`, `death_cause`, `death_tick`) sin afectar la física.
     - Ruta rápida de paso (`fast_step` / lectura directa sin `deepcopy`) para entrenamientos de larga duración.
     - Posibles mejoras de observación solo si Darwin y Sentinel las aprueban de forma trazable bajo nueva `world_revision`.

2. **Backend local interactivo (`server/` + `serve.py`):**
   - Servidor local **FastAPI + Uvicorn** en `127.0.0.1` (puerto configurable / libre) sirviendo el frontend estático (`visual/`) y la API `/api/*` + WebSocket `/ws/experiments/{id}` (con fallback polling/SSE si hace falta).
   - **Gestor de experimentos (`ExperimentManager`):**
     - Crea y persiste experimentos en `runs/exp-<id>/` (metadatos, configuración, historial de métricas, checkpoints periódicos de población completa para reanudar tras cerrar la app, campeones por generación y muestras ligeras de episodios).
     - También lee `runs/piloto-001/` en modo solo lectura para "Ver simulaciones anteriores" y comparación histórica.
     - Separa estrictamente el **hilo/proceso de entrenamiento** del **flujo de visualización**:
       - **EN DIRECTO:** el motor transmite frames de una evaluación real en curso (etiquetado `source: "live"`).
       - **MEJOR EQUIPO:** reproduce al campeón de la última generación finalizada (`source: "replay"`, `replayKind: "best_team"`).
       - **ENTRENAMIENTO RÁPIDO:** entrena a máxima velocidad en CPU multiproceso sin serializar frames por tick, emitiendo solo actualizaciones de progreso y métricas por generación.
       - **MODO AUTOMÁTICO:** selecciona hitos reales (récord de oleadas, primera cooperación efectiva, primera victoria, salto de generación) indicando siempre `source: "replay"` y el tipo de hito.
     - **Pausa desacoplada:** `pause_training` / `resume_training` / `stop_and_save` independientes de `pause_playback` / `speed` en el cliente.
     - **Comparación sincronizada:** endpoint que ejecuta o sirve dos modelos/generaciones (o modelo vs azar / cooperación ON vs OFF) bajo exactamente la misma semilla y escenario, devolviendo ambas trazas alineadas tick a tick.
     - **Exportación e informes:** descarga de modelos/resultados y generación de informe científico real desde métricas medidas (nunca sintéticas).

3. **Siguiente paso:**
   - Integrar las auditorías de Darwin (aprendizaje y rendimiento), Prism (UX, dirección artística y contratos visuales) y Sentinel (protocolo experimental, métricas y criterios de validación) en `docs/ARQUITECTURA_002.md` y `docs/PLAN_002.md` antes de iniciar la Fase 3 de implementación paralela.
