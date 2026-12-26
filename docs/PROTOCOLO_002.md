# Unscripted — Protocolo Experimental y de Validación Independiente (Iteración 002)

**Autor:** Sentinel (investigación independiente y aseguramiento de calidad)  
**Fecha:** 2026-12-26  
**Estado:** Congelado para Fase 3–5 (previo a la campaña confirmatoria)  
**Referencias:** `ESPECIFICACION_ITERACION_002.md`, `docs/ARQUITECTURA_002.md`, `docs/PLAN_002.md`, `docs/AUDITORIA_SENTINEL_002.md`, `world/v2.py`  
**Compromiso de reserva independiente:** `validation/holdout_002.commitment.json`  
- SHA-256 de `validation/holdout_002_cases.json`: `b05b52caf4d9f35526e0c1df18dc345698d2cb5be83799340a3aa83b924399c0`  
- SHA-256 de `validation/holdout_002.commitment.json`: `a21d66e8190f27ea9e9cf39af9310a407728ef95474df08b279bfe58de6e8f71`  
- SHA-256 de `runs/piloto-001/freeze.json` (inmutable): `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`

---

## 1. Principio rector: dos veredictos independientes

De acuerdo con la sección 12 de `ESPECIFICACION_ITERACION_002.md`, la evaluación final de la Iteración 002 emite **dos veredictos separados**, cada uno con resultado `APROBADO`, `APROBADO CON RESERVAS` o `RECHAZADO`:

1. **Veredicto técnico, funcional y de experiencia de usuario (UX):** Evalúa arranque en Windows, claridad de la interfaz, control interactivo del entrenamiento, persistencia y reanudación, distinción estricta entre simulación en directo y repetición, inspector individual, visualizador de red neuronal, comparación sincronizada, coherencia UI–disco, calidad artística, ausencia de créditos externos y reproducibilidad bit a bit. **No exige victorias artificiales.**
2. **Veredicto científico de eficacia del aprendizaje:** Evalúa si las políticas neuronales entrenadas en `WorldV2` superan de forma reproducible y generalizable a las líneas base (azar uniforme y generación 0), si existe cooperación aprendida o solo coincidencias, y documenta resultados positivos, nulos o negativos con igual rigor.

Un fallo bloqueante en integridad (lógica hardcodeada, fuga de la reserva, repetición presentada como directo, pérdida de progreso al reanudar, discrepancia UI–disco o alteración de `runs/piloto-001/`) provoca veredicto `RECHAZADO` en el plano afectado hasta su corrección y revalidación completa.

---

## 2. Conservación del Piloto 001

Quedan estrictamente congelados y en modo solo lectura:
- `runs/piloto-001/**` (79 artefactos, SHA-256 de `freeze.json` = `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`).
- Archivos fuente v1: `world/__init__.py`, `test_world.py`, `learning/{__init__,__main__,artifacts,evaluation,policy,training,test_learning}.py`.
- Artefactos v1 de validación: `validation/{pilot.json,PILOTO.md,pilot_analysis.py,pilot.commitment.json,audit_pilot.py,evaluate_pilot.py,freeze_pilot.py,test_pilot.py}`.

Las semillas usadas en `piloto-001` (entrenamiento, validación, réplicas y casos abiertos) y el rango técnico `0..99` están excluidos de la reserva independiente de la Iteración 002.

---

## 3. Diseño de la campaña confirmatoria

### 3.1 Configuración experimental congelada

Se distinguen dos tipos de corrida:
- **Exploratorias (UI):** perfiles `fast` (32×40), `standard` (48×120), `extended` (64×300) y `custom`, etiquetados como `run_kind: "interactive"`.
- **Confirmatoria oficial (Fase 4–5):** etiquetada como `run_kind: "confirmatorio"` y ejecutada con:

| Parámetro | Valor congelado |
| --- | --- |
| Motor | `WorldV2` (`WORLD_REVISION_V2 = "v2"`, 53 observaciones, subflujos RNG separados `layout` / `spawns`) |
| Réplicas evolutivas | **5 réplicas independientes emparejadas** (`r1`–`r5`) |
| Brazos por réplica | **2 brazos** desde idéntica población inicial G0 y agenda: `cooperation=True` vs `cooperation=False` (10 entrenamientos totales) |
| Población por generación | `48` equipos (`Alpha`, `Beta`, `Gamma`, `Delta` simétricos) |
| Generaciones por brazo | `100` generaciones completas (`G0`..`G99`) |
| Episodios de entrenamiento / equipo / gen | `4` (`base`, `normal`, `waves_target=10`, `max_steps=300`) |
| Episodios de validación / campeón / gen | `12` (`base`, `normal`, `waves_target=10`, `max_steps=300`), disjuntos de entrenamiento y reserva |
| Selección de campeón histórico | Solo en validación: `(val_wins, val_waves_mean, val_alive_end_mean, val_fitness_mean, -generation)` |
| Reserva independiente (`holdout_002`) | **40 casos vírgenes** bajo custodia de Sentinel (compromiso publicado antes de entrenar) |

