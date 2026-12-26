# Aprendizaje neuronal de Unscripted

El piloto ejecuta cuatro entrenamientos locales en CPU. Cada réplica usa una semilla evolutiva y enfrenta los mismos escenarios en dos brazos, con y sin transferencia. Cada equipo tiene cuatro redes independientes. El motor recibe cuatro índices simultáneos. El aprendizaje conserva el campeón de cada generación y señala el modelo seleccionado por validación.

## Ejecutar el piloto

Desde la raíz del proyecto y una vez autorizado el piloto, con Python 3.11, NumPy instalado y un directorio de salida nuevo:

```powershell
py -3.11 -B -m learning --manifest validation/pilot.json --output-dir runs/piloto-001
```

El manifiesto público contiene `train` (ocho semillas de mundo), `validation` (cuatro) y `replicas` (dos semillas evolutivas). Se usan escenarios `base`. Las semillas de entrenamiento se consumen de dos en dos, en el orden del manifiesto. Cada par de brazos empieza con los mismos pesos por candidato y recibe la misma agenda. Las cuatro evaluaciones de validación son fijas y seleccionan entre campeones. Los padres se eligen con los episodios de entrenamiento.

Cada brazo tiene ocho equipos, dos élites, torneos de tres candidatos y cuatro generaciones, G0 a G3. Los topes por brazo son 50.000 pasos del motor, 120 s de CPU y 180 s de reloj. El comando usa un proceso, ejecuta los brazos en orden y fija a uno los hilos de las bibliotecas numéricas antes de cargar NumPy. Los plazos se comprueban antes de cada paso del mundo. La inferencia, un paso o la escritura que ya esté en curso pueden terminar después del último control. `pilot-summary.json` y `run.json` registran el coste y el motivo de parada. Un brazo que agota su presupuesto conserva las generaciones completas y el piloto sigue con el siguiente brazo. Un cierre manual devuelve código 130.

El comando recibe únicamente el manifiesto público. La evaluación reservada y las comparativas científicas quedan a cargo de validación.

## Archivos e integración

| Ruta relativa al resultado del piloto | Contenido |
| --- | --- |
| `input.json` | Copia normalizada del manifiesto público. |
| `pilot-summary.json` | SHA-256 del manifiesto leído y estado, rutas y coste de los cuatro brazos. |
| `replica-01/enabled/learning/config.json` | Parámetros, semillas por generación, casos de validación, entorno y huellas del código. |
| `replica-01/enabled/learning/run.json` | Índice `generations`, `selected_generation` y `selected_model_path`. |
| `replica-01/enabled/learning/generation-0000/record.json` | Candidatos, parentesco, rango de entrenamiento, validación del campeón y huella de pesos. |
| `replica-01/enabled/learning/generation-0000/model/` | `manifest.json` y `params.npz` del campeón. |
| `replica-01/enabled/learning/incomplete-generation.json` | Evaluaciones terminadas antes de un corte y estado de la generación a medias, cuando proceda. |

Los demás brazos tienen el mismo esquema, con carpetas `enabled` y `disabled` en `replica-01` y `replica-02`. Las rutas del índice de cada brazo se resuelven desde su directorio `learning`. El ganador de cada generación se elige por victorias en entrenamiento, media del puntaje auxiliar y menor identificador de candidato. El modelo final se elige por victorias y media auxiliar en validación, con preferencia por la generación más temprana si hay empate. La generación se publica junta con su registro y modelo al terminar toda la evaluación. Una generación parcial carece de campeón publicado y queda fuera del índice.

Cargar y repetir la primera semilla de validación de G0 para el primer brazo:

```python
import hashlib
import json
from pathlib import Path

from learning import action_bytes, load_team
from world import ACTION_NAMES, OBS_NAMES, World

run_dir = Path("runs/piloto-001/replica-01/enabled/learning")
run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
generation = run["generations"][0]
record = json.loads((run_dir / generation["record_path"]).read_text(encoding="utf-8"))
episode = record["validation"]["episodes"][0]
team = load_team(
    run_dir / generation["model_path"],
    obs_names=OBS_NAMES,
    action_names=ACTION_NAMES,
)
world = World(episode["seed"], cooperation=episode["cooperation"],
              scenario_id=episode["scenario_id"])
digest = hashlib.sha256()
for _ in range(episode["max_steps"]):
    obs = world.observe()
    decision = team.decide(obs)
    # El exportador usa las activaciones y los índices de esta misma decisión.
    digest.update(action_bytes(decision.actions))
    world.step(decision.actions)
    if world.done:
        break
if digest.hexdigest() != episode["actions_sha256"]:
    raise ValueError("Las acciones de la reproducción difieren del episodio registrado")
for name, value in world.metrics().items():
    if name == "end_reason" and value is None:
        value = "case_limit"
    if episode[name] != value:
        raise ValueError(f"La métrica {name} difiere del episodio registrado")
```

El digest de acciones contiene cuatro índices crudos por tick, en orden de protagonista, cada uno como entero de 32 bits little-endian. Incluye índices que el motor ignora por muerte. Calcularlo durante el mismo recorrido que se exporta. Comparar por separado las métricas terminales. Usar `validation.episodes` y seleccionar el episodio por semilla para repetir cualquier caso. Cada registro conserva además acciones intentadas y aplicadas por protagonista, primera muerte y transferencias intentadas y efectivas.

`TeamPolicy.act(obs)` devuelve `int32[4]`. `decide(obs)` devuelve `actions`, `h1` de tamaño `[4,32]`, `h2` de tamaño `[4,16]` y `logits` de tamaño `[4,10]`. Las observaciones vienen de `World.observe()` justo antes del paso. `load_team` comprueba formato, contrato y orden de entrada y salida del motor, digest de pesos y tensores. `team.parameters` ofrece los tensores de solo lectura para el exportador. `evaluate_team(team, cases)` ejecuta casos suministrados por quien llama usando `ScenarioCase(scenario_id, seed, cooperation, max_steps)`. Para llamar a `train` como biblioteca, fijar los hilos antes de importar NumPy si se necesita el mismo entorno del piloto.

## Pruebas locales

```powershell
py -3.11 -B -m unittest -v learning.test_learning
```

La prueba del comando usa un manifiesto sintético con semillas entre 0 y 99 y un directorio temporal. Comprueba los cuatro brazos, los casos emparejados, la carga de campeones y todos sus digests de validación. Las demás pruebas cubren separación de las políticas, desempates, mutación determinista, integridad de modelos y cortes de presupuesto. Estas ejecuciones comprueban la integración, no constituyen el piloto ni aportan evidencia sobre generalización.
