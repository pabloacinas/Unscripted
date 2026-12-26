# Unscripted — Auditoría Científica de Aprendizaje, Benchmarks en CPU y Propuesta Técnica (Iteración 002 · Fase 1)

**Autor:** Darwin (inteligencia artificial, neuroevolución y sistemas multiagente)  
**Fecha:** 2026-12-26  
**Asignación:** D03 · Iteración 002 — Fase 1 (Auditoría independiente de aprendizaje)  
**Fuentes auditadas:** `ESPECIFICACION_ITERACION_002.md`, `world/__init__.py` (`WORLD_REVISION = "v1"`), `learning/*`, `validation/INFORME_PILOTO.md`, `validation/PILOTO.md` y artefactos congelados en `runs/piloto-001/` (inspeccionados estrictamente en solo lectura).  
**Garantía de integridad:** Ningún archivo de `runs/piloto-001/`, `world/`, `learning/`, `visual/` ni `validation/` ha sido modificado. Todos los diagnósticos y experimentos comparativos se ejecutaron en un directorio temporal aislado usando semillas sintéticas verificadas como 100 % disjuntas de `validation/pilot.json` y `runs/piloto-001/validation/casos-abiertos.json`. Sin servicios de pago, APIs externas ni consumo de créditos adicionales.

---

## Resumen ejecutivo

Las políticas neuronales seleccionadas en el piloto 001 obtuvieron un rendimiento inferior al azar uniforme (**5,000 frente a 5,875 oleadas**, con **0 victorias** en 80 episodios reservados) por la interacción de **cinco causas raíz demostradas empíricamente**:

1. **Parálisis determinista por punto fijo en `argmax_first`:** En la evaluación reservada, el **79,4 %** de los turnos del modelo seleccionado (`81,1 %` en G0 y `91,4 %` en el reentrenado sin cooperación) se perdieron en **acciones inválidas sin efecto (`no_effect`)**, frente al **35,1 %** del azar. Al no cambiar la celda `(x, y)` en el **91,7 %** de los ticks, el vector `obs` apenas varía y la red sin memoria repite exactamente la misma acción inválida en rachas de hasta **170 ticks consecutivos** (racha máxima media: **64,6 ticks**, visitando solo **7,72 de 165 celdas**). Por ello, los equipos seleccionados ni siquiera llegaron a comer sus 4 raciones iniciales (**2,56 comidas/episodio** frente a **23,62** del azar), multiplicando por **3,5×** las muertes por inanición.
2. **Demostración causal directa manteniendo fijos los pesos del piloto 001:** Evaluando **exactamente los mismos tensores de pesos congelados** de los campeones del piloto 001 sobre 40 episodios sintéticos nuevos y cambiando únicamente `argmax` ($\tau = 0$) por muestreo de Boltzmann reproducible `softmax(logits / 0,50)`, las oleadas suben de inmediato **+1,050** (**de 5,275 a 6,325 oleadas**), las acciones inválidas caen del **80,3 % al 45,9 %** y la ingesta sube de **2,5 a 19,9 comidas/episodio**. El bloqueo determinista explica por sí solo cerca del 90 % de la brecha frente al azar.
3. **Ceguera sensorial severa y discontinuidad geométrica en `obs_v1`:** Un radio Manhattan `4` en un mapa `15×11` (distancia máxima `24`) cubre como máximo el `24,8 %` del tablero (`9,1 %` desde una esquina). En fase de ataque con lobos activos, los protagonistas están **ciegos a todo enemigo (`enemy_present == 0`) el 62,7 % del tiempo** y sin ningún aliado visible el **56,0 %** del tiempo. Cuando perciben comida o enemigos (`r ≤ 4`), en el **65,3 %** y **42,2 %** de los ticks **no están a alcance de acción (`r ≤ 1`)**, sin sensor de adyacencia ni aviso de fallo previo, y en el **23,1 %–31,1 %** de los combates hay **≥ 2 lobos cercanos** invisibles tras el único slot enemigo.
4. **Destrucción mutacional multiagente y presupuesto insuficiente:** Con `8 equipos × 4 generaciones` solo se evaluaron **26 candidatos únicos** para **7.528 parámetros**. Un paso de mutación del piloto (`p = 0,10, σ = 0,10` simultáneo en las 4 redes, ~753 pesos alterados, `ΔL2 = 2,731`) **voltea el 68,5 % de las decisiones conjuntas del equipo en una sola generación**, destruyendo mejoras individuales al no existir cruce modular entre protagonistas. Unido al ruido de evaluar solo **2 semillas rotatorias por generación**, la Réplica 1 quedó congelada en su campeón aleatorio de G0 (`987e3dcbf4`) de principio a fin.
5. **Acantilado de `fitness_v1` tras la primera muerte:** `all_alive_steps` deja de crecer en cuanto muere **1** de los 4 agentes (premiando igual mantener vivos a 3 protagonistas durante 160 pasos más que esconder a 1 en una esquina), y `final_hp` vale `0,0` en toda extinción, favoreciendo óptimos locales pasivos o atrincherados sin recolección.

En pruebas comparativas controladas (`32 equipos × 40 generaciones`, 2 réplicas, 24 casos sintéticos inéditos `base`/`sparse`/`rush`), el rediseño propuesto (**`obs_v2` + Cruce modular por protagonista + Mutación multiescala + `fitness_v2` + recurrencia ligera o muestreo Boltzmann reproducible**) eleva el rendimiento desde **5,667 oleadas (Azar)** y **6,458 (Piloto-001 escalado)** hasta **7,375–7,542 oleadas medias** (**7,83–7,92 en `base`**, **+1,88 oleadas sobre el azar** en solo ~45 s de entrenamiento), abatiendo **3,3×–4,1× más lobos** (`12,6–15,8` por episodio) y reduciendo las acciones inválidas en **30–35 puntos porcentuales** con Boltzmann (`21,6` comidas y `2,46` entregas efectivas por episodio, sin premiar `give_food` en el fitness).

---

## 1. Auditoría empírica del Piloto 001

### 1.1 Linaje real, estancamiento evolutivo y selección en los 4 brazos congelados

El análisis de `runs/piloto-001/replica-*/.../record.json` confirma que el piloto seleccionó políticas prácticamente no evolucionadas:

| Réplica y brazo | G0 `train` / `val` (aux) | G1 `train` / `val` | G2 `train` / `val` | G3 `train` / `val` | Modelo elegido | Linaje de campeones (`params_sha256[:10]`) | `% no_effect` reserva | Oleadas reserva (vs Azar) |
| --- | :---: | :---: | :---: | :---: | --- | --- | ---: | :---: |
| **R1 · `enabled`** | 0,4935 / **0,4625** | 0,4960 / 0,4625 | 0,5215 / 0,4625 | 0,4570 / 0,4625 | **G0, cand. 1** | `987e3dcbf4` fijo en G0, G1, G2 y G3 (élite inamovible) | **79,4 %** *(R1+R2)* | **5,250** *(Azar: 6,125)* |
| **R1 · `disabled`** | 0,4995 / **0,4530** | 0,4830 / 0,4530 | 0,5215 / 0,4530 | 0,4570 / 0,4530 | **G0, cand. 1** | `987e3dcbf4` fijo en G0, G1, G2 y G3 (élite inamovible) | — | **5,125** *(Azar: 6,125)* |
| **R2 · `enabled`** | 0,4505 / 0,4338 | 0,4520 / **0,4380** | 0,4590 / 0,4380 | 0,4810 / 0,4287 | **G1, cand. 2** | `d78489b1bd (G0) → 7741c226b9 (G1–G2) → 3678ab4e52 (G3)` | **79,4 %** *(R1+R2)* | **4,750** *(Azar: 5,625)* |
| **R2 · `disabled`** | 0,4440 / **0,4605** | 0,4335 / 0,4368 | 0,4250 / 0,4113 | 0,4550 / 0,4095 | **G0, cand. 5** | `17607e1e9d → ae010887f8 → 85ca43cf60 → a3370e30b8` | **91,4 %** *(R1+R2)* | **4,750** *(Azar: 5,625)* |

- **3 de 4 brazos eligieron un modelo aleatorio de G0.** En la Réplica 1 ningún descendiente mutado superó jamás a la élite inicial. En `R2 disabled`, cada nuevo campeón elegido en entrenamiento degradó monótonamente en validación (`0,4605 → 0,4095`). En `R2 enabled`, G1 superó a G0 en validación por apenas `+0,0042` y cayó `−0,125` oleadas por debajo de G0 al abrir la reserva.

### 1.2 Desglose cuantitativo de acciones inválidas, bucles estáticos y metabolismo

Reproduciendo en memoria los episodios reservados de `runs/piloto-001/validation/episodios.jsonl` (`16` episodios por brazo, `64` agentes evaluados por brazo):