### 3.2 Composición de la reserva independiente (`holdout_002`)

Generada con `secrets.randbits(32)` sin reemplazo, excluyendo `0..99` y las 122 semillas únicas registradas entre rango técnico y `piloto-001` (0 solapamientos verificados):

| Grupo | Escenario | Dificultad | `waves_target` | `max_steps` | Casos | Rol |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `known_base_normal` | `base` | `normal` | 10 | 300 | 16 | Contraste primario (familia conocida) |
| `gen_sparse_normal` | `sparse` | `normal` | 10 | 300 | 8 | Generalización por escasez de alimento |
| `gen_rush_normal` | `rush` | `normal` | 10 | 300 | 8 | Generalización por presión enemiga |
| `gen_base_hard` | `base` | `hard` | 10 | 300 | 8 | Generalización por dificultad superior |
| **Total** | | | | | **40** | **100 % disjuntos de entrenamiento, validación y piloto 001** |

**Regla de custodia:** Ni Atlas ni Darwin leerán `validation/holdout_002_cases.json` durante las Fases 3 y 4. La apertura y evaluación se realizan exclusivamente en la Fase 5 tras verificar `freeze.json` de los 10 entrenamientos y la integridad de `piloto-001`.

---

## 4. Comparadores obligatorios

Todos los comparadores se evalúan sobre los **mismos 40 casos** de `holdout_002_cases.json`, con idéntico `world_revision = "v2"`, `waves_target = 10`, `max_steps = 300`, observaciones y orden de agentes:

| Comparador | Artefacto / regla | `cooperation` al evaluar | Pregunta científica |
| --- | --- | :---: | --- |
| **`random_uniform`** | Elección uniforme independiente entre 0..9 (`PCG64` + `SeedSequence` derivado de `replica`, `case_id`, `seed`, `tick`) | `True` | Rendimiento del espacio de acciones sin aprendizaje |
| **`random_masked`** *(condicional)* | Obligatorio **solo** si el candidato evaluado activa `action_masking=True`; muestreo uniforme entre acciones viables locales | `True` | Aporte atribuible solo a evitar acciones inválidas |
| **`g0`** | Campeón inicial de generación 0 del brazo con cooperación | `True` | Punto de partida neuronal sin entrenamiento |
| **`selected`** | Campeón histórico elegido exclusivamente en validación del brazo con cooperación | `True` | Eficacia real de la política entrenada |
| **`ablation`** | **Exactamente el mismo artefacto** `selected`, con `give_food` sin efecto | `False` | Dependencia causal respecto a la transferencia de comida |
| **`nocoop`** | Campeón histórico del brazo emparejado entrenado con `cooperation=False` desde idéntica G0 | `False` | Rendimiento alcanzable sin cooperación desde el inicio |

*Referencia histórica opcional:* `piloto-001` solo se compara de forma directa en `World v1`; nunca se mezclan medias de `World v1` y `WorldV2` en una misma cifra sin advertencia explícita.

---

## 5. Salvaguardas anti-trampa y anti-reward-hacking

