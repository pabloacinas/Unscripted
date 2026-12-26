# Unscripted — Arquitectura y Contratos Definitivos (Iteración 002)

**Responsable:** Atlas  
**Fecha:** 2026-12-26  
**Estado:** Congelado para Fase 3 (Implementación paralela)  
**Consolidado a partir de:** `AUDITORIA_ATLAS_002.md`, `AUDITORIA_DARWIN_002.md`, `AUDITORIA_PRISM_002.md`, `AUDITORIA_SENTINEL_002.md` y `ESPECIFICACION_ITERACION_002.md`.

---

## 1. Regla de oro de conservación del Piloto 001

La auditoría de `validation/audit_pilot.py` verifica las huellas SHA-256 de los 79 artefactos de `runs/piloto-001/` **y además** las huellas exactas de los ficheros fuente v1 (`world/__init__.py` y `learning/{__init__,__main__,artifacts,evaluation,policy,training}.py`) y los archivos de compromiso de `validation/`.

En consecuencia, **ninguno de los siguientes archivos puede modificarse en la Iteración 002**:
- `runs/piloto-001/**` (inmutable, `freeze.json` SHA-256 `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`).
- `world/__init__.py` y `test_world.py`.
- `learning/{__init__,__main__,artifacts,evaluation,policy,training}.py` y `learning/test_learning.py`.
- `validation/{pilot.json,PILOTO.md,pilot_analysis.py,pilot.commitment.json,audit_pilot.py,evaluate_pilot.py,freeze_pilot.py,test_pilot.py}`.

Toda la funcionalidad nueva de la Iteración 002 vive en módulos nuevos coexistentes (`world/v2.py`, `learning/v2_*.py`, `server/*.py`, `validation/*_002*.py`) y en el nuevo frontend de `visual/`.

---

## 2. Propiedad exclusiva de componentes (Fase 3 en paralelo)

| Agente | Archivos y carpetas en propiedad | No puede modificar |
| --- | --- | --- |
| **Atlas** | `world/v2.py`, `test_world_v2.py`, `server/*`, `serve.py`, `Abrir.cmd`, `README.md`, `docs/ARQUITECTURA_002.md`, `docs/PLAN_002.md`, `docs/REGISTRO.md`, `docs/MANUAL_USUARIO.md` | Archivos v1 congelados, `learning/*`, `visual/*`, `validation/*`, `runs/piloto-001/*` |
| **Darwin** | `learning/v2_*.py`, `learning/test_learning_v2.py`, `docs/APRENDIZAJE_002.md` | Archivos v1 congelados, `world/*`, `server/*`, `visual/*`, `validation/*`, `runs/piloto-001/*` |
| **Prism** | `visual/**` (incl. `visual/tools/build_assets.py`, `visual/assets/*`, `visual/js/*`, `visual/styles/*`, `visual/tests/*`, `visual/README.md`) | `world/*`, `learning/*`, `server/*`, `validation/*`, `runs/piloto-001/*` |
| **Sentinel** | `validation/*_002*`, `validation/holdout_002*`, `docs/PROTOCOLO_002.md`, `validation/INFORME_CIENTIFICO_002.md`, `validation/INFORME_VALIDACION_002.md` | `world/*`, `learning/*`, `server/*`, `visual/*`, `runs/piloto-001/*` |

---

## 3. Decisiones técnicas congeladas (cierre de las 5 decisiones abiertas)

### 3.1 Motor de simulación `WorldV2` (`world/v2.py`)
- **Revisión:** `WORLD_REVISION_V2 = "v2"`. Totalmente independiente de `generation`, `experiment_id` o `candidate_id`.
- **Protagonistas simétricos:** `AGENT_NAMES = ("Alpha", "Beta", "Gamma", "Delta")` (`id = 0..3`), idénticos atributos iniciales (`hp=100, energy=100, hunger=0, food=1`), sin roles fijos.
- **Parámetros configurables:**
  - `seed: int` (`uint32`)
  - `cooperation: bool = True`
  - `scenario_id: "base" | "sparse" | "rush"` (default `"base"`)
  - `difficulty: "easy" | "normal" | "hard"` (default `"normal"`, idéntica en balance a v1)
  - `waves_target: int = 10` (`1..30`, horizonte `max_steps = waves_target * 30` salvo override explícito)
