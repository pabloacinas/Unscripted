# Registro de colaboración
## 2026-12-25 | Inicio
- A01 Atlas. Lectura completa y copia de la especificación. Igualdad SHA-256 verificada.
- A02 Atlas. Python 3.11 y NumPy localizados. Contratos preliminares y propiedad en ARQUITECTURA.md.
- S01 Sentinel, D01 Darwin, P01 Prism. Pendientes de propuestas en docs/. La implementación queda condicionada a la integración de las tres en PLAN.md.
- Asignaciones S01, D01 y P01 aceptadas por el canal en ese orden. Pendientes de entrega.
- S01, D01 y P01 entregados. A03 integrado en PLAN.md antes del código. Piloto exploratorio reducido para verificar el ciclo completo.
- A03 motor implementado. En extinción justo en el límite del ciclo la fracción queda en 29/30 para evitar premiar una oleada fallida. python -m unittest -v test_world pasó 5 pruebas, incluidas las tres familias.
- S02 congelación y validación, D02 aprendizaje y P02 interfaz asignados. Pendientes de entrega. Sin entrenamiento piloto hasta revisar los tres.
- S02, D02, P02 recibidos. Verificadas huellas de insumos públicos, semillas iniciales compartidas por pareja, agenda y límites. 29 pruebas Python y 4 web superadas.
- A04 piloto-001 completo. 16 campeones, 64 digest y métricas de validación reproducidos. 0 victorias en validación. 16 trazas de ejemplo y cuatro series aceptadas por los lectores del visor tras completar el arranque del servidor. Primer sondeo anterior al arranque rechazado, segundo correcto.
- Congelación previa a S03 de 79 artefactos, SHA-256 de freeze.json eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af. Evaluación independiente y revisión visual solicitadas.
- P03 Prism verificó cámara, reproducción, red, comparación y entrega P3 a P2 en el paso 131. Ajustó etiquetas y eventos. El servidor temporal dejó de responder sin error final en el registro. Atlas recuperó el servicio y verificó las 16 trazas por HTTP. Abrir.cmd inicia una instancia local en puerto libre.
- S03 Sentinel auditó y reprodujo el piloto. Aprobado con reservas por su alcance exploratorio. Atlas contrastó las 79 huellas y los 80 registros únicos de prueba. Todos terminaron por extinción. Las redes seleccionadas completaron 5 oleadas de media frente a 5,875 del azar. No se acredita cooperación aprendida.
- Cierre del prototipo 1. Mantener intacta la evidencia. Para la siguiente campaña usar casos reservados nuevos y más réplicas antes de atribuir mejoras al entrenamiento.

## 2026-12-26 | Iteración 002 — Fase 1 (Auditoría independiente)
- A05 Atlas. Verificada `ESPECIFICACION_ITERACION_002.md` (SHA-256 `60D9A51777F2B9900649B68DB7B613BB64D6E0C6B06CDEB2F994EEA1CD08AFA7`) y entorno local (Python 3.11.5, NumPy, Numba 0.58.1, Torch CPU, FastAPI 0.138, Uvicorn 0.49, Pillow 10.4, Node 24.14.1, i7-10750H 6C/12T).
- A06 Atlas. Redactada `docs/AUDITORIA_ATLAS_002.md` y lanzada Fase 1 en paralelo: D03 (Darwin), P04 (Prism) y S04 (Sentinel). `runs/piloto-001/` se mantiene intacto.

## 2026-12-26 | Iteración 002 — Fase 2 y Fase 3 (Diseño, contratos e implementación paralela)
- D03 Darwin, P04 Prism, S04 Sentinel entregadas (`AUDITORIA_DARWIN_002.md`, `AUDITORIA_PRISM_002.md`, `AUDITORIA_SENTINEL_002.md`).
- A07 Atlas. Consolidada la arquitectura y los contratos en `docs/ARQUITECTURA_002.md` y `docs/PLAN_002.md`. Implementado `world/v2.py` (protagonistas simétricos Alpha..Delta, 53 observaciones, subflujos RNG separados, telemetría nativa) y verificado con `test_world_v2.py`.
- A08 Atlas. Lanzada Fase 3 en paralelo: D04 (Darwin — aprendizaje v2), P05 (Prism — pixel art + SPA) y S05 (Sentinel — protocolo, reserva comprometida `holdout_002` y suite de auditoría).
- A09 Atlas. Implementado el backend FastAPI + WebSocket (`server/{__init__,app,manager,storage,pilot001,learning_bridge}.py`), actualizado `serve.py` y `Abrir.cmd`, y verificado con `test_server.py` (incluyendo modo solo lectura e integridad SHA-256 de `runs/piloto-001/`).
- D04 Darwin, P05 Prism, S05 Sentinel entregadas: sistema evolutivo v2 (`learning/v2_*.py`, `docs/APRENDIZAJE_002.md`, 7/7 pruebas OK), rediseño pixel art local y SPA completa (`visual/**`, 9 PNG + `LICENSES.md`, 7/7 pruebas Node OK) y protocolo/reserva comprometida (`docs/PROTOCOLO_002.md`, `validation/holdout_002.commitment.json`, `freeze_002.py`, `audit_002.py`, `evaluate_002.py`, 8/8 pruebas OK).

