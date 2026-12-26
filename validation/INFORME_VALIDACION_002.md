# Unscripted — Informe de Validación Técnica, Funcional y UX (Iteración 002)

**Autor:** Sentinel (investigación independiente y aseguramiento de calidad)  
**Fecha:** 2026-12-26  
**Referencias:** `docs/PROTOCOLO_002.md`, `docs/ARQUITECTURA_002.md`, `validation/INFORME_CIENTIFICO_002.md`  
**Independencia:** No se modificó ningún archivo de `world/`, `learning/`, `server/`, `visual/`, `runs/piloto-001/` ni archivos v1 de `validation/`.

---

## 1. Dos veredictos independientes

| Plano evaluado | Veredicto | Resumen ejecutivo |
| --- | :---: | --- |
| **1. Técnico, Funcional y UX (`§12`, `UX-01..UX-14`)** | **`APROBADO`** | 0 incidencias bloqueantes. Los 14 criterios `UX-01..UX-14` se cumplen con evidencia real verificada (API, WebSocket, navegador, capturas, persistencia tras cierre abrupto y reproducibilidad bit a bit). Se documentan 5 observaciones menores de pulido visual/consistencia y 1 recomendación futura. |
| **2. Científico de Eficacia del Aprendizaje** | **`APROBADO CON RESERVAS`** | Criterio confirmatorio primario superado (`5/5` réplicas, `p = 0,03125`, `+3,513` oleadas en `base/normal`, `9/200` victorias `W10/4` en reserva), con 2 reservas explícitas: `no_effect_rate = 69,0 % > 50 %` y cooperación aprendida no demostrada (`2/4` criterios). |

---

## 2. Auditoría de integridad y salvaguardas anti-trampa

| Comprobación | Resultado | Evidencia |
| --- | :---: | --- |
| `validation.audit_pilot` (Piloto 001 v1) | **OK (`EXIT=0`)** | 79/79 huellas intactas (`freeze.json` SHA-256 `eb04f059...`), 256 episodios de entrenamiento, 64 de validación y 16 exportaciones verificadas |
| `validation.audit_002` (10 corridas confirmatorias) | **OK (`EXIT=0`)** | 10/10 corridas verificadas (100 generaciones, 100 campeones y `checkpoints/latest.json` cada una, 0 errores, 0 advertencias) |
| `holdout_002.commitment.json` vs `holdout_002_cases.json` | **OK** | 40 casos vírgenes (`16/8/8/8`), 0 solapamientos frente a 122 semillas excluidas (`0..99` + `piloto-001`), 0 semillas expuestas en el commitment |
| Fuga de semillas `holdout_002` en `runs/exp-*` | **OK (0 fugas)** | Revisado en las 10 corridas confirmatorias y en `runs/exp-demo-v2` |
| Anti-trampa estático/dinámico `world/v2.py` | **OK (10/10)** | Sin imports prohibidos, sin parámetros `generation`/`experiment_id`/`candidate_id`, simetría `Alpha..Delta`, aislamiento RNG `base` vs `rush`, paridad `record_events=False`, ablación aislada, fronteras `29/30` y victoria `W10/4` |
| Anti-trampa estático `learning/v2_*.py` | **OK** | Sin imports de red/LLM/frontend; única mención textual a `holdout_002` es un comentario en `v2_campaign.py:13` indicando que no lo lee |
| Paridad de configuración `coop` vs `nocoop` y selección | **OK (10/10)** | Únicas diferencias en `config.json`: `{'cooperation', 'name'}`. Regla de selección recalculada desde `metrics.jsonl` coincide 10/10 con `runs/validation_candidates_002.json` |
| Reproducibilidad ciega (`evaluate_002.py`) | **OK** | 1.000 episodios × 2 ejecuciones independientes: `episodios.jsonl` idéntico byte a byte (`9a758e5f85d1079510d9d087d62ecddb669fc59bd07112173665ad354892b400`) |

---

## 3. Matriz completa de validación funcional y UX (`UX-01..UX-14`)

