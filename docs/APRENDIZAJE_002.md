# Unscripted — Sistema de Aprendizaje y Neuroevolución v2 (Iteración 002)

**Responsable:** Darwin (inteligencia artificial, redes neuronales y algoritmos evolutivos)  
**Fecha:** 2026-12-26  
**Estado:** Implementado y verificado en Fase 3 (`learning/v2_*.py`, `learning/test_learning_v2.py`)  
**Referencias:** `docs/ARQUITECTURA_002.md`, `docs/PROTOCOLO_002.md`, `docs/AUDITORIA_DARWIN_002.md`, `world/v2.py`

---

## 1. Principios de integridad científica y conservación del Piloto 001

El sistema de aprendizaje v2 se ha diseñado bajo cuatro reglas innegociables:

1. **Inmutabilidad total de v1 y del Piloto 001:** Ningún archivo de `learning/{__init__,__main__,artifacts,evaluation,policy,training,test_learning}.py` ni de `runs/piloto-001/` (`freeze.json` SHA-256 `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`) se modifica. Toda la implementación vive en módulos coexistentes `learning/v2_*.py`.
2. **Cero comportamiento guionizado y simetría total:** No existe ninguna heurística, regla `if/else` de combate o alimentación, rol preasignado ni peso compartido. `Alpha`, `Beta`, `Gamma` y `Delta` poseen arquitecturas idénticas, inicializaciones independientes extraídas de la misma distribución y acceso exclusivo a sus propios sensores locales.
3. **Separación estricta entre aprendizaje, validación y reserva:** Las semillas de entrenamiento y validación interna se derivan algorítmicamente de la semilla evolutiva del experimento (`evolutionSeed`) sin leer ni importar jamás `validation/holdout_002*`.
4. **Cero *reward hacking* en cooperación:** La función de aptitud `fitness_v2` otorga **0,0 puntos directos** por intentar o completar `give_food`. Cualquier transferencia que persista durante la evolución solo puede prosperar si mejora indirectamente la supervivencia y cohesión del grupo.

---

## 2. Mejoras estructurales respecto al Piloto 001

| Limitación diagnosticada en v1 (`AUDITORIA_DARWIN_002.md`) | Solución implementada en v2 (`learning/v2_*.py`) |
| --- | --- |
| Miopía sensorial (`r <= 4`, sin memoria de fallo reciente) | Vector `OBS_NAMES_V2` de **53 canales** acotados en `[-1, 1]` con dirección al alimento más cercano, 2 amenazas próximas, densidad local `r <= 3`, estado de los 3 aliados y propiocepción inmediata (`can_eat`, `can_rest`, `last_action_failed`, `last_move_dx/dy`). |
| Bloqueo determinista por `argmax` rígido (79,4 % acciones sin efecto) | Selección por defecto **`boltzmann_seeded`** (`tau = 0.30`, sin máscara) 100 % determinista por `(world_seed, tick)`, distinguiendo explícitamente `logits` brutos y `probabilities` reales (`softmax(logits / tau)`). |
| Mutación global sin recombinación entre supervivientes | **Cruce modular por protagonista** (`55 %`), cruce lineal **BLX** (`20 %`), mutación multiescala (focalizada en 1–2 protagonistas + ajuste fino de equipo) e inmigrantes adaptativos de diversidad. |
| Señal auxiliar gruesa con escasa resolución temprana | **`fitness_v2` ecológico continuo** con prioridad lexicográfica `(wins, fitness_mean)` y selección histórica exclusiva sobre validación independiente. |
| Ejecución secuencial por lotes sin pausa ni reanudación | **`PopulationTrainer`** multiproceso en Windows (`spawn`, BLAS a 1 hilo), pausa cooperativa inmediata, topes de pared/CPU y guardado atómico reanudable bit a bit. |

---

## 3. Contrato sensorial (`OBS_NAMES_V2`) y espacio de acciones

Cada protagonista recibe en cada tick su propia fila `float32[53]` generada por `WorldV2.observe()` (filas a cero para agentes fallecidos, cuyas acciones ignora el motor):