1. **Cero lógica hardcodeada:** Ninguna heurística ni regla táctica en `world/v2.py` ni en `learning/v2_*.py` (salvo comparadores explícitamente etiquetados `random*`). Verificación estática (AST/imports) y dinámica en `validation/audit_002.py`.
2. **Simetría estricta de protagonistas:** `Alpha`, `Beta`, `Gamma` y `Delta` arrancan con exactamente `hp=100, energy=100, hunger=0, food=1, alive=True`, sin profesiones ni roles fijos.
3. **Invarianza a `generation`, `experiment_id` y `candidate_id`:** `WorldV2` desconoce por completo la generación o el identificador del experimento; la misma semilla y secuencia de acciones producen idéntico resultado byte a byte.
4. **Aislamiento de RNG exógeno:** `WorldV2` separa `rng_layout` (posiciones y recursos) y `rng_spawns` (enemigos), garantizando idéntica disposición inicial entre `base` y `rush` para la misma semilla.
5. **Separación de fitness y evaluación:** `fitness_v2` otorga **0 puntos directos por `give_food`** (evita el bucle de pasarse comida). Las decisiones científicas se basan en `waves_cleared`, `won`, `alive_end`, `all_alive_steps` y tasas `no_effect`, no solo en `fitness_v2`.
6. **Alerta de *reward hacking*:** Se marcará alerta en el informe si `fitness_v2` aumenta ≥ 20 % respecto a G0 mientras `waves_cleared` y `alive_end` no mejoran, o si la tasa `no_effect` supera el 50 % o aparece colapso de una sola acción.
7. **Regla de 4 criterios para cooperación aprendida:** Prohibido calificar una entrega de comida como "cooperación aprendida" salvo que se verifiquen simultáneamente:
   - **(C1) Superación de línea base:** Tasa contextual de entregas efectivas superior a `random_uniform` y distinta de `g0`.
   - **(C2) Respuesta a necesidad real:** Mayor proporción de entregas con necesidad (`recipient.hunger >= 50` o `recipient.food == 0`) frente a entregas sin necesidad.
   - **(C3) Consistencia entre réplicas:** Patrón reproducido en la mayoría de las 5 réplicas independientes (≥ 3/5).
   - **(C4) Impacto causal en ablación:** Diferencia emparejada positiva `selected − ablation` en `waves_cleared`, `alive_end` o `won` (≥ 3/5 réplicas con Δ > 0 y media positiva).
   Si no se cumplen los 4 criterios, debe etiquetarse como **"Transferencia ocasional / coincidencia observada (cooperación aprendida no demostrada)"**.
8. **Respeto a `holdout_002`:** `validation/audit_002.py` comprueba que ninguna semilla de `holdout_002_cases.json` aparezca en el `config.json` de ningún experimento `runs/exp-*`.

---

## 6. Métricas y análisis estadístico

### 6.1 Métricas por episodio y por generación
Definidas según el esquema canónico de `docs/ARQUITECTURA_002.md` §5:
- **Entrenamiento y validación:** `fitnessMean`, `fitnessBest`, `fitnessStd`, `wavesMean`, `wavesBest`, `wins`, `winRate`, `winRateBounds`, `survivorsMean`, `allAliveStepsMean`, `durationMean`, `validEpisodes`, `plannedEpisodes`.
- **Línea base aleatoria:** `randomBaseline` (`wavesMean`, `winRate`, `survivorsMean`, `durationMean`, `invalidRate`).
- **Diversidad poblacional:** `genotypicL2`, `ratioG0`, `uniqueGenomesPct`, `phenotypicEntropyBits`.
- **Acciones:** `attempted[10]`, `applied[10]`, `invalidRate` (`no_effect`).
- **Causas de muerte:** `enemy`, `hunger`, `other`, `meanFirstDeathTick` (censurada al tick final si nadie murió).
- **Cooperación e interacciones:** `sharedFood` (`attempts`, `effective`, `units`, `needful`, `successRate`) e `interactionMatrix4x4`.
- **Cómputo:** `cpuSeconds`, `wallSeconds`, `stepsCumulative`, `stepsPerSecond`.

### 6.2 Pruebas estadísticas en `validation/evaluate_002.py`
- **Unidad experimental:** la réplica evolutiva (`n = 5`). Los episodios dentro de una réplica son medidas repetidas sobre el mismo modelo.
- **Contraste confirmatorio primario:** diferencia media emparejada `selected − random_uniform` en `waves_cleared` sobre `known_base_normal` (16 pares por réplica).
  - Criterio confirmatorio: **5 de 5 réplicas estrictamente positivas** (prueba unilateral exacta de signos `p = 1/32 = 0,03125`) **y** media de las 5 diferencias `≥ +0,5` oleadas.
  - Empates no cuentan como positivos.
- **Contrastes secundarios descriptivos** (por réplica y por grupo `known_base_normal`, `gen_sparse_normal`, `gen_rush_normal`, `gen_base_hard`, `all`): `selected − g0`, `selected − random_masked` (si aplica), `selected − ablation` y `nocoop − ablation`, con media, desviación típica, mediana, mínimo, máximo e IC 95 % por bootstrap emparejado determinista.
- **Datos ausentes o cortados:** nunca se descartan; se informa siempre `valid/planned` e intervalo extremo `[wins/planned, (wins + missing)/planned]`.
- **Reproducibilidad bit a bit:** cada episodio calcula `actions_sha256` (bytes little-endian `<4i` de las 4 acciones crudas por tick) y se verifica mediante reejecución exacta desde la misma política/semilla o inyección de `raw_actions`.