## 2026-12-26 | Iteración 002 — Fase 4 (Integración, campaña confirmatoria e inspección visual)
- A10 Atlas. Integración E2E del backend con `learning/v2_*.py`, creación del experimento de demostración `runs/exp-demo-v2` (15 generaciones reales) y redacción de `docs/MANUAL_USUARIO.md`. Delegación en paralelo de D05 (Darwin) y P06 (Prism).
- P06 Prism. Inspección real en navegador a 1440×900 sobre servidor dedicado (`8766`), 9 capturas reales verificadas en `docs/capturas/01..09.png`, 0 errores de consola y corrección de 4 defectos reales dentro de `visual/`: bucle `ResizeObserver` del lienzo en simulación, preselección y formato de capas/delta L2 en red neuronal, renderizado Markdown en informes (código en tablas y citas) y etiquetas históricas `P1..P4` en Piloto 001.
- D05 Darwin. Campaña confirmatoria emparejada completada y congelada: 5 réplicas × 2 brazos (`runs/exp-confirm-r{1..5}-{coop|nocoop}/`, 48×100, 54.733.948 pasos simulados en CPU local, ~40,1 min pared), manifiesto `runs/validation_candidates_002.json` (`eb168757...`) y 10 archivos `freeze.json`. En validación interna: 9,750 oleadas medias (`coop`, 13/60 victorias `W10/4`) y 9,550 (`nocoop`, 10/60) frente a 6,167–6,217 del azar. Reserva `holdout_002` no abierta; `runs/piloto-001/` intacto.
- A11 Atlas. Verificación integral de prerrequisitos (§8 de `PROTOCOLO_002.md`): 41/41 pruebas Python y 7/7 pruebas Node en verde. Delegación de Fase 5 en Sentinel (S06).

## 2026-12-26 | Iteración 002 — Fase 5 (Validación independiente)
- S06 Sentinel. Auditoría completa (`audit_pilot` EXIT=0, `audit_002` EXIT=0, 10/10 corridas confirmatorias limpias, 0 fugas de semillas, 10/10 salvaguardas anti-trampa), evaluación ciega sobre los 40 casos vírgenes de `holdout_002_cases.json` ejecutada dos veces con reproducibilidad bit a bit (`1.000/1.000` episodios, `episodios.jsonl` SHA-256 `9a758e5f...`) y validación real en navegador/API/WS (`UX-01..UX-14`, incluyendo prueba de cierre abrupto del servidor y reanudación exacta desde `checkpoints/latest.json`).
- Resultados independientes (`validation/INFORME_CIENTIFICO_002.md`, `validation/INFORME_VALIDACION_002.md`, `validation/results_002.json`):
  - **Veredicto Técnico, Funcional y UX:** `APROBADO` (0 bloqueantes, 14/14 criterios cumplidos, 5 observaciones menores `M-01..M-05` y 1 recomendación `R-01` para Iteración 003).
  - **Veredicto Científico:** `APROBADO CON RESERVAS` (contraste confirmatorio superado `5/5`, `p = 0,03125`, `+3,513` oleadas sobre azar en `base/normal`, `9/200` victorias `W10/4` en reserva ciega; reservas: `no_effect = 69,0 %` por defensa estática de `melee` sin coste en fallo, y cooperación aprendida no demostrada `2/4`).

## 2026-12-26 | Iteración 002 — Fase 6 (Pulido final, empaquetado y verificación)
- A12 Atlas. Corrección de `M-05` en `server/storage.py` (redondeo `ROUND_HALF_UP` con aritmética exacta `Decimal` y coma decimal española en `report.md`, alineado con el frontend en `50,9 %`), actualización de `README.md`, `docs/PLAN_002.md` y `docs/REGISTRO.md`. Delegación de P07 en Prism para pulir `M-01..M-04` en `visual/` y actualizar las capturas afectadas.
- P07 Prism. Corregidas las 4 incidencias menores en `visual/` (`M-01` insignia `SOLO SESGOS (logits b3)` vs `LOGITS Y PROBABILIDADES (τ=0,3)`, `M-02` `<select>` sin recorte y etiquetas compactas de protagonistas sin truncado, `M-03` `Abrir último experimento` cuando todos están finalizados, `M-04` gráficas separadas de supervivientes `0–4` y tasa de victorias `0 %–100 %`), actualizadas y verificadas las 5 capturas afectadas en `docs/capturas/` a `1440×900` (0 errores de consola, 7/7 pruebas Node OK).
- A13 Atlas. Verificación integral final: 41/41 pruebas Python, 7/7 pruebas Node, `validation.audit_pilot` (79/79 huellas intactas en `runs/piloto-001/`) y `validation.audit_002` (10/10 corridas confirmatorias congeladas limpias, 0 errores, 0 advertencias). Empaquetado de `Unscripted-piloto-002.zip` (excluyendo cachés y temporales) y verificación funcional en copia descomprimida limpia (integridad de `piloto-001`, auditoría, pruebas y arranque real del servidor local). Cierre de la Iteración 002.