| Índices | Campos (`OBS_NAMES_V2`) | Descripción y normalización |
| --- | --- | --- |
| `0..3` | `hp, energy, hunger, food` | Vitales propios en `[0, 1]` (`hp/100`, `energy/100`, `hunger/100`, `food/4`). |
| `4..10` | `attack_phase, wave, phase_remaining, blocked_n, blocked_e, blocked_s, blocked_w` | Fase actual (`0/1`), progreso de oleada (`wave / waves_target`), tiempo restante de fase y bordes del mapa `15×11`. |
| `11..15` | `food_present, food_dx, food_dy, food_can_gather, food_dist` | Arbusto más cercano en el claro (`dx/14`, `dy/10`, recolectable a `d <= 1` con `food < 4`, distancia Manhattan `/24`). |
| `16..21` | `enemy0_present, enemy0_dx, enemy0_dy, enemy0_hp, enemy0_can_melee, enemy0_dist` | Lobo más cercano (`hp/30` truncado a `1.0`, atacable a `d <= 1` con `energy >= 3`). |
| `22..26` | `enemy1_present, enemy1_dx, enemy1_dy, enemy1_hp, enemies_nearby_r3` | Segundo lobo más cercano y densidad de amenazas en radio Manhattan `<= 3` (`/4`). |
| `27..47` | `ally{0..2}_{present, dx, dy, hp, hunger, food, can_give}` | Hasta 3 aliados vivos ordenados por `(dist, y, x, id)`, incluyendo `can_give` (`cooperation and d <= 1 and food > 0 and ally_food < 4`). |
| `48..52` | `can_eat, can_rest, last_action_failed, last_move_dx, last_move_dy` | Propiocepción inmediata del último paso resuelto por el motor. |

El espacio de salida consta de los `10` verbos discretos de `ACTION_NAMES`:
`0: wait`, `1: move_n`, `2: move_e`, `3: move_s`, `4: move_w`, `5: gather_food`, `6: eat`, `7: rest`, `8: melee`, `9: give_food`.

---

## 4. Arquitecturas neuronales e inferencia (`learning/v2_policy.py`)

### 4.1 Arquitecturas soportadas en `TeamPolicyV2`

Cada equipo almacena tensores `float32` con eje líder de protagonista `4` (`Alpha=0, Beta=1, Gamma=2, Delta=3`), sin ningún parámetro compartido entre filas:

1. **`mlp_v2` (por defecto · `[53 → 32 → 16 → 10]`):**
   - `h1 = tanh(obs @ W1 + b1)` con `W1: [4, 53, 32]`, `b1: [4, 32]`
   - `h2 = tanh(h1 @ W2 + b2)` con `W2: [4, 32, 16]`, `b2: [4, 16]`
   - `logits = h2 @ W3 + b3` con `W3: [4, 16, 10]`, `b3: [4, 10]`
   - **Parámetros:** `2.426` por protagonista (`9.704` por equipo).

2. **`elman_v2` (recurrente ligera con memoria de corto plazo):**
   - `h1_t = tanh(obs_t @ W1 + h2_{t-1} @ Wr + b1)` añadiendo `Wr: [4, 16, 32]` (inicializado con escala Glorot `0.5` para estabilidad espectral).
   - `reset_state()` pone a cero `h2_{t-1}` al inicio de cada episodio, impidiendo cualquier fuga de estado entre semillas o partidas.
   - **Parámetros:** `2.938` por protagonista (`11.752` por equipo).

### 4.2 Reglas de decisión y determinismo bit a bit

- **`boltzmann_seeded` (por defecto, `temperature = 0.30`, `action_masking = False`):**
  Calcula probabilidades reales `p = softmax(logits / tau)` en `float64` para estabilidad numérica y muestrea la acción de cada protagonista mediante `Generator(PCG64(SeedSequence(world_seed, spawn_key=(207, tick))))`. De este modo:
  - El mismo modelo sobre la misma `(world_seed, tick)` elige **exactamente la misma secuencia de acciones** en entrenamiento, validación, visualización y auditoría independiente (`actionsSha256` idéntico).
  - `decide()` expone tanto `logits` (puntuaciones sin normalizar) como `probabilities` (`float32[4, 10]`), permitiendo al visualizador mostrar ambos sin confundirlos.
- **`argmax_first` (opcional determinista rígido):**
  Selecciona `argmax(logits)` (menor índice ante empate exacto) y devuelve `probabilities = None`.
- **`action_masking` (opcional avanzado, `False` por defecto):**
  Si el usuario lo activa explícitamente, `valid_mask_from_obs_v2(obs)` filtra acciones físicamente imposibles usando únicamente canales locales de `obs` (`0: wait` siempre válido). Queda registrado en `config.json` y en `manifest.json` del modelo, activando automáticamente la comparación adicional frente a `random_masked`.

### 4.3 Persistencia verificada de modelos