| ID | Criterio (§12) | Estado | Evidencia real verificada |
| --- | --- | :---: | --- |
| **UX-01** | Arranque sencillo en Windows | **OK** *(nota)* | `Abrir.cmd` inspeccionado (detecta `py -3`/`python` + `fastapi, uvicorn, numpy`, mensaje claro de error, `serve.py --port 0 --open`). Arranque de `python serve.py --port 0` comprobado sin errores. *No se lanzó doble clic interactivo con ventana persistente.* |
| **UX-02** | Menú principal comprensible | **OK** | Verificado en `01_menu_principal.png` y navegador real (`http://127.0.0.1:8767/`): escena animada pixel art, 6 accesos claros (`Nuevo experimento`, `Continuar entrenamiento`, `Ver simulaciones anteriores`, `Laboratorio científico`, `Informes`, `Configuración`), cero jerga técnica en portada. *(Ver incidencia menor `M-03`.)* |
| **UX-03** | Iniciar entrenamiento sin consola | **OK** | `02_nuevo_experimento.png` + API `GET /api/presets` (`fast`, `standard`, `extended`, `custom`), estimación dinámica y creación/arranque real de experimento desechable vía `POST /api/experiments` + `control: start` (`status: "running"`). *(Ver `M-02`.)* |
| **UX-04** | Observar 4 protagonistas | **OK** | Medido en navegador real (`1536×731`): `sim-canvas` ocupa **`1171×595` px (`76,2 %` de ancho, `81,4 %` de alto)**. `Alpha`, `Beta`, `Gamma` y `Delta` bien diferenciados con sprites `32×32`, estados caídos (`04_inspector_protagonista.png`) y decoración perimetral fuera de `15×11`. |
| **UX-05** | Acelerar, pausar y reanudar | **OK** | Comprobado por API/WS: `viewerPaused: true` detuvo `sim_frame` (`0` frames emitidos) mientras el entrenamiento avanzó de `gen 1 → 4`. Aparte, `pause_training` congeló la generación (`gen_t1=2`, `gen_t2=2`, `status="paused"`). |
| **UX-06** | Distinguir directo vs repetición | **OK** | Comprobado por WebSocket: modo `live` emitió `source: "live"`; `fast` emitió `0` `sim_frame`; `best_team` emitió `source: "replay"`; `auto` emitió `source: "replay"` (`replayKind: "milestone_record"`). Insignia visible en `03_simulacion_directo.png` y `Piloto 001`. |
| **UX-07** | Progreso real del entrenamiento | **OK** | Verificado en `03`/`04` y navegador real (ticks avanzan `T1 → T26`, fase `Preparación → Ataque`, gen, oleada, supervivientes, récord, tiempo y barra). |
| **UX-08** | Inspector individual completo | **OK** | `04_inspector_protagonista.png` y `Piloto 001` en navegador: retrato, salud, hambre, energía, inventario, stats reales (o `No registrado en Piloto 001` en v1), sensores en claro, decisiones neuronales, historial y log narrativo. Cero pensamientos o sentimientos inventados. |
| **UX-09** | Red neuronal verificable | **OK** *(nota)* | `GET /api/experiments/exp-demo-v2/network/10/0?compareGen=0` cotejado contra `params.npz` en disco: `outputKind="logits"`, `samplingMode="boltzmann_seeded"`, `max_weight_abs_err = 5,0e-06`, `perLayerL2_max_err = 3,86e-06`, `totalL2_err = 1,02e-06`. *(Ver `M-01` sobre insignia en vista solo sesgos.)* |
| **UX-10** | Comparación sincronizada | **OK** | `POST /api/compare/sync` (`exp-demo-v2` Gen 0 vs Gen 14, semilla `101`, `base/normal`): ambos lados comparten semilla exacta; reejecución independiente en `WorldV2` coincide en `actionsSha256`, `wavesCompleted` y `survivors` (`left`: 240 ticks, `right`: 209 ticks). `07_comparacion_sincronizada.png`. |
| **UX-11** | Guardar, cerrar y recuperar | **OK** | Prueba real a mitad de entrenamiento (`exp-...-sentinel-midrun-killresume`, `24×12`): pausado y guardado en gen `2/12` (`latest_gen=2`, `metrics_lines=2`), **proceso `serve.py` terminado abruptamente**, reiniciado servidor nuevo → detectado `resumable: true` en gen `2` → reanudado hasta **`completed` `12/12`** con `metrics.jsonl` monótono `0..11`. Experimento desechable eliminado al finalizar. |
| **UX-12** | Calidad visual y modo offline | **OK** | Revisadas las 9 capturas reales (`docs/capturas/01..09.png`) y `visual/assets/LICENSES.md`: 9/9 PNG verificados con dimensiones exactas (`survivors 352×128`, `enemies 128×64`, `resources 96×32`, `terrain/perimeter 256×32`, `portraits 64×64`), 100 % locales generados por `build_assets.py`, 0 dependencias externas y 0 créditos OpenBot. 0 errores de consola en navegador (`diagnostics: []`). |
| **UX-13** | Coherencia UI–disco | **OK** *(nota)* | `GET /api/experiments/exp-demo-v2/metrics` coincide 100 % con `runs/exp-demo-v2/metrics.jsonl` en disco; `export` devuelve ZIP válido (`200`, `80.483` bytes en prueba desechable). `Piloto 001` figura como `readOnly: true` con 79/79 hashes intactos. *(Ver `M-05` por redondeo `50,9 %` vs `50.8 %`.)* |
| **UX-14** | Evaluación independiente | **OK** | Completada sobre los 40 casos vírgenes en `validation/results_002.json` y `validation/INFORME_CIENTIFICO_002.md` con reproducibilidad byte a byte. |