- **Subflujos RNG separados:**
  - `rng_layout = Random((seed & 0xFFFFFFFF) ^ 0xA5A55A5A)` para posiciones iniciales y recursos (`sample(165, 28)[:n]`), garantizando idéntica disposición inicial entre `base` y `rush` bajo la misma semilla.
  - `rng_spawns = Random((seed & 0xFFFFFFFF) ^ 0x5A5AA5A5)` para aparición de lobos por oleada.
- **Escala de dificultad (explícita y constante en todas las generaciones):**
  - `normal`: `hp = 10 + 2*w`, `dmg = 2 + w`, `spawns = 1 + (w-1)//3 + rush`, `recursos = 24` (`12` en `sparse`).
  - `easy`: `hp = max(6, 8 + (3*w)//2)`, `dmg = max(1, 1 + (3*w)//4)`, `spawns = max(1, 1 + (w-1)//4 + rush)`, `recursos = 28` (`16` en `sparse`).
  - `hard`: `hp = 12 + 3*w`, `dmg = 3 + (5*w)//4`, `spawns = 1 + (w-1)//2 + rush`, `recursos = 20` (`10` en `sparse`).
- **Observaciones `OBS_NAMES_V2` (`53` entradas `float32` en `[-1, 1]`, búsqueda lineal sin `sorted(lambda)`):**
  - `0..3`: `hp, energy, hunger, food`
  - `4..10`: `attack_phase, wave, phase_remaining, blocked_n, blocked_e, blocked_s, blocked_w`
  - `11..15`: `food_present, food_dx, food_dy, food_can_gather, food_dist`
  - `16..21`: `enemy0_present, enemy0_dx, enemy0_dy, enemy0_hp, enemy0_can_melee, enemy0_dist`
  - `22..26`: `enemy1_present, enemy1_dx, enemy1_dy, enemy1_hp, enemies_nearby_r3`
  - `27..47`: `ally{0..2}_{present, dx, dy, hp, hunger, food, can_give}`
  - `48..52`: `can_eat, can_rest, last_action_failed, last_move_dx, last_move_dy`
- **Ruta rápida de entrenamiento vs trazas completas:**
  - `step(actions, record_events=False)` omite construir diccionarios de eventos manteniendo física y contadores exactos bit a bit.
  - `metrics()` devuelve sin `deepcopy` todas las estadísticas del episodio, muertes por causa (`enemy`/`hunger`), conteos de acciones `attempted`/`applied`, `transfer_attempts`, `transfer_units`, `needful_transfers` (`recipient.hunger >= 50 or recipient.food == 0`) y `interaction_matrix_4x4`.
  - `snapshot()` devuelve copia JSON-safe para streaming/reproducción con `name`, `stats`, `enemies[].maxHp`, `resources[].maxQuantity` y `events[]`.

### 3.2 Sistema de aprendizaje `learning/v2_*.py` (Darwin)
- **Arquitecturas:**
  - `mlp_v2` (por defecto): `[53 → 32 → 16 → 10]`, activación `tanh` en capas ocultas, salida `logits` (4 redes independientes sin pesos compartidos).
  - `elman_v2` (avanzado): añade memoria recurrente `h1_t = tanh(obs_t @ W1 + h2_{t-1} @ Wr + b1)` (`Wr` `[4, 16, 32]`).
- **Regla de selección e inferencia:**
  - Por defecto: `boltzmann_seeded` con `tau = 0.30` y `action_masking = False`. El muestreo usa `PCG64(SeedSequence(world_seed, spawn_key=(RNG_INFERENCE, tick)))`, 100 % reproducible bit a bit. Expone tanto `logits` (puntuaciones sin normalizar) como `probabilities` (`softmax(logits / tau)`).
  - Opcional avanzado: `argmax_first` (`tau = 0`, `probabilities = null`) y `action_masking = True` (si se activa, queda registrado en `config.json` y se compara también contra `Azar enmascarado`).
- **Función de aptitud `fitness_v2` (recompensa directa por `give_food` = 0):**
  - Prioridad lexicográfica: `(wins, fitness_v2_mean)`.
  - `fitness_v2 = 0.40 * progress + 0.22 * individual_survival + 0.15 * squad_cohesion + 0.10 * end_survivors + 0.05 * final_hp + 0.05 * metabolic_vitality + 0.05 * active_defense - 0.04 * invalid_rate`.
  - Selección del campeón histórico en validación: `(val_wins, val_waves_mean, val_alive_end_mean, val_fitness_mean, -generation)`.