| Métrica empírica (16 episodios emparejados por brazo) | Azar uniforme | G0 inicial | Seleccionado | Ablación (`coop=False`) | Reentrenado (`coop=False`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Oleadas completadas (media)** | **5,875** | 5,062 | **5,000** | 4,938 | 4,938 |
| **Pasos totales del episodio (media)** | **199,4** | 172,0 | **170,2** | 168,9 | 167,3 |
| **Pasos con los 4 protagonistas vivos** | **127,7** | 93,7 | **88,6** | 90,1 | 108,2 |
| **Tick medio de la primera baja** | **128,7** | 94,7 | **89,6** | 91,1 | 109,2 |
| **Turnos vivos totales analizados** | 10.636 | 8.820 | 8.595 | 8.617 | 9.043 |
| **Acciones inválidas (`no_effect`)** | **35,1 %** | **81,1 %** | **79,4 %** | **79,3 %** | **91,4 %** |
| **Acción `wait` (espera sin cambio físico)** | 10,3 % | 5,7 % | 8,9 % | 8,9 % | 2,4 % |
| **Acciones físicas efectivas (distintas de `wait`)** | **54,6 %** | 13,2 % | **11,7 %** | 11,7 % | **6,2 %** |

#### Distribución por acción y tasa de éxito (`aplicadas / intentadas`) en `Seleccionado` vs `Azar`

| Índice y acción | Intentos `Azar` (% turnos) | Éxito `Azar` | Intentos `Seleccionado` (% turnos) | Éxito `Seleccionado` | Diagnóstico del fallo en `Seleccionado` |
| --- | ---: | ---: | ---: | ---: | --- |
| `0: wait` | 1.097 (10,3 %) | 100,0 % | 766 (8,9 %) | 100,0 % | Inactividad pura |
| `1: move_n` | 1.054 (9,9 %) | 94,9 % | 932 (10,8 %) | **13,1 %** | Encajonamiento continuo contra el borde norte (`y=0`) |
| `2: move_e` | 1.118 (10,5 %) | 96,8 % | 387 (4,5 %) | 64,3 % | Sesgo direccional fijo por pesos iniciales |
| `3: move_s` | 1.093 (10,3 %) | 91,5 % | 839 (9,8 %) | **11,8 %** | Encajonamiento continuo contra el borde sur (`y=10`) |
| `4: move_w` | 1.006 (9,5 %) | 98,9 % | 776 (9,0 %) | 31,4 % | Colisiones repetidas en esquina oeste (`x=0`) |
| `5: gather_food` | 1.072 (10,1 %) | 31,2 % | 748 (8,7 %) | **7,4 %** | Intenta recolectar sin arbusto a distancia `≤ 1` |
| `6: eat` | 1.058 (9,9 %) | 35,7 % | 731 (8,5 %) | **5,6 %** | Un agente espamea `eat` vacío; otros mueren sin comer su ración inicial |
| `7: rest` | 1.058 (9,9 %) | 80,0 % | 746 (8,7 %) | **7,5 %** | Espamea `rest` con `energy == 100` (`reason="full"`, 690 veces) |
| `8: melee` | 1.032 (9,7 %) | 12,1 % | **2.256 (26,2 %)** | **6,1 %** | Más de 1 de cada 4 turnos golpeando al aire sin lobo adyacente |
| `9: give_food` | 1.048 (9,9 %) | 4,0 % | 414 (4,8 %) | **0,7 %** | 3 entregas efectivas frente a 42 del azar *(en `reentrenado`: 1.576 intentos con `coop=False`)* |

#### Telemetría espacial, metabólica y de combate (`Seleccionado` vs `Azar`)

- **Inmovilidad y bloqueo en bucles:** En `Seleccionado`, los agentes permanecen en la misma casilla el **91,7 %** de sus ticks vivos (`7.881 / 8.595`, frente al `61,7 %` del azar), exploran solo **7,72 celdas únicas de 165** por vida (mediana `7,0`, frente a `31,11` del azar) y alcanzan una racha máxima media de **64,6 ticks consecutivos repitiendo exactamente el mismo índice de acción** (máximo observado: **170 ticks seguidos**, frente a `2,8` ticks de media y `4` de máximo en el azar).
- **Desglose exacto de fallos (`reason`):** `unavailable = 3.223` (`47,2 %` de los fallos), `boundary = 2.220` (`32,5 %`, **11,4× más choques de borde que los 194 del azar**), `full = 690` (`10,1 %`), `empty = 690` (`10,1 %`).
- **Colapso metabólico frente a la retirada automática de lobos:** Como `World` retira automáticamente todos los lobos vivos cada 30 ticks (`tick % 30 == 0`), el paseo difusivo del azar dispersa a los 4 agentes, recolecta **20,94 bayas/episodio** y consume **23,62 comidas/episodio** (`+15 HP, −50 hambre` cada una), sufriendo solo **4 muertes por hambre de 64 agentes (6,2 %)**. En cambio, `Seleccionado` recolecta apenas **3,44 bayas/episodio** y consume **2,56 comidas/episodio** (menos de las 4 unidades con las que empieza el equipo), sufriendo **14 muertes por inanición pura de 64 (21,9 %, 3,5× más)** y llegando debilitado a las oleadas 4–6 a pese a abatir `4,56` lobos/episodio frente a `3,62` del azar.

#### Prueba causal de punto fijo: variación exclusiva de la temperatura de inferencia $\tau$

Manteniendo **intactos los pesos** de los modelos seleccionados de `replica-01` y `replica-02` sobre 20 semillas sintéticas inéditas (`70000..70019`, 40 episodios por fila):

| Política evaluada (mismos pesos congelados del piloto 001) | Oleadas medias | `% acciones inválidas` | Comidas / ep | Celdas únicas / agente |
| --- | ---: | ---: | ---: | ---: |
| **`argmax_first` determinista ($\tau = 0$, piloto 001)** | **5,275** | **80,3 %** | **2,5** | **7,8** |
| Muestreo Boltzmann `softmax(logits / 0,25)` | 5,900 | 58,5 % | 11,5 | 19,6 |
| **Muestreo Boltzmann `softmax(logits / 0,50)`** | **6,325** | **45,9 %** | **19,9** | **25,3** |
| Muestreo Boltzmann `softmax(logits / 1,00)` | 6,200 | 38,2 % | 25,8 | 28,5 |
| Comparador `Azar uniforme` ($\tau \to \infty$) | 6,450 | 34,2 % | 29,1 | 32,9 |

Esta intervención demuestra causalmente que `argmax` sobre una red feedforward sin propiocepción convierte cualquier estado sin efecto en un pozo absorbente.

### 1.3 Deficiencias sensoriales y de normalización en `obs_v1`

Mediciones directas sobre las trayectorias reales del piloto:
1. **Ceguera de amenazas en ataque (`62,7 %`):** Durante los ticks de `phase == "attack"` con lobos vivos en el mapa, `enemy_present == 0` en el **62,7 %** de las observaciones de `Seleccionado` (`57,6 %` en `Azar`). El radio Manhattan `4` es demasiado corto para un tablero `15×11` donde los lobos aparecen en los bordes y la red carece de memoria espacial.
2. **Ceguera social (`56,0 %`):** En el **56,0 %** de los ticks (`39,7 %` en `Azar`), `ally0_present == 0`. Un protagonista con excedente de comida no puede localizar a un compañero hambriento a >4 celdas.
3. **Saturación por enemigo único (`23,1 %–31,1 %`):** En casi un tercio de los ticks con enemigo visible existen **2 o más lobos** dentro del radio 4; la red ignora por completo el segundo atacante y la densidad local de peligro.
4. **Falta de sensores de alcance válido (`r ≤ 1`) y propiocepción:** Cuando `food_present == 1`, en el **65,3 %** de los casos el arbusto está a distancia `2..4` (`gather_food` falla). Cuando `enemy_present == 1`, en el **42,2 %** el lobo está a distancia `2..4` (`melee` falla). Además, una entidad en la misma celda (`dx=0, dy=0`, distancia 0, acción válida) comparte `(0, 0)` con el estado vacío (`present=0`), dificultando separar ambos regímenes con una primera capa lineal sin sesgo previo.

### 1.4 Cuellos de botella evolutivos: fitness, mutación conjunta y agenda

1. **Teorema metabólico de `World` y trampa del "búnker" en `fitness_v1`:**
   - En 300 ticks un protagonista acumula `+300` de hambre. Con `100 HP` y `1` ración inicial (`−50` hambre, `+15 HP`), cualquier estrategia estática que no recolecte bayas entra en inanición en el tick 150 y **muere matemáticamente antes del tick 250 (~oleada 8,3)** aunque mate a todos los lobos sin recibir daño.
   - En `fitness_v1`, `all_alive_steps` vale `0` marginal tras la primera baja y `final_hp` vale `0` en toda extinción, creando dos trampas locales: en generaciones muy tempranas (`G0–G5`) premia huir a esquinas para retrasar el primer contacto; en generaciones medias (`G10–G40`) premia agruparse inmóviles haciendo `melee + rest` hasta morir de hambre en la oleada 8.
2. **Interferencia destructiva al mutar 4 redes independientes a la vez (`68,5 %` de salto conjunto):**
   - Evaluado sobre 100 observaciones reales representativas:

| Régimen de mutación (sin cruce) | Salto euclídeo `ΔL2` medio | Cambio de acción por agente | Cambio en la acción conjunta de los 4 agentes |
| --- | ---: | ---: | ---: |
| **Piloto 001 (`p = 0,10, σ = 0,10` en los 4 agentes)** | **2,731** | **24,4 %** | **68,5 %** |
| Intermedio (`p = 0,05, σ = 0,06` en los 4 agentes) | 1,151 | 10,0 % | 34,4 % |
| Ajuste fino (`p = 0,03, σ = 0,04` en los 4 agentes) | **0,596** | **5,3 %** | **20,0 %** |

   - Voltear dos tercios de las decisiones del equipo en cada descendiente sin poder recombinar protagonistas sanos mediante cruce convierte la búsqueda en un muestreo casi aleatorio.

---

## 2. Rediseño del sistema de aprendizaje para la Iteración 002

### 2.1 Cumplimiento estricto de integridad experimental

El rediseño propuesto respeta al 100 % las restricciones de `ESPECIFICACION_ITERACION_002.md` (§7) y las salvaguardas de auditoría de Sentinel:
- **Cero comportamientos programados ni heurísticas tácticas:** Ningún `if` externo elige huir, comer, recolectar, atacar o compartir. Todas las acciones proceden exclusivamente de la propagación neuronal sobre observaciones sensoriales legítimas.
- **Sin máscara dura de acciones por defecto:** Para preservar igualdad estricta con `Azar uniforme` (y evitar mejoras artificiales por filtrado externo), la política **no enmascara logits** en el modo principal; aprende a evitar acciones inválidas a través de sensores físicos de alcance (`obs_v2`), retroalimentación propioceptiva de fallo previo y selección evolutiva. *(Si el usuario activa opcionalmente una máscara local en Configuración Avanzada exploratoria, el sistema registrará `action_masking: true` y evaluará también contra `Azar enmascarado` conforme al protocolo de Sentinel).*
- **Simetría total entre Alpha, Beta, Gamma y Delta:** Misma arquitectura, mismas entradas sensoriales (sin `agent_id` one-hot que induzca roles prefijados), misma distribución inicial Glorot y mismas capacidades físicas en todas las generaciones.
- **Física invariante a la generación y custodia intacta:** `World` desconoce `generation`. Los experimentos interactivos se etiquetan `run_kind: "interactive"` y la campaña confirmatoria de Fase 5 usará semillas vírgenes bajo compromiso SHA-256 previo.

### 2.2 Propuesta de observaciones sensoriales `obs_v2` (`WORLD_REVISION = "v2"`, 53 entradas en `[-1, 1]`)

Manteniendo `WORLD_REVISION = "v1"` (`36` entradas) intacto para reproducir `runs/piloto-001/`, se propone introducir `obs_v2` (`53` flotantes `float32` por protagonista, todos acotados en `[-1, 1]`):

| Bloque | Índices | Campos (`53` escalares por protagonista) | Normalización y justificación física |
| --- | :---: | --- | --- |
| **Estado vital propio** | `0..3` | `hp, energy, hunger, food` | `[0, 1]` (`hp/100`, `energy/100`, `hunger/100`, `food/4`). Idéntico a `v1`. |
| **Fase y paredes adyacentes** | `4..10` | `attack_phase, wave, phase_remaining, blocked_n, blocked_e, blocked_s, blocked_w` | `[0, 1]` (`wave / waves_target`). Compatible con horizonte configurable de oleadas. |
| **Recurso más cercano en arena** | `11..15` | `food_present, food_dx, food_dy, food_can_gather, food_dist` | Percepción en todo el claro `15×11` (`dx/14`, `dy/10` en `[-1,1]`, `dist/24` en `[0,1]`) + indicador físico inmediato `food_can_gather` (`d ≤ 1` y `food < 4`). Elimina la ceguera al forrajear en `sparse`. |
| **Amenaza primaria** | `16..21` | `enemy0_present, enemy0_dx, enemy0_dy, enemy0_hp, enemy0_can_melee, enemy0_dist` | Percepción completa en arena (`dx/14`, `dy/10`, `hp/30`, `dist/24`) + indicador físico `enemy0_can_melee` (`d ≤ 1` y `energy ≥ 3`). Elimina el `62,7 %` de ceguera en ataque. |
| **Amenaza secundaria y presión local** | `22..26` | `enemy1_present, enemy1_dx, enemy1_dy, enemy1_hp, enemies_nearby_r3` | Segundo lobo más cercano + densidad de manada a distancia Manhattan `≤ 3` (`min(1, count/4)`). Permite distinguir un lobo aislado de una emboscada múltiple en oleadas 4–10 y `rush`. |
| **Tres aliados (`Alpha..Delta` vivos)** | `27..47` | `ally{0..2}_{present, dx, dy, hp, hunger, food, can_give}` (`3 × 7`) | Posición y estado vital de los hasta 3 compañeros vivos en todo el claro + `can_give` (`d ≤ 1`, `cooperation`, `own_food > 0`, `ally_food < 4`). Habilita coordinación y socorro real a distancia. |
| **Propiocepción inmediata** | `48..52` | `can_eat, can_rest, last_action_failed, last_move_dx, last_move_dy` | Estado interno inmediato (`food > 0`, `energy < 100`), señal táctil de si la acción del tick previo quedó `no_effect` (`0/1`) y desplazamiento real ejecutado (`-1, 0, +1`). Rompe colisiones perpetuas contra bordes. |

*Nota de rendimiento:* Calculado en una sola pasada lineal sin `sorted(lambda)`, `obs_v2` es **2,1× más rápido** que el `World.observe()` actual de `v1`.

### 2.3 Función de aptitud ecológica `fitness_v2` (sin *reward hacking*)

El ordenamiento de candidatos mantiene **prioridad lexicográfica primaria en victorias estrictas (`wins`, donde `won = waves_cleared == waves_target and alive_end == 4`)**, seguida de la media sobre los episodios de entrenamiento del puntaje ecológico `fitness_v2`:

$$\begin{aligned}
\text{fitness\_v2} &= 0{,}40 \cdot \underbrace{\frac{\text{waves\_cleared} + \text{wave\_fraction}}{W_{\text{target}}}}_{\text{progreso de oleadas}}
+ 0{,}22 \cdot \underbrace{\frac{\sum_{i=1}^{4} \text{alive\_ticks}_i}{4 \cdot H}}_{\text{supervivencia individual acumulada}}
+ 0{,}15 \cdot \underbrace{\frac{\text{all\_alive\_steps}}{H}}_{\text{cohesión de escuadra viva}} \\
&+ 0{,}10 \cdot \underbrace{\frac{\text{alive\_end}}{4}}_{\text{supervivientes al cierre}}
+ 0{,}05 \cdot \underbrace{\frac{\sum_{i=1}^{4} \text{hp\_final}_i}{400}}_{\text{salud remanente}}
+ 0{,}05 \cdot \underbrace{\frac{\min(1, \text{gathered}/16) + \min(1, \text{eaten}/16)}{2}}_{\text{vitalidad metabólica acotada}} \\
&+ 0{,}05 \cdot \underbrace{\min(1, \text{enemy\_damage}/180)}_{\text{defensa activa acotada}}
- 0{,}04 \cdot \underbrace{\frac{\text{invalid\_actions}}{\text{live\_ticks}}}_{\text{coste de parálisis}}
\end{aligned}$$

**Justificación anti-explotación (*anti-reward-hacking*):**
- **Recompensa directa CERO a `give_food`:** Evita por construcción el bucle patológico de pasarse una baya de ida y vuelta (`Alpha ↔ Beta`). Compartir alimento solo mejora el fitness si evita la muerte o inanición de un compañero y eleva `alive_ticks`, `all_alive_steps`, `alive_end` o `won`.
- **Cotas físicas finitas en recolección y daño:** Tanto las bayas del mapa como los lobos generados son cantidades finitas del entorno; ningún agente puede "farmear" puntos infinitos repitiendo gestos en vacío.
- **Eliminación del acantilado tras la primera muerte:** `sum(alive_ticks_i) / (4H)` y `alive_end / 4` mantienen gradiente selectivo continuo entre 1, 2, 3 y 4 supervivientes hasta conquistar `W10/4`.
- **Selección de campeón en validación:** Prioriza métricas primarias de evaluación (`wins` en validación → `mean_waves_cleared` → `mean_alive_end` → `fitness_v2` → generación más temprana), garantizando alineación directa con la evaluación independiente de Sentinel.

### 2.4 Arquitectura neuronal, muestreo reproducible y operadores genéticos v2

1. **Arquitecturas soportadas en `TeamPolicy` v2 (4 redes independientes, sin pesos compartidos):**
   - **Modo estándar (`mlp_v2`, recomendado por velocidad y claridad visual):** `[53 → 32 → 16 → 10]` con `tanh` oculta (`2.394` parámetros/protagonista, `9.576` por equipo) + **muestreo de Boltzmann determinista por semilla (`selection_rule = "boltzmann_seeded"`, $\tau = 0,25\text{–}0,35$ configurable, o $\tau$ auto-templado)**.
     - *Reproducibilidad bit a bit:* el uniforme $u \in [0, 1)^4$ en cada paso se extrae de `PCG64(SeedSequence(world_seed, spawn_key=(RNG_INFERENCE, tick)))`, por lo que depende solo de `(semilla_mundo, tick)`, nunca del hilo ni de episodios previos. Al repetir el episodio o comparar en el visor, produce **exactamente las mismas acciones y el mismo `actions_sha256` byte a byte**, y permite mostrar en el Inspector Neuronal tanto los **`logits` (puntuaciones)** como las **`probabilities` reales (`softmax(logits / τ)`)**.
   - **Modo recurrente ligero (`elman_v2`, disponible en Configuración Avanzada):** añade realimentación de memoria a corto plazo `h1_t = tanh(obs_t @ W1 + h2_{t-1} @ Wr + b1)` (`Wr` de forma `[4, 16, 32]`, `+2.048` parámetros por equipo, inicializado con escala `0,5 · Glorot` y `h2_{-1} = 0`), permitiendo recordar amenazas y recursos recién salidos de vista incluso con `argmax_first` ($\tau = 0$).
2. **Operadores evolutivos v2 (`breed_v2`):**
   - **Elitismo protegido:** `elites = 3` (para `Pop = 32`) o `4` (para `Pop = 48–64`), copiados sin mutar.
   - **Cruce modular por protagonista (`55 %` de la descendencia):** Dados dos padres `A` y `B` ganadores de torneos independientes (`k = 3`), cada protagonista `i ∈ {0..3}` hereda la red completa de `A[i]` o `B[i]` al `50 %`. Resuelve el problema de asignación de crédito multiagente combinando buenos recolectores/defensores descubiertos en equipos distintos sin asignar roles fijos.
   - **Cruce lineal / BLX de pesos (`20 %`):** Interpolación `α·A + (1−α)·B` con `α ~ U(0,2, 0,8)` para ajuste fino continuo cuando la población converge.
   - **Mutación multiescala calibrada:** `50 %` mutación **focalizada** en `1` o `2` protagonistas elegidos al azar (`p = 0,08, σ = 0,08`, dejando intactos a los otros compañeros) y `50 %` mutación **suave de equipo** (`p = 0,03, σ = 0,045`, `ΔL2 ≈ 0,60`).
   - **Mantenimiento activo de diversidad:** `1–2` inmigrantes aleatorios frescos por generación (aumentando temporalmente a `4` si la distancia L2 media cae por debajo del `35 %` de la diversidad inicial de G0) para evitar colapso prematuro en corridas de `300–500` generaciones.
3. **Agenda de entrenamiento estabilizada:** `K = 4` episodios por generación compuestos por **2 semillas de anclaje** (que rotan cada 5 generaciones para comparar padres e hijos bajo idénticas condiciones) + **2 semillas rotativas** de un banco amplio (`≥ 128` semillas `base`), reduciendo a la mitad la varianza de selección sin memorizar semillas fijas. *(Currículo opcional desactivado por defecto; si el usuario lo activa en Avanzado, se documenta explícitamente y validación corre siempre a 10 oleadas y dificultad objetivo).*

### 2.5 Evidencia experimental comparativa del rediseño (7 condiciones sobre banco sintético disjunto)

Para respaldar cada decisión con datos reales antes de modificar el repositorio, se ejecutó un experimento factorial controlado (`Pop = 32`, `40 generaciones`, `2 réplicas` evolutivas `7001` y `7002`, `8` casos de validación para selección de campeón) evaluado sobre **24 episodios sintéticos inéditos** (`12 base`, `6 sparse`, `6 rush`, `48` evaluaciones emparejadas por condición, verificados como 100 % disjuntos de todas las semillas del piloto 001):

| Condición experimental (`Pop=32, Gen=40`) | Oleadas totales | `base` (12) | `sparse` (6) | `rush` (6) | `Δ vs Azar` | `% inválidas` | Comidas / ep | Lobos abatidos / ep | Entregas (`give`) / ep |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`C0` · Azar uniforme** | **5,667** | — | — | — | `0,000` | 35,1 % | 24,9 | 3,83 | — |
| **`C1` · Piloto-001 escalado (`32×40`, sin cambios)** | **6,458** | 6,83 | 6,08 | 6,08 | `+0,791` | 84,5 % | 4,2 | 10,71 | 0,21 |
| **`C2` · `obs_v1` + Cruce modular + `fitness_v2`** | **7,021** | 7,33 | 6,75 | 6,67 | `+1,354` | 70,9 % | 5,9 | 11,38 | 0,12 |
| **`C3` · `obs_v1` + Recurrencia + Evo v2** | **6,542** | 6,71 | 6,50 | 6,25 | `+0,875` | 91,1 % | 3,0 | 11,56 | 0,21 |
| **`C4` · `obs_v2` + MLP `argmax` + Evo v2** | **6,917** | 7,38 | 6,75 | 6,17 | `+1,250` | 89,1 % | 6,4 | 12,44 | 0,42 |
| **`C5` · `obs_v2` + Recurrencia `argmax` + Evo v2** | **7,542** | **7,92** | **7,08** | **7,25** | **`+1,875`** | 86,0 % | 5,1 | **15,75** | 0,12 |
| **`C6` · `obs_v2` + MLP Boltzmann ($\tau=0,30$) + Evo v2** | **7,375** | **7,83** | 6,75 | **7,08** | **`+1,708`** | **54,4 %** | **21,6** | **12,56** | **2,46** |

**Lectura científica de la ablación:**
1. **Escalar presupuesto sin rediseñar (`C1`) es insuficiente:** Aunque subir de `8×4` a `32×40` supera al azar en `+0,79` oleadas por pura fuerza bruta de combate (`10,71` lobos abatidos), mantiene un **84,5 % de acciones inválidas** y apenas come **4,2 raciones**, estancándose pronto.
2. **El operador evolutivo modular + `fitness_v2` (`C2`) aporta `+0,56` oleadas adicionales incluso sin tocar `World` (`obs_v1` intacto)** y logra los primeros supervivientes que alcanzan el horizonte de 300 ticks (`alive_end > 0`), mejorando también la generalización a `sparse` (`6,75`) y `rush` (`6,67`).
3. **Complementariedad entre `C5` (`obs_v2` + recurrencia) y `C6` (`obs_v2` + Boltzmann $\tau=0,30$):**
   - `C5` alcanza **7,92 oleadas en `base` y 7,25 en `rush`** con letalidad defensiva récord (**15,75 lobos abatidos/episodio**, `4,1×` el azar), pero con `argmax` ($\tau=0$) queda limitado por el techo metabólico de la oleada 8 (`5,1` comidas/ep).
   - `C6` rompe simultáneamente la parálisis (`inv` baja al **54,4 %**) y el techo metabólico (**21,6 comidas/episodio** + **12,56 lobos abatidos** + **2,46 entregas efectivas de alimento por episodio** emergentes sin recompensa directa), corriendo a **27.836 pasos/s** (`45,5 s` por réplica).
   - **Recomendación para Fase 3:** Adoptar `obs_v2` + `Evo v2` + `fitness_v2` con `MLP Boltzmann (τ = 0,25–0,30)` como configuración predeterminada (y permitir activar la capa recurrente `elman_v2` o `argmax` en el panel avanzado), habilitando a poblaciones de `48–64` equipos durante `120–300` generaciones superar el umbral de la oleada 8 hacia victorias completas `W10/4`.

### 2.6 Checkpoints reanudables y métricas científicas en tiempo real

- **Persistencia atómica para cerrar y continuar (`checkpoints/gen-XXXX/`):**
  - Al finalizar cada generación `g` (o cada `checkpoint_interval` generaciones y siempre al pulsar `Pausar` / `Detener y guardar`), se escribe en directorio temporal del mismo volumen y se publica con `os.replace`:
    1. `population.npz`: tensores `float32` apilados `[P, 4, ...]` de **toda la población** (no solo el campeón). Tamaño medido: **942 KB** (`P=32`) a **1.883 KB** (`P=64`), guardado en **6,2–11,2 ms**.
    2. `rng_state.json`: estado exacto serializado de `PCG64.state` del generador maestro evolutivo y cursor de la agenda de semillas (verificado con restauración bit a bit en `bench_checkpoint_metrics.py`).
    3. `state.json`: generación completada, linaje (`candidate_id`, `parent_ids`, `origin`), contadores acumulados (`steps`, `cpu_seconds`, `wall_seconds`), mejor campeón histórico y `source_sha256`.
    4. `latest.json`: puntero atómico con `generation` y `sha256` de verificación. Para no inflar el disco en corridas de 300–500 generaciones, se conservan los últimos `2` checkpoints de población completa + múltiplos de `50`, mientras que `champions/gen-XXXX/params.npz` (~38 KB por campeón) se conserva para todas las generaciones o cadencia elegida (~15 MB totales para 400 generaciones).
- **Métricas emitidas al cierre de cada generación (`metrics.jsonl` + evento `generation_complete`):**
  - `fitness_mean`, `fitness_best`, `fitness_std` (`training`) y `val_fitness`, `val_waves_mean`, `val_win_rate`, `val_survivors_mean`, `val_duration_mean` (`validation`), junto con la línea base fija `random_baseline` evaluada una vez sobre las mismas semillas de validación al crear el experimento.
  - **Diversidad poblacional dual:**
    1. *Genotípica:* distancia euclídea media entre todos los pares $\binom{P}{2}$ calculada mediante matriz de Gram en **6,48 ms** para `P=64`, normalizada también respecto a `G0` (`diversity_l2`, `diversity_ratio_g0`, `unique_genomes_pct`).
    2. *Fenotípica:* entropía media de Shannon $H = -\sum_{a=0}^9 p_a \log_2 p_a$ (en bits, `0..3,322`) de las frecuencias de acción de la población.
  - **Frecuencia de acciones:** vector `[10]` de `attempted`, `applied` y `no_effect` global y desglosado por protagonista `Alpha..Delta`.
  - **Causas de muerte:** conteo y porcentaje de bajas por `enemy` (ataque de lobo) frente a `hunger` (inanición a `hunger == 100`), más `mean_first_death_tick`.
  - **Cooperación e interacciones:** `give_attempts`, `give_effective`, `food_given`, tasa de entregas con necesidad real (`recipient_hunger >= 40` o `recipient_food == 0`), **matriz `4×4` `donor → recipient`** (`Alpha..Delta`), y evaluación automática de los **4 criterios de cooperación aprendida** definidos con Sentinel (superación de azar por oportunidad, sensibilidad a necesidad, consistencia y ganancia en ablación rápida opcional) para no confundir coincidencias con cooperación aprendida.

---

## 3. Benchmarks reales de rendimiento en este equipo y perfiles sugeridos para la UI

### 3.1 Mediciones empíricas en hardware local (`Intel Core i7-10750H 6C/12T`, 16 GB RAM, Windows, Python 3.11.5)

Todas las pruebas se ejecutaron fijando `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1` y `MKL_NUM_THREADS=1` por proceso para evitar contención interna de hilos BLAS:

#### A. Comparativa de motores de inferencia neuronal (`20.000` inferencias de equipo `[4, 36] → 32 → 16 → 10`, 1 hilo)

| Backend evaluado | Inferencias de equipo / s | Latencia por tick (4 agentes) | Observaciones técnicas |
| --- | ---: | ---: | --- |
| **Numba `0.58.1` (`@njit`, CPU)** | **105.289 inf/s** | **9,5 µs** | El más rápido (+65 % sobre NumPy); requiere `2,18 s` de compilación JIT al arrancar. |
| **NumPy (`TeamPolicy.act` actual)** | **63.968 inf/s** | **15,6 µs** | Cero tiempo de compilación, determinismo simple y portable. |
| **NumPy (`einsum` sin chequeos repetidos)** | **61.934 inf/s** | **16,1 µs** | Equivalente a `matmul` para lotes de 4 filas. |
| **PyTorch CPU (`2.12.0+cpu`, `no_grad`)** | **15.625 inf/s** | **64,0 µs** | **4,1× más lento que NumPy y 6,7× más lento que Numba** por sobrecarga de despacho en tensores pequeños. **Descartado** para simulación por paso. |

#### B. Rendimiento extremo a extremo (`World` + inferencia neuronal) y escalado multinúcleo

| Configuración medida | Procesos | Velocidad sostenida (`steps/s`) | Aceleración vs Piloto 001 | RAM residente total | Coste por generación (`Pop=64 × 4 eps`) |
| --- | :---: | ---: | ---: | ---: | ---: |
| **1. `evaluate_team` Piloto 001 (`deepcopy` por tick + SHA-256)** | 1 | **3.983 steps/s** | `1,00×` | ~42 MB | ~10,20 s |
| **2. Bucle sin `deepcopy` + NumPy (motor `World` v1 intacto)** | 1 | **11.511 steps/s** | `2,89×` | ~40 MB | ~3,54 s |
| **3. Bucle sin `deepcopy` + Numba `@njit` MLP** | 1 | **12.200 steps/s** | `3,06×` | ~68 MB | ~3,34 s |
| **4. Multiproceso `ProcessPoolExecutor` (motor `v1` sin `deepcopy`)** | 4 | **27.312 steps/s** | `6,86×` | ~180 MB | 1,49 s |
| **5. Multiproceso `ProcessPoolExecutor` (6 núcleos físicos)** | 6 | **39.983 steps/s** | `10,04×` | ~245 MB | 1,02 s |
| **6. Multiproceso `ProcessPoolExecutor` (óptimo UI en vivo)** | **8** | **44.908 steps/s** | **`11,27×`** | **312 MB** | **0,91 s** *(~1,4–1,8 s con `obs_v2` y partidas largas)* |
| **7. Multiproceso `ProcessPoolExecutor` (modo entrenamiento rápido)** | **10** | **49.670 steps/s** | **`12,47×`** | **380 MB** | **0,82 s** *(deja 2 hilos libres para servidor/UI)* |

- **Perfilado interno del paso en 1 hilo:** `World.observe()` consume el **56,4 %** del tiempo (debido a 12 ordenaciones `sorted(..., key=lambda)` por paso), la red neuronal el **20,2 %** y `World.step()` el **23,4 %**. Sustituir `sorted()` por búsqueda lineal de mínimo en `observe()` se verificó bit a bit idéntico en 5.289 pasos y acelera la observación **2,11×**, elevando el caudal efectivo con `obs_v2` en 8 workers a **~28.000–45.000 steps/s** según la duración media de supervivencia de la población.

### 3.2 Perfiles predefinidos recomendados para la UI (`/api/presets`) y estimador de tiempo

Se recomienda reservar por defecto **8 procesos worker** (`max(2, cpu_count - 4)` en este `i7-10750H` de 12 hilos) cuando el usuario observa en directo (dejando margen holgado de CPU y GPU para que el Canvas a 60 FPS y FastAPI respondan sin tirones), y permitir subir hasta **10 workers** en modo `ENTRENAMIENTO RÁPIDO`:

| Perfil predefinido de UI | Población (`P`) | Generaciones (`G`) | Episodios/gen (`train` + `val`) | Pasos totales estimados* | Tiempo real estimado (`i7-10750H`, 8 workers) | Límites de seguridad (`wall` / `CPU` / disco) | Propósito para el usuario |
| --- | ---: | ---: | :---: | ---: | :---: | :---: | --- |
| **Experimento rápido** (`fast`) | **32 equipos** | **40 gen** | `4` train + `6` val (`134` eps/gen) | `~1,1 – 1,3 M` | **35 – 55 s** *(~0,7 min)* | `180 s` pared / `900 s` CPU / ckpt cada `10` gen (~4 MB) | Primera toma de contacto inmediata: ver en menos de un minuto cómo superan al azar. |
| **Experimento estándar** (`standard`) | **48 equipos** | **120 gen** | `4` train + `8` val (`200` eps/gen) | `~5,0 – 6,2 M` | **2,5 – 3,8 min** *(150–230 s)* | `600 s` pared / `3.600 s` CPU / ckpt cada `10` gen (~9 MB) | Perfil principal recomendado: evolución clara de combate, recolección y comparación entre generaciones. |
| **Experimento prolongado** (`extended`) | **64 equipos** | **300 gen** *(personalizable hasta 500)* | `4` train + `12` val (`268` eps/gen) | `~18 – 22 M` *(~33 M a 500 gen)* | **8,0 – 11,5 min** *(13–19 min si `G=500`)* | `1.800 s` pared (`2.700 s` a 500 gen) / `12.000 s` CPU / ckpt cada `10` gen (~22 MB) | Investigación profunda de estrategias cooperativas, nichos de diversidad y búsqueda de victorias `W10/4`. |

*\*Asumiendo duración media progresiva `L_mean ≈ 220–260` ticks/episodio conforme los equipos aprenden a sobrevivir hasta las oleadas 8–10 (en generaciones iniciales `L_mean ≈ 165` ticks, por lo que el arranque avanza aún más rápido).*

#### Fórmula de estimación dinámica para `POST /api/estimate` y barra `ETA`
1. **Antes de iniciar (en pantalla *Nuevo experimento*):**
   $$\text{steps\_est} = G \cdot (P \cdot K_{\text{train}} + K_{\text{val}}) \cdot L_{\text{esperado}}(\text{oleadas}, \text{dificultad}), \qquad T_{\text{est}} = t_{\text{pool\_init}} + \frac{\text{steps\_est}}{R_{\text{medido}}(W)}$$
   donde $t_{\text{pool\_init}} \approx 1{,}8\text{ s}$ en Windows, $L_{\text{esperado}} \approx 23 \cdot W_{\text{target}}$ pasos (`230` para 10 oleadas, rango `[175, 285]`) y $R_{\text{medido}}(8\text{ workers}) \approx 30.000\text{ steps/s}$ conservador (escalable linealmente por un micro-benchmark de calibración de `0,25 s` al arrancar el servidor).
2. **En directo durante el entrenamiento:** Media móvil exponencial ($\alpha = 0{,}25$) del tiempo real por generación completada para ajustarse automáticamente si los equipos sobreviven más oleadas en generaciones avanzadas.

---

## 4. Contrato de interfaz e integración requerido con Atlas (y alineación con Prism y Sentinel)

```mermaid
flowchart LR
  UI["Frontend Prism<br/>(Nuevo Exp / Directo / Lab)"] <-->|"REST /api/* + WS /ws/experiments/{id}"| MGR["Atlas · ExperimentManager<br/>(FastAPI + Hilo Coordinador)"]
  MGR -->|"step_generation() / control"| TRN["Darwin · PopulationTrainer<br/>(learning/trainer_v2.py)"]
  TRN -->|"Pool 8 workers (sin deepcopy)"| WFAST["Atlas · World v2 (ruta rápida)<br/>observe_v2() + step() + stats"]
  MGR -->|"1 episodio con frames (live / replay)"| WSTREAM["StreamRunner (hilo ligero)<br/>sim_frame + neural activations"]
  TRN -->|"escritura atómica .tmp -> replace"| DISK["runs/exp-<id>/<br/>checkpoints/ + champions/ + metrics.jsonl"]
```

### 4.1 Cambios solicitados a Atlas en `world/` (preservando `WORLD_REVISION = "v1"` intacto)

1. **Compatibilidad dual `v1` / `v2`:** Mantener `World(seed, cooperation=True, scenario_id="base")` con comportamiento y `OBS_NAMES` (`36`) 100 % idénticos cuando `revision="v1"` (por defecto para `test_world.py`, `piloto-001` y scripts de auditoría v1). Añadir soporte `revision="v2"` (o clase/configuración `WorldConfig(revision="v2", waves_target=10, scenario_id="base", difficulty="normal", cooperation=True)`):
   - **Protagonistas nombrados con simetría exacta:** `AGENT_NAMES = ("Alpha", "Beta", "Gamma", "Delta")` para `id = 0..3`, con atributos iniciales idénticos.
   - **Observación rápida `observe_v2()` (`53` características `OBS_NAMES_V2`):** Implementada con bucle lineal de mínimo (sin `sorted(lambda)`), incluyendo los sensores de arena completa, 2.º enemigo, densidad `r ≤ 3`, alcanzabilidad física `d ≤ 1` (`can_gather`, `can_melee`, `can_give`, `can_eat`, `can_rest`) y propiocepción del paso previo (`last_action_failed`, `last_move_dx`, `last_move_dy`).
   - **Contadores acumulados por protagonista en vivo (sin `deepcopy`):** Diccionario o `slots` ligeros en cada agente con `gathered`, `eaten`, `kills`, `damage_dealt`, `damage_taken`, `shared_given`, `shared_received`, `shared_given_to` (`[0,0,0,0]` para la matriz `4×4`), `invalid_actions`, `death_cause` (`None | "enemy" | "hunger"`) y `death_tick`. Esto permite que tanto el evaluador rápido de Darwin como el Inspector de Prism lean todas las estadísticas directamente al final del episodio o en cada tick sin reconstruir historiales pesados.
   - **Ruta sin `snapshot()` en entrenamiento:** Confirmar que `learning` puede leer `world.metrics()` y los contadores por agente al terminar el episodio sin llamar nunca a `deepcopy` durante el entrenamiento masivo.
   - **Separación opcional de subflujos RNG en `v2`:** Aislar `rng_layout` (posiciones iniciales y bayas) de `rng_spawns` (aparición de lobos por oleada) en `v2` para que una misma semilla en `base` y `rush` comparta exactamente el mismo mapa inicial, facilitando comparaciones causales limpias (tal como recomendó también Sentinel).

### 4.2 API de entrenamiento controlable y callbacks que Darwin expondrá a Atlas (`learning/`)

Darwin mantendrá intactas todas las funciones públicas de `v1` (`TeamPolicy`, `load_team`, `evaluate_team`, `train`) y añadirá un controlador orientado a eventos y por generación (`PopulationTrainer`) para que el backend FastAPI de Atlas gestione el ciclo de vida sin acoplarse a los detalles evolutivos:

```python
# Propuesta de contrato Python learning <-> server (Atlas)
class PopulationTrainer:
    @classmethod
    def create(cls, exp_dir: Path, config: ExperimentTrainConfig) -> "PopulationTrainer": ...

    @classmethod
    def resume(cls, exp_dir: Path) -> "PopulationTrainer":
        """Carga checkpoints/latest.json + population.npz + rng_state.json + state.json,
        verifica SHA-256 y compatibilidad de world_revision/obs_names, y reanuda exactamente
        en next_generation sin pérdida de determinismo."""

    def run_next_generation(
        self,
        *,
        on_candidate_done: Callable[[ProgressTick], None] | None = None,
        should_pause_or_stop: Callable[[], str | None] | None = None,
    ) -> GenerationReport:
        """Evalúa la población en el ProcessPoolExecutor reutilizable, valida al campeón,
        calcula las 12 métricas científicas, guarda campeón + metrics.jsonl + checkpoint
        atómico si toca, y avanza la población."""

    def sample_live_policy(self) -> tuple[str, TeamPolicyV2, ScenarioCase]:
        """Devuelve una copia inmutable en memoria de un candidato de la generación actual
        (o del último campeón según el modo) y su semilla para que el hilo de streaming de
        Atlas emita frames 'live' a 5–30 FPS sin bloquear el pool multiproceso."""

    def export_network_inspector(self, generation: int, agent_id: int) -> dict:
        """Devuelve pesos reales (W1, b1, W2, b2, W3, b3[, Wr]), estadísticas por capa y
        diferencia ΔL2 respecto a G0 (o generación de referencia) para /network/{gen}/{agentId}."""

    def close(self) -> None:
        """Cierra limpiamente el pool de procesos workers."""
```

### 4.3 Arquitectura sin bloqueo para los 4 modos de visualización (`EN DIRECTO`, `MEJOR EQUIPO`, `RÁPIDO`, `AUTOMÁTICO`)

Para cumplir simultáneamente el requisito de *"no limitar la velocidad de entrenamiento por el renderizado"* (§4.3) y *"nunca presentar una repetición como directo"*:
1. **Desacoplamiento total entre el Pool de Entrenamiento y el Streamer Visual:**
   - El `ProcessPoolExecutor` (`8` workers) evalúa lotes de generaciones a máxima velocidad en segundo plano (~1 s por generación) y emite callbacks ligeros de progreso (`evaluationsDone / evaluationsTotal`, `etaSeconds`) y `GenerationReport` al cerrar cada generación.
   - En paralelo, cuando el cliente está en modo **`EN DIRECTO` (`source: "live"`)**, el hilo ligero de streaming de Atlas toma el equipo actual en evaluación (`sample_live_policy()`) y avanza una instancia local de `World v2` paso a paso al ritmo visual solicitado por el usuario (`0,5× .. 8×`), adjuntando `decision = policy.decide(obs)` (`input`, `h1`, `h2`, `logits` y `probabilities` reales si $\tau > 0$). Si el usuario **pausa solo el visor**, este hilo visual se detiene en su tick actual mientras `PopulationTrainer` sigue avanzando generaciones en segundo plano. Si el usuario **pausa el entrenamiento**, `PopulationTrainer` guarda checkpoint atómico al terminar el lote en curso y se detiene.
   - En **`MEJOR EQUIPO`** y **`MODO AUTOMÁTICO`**, el streamer reproduce al campeón de la última generación cerrada o un hito registrado en `events_highlights.jsonl` (nuevo récord de oleadas, primera entrega contextual efectiva, primera victoria `W10/4`), marcando siempre `source: "replay"` y `replayKind`.
   - En **`ENTRENAMIENTO RÁPIDO`**, el streamer visual se suspende (`0` frames serializados), liberando hasta `10` workers para el pool evolutivo y enviando únicamente `training_status` y `generation_complete`.
2. **Comparación sincronizada (`POST /api/compare/sync`):**
   - Darwin expondrá `learning.rollout_comparison(left_policy_or_random, right_policy_or_random, case: ScenarioCase)` que ejecuta ambos equipos bajo exactamente la misma semilla y configuración inicial, devolviendo ambas trazas alineadas tick a tick, sus `actions_sha256` verificables y el diferencial de métricas (`oleadas`, `supervivientes`, `bayas`, `entregas`, `lobos eliminados`).

---

## 5. Resumen de decisiones propuestas para consolidar en Fase 2

1. **Mantener `World v1` y `runs/piloto-001/` 100 % intactos** y añadir `World v2` con `obs_v2` (`53` entradas sin ceguera artificial en `15×11`, alcance `d ≤ 1`, 2.º enemigo y propiocepción), contadores nativos por protagonista (`Alpha..Delta`) y observación rápida sin `sorted(lambda)`.
2. **Adoptar `PopulationTrainer` v2** con cruce modular por protagonista, mutación multiescala calibrada, inmigrantes de diversidad, `fitness_v2` libre de *reward hacking* (0 puntos directos por `give_food`) y muestreo Boltzmann determinista por semilla (`τ = 0,30`, más opción recurrente `elman_v2` y `argmax` en panel avanzado).
3. **Configurar el motor multiproceso en NumPy/Numba con 8 workers por defecto** (`~30.000–45.000 steps/s`, `312 MB` RAM), descartando PyTorch en el bucle por tick (`4,1×` más lento), y publicar en `/api/presets` los tres perfiles medidos: **Rápido (`32×40`, ~45 s)**, **Estándar (`48×120`, ~3 min)** y **Prolongado (`64×300`, ~9,5 min; ampliable a `500` gen)**.
4. **Adoptar el esquema unificado de checkpoints atómicos (`population.npz` + `rng_state.json` + `state.json`) y `metrics.jsonl`** alineado con los requisitos de auditoría de Sentinel y los endpoints `/api/*` + WebSocket de Atlas y Prism.