`save_team_v2(directory, team, metadata)` serializa `params.npz` en memoria, calcula su huella `params_sha256` y escribe atómicamente `params.npz` y `manifest.json`. `load_team_v2(directory)` carga con `allow_pickle=False`, verifica `format_version == 2`, `world_revision == "v2"`, nombres de canales/acciones y el hash SHA-256 antes de construir `TeamPolicyV2`.

---

## 5. Función de aptitud `fitness_v2` y criterio de selección

Sea $H = \text{max\_steps}$ y $W_{\text{target}} = \text{waves\_target}$. Al finalizar cada episodio, `compute_fitness_v2(metrics)` evalúa:

- $\text{progress} = (\text{waves\_cleared} + \text{wave\_fraction}) / W_{\text{target}}$
- $\text{individual\_survival} = \sum_{a=0}^{3} \text{alive\_ticks}_a / (4 H)$
- $\text{squad\_cohesion} = \text{all\_alive\_steps} / H$
- $\text{end\_survivors} = \text{alive\_end} / 4$
- $\text{final\_hp} = \sum_{a=0}^{3} \text{hp\_norm}_a / 4$
- $\text{metabolic\_vitality} = \frac{1}{2}\left(\min(1, \text{gathered}/16) + \min(1, \text{eaten}/16)\right)$
- $\text{active\_defense} = \min(1, \text{enemy\_damage}/180)$
- $\text{invalid\_rate} = \text{total\_invalid\_actions} / \max(1, \text{total\_live\_ticks})$

En el perfil principal **`ecological_v2`**:

$$\text{fitness\_v2} = 0.40\,\text{progress} + 0.22\,\text{individual\_survival} + 0.15\,\text{squad\_cohesion} + 0.10\,\text{end\_survivors} + 0.05\,\text{final\_hp} + 0.05\,\text{metabolic\_vitality} + 0.05\,\text{active\_defense} - 0.04\,\text{invalid\_rate}$$

*(También está disponible `strict_waves_v2`: $0.55\,\text{progress} + 0.20\,\text{individual\_survival} + 0.15\,\text{squad\_cohesion} + 0.10\,\text{end\_survivors}$.)*

### Jerarquía de selección
1. **Dentro de cada generación (sobre `K_train` episodios de entrenamiento):** orden lexicográfico por `(train_wins, train_fitness_mean, train_waves_mean, train_survivors_mean, -candidate_idx)`.
2. **Selección del campeón histórico del experimento (exclusivamente sobre `K_val` episodios fijos de validación, disjuntos de entrenamiento):** orden lexicográfico estricto por `(val_wins, val_waves_mean, val_alive_end_mean, val_fitness_mean, -generation)`.

---

## 6. Operadores evolutivos v2 y diversidad (`learning/v2_trainer.py`)

Para construir la generación $g + 1$ de tamaño $P$ usando un único generador evolutivo reproducible `PCG64`:

```mermaid
flowchart LR
    P["Población evaluada Gen g (P equipos)"] --> R["Orden lexicográfico (wins, fitness_v2)"]
    R --> E["Elitismo único protegido (3..4 equipos intactos)"]
    R --> T["Torneo k=3"]
    T --> C1["55% Cruce modular por protagonista"]
    T --> C2["20% Cruce lineal BLX (alpha 0.2..0.8)"]
    T --> C3["25% Clon directo"]
    C1 & C2 & C3 --> M["Mutación multiescala: 65% focalizada (1-2 ag.) / 35% suave de equipo"]
    I["Inmigrantes Glorot (2, o 4 si ratioG0 < 0.35)"] --> N["Nueva población Gen g+1 (P equipos)"]
    E --> N
    M --> N
```

- **Elitismo único protegido:** los mejores `elites` genomas distintos (verificados por hash SHA-256 de su vector plano `float32`) pasan sin mutación.
- **Cruce modular por protagonista (`crossover_modular_v2`):** cada posición `0..3` hereda la red completa intacta del padre A o del padre B, forzando recombinación efectiva (al menos 1 protagonista de cada padre).
- **Cruce lineal BLX (`crossover_blx_v2`):** interpolación convexa uniforme $\alpha \sim U(0.2, 0.8)$ entre tensores de dos padres ganadores de torneo.
- **Mutación multiescala (`mutate_parameters_v2`):** el `65 %` de los descendientes muta únicamente 1 o 2 protagonistas al azar (`prob = 0.08`, `sigma = 0.08`) para permitir mejoras individuales sin desestabilizar al resto del escuadrón; el `35 %` restante recibe ajuste fino colectivo en los 4 protagonistas (`prob = 0.03`, `sigma = 0.045`), acotado siempre a `[-5, 5]`.
- **Métricas de diversidad registradas en cada generación:**
  - `genotypicL2`: distancia euclídea media exacta entre los $\binom{P}{2}$ pares de vectores de parámetros de la población.
  - `ratioG0`: cociente `genotypicL2 / g0_genotypicL2` (`1.0` en `Gen 0`; si cae por debajo de `0.35`, eleva automáticamente los inmigrantes de diversidad hasta `4`).
  - `uniqueGenomesPct`: porcentaje de genomas únicos en la población.
  - `phenotypicEntropyBits`: entropía de Shannon en bits ($-\sum p_a \log_2 p_a$) sobre la distribución empírica de acciones intentadas.