- **Operadores evolutivos v2:** elitismo protegido (`3–4`), cruce modular por protagonista (`55 %`), cruce lineal BLX (`20 %`), mutación multiescala (focalizada en 1–2 agentes + suave de equipo) e inmigrantes de diversidad (`1–2`, subiendo a `4` si `diversity_ratio_g0 < 0.35`).
- **Perfiles predefinidos (`/api/presets`):**
  - `fast` (*Experimento rápido*): `pop=32`, `gen=40`, `train=4`, `val=6`, est. `35–55 s`, límites `180 s wall / 900 s CPU`.
  - `standard` (*Experimento estándar*): `pop=48`, `gen=120`, `train=4`, `val=8`, est. `150–230 s`, límites `600 s wall / 3600 s CPU`.
  - `extended` (*Experimento prolongado*): `pop=64`, `gen=300` (personalizable hasta `500`), `train=4`, `val=12`, est. `480–690 s`, límites `1800 s wall / 12000 s CPU`.
- **Campaña confirmatoria (Fase 4–5):** 5 réplicas independientes emparejadas (`cooperation=True` vs `cooperation=False` desde idéntica G0), `pop=48`, `gen=100`, `train=4`, `val=12`, evaluadas por Sentinel sobre 40 casos vírgenes reservados (`16 base`, `8 sparse`, `8 rush`, `8 hard`) comprometidos antes de entrenar en `validation/holdout_002.commitment.json`.

---

## 4. Contrato Python `learning/v2_trainer.py` ↔ `server/`

Darwin implementa y exporta en `learning/v2_trainer.py`, `learning/v2_policy.py`, `learning/v2_presets.py` y `learning/v2_compare.py`:

```python
# learning/v2_presets.py
def get_presets() -> dict: ...
# Devuelve {"presets": [...], "scenarios": [...], "difficulties": [...], "advancedSchema": [...]}
def estimate_duration(config: dict, measured_steps_per_sec: float | None = None) -> dict: ...
# Devuelve {"estimatedSeconds": float, "rangeSeconds": [low, high], "confident": bool, "note": str}

# learning/v2_policy.py
class TeamPolicyV2:
    # architecture: "mlp_v2" | "elman_v2"
    # selection_rule: "boltzmann_seeded" | "argmax_first"
    # temperature: float (default 0.30)
    # action_masking: bool (default False)
    def reset_state(self) -> None: ...
    def act(self, obs: np.ndarray, *, world_seed: int, tick: int) -> np.ndarray: ...
    def decide(self, obs: np.ndarray, *, world_seed: int, tick: int) -> DecisionV2: ...
    # DecisionV2: actions (int32[4]), h1 (f32[4,32]), h2 (f32[4,16]), logits (f32[4,10]), probabilities (f32[4,10] | None)
    def parameter_dict(self) -> dict[str, np.ndarray]: ...
def save_team_v2(directory: Path, team: TeamPolicyV2, metadata: dict) -> dict: ...
def load_team_v2(directory: Path) -> tuple[TeamPolicyV2, dict]: ...

# learning/v2_trainer.py
class PopulationTrainer:
    @classmethod
    def create(cls, exp_dir: Path, config: dict) -> "PopulationTrainer": ...
    @classmethod
    def resume(cls, exp_dir: Path) -> "PopulationTrainer": ...
    def run_next_generation(
        self,
        *,
        on_candidate_done: Callable[[dict], None] | None = None,
        should_pause_or_stop: Callable[[], str | None] | None = None,
    ) -> dict | None:
        """Devuelve el registro de la generación completada (mismo esquema que una línea de metrics.jsonl)
        o None si se detuvo/pausó antes de cerrarla."""
    def save_checkpoint(self) -> dict: ...
    def sample_live_policy(self) -> tuple[str, TeamPolicyV2, dict]:
        """Devuelve (team_label, policy_copy, case_dict{seed, scenario_id, difficulty, waves_target, cooperation})."""
    def get_best_team_policy(self, generation: int | None = None) -> tuple[str, TeamPolicyV2, dict]: ...
    def export_network_inspector(self, generation: int, agent_id: int, compare_gen: int = 0) -> dict: ...
    def get_status(self) -> dict: ...
    def close(self) -> None: ...

# learning/v2_compare.py
def rollout_episode(
    policy_or_random: TeamPolicyV2 | str,
    case: dict,
    *,
    include_neural: bool = True,
    inspect_agent_id: int | None = None,
    random_seed_offset: int = 0,
) -> dict:
    """Ejecuta un episodio determinista en WorldV2 devolviendo traza completa, metrics y actions_sha256."""

def rollout_comparison(left_spec: dict, right_spec: dict, case: dict) -> dict:
    """Ejecuta ambos lados sobre exactamente el mismo case (misma semilla, escenario y dificultad)
    devolviendo {seed, scenarioId, difficulty, wavesTarget, leftTrace, rightTrace, summaryDiff}."""
```