---

## 7. Matriz de validación funcional y visual (Criterios Sección 12)

En Fase 5, Sentinel comprobará sobre la aplicación real en Windows (y sobre la copia descomprimida de `Unscripted-piloto-002.zip` en Fase 6):

| ID | Criterio | Verificación independiente |
| --- | --- | --- |
| **UX-01** | Arranque sencillo en Windows | Lanzador `Abrir.cmd` con puerto libre, apertura automática y diagnóstico claro sin Python |
| **UX-02** | Menú principal comprensible | 6 accesos claros, escena animada del mundo, cero jerga científica innecesaria |
| **UX-03** | Iniciar entrenamiento sin consola | Presets (`fast`/`standard`/`extended`/`custom`), estimación dinámica, panel avanzado desplegable, inicio en 1 botón |
| **UX-04** | Observar 4 protagonistas | Mundo ocupa ~75–80 % en escritorio; `Alpha..Delta` distinguibles en pixel art sin roles ni obstáculos falsos |
| **UX-05** | Acelerar, pausar y reanudar | Pausa visual desacoplada de pausa de entrenamiento; velocidad, zoom, pan, seguimiento, fullscreen y ocultar UI |
| **UX-06** | Distinguir directo vs repetición | 4 modos (`EN DIRECTO`, `MEJOR EQUIPO`, `ENTRENAMIENTO RÁPIDO`, `MODO AUTOMÁTICO`) con `source: "live" \| "replay"` verificable |
| **UX-07** | Progreso real del entrenamiento | Gen actual/prevista, oleada, fase, vivos, récord, equipo, estado, tiempo y barra alineados con `metrics.jsonl` |
| **UX-08** | Inspector individual completo | Salud, hambre, energía, inventario, stats reales, historial, sensores, decisiones; cero pensamientos inventados |
| **UX-09** | Red neuronal verificable | Capas, activaciones, pesos, distinción explícita `logits` vs `probabilidades` y cotejo numérico con `params.npz` |
| **UX-10** | Comparación sincronizada | Dos lienzos paralelos con misma semilla/escenario/dificultad, pausa/paso sincronizados y `actionsSha256` consistente |
| **UX-11** | Guardar, cerrar y recuperar | Detener, cerrar proceso real del servidor, reiniciar y reanudar desde `checkpoints/latest.json` sin pérdida |
| **UX-12** | Calidad visual y modo offline | Capturas reales en escritorio, sin solapamientos, licencias locales documentadas, cero créditos externos |
| **UX-13** | Coherencia UI–disco | Gráficas e informes coinciden exactamente con `metrics.jsonl` y `piloto-001` sigue en solo lectura (79 hashes intactos) |
| **UX-14** | Evaluación independiente | Ejecución de `evaluate_002.py` sobre `holdout_002_cases.json` con reproducibilidad bit a bit y veredicto separado |

---

## 8. Artefactos de congelación exigidos antes de Fase 5

Antes de abrir `validation/holdout_002_cases.json`:
1. `runs/piloto-001/` intacto (79/79 huellas verificadas por `validation/audit_pilot.py`).
2. `validation/holdout_002.commitment.json` coincidente con `holdout_002_cases.json` (verificado por `validation/audit_002.py`).
3. Para cada una de las 10 corridas confirmatorias (`runs/exp-confirm-r{1..5}-{coop|nocoop}/`):
   - `manifest.json`, `config.json`, `metrics.jsonl`, `events_highlights.jsonl`, `checkpoints/latest.json` (+ población completa y RNG), `champions/gen-XXXX/{manifest.json,params.npz}` y `freeze.json` generado por `validation/freeze_002.py`.
4. Manifiesto de candidatos `validation_candidates_002.json` indicando por réplica las rutas exactas y `params_sha256` de `g0`, `selected` (`coop`) y `nocoop`.
5. Capturas reales de todas las pantallas y documentación de licencias de assets por Prism.
6. Suites automatizadas de `world/v2.py`, `learning/v2_*`, `server/`, `visual/` y `validation/test_validation_002.py` en verde.