---

## 7. Paralelización en Windows, persistencia atómica y reanudación

- **Ejecución paralela segura:** `PopulationTrainer` emplea `multiprocessing.get_context("spawn")` y fuerza `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `MKL_NUM_THREADS=1` y `NUMEXPR_NUM_THREADS=1` tanto en el proceso principal como en `_worker_init()` de cada trabajador. Los trabajadores ejecutan la ruta rápida `WorldV2.step(..., record_events=False)`. Como la evaluación de cada candidato es puramente funcional respecto a sus pesos y semillas, el resultado es **idéntico bit a bit** con `1`, `2`, `6` u `8` procesos.
- **Pausa cooperativa y límites duros:** `run_next_generation` comprueba `should_pause_or_stop` tras cada candidato evaluado. Si recibe pausa o parada a mitad de generación, cierra inmediatamente el pool activo sin alterar la población ni el estado RNG de la generación en curso, permitiendo guardar un checkpoint limpio y reanudar sin pérdida ni duplicación. Respeta igualmente `maxWallSeconds` y `maxCpuSeconds`.
- **Estructura atómica en `runs/exp-<id>/`:**
  - `manifest.json` y `config.json` (incluyendo `evolutionSeed`, `validationSeeds`, `fitnessFormula` y `sourceSha256`).
  - `metrics.jsonl`: 1 línea JSON por generación completada con las 15 claves canónicas (`gen`, `train`, `eval`, `randomBaseline`, `diversity`, `actionFreq`, `deathCauses`, `sharedFood`, `interactionMatrix4x4`, `cpuSeconds`, `wallSeconds`, `stepsCumulative`, `stepsPerSecond`, `championModelPath`, `championSha256`).
  - `events_highlights.jsonl`: hitos reales verificados (`record`, `first_coop`, `first_victory`, `stopped`).
  - `champions/gen-XXXX/{manifest.json, params.npz}` y `checkpoints/gen-XXXX/{population.npz, rng_state.json, state.json}` + `checkpoints/latest.json` con verificación SHA-256.

---

## 8. Comparación sincronizada y campaña confirmatoria

- ** Perfiles interactivos (`learning/v2_presets.py`):** `fast` (`32×40`), `standard` (`48×120`), `extended` (`64×300`) y `custom`, con descripciones para público no técnico y estimador dinámico calibrado en CPU (`estimate_duration`).
- **Comparador sincronizado (`learning/v2_compare.py`):**
  - `rollout_episode` ejecuta `TeamPolicyV2`, `"random"` o `"random_masked"` en `WorldV2` devolviendo traza `schemaVersion: 2` completa (incluyendo telemetría individual `stats`, activaciones `h1, h2`, `logits`, `probabilities` y huella `actionsSha256` empaquetada en `<4i` little-endian).
  - `rollout_comparison` contrasta dos políticas o ablaciones (`cooperation=False`) sobre exactamente la misma semilla, disposición inicial, escenario y dificultad.
- **Ejecutor de campaña confirmatoria (`learning/v2_campaign.py`):**
  Preparado para lanzar en la Fase 4 las **5 réplicas independientes emparejadas** (`r1..r5`, `runs/exp-confirm-r{1..5}-{coop|nocoop}/`, `48 equipos × 100 generaciones`, `train=4`, `val=12`). Cada par `(coop, nocoop)` comparte idéntica semilla evolutiva, partiendo exactamente de la misma población inicial `G0` y la misma agenda de semillas de entrenamiento y validación, y genera automáticamente `validation_candidates_002.json` para la auditoría ciega de Sentinel en Fase 5:

```powershell
python -m learning.v2_campaign --candidates-out runs/validation_candidates_002.json
```