---

## 5. Estructura de almacenamiento en disco (`runs/exp-<id>/`)

Toda escritura crítica (`manifest.json`, `latest.json`, `checkpoints/gen-XXXX/`, `champions/gen-XXXX/`) es **atómica** (archivo temporal en el mismo directorio + `os.replace`).

```text
runs/exp-<id>/
  manifest.json            # id, name, run_kind, createdAt, updatedAt, status, world_revision, bestWaves, winRate, generationsCompleted, generationsPlanned, resumable, source_sha256
  config.json              # configuración completa + semillas + fitness + arquitectura + entorno
  metrics.jsonl            # 1 línea JSON por generación completada (append + flush)
  events_highlights.jsonl  # hitos reales: record, first_coop, first_victory, stopped
  checkpoints/
    latest.json            # {generation, checkpoint_dir, population_sha256, state_sha256}
    gen-XXXX/
      population.npz       # tensores float32 de toda la población [P, 4, ...]
      rng_state.json       # estado exacto PCG64 + cursor de agenda
      state.json           # generación, linaje, acumulados steps/cpu/wall, best_so_far
  champions/
    gen-XXXX/
      manifest.json        # contrato de modelo + params_sha256
      params.npz           # pesos float32 del campeón
  replays/                 # episodios destacados/bajo demanda (compactos)
  report.md                # informe científico generado desde métricas reales
```

### Esquema canónico de una línea de `metrics.jsonl` (y `GET /api/experiments/{id}/metrics`)
```json
{
  "gen": 12,
  "train": {
    "fitnessMean": 0.581,
    "fitnessBest": 0.712,
    "fitnessStd": 0.064,
    "wavesMean": 6.45,
    "wavesBest": 8.0,
    "winRate": 0.0,
    "survivorsMean": 1.12,
    "durationMean": 218.4,
    "validEpisodes": 192,
    "plannedEpisodes": 192
  },
  "eval": {
    "fitnessMean": 0.684,
    "wavesMean": 7.125,
    "wavesBest": 8,
    "wins": 0,
    "winRate": 0.0,
    "winRateBounds": [0.0, 0.0],
    "survivorsMean": 1.5,
    "allAliveStepsMean": 152.3,
    "durationMean": 236.0,
    "validEpisodes": 8,
    "plannedEpisodes": 8
  },
  "randomBaseline": {
    "wavesMean": 5.625,
    "winRate": 0.0,
    "survivorsMean": 0.125,
    "durationMean": 191.2,
    "invalidRate": 0.351
  },
  "diversity": {
    "genotypicL2": 4.21,
    "ratioG0": 0.78,
    "uniqueGenomesPct": 93.75,
    "phenotypicEntropyBits": 2.41
  },
  "actionFreq": {
    "names": ["wait","move_n","move_e","move_s","move_w","gather_food","eat","rest","melee","give_food"],
    "attempted": [10,20,25,22,18,40,35,30,50,12],
    "applied": [10,19,24,21,17,22,28,25,18,3],
    "invalidRate": 0.286
  },
  "deathCauses": {
    "enemy": 18,
    "hunger": 4,
    "other": 0,
    "meanFirstDeathTick": 148.5
  },
  "sharedFood": {
    "attempts": 12,
    "effective": 3,
    "units": 3,
    "needful": 2,
    "successRate": 0.25
  },
  "interactionMatrix4x4": [[0,1,0,0],[0,0,1,0],[1,0,0,0],[0,0,0,0]],
  "cpuSeconds": 18.4,
  "wallSeconds": 4.9,
  "stepsCumulative": 248120,
  "stepsPerSecond": 32400.0,
  "championModelPath": "champions/gen-0012",
  "championSha256": "..."
}
```

---

## 6. Contrato HTTP REST y WebSocket (`server/` ↔ `visual/`)

Servidor local **FastAPI + Uvicorn** en `http://127.0.0.1:<port>` (sin red externa). Sirve `visual/` en `/` y `/assets/*`, `/styles/*`, `/js/*`, y la API en `/api/*` y `/ws/*`.