---

## 4. Incidencias detectadas (0 bloqueantes · 5 menores · 1 recomendación futura)

| ID | Severidad | Responsable | Descripción verificada | Sugerencia para Fase 6 / Iteración 003 |
| --- | :---: | :---: | --- | --- |
| **M-01** | Menor | Prism | En `06_red_neuronal.png`, el panel `Sesgos de salida (b3)` muestra la insignia verde `PROBABILIDADES REALES (T=0,3)` cuando no hay fotograma en vivo y la columna `Prob.` está vacía (`—`), mostrando únicamente sesgos `b3` (logits). | Cambiar el texto de la insignia según estado: `SOLO SESGOS (logits b3)` sin fotograma activo, y `LOGITS Y PROBABILIDADES (T=0,3)` cuando haya `probabilities` reales. |
| **M-02** | Menor | Prism | En `02_nuevo_experimento.png`, los textos largos de los `<select>` (`Cooperación`, `Escenario`, `Dificultad`) se recortan en el borde derecho a 1440×900; en `03_simulacion_directo.png`, la tarjeta superior de Delta trunca `Recolectando alim...`. | Acortar las etiquetas de las opciones `<select>` o ajustar su `padding-right`/ancho. |
| **M-03** | Menor | Prism | En el menú principal en vivo, el botón `Continuar entrenamiento` muestra `Confirmatorio R5 · Sin cooperación · Generación 100 de 100` aunque el experimento ya está finalizado (`completed`). | Si no hay experimentos `paused`/`stopped` reanudables, cambiar la etiqueta a `Abrir último experimento` o mostrarlo como `Finalizado`. |
| **M-04** | Menor | Prism | En `05_laboratorio_metricas.png`, la gráfica `Supervivientes al final y tasa de victorias` dibuja supervivientes (`0..4`) junto con `Victorias ×4 (escala)` sobre un mismo eje sin segundo eje explícito. | Añadir eje derecho o separar `Tasa de victorias (%)` en su propia curva/escala explícita. |
| **M-05** | Menor | Prism / Atlas | Para `exp-demo-v2` (`invalidRate = 0,5085`), el Laboratorio Científico muestra `50,9 %` (coma, redondeo JS) y `report.md` muestra `50.8 %` (punto, redondeo *half-to-even* Python `:.1f`). | Unificar redondeo (*half-up*) y separador decimal (coma española) entre frontend e informe generado. |
| **R-01** | Recomendación | Darwin | La tasa `no_effect` en reserva (`69,0 %`) supera el 50 % por repetición de `melee` sin objetivo adyacente (sin coste energético en `WorldV2`). | Para futura Iteración 003: evaluar coste energético mínimo en fallo de `melee` o experimento comparativo `action_masking=True` vs `False` (con `random_masked`). |

---

## 5. Cierre y estado de archivos

- **Limpieza verificada:** Todos los experimentos desechables creados durante las pruebas (`exp-20261226-141709-sentinel-ux-qa-disposable`, `exp-20261226-141737-sentinel-midrun-killresume`) fueron eliminados. Pestaña del navegador cerrada y servidor temporal `8767` detenido.
- **No modificados:** `world/`, `learning/`, `server/`, `visual/`, `runs/piloto-001/` (79/79 intactos), `runs/exp-demo-v2/`, `runs/exp-confirm-*` y archivos v1 de `validation/`.
- **Nota sobre entorno:** Durante la comprobación se detectó un servicio ajeno respondiendo `{'error': 'unauthorised'}` en `127.0.0.1:8765`, por lo que toda la validación se ejecutó en el puerto aislado `8767` sin interferir con `8765`.