### 6.1 Endpoints REST
- `GET /api/health` → `{ status: "ok", version: "0.2.0", cpuThreads, logicalCores, activeExperimentId, measuredStepsPerSec }`
- `GET /api/presets` → `{ presets, scenarios, difficulties, advancedSchema }`
- `POST /api/estimate` → Body `config` → `{ estimatedSeconds, rangeSeconds, confident, note }`
- `GET /api/experiments` → `{ experiments: [...] }` (lista `runs/exp-*` ordenados por `updatedAt` desc + `piloto-001` como solo lectura `readOnly: true, isPilot001: true`)
- `POST /api/experiments` → Body `{ name, presetId, config, autoStart }` → `201 { experiment }`
- `GET /api/experiments/{id}` → `{ experiment, generationsAvailable, milestones, episodes }`
- `POST /api/experiments/{id}/control` → Body `{ action: "start"|"pause_training"|"resume_training"|"stop_and_save"|"reset" }` → `{ status, checkpointSaved, experiment }`
- `GET /api/experiments/{id}/metrics` → `{ experimentId, readOnly, worldRevision, generations: [...], randomBaseline, metadata }`
- `GET /api/experiments/{id}/episodes/{epId}` → Traza completa (`schemaVersion: 2`, `source: "replay"`, `episodeMeta`, `width`, `height`, `wavesTarget`, `actionNames`, `obsNames`, `frames`, `result`, `actionsSha256`). Para `piloto-001` lee sus JSON congelados en solo lectura y los adapta al esquema sin modificar ni un byte en disco (manteniendo `originalLabel: "P1..P4"` y `stats: null` donde no se registraron en v1).
- `GET /api/experiments/{id}/network/{gen}/{agentId}?compareGen=0` → `{ generation, compareGen, agentId, agentName, architecture, outputKind: "logits", samplingMode, temperature, weights: { W1, b1, W2, b2, W3, b3, Wr? }, layerStats, deltaFromCompare }`
- `POST /api/compare/sync` → Body `{ left: { experimentId, generation, kind: "champion"|"random"|"ablation" }, right: { experimentId, generation, kind }, scenarioId, difficulty, wavesTarget, seed }` → `{ seed, scenarioId, difficulty, wavesTarget, leftTrace, rightTrace, summaryDiff }`
- `GET /api/experiments/{id}/report` → `{ markdown, generatedAt, metricsSnapshot }` (genera o actualiza `report.md` con métricas reales; para `piloto-001` devuelve `validation/INFORME_PILOTO.md` en solo lectura).
- `GET /api/experiments/{id}/export` → descarga `.zip` en memoria con `manifest.json`, `config.json`, `metrics.jsonl`, `report.md` y campeones clave.

### 6.2 WebSocket `/ws/experiments/{id}`
- **Cliente → Servidor:**
  - `{ "type": "set_mode", "mode": "live" | "best_team" | "fast" | "auto" }`
  - `{ "type": "set_options", "targetFps": 10, "inspectAgentId": 0, "includeNeural": true, "viewerPaused": false }`
- **Servidor → Cliente:**
  - `training_status` (cada ~500 ms o al cambiar estado): `{ type, state, generation, generationsPlanned, evaluationsDone, evaluationsTotal, elapsedSeconds, etaSeconds, bestWavesEver, victoriesEver, mode, stepsPerSecond, viewerPaused }`
  - `sim_frame` (emitido solo en `live`, `best_team` y `auto`, **nunca** en `fast` ni cuando `viewerPaused === true`):
    - Incluye obligatoriamente `source: "live" | "replay"`, `replayKind`, `replayReason`, `teamLabel`, `generation`, `seed`, `scenarioId`, `difficulty`, `width`, `height`, `wavesTarget`, `actionNames`, `obsNames`, `frame` (con `agents[]` de Alpha..Delta incluyendo `stats` y `decision.neural` con `input`, `layers`, `output`, `probabilities`).
    - **Garantía de honestidad:** `source: "live"` se envía únicamente cuando el backend ejecuta paso a paso una evaluación activa de un equipo de la generación actual en el motor; cualquier reproducción de un campeón anterior, hito o historial lleva siempre `source: "replay"`.
  - `generation_complete`: `{ type: "generation_complete", metric: <línea de metrics.jsonl> }`
  - `milestone`: `{ type: "milestone", kind, generation, message, episodeId }`
  - `error`: `{ type: "error", message }`
