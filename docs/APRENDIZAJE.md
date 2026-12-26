# Unscripted | Diseño del aprendizaje en CPU

Propuesta D01 para integrar con [la especificación](../ESPECIFICACION.md), [la arquitectura](ARQUITECTURA.md) y el protocolo experimental. Los tamaños, campos y valores de arranque de este documento son propuestas. Su rendimiento y su capacidad para superar las diez oleadas quedan por medir.

## Método y políticas

Usar neuroevolución por equipos con mutación gaussiana y selección por episodios completos. El motor es discreto, las decisiones interactúan y la victoria llega al final de diez oleadas. Evaluar equipos completos permite buscar combinaciones de políticas sin derivar el motor, sin asignar a mano el mérito de cada acción y sin definir ejemplos de conducta deseada. La evaluación en CPU domina el coste esperado y se puede medir en pasos del mundo. El principal riesgo es necesitar muchos episodios para descubrir coordinación cuando las primeras victorias son escasas.

Cada equipo contiene cuatro redes densas independientes. Comparten arquitectura y capacidades iniciales, con parámetros inicializados por separado de la misma distribución y sin pesos compartidos. Cada red recibe solo la fila de observación de su protagonista. Sin memoria recurrente, identificador como entrada, roles fijos, comunicación neuronal directa ni controlador central. La selección opera sobre el equipo para conservar combinaciones que funcionen juntas.

Propuesta inicial por red, con lotes de un equipo y pesos `float32`:

| Capa | Operación | Forma de los pesos de un equipo |
| --- | --- | --- |
| Oculta 1 | `h1 = tanh(obs @ W1 + b1)` por protagonista | `[4, D, 32]` |
| Oculta 2 | `h2 = tanh(h1 @ W2 + b2)` por protagonista | `[4, 32, 16]` |
| Salida | `logits = h2 @ W3 + b3` por protagonista | `[4, 16, A]` |

Los sesgos tienen forma `[4, 32]`, `[4, 16]` y `[4, A]`. Inicializar cada matriz con uniforme de Glorot, con límite `sqrt(6 / (fan_in + fan_out))`, y los sesgos a cero. Con `D=36` y `A=10`, son 1.882 parámetros por protagonista y 7.528 por equipo. La decisión es el índice del mayor logit. Ante igualdad exacta gana el menor índice. Los logits son valores de salida de la red, no probabilidades.

## Contrato de observación y acción con el motor

`World(seed: int, cooperation: bool = True)` conserva `observe() -> float32[4,D]`, `step(actions) -> None`, `done`, `snapshot()` y `metrics()`. Las filas coinciden con los protagonistas `0..3` durante todo el episodio. Las observaciones contienen valores finitos. El motor devuelve copia o lectura estable que el aprendizaje trata como inmutable. Para filas de protagonistas muertos se proponen ceros. El motor ignora sus acciones y registra su muerte.

Propuesta `obs_v1` con 36 números por protagonista en el siguiente orden. Atlas materializa los límites y los nombres exactos en `world.OBS_NAMES` y en una revisión del contrato del mundo. Usar prefijos por bloque cuando se repitan campos, con aliados numerados desde 0 en orden de visibilidad.

| Bloque | Campos en orden | Escala |
| --- | --- | --- |
| Estado propio | `hp, energy, hunger, food` | `[0,1]`, divididos por máximos de reglas. Hambre alta significa mayor necesidad. |
| Fase | `attack_phase, wave, phase_remaining` | Indicador de ataque, oleada en curso dividida por 10 y fracción de tiempo que queda en la fase. |
| Terreno adyacente | `blocked_n, blocked_e, blocked_s, blocked_w` | Indicadores de límite o terreno fijo infranqueable. No expresan la validez de una acción. |
| Comida visible más cercana | `present, dx, dy` | Indicador y desplazamientos relativos. |
| Enemigo visible más cercano | `present, dx, dy, hp` | Indicador, desplazamientos y salud normalizada. |
| Tres aliados visibles | `present, dx, dy, hp, hunger, food` por aliado | Indicador, desplazamientos y estado normalizado. Se excluye al propio protagonista. |

Proponer radio local de cuatro casillas de distancia Manhattan. `dx` positivo hacia la derecha y `dy` positivo hacia abajo, divididos por el radio. En ausencias, todos los campos del bloque valen cero. Vecinos y objetos se ordenan por distancia Manhattan, coordenadas `y, x` e identificador estable si coinciden. El motor decide la visibilidad efectiva y fija el criterio en la versión del mundo. Todas las magnitudes sobre aliados y enemigos provienen de entidades visibles. La fase es información pública. Las entradas excluyen generación, semilla, estado futuro, objetivo recomendado y eficiencia histórica del equipo.

Propuesta de índice en `world.ACTION_NAMES`: `wait, move_n, move_e, move_s, move_w, gather_food, eat, rest, melee, give_food`. El orden final se verifica al cargar el modelo. `melee` y `give_food` necesitan una regla local de objetivo (alcance, cantidad y desempate) documentada por Atlas y común a todas las políticas y al comparador aleatorio. La red elige el verbo. El motor resuelve los cuatro índices desde el mismo estado previo al paso, aplica su regla de conflictos y deja sin efecto acciones inviables. La política no enmascara, corrige ni sustituye acciones. La ablación conserva el mismo espacio y desactiva únicamente el efecto de `give_food`. Al sumar acciones o entradas, versionar el esquema y entrenar modelos compatibles con él.

## Selección, evaluación y semillas

Generación 0 de 32 equipos inicializados desde cero. Evaluar cada equipo completo sobre las mismas cuatro semillas de entrenamiento de la generación, empezando cada episodio con un mundo nuevo. Propuesta de selección:

1. Conservar dos élites sin mutar. Para cada descendiente sortear tres equipos distintos uniformemente y copiar al mejor del torneo. En empates de evaluación usar el identificador de candidato asignado antes de evaluar, en orden ascendente.
2. En la copia, mutar cada escalar de las cuatro redes de manera independiente con probabilidad `0.10`. Sumar ruido normal de media cero y desviación `0.10` a cada escalar elegido. Acotar parámetros mutados a `[-5,5]`. Sin cruce en el primer corte, para conservar equipos viables y reducir decisiones experimentales.
3. Reevaluar los 32 equipos, incluidas las élites, sobre las semillas comunes de la siguiente generación. La generación solo indexa el registro y las semillas. La física, la inferencia, el criterio de selección y los hiperparámetros son fijos durante la corrida.

Ordenar primero por número de victorias estrictas y después por media del siguiente puntaje auxiliar de episodio:

```text
progreso = (oleadas_completadas + fraccion_oleada_en_curso) / 10
supervivencia = pasos_con_los_cuatro_vivos / H
salud = suma_de_hp_final_normalizado / 4
auxiliar = 0.60 * progreso + 0.30 * supervivencia + 0.10 * salud
```

`H` es el máximo de pasos del escenario, fijado antes de ejecutarlo. La fracción de oleada se mide como pasos completados desde su inicio sobre su presupuesto de pasos (`[0,1)` mientras esté en curso). Vale cero antes de empezar una oleada y al completar la décima, donde `progreso=1`. Contar supervivencia sobre los estados inmediatamente **posteriores** a cada paso. Salud final de un muerto vale cero. Usar `float64` para agregados y el orden del manifiesto para reducir. Estas señales ordenan equipos que apenas avanzan y dejan la victoria estricta como primer criterio. Transferencias, ataques y acciones particulares no dan puntos directos. El evaluador requiere `World.metrics()` o datos equivalentes del motor para obtener `won`, `waves_cleared`, `wave_fraction`, `alive_end` y salud final por agente. Los pasos con cuatro vivos se pueden acumular desde el estado del motor. El límite científico del escenario produce un episodio evaluable y se registra como límite alcanzado si el mundo no terminó.

| Partición | Uso propuesto |
| --- | --- |
| Entrenamiento | Cuatro semillas comunes por generación, distintas entre generaciones. Solo esta partición decide los padres. |
| Desarrollo | Ocho semillas fijas. Evaluar el ganador de cada generación y escoger el modelo de la corrida por victorias, puntaje auxiliar y, en empate, generación más temprana. |
| Prueba reservada | Manifiesto independiente custodiado por Sentinel hasta congelar modelos, configuraciones y comparaciones. Evaluar una sola vez por protocolo y reportar cada episodio. |

Sentinel cierra los tamaños y condiciones antes de entrenar. Usar varias semillas evolutivas para distinguir el rendimiento de una corrida del rendimiento del método. En escenarios comunes comparar el modelo seleccionado con el candidato de generación 0 seleccionado por entrenamiento y con acciones uniformes sobre los mismos índices, sin máscara. Registrar las semillas del comparador por episodio. Comparar cooperación habilitada, ablación al evaluar el mismo modelo y, si el protocolo lo incluye, entrenamiento desde cero con transferencia deshabilitada y presupuesto igual. Distinguir dependencia de la transferencia de capacidad para aprender sin ella. Registrar victoria, oleadas, cuatro vivos, primera muerte, acciones intentadas y resueltas y transferencias efectivas. Interpretar cooperación y especialización junto con los contextos donde cada protagonista pudo actuar. El primer mundo permite probar semillas desconocidas. Si se añaden familias de escenarios, reservar también configuraciones completas para medir generalización fuera de la distribución de entrenamiento.

Separar azar evolutivo, construcción de manifiestos, azar interno de cada mundo y azar del comparador. Propuesta en NumPy `Generator(PCG64(SeedSequence(...)))` con claves enteras versionadas para inicialización, selección y mutación. Derivar por generación e identificador de candidato, y por protagonista en inicialización y mutación. El comparador deriva su azar por escenario, tick y protagonista. Registrar claves y semillas asignadas, algoritmo, orden de candidatos y manifiestos explícitos. El entrenamiento solo recibe semillas de entrenamiento y desarrollo. Validar que sus semillas sean únicas. Sentinel añade la comprobación de disjunción con prueba sin compartir la reserva. Formato de semilla de escenario propuesto: entero sin signo de 32 bits, apto para JSON y `World(seed)`.

## Ejecución y límites en CPU

Primer corte en Python 3.11 y NumPy, un proceso de evaluación secuencial, un hilo para las bibliotecas numéricas que lo permitan y sin renderizado ni captura de activaciones. Agrupar las cuatro inferencias en NumPy con un eje de protagonista. Reusar tensores locales. Medir pasos por segundo y memoria en el prototipo antes de aumentar población o paralelizar. Una evaluación del primer corte cuesta hasta `(32 × 4 + 8) × H` pasos por generación para escenarios con el mismo horizonte.

Configuración propuesta para una corrida exploratoria: hasta 100 generaciones completas contando la generación 0, 900 s y 1.000.000 de pasos del mundo acumulados en entrenamiento y desarrollo. Todos los límites son configurables y aplica el primero que se alcance. El manifiesto de escenario fija `H`. Limitar un proceso, un episodio en memoria y una población acotada por configuración. Establecer `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` y `MKL_NUM_THREADS` antes de importar NumPy para los backends que los admitan. Registrar tiempo, pasos consumidos, generaciones completas, configuración de CPU, versiones y motivo de parada. Sentinel fija por separado el presupuesto de prueba, con el mismo horizonte para los comparadores.

Comprobar el plazo con reloj monótono y el presupuesto de pasos antes de cada `World.step`. El límite temporal es cooperativo y puede excederse por el coste de un paso o de la escritura final. Una generación solo cuenta si terminó la evaluación de toda su población y del ganador en desarrollo. Si se agota el presupuesto con trabajo a medias, no usar esa generación para selección, gráficas de generaciones completas ni reemplazo del mejor modelo. Conservar los pasos consumidos y el estado de interrupción separados. Sin una generación completa, informar que no hay modelo seleccionado. Reproducir el experimento por presupuesto de pasos o generaciones en un entorno fijado. El plazo depende del rendimiento del equipo y puede cambiar el número de generaciones completas aunque la secuencia sea idéntica hasta el corte.

## Interfaz de aprendizaje y guardado

Firmas propuestas. `f32` e `i32` denotan tipos NumPy y las formas describen el orden de los ejes.

```text
learning.TeamPolicy.act(obs: f32[4,D]) -> i32[4]
learning.TeamPolicy.decide(obs: f32[4,D]) -> Decision
Decision.actions: i32[4]
Decision.h1: f32[4,32]
Decision.h2: f32[4,16]
Decision.logits: f32[4,A]

learning.load_team(path: Path,
                   *, obs_names: Sequence[str],
                   action_names: Sequence[str]) -> TeamPolicy

learning.evaluate_team(team: TeamPolicy, cases: Sequence[ScenarioCase],
                       *, budget: Budget | None = None) -> Evaluation
ScenarioCase: scenario_id: str, seed: int, cooperation: bool, max_steps: int
Evaluation: episodes: Sequence[EpisodeResult], completed: bool
EpisodeResult: scenario_id, seed, cooperation, steps, end_reason,
               won, waves_cleared, wave_fraction, all_alive_steps,
               alive_end, final_hp_normalized[4], auxiliary_score,
               actions_sha256

learning.train(config: TrainConfig, train_manifest: TrainManifest,
               dev_cases: Sequence[ScenarioCase], *,
               output_dir: Path) -> RunSummary
```

`act` y `decide` usan la misma propagación. `act` devuelve solo índices. `decide` devuelve las activaciones de la decisión ya tomada, sin reevaluar con un estado posterior. Ambas rechazan forma, tipo o valores no finitos incompatibles. `World.step` recibe cuatro enteros en orden 0 a 3. `Evaluation` incompleta conserva solo sus episodios terminados y no se puede clasificar. `TrainManifest` relaciona cada generación con sus escenarios ordenados. `TrainConfig` contiene semilla y protocolo de azar evolutivo, revisión del mundo, dimensiones derivadas del motor, hiperparámetros y límites. `RunSummary` devuelve estado, motivo, generaciones completas, pasos consumidos y ruta del modelo seleccionado, si existe.

Propuesta de ubicación bajo `runs/<id>/learning/`. Cada generación completa tiene un registro y el modelo ganador, con el mejor de la corrida referenciado por un manifiesto final. Registrar por candidato la identidad y parentesco, puntuación, resultados por semilla y posición en la selección. Los registros de desarrollo, metadatos de ejecución y configuración permiten reconstruir la elección. Guardar por episodio un SHA-256 actualizado con los cuatro índices en `int32` little-endian por tick, incluidos los índices ignorados por muerte. Así se puede cotejar la secuencia original sin almacenar fotogramas ni activaciones.

- **Artefacto de modelo.** Un directorio por modelo, con `manifest.json` y `params.npz` que contiene exactamente `W1, b1, W2, b2, W3, b3`. El manifiesto contiene versión de formato, versión del contrato de observación y acción, revisión del mundo, orden de entradas y acciones, tamaños de capas, regla de activación y desempate, generación, candidato, referencia a configuración y registros, y SHA-256 de los pesos. El primer eje de cada tensor respeta el orden de protagonistas del motor.
- **Escritura.** Preparar cada generación completa en un directorio temporal del mismo volumen y publicarlo mediante renombrado a destino nuevo tras cerrar los archivos. El manifiesto final referencia solo generaciones publicadas. Una corrida usa un identificador nuevo. Una interrupción que deje temporales no altera los modelos ya publicados.
- **Carga.** Verificar versión, suma, claves, tipos, formas, finitud y coincidencia exacta de nombres y orden con el motor. Cargar NumPy con `allow_pickle=False`; rechazar archivos incompatibles con un error descriptivo. El reproductor verifica también revisión y configuración del mundo. Las dimensiones iguales por sí solas no bastan para declarar compatibilidad.
- **Reproducción del entrenamiento.** Registrar semilla evolutiva, topología, manifiestos, versiones de Python y NumPy, biblioteca numérica, número de hilos, plataforma, revisión del código y configuración del mundo. La inferencia y la evolución se reproducen con los mismos datos y un entorno fijado. Entre bibliotecas o plataformas puede variar el redondeo, sobre todo cerca de empates en los logits.

## Contrato para traza, interfaz y validación

Atlas exporta con el modelo, semilla, configuración y horizonte del episodio elegido. Antes de avanzar un tick, captura el estado, obtiene `obs = world.observe()` y llama una vez a `decision = team.decide(obs)`. Adjunta al fotograma de ese tick las observaciones, activaciones y acciones elegidas, y pasa `decision.actions` a `World.step`. Los eventos de esa transición se leen del motor y se asocian al mismo fotograma bajo un campo de transición explícito. El fotograma terminal contiene el estado posterior final y `decision: null`. Si el episodio acaba por el horizonte, conservar ese motivo. Nunca inferir una acción pasada desde el estado siguiente.

```text
trace.model: {generation, candidate_id, params_sha256, hidden_sizes: [32,16]}
trace.obsNames: string[D]
trace.actionNames: string[A]
frame.decision: null | {obs: number[4][D], h1: number[4][32],
                        h2: number[4][16], logits: number[4][A],
                        actions: integer[4]}
```

El resto del fotograma usa el contrato de mundo y visualización. Prism puede resaltar la salida elegida y distinguir el intento de su efecto real con los eventos del motor. En una fila de protagonista muerto, los datos calculados son diagnósticos y el mundo ignora el índice. Si la interfaz muestra conexiones ponderadas, Atlas exporta aparte los pesos reales de ese modelo, con orden de protagonistas y formas del manifiesto. En un comparador aleatorio puede mostrarse el índice según el registro de acciones, con `model: null` y sin activaciones neuronales. Exportar trazas de episodios seleccionados con su horizonte y un límite configurable de tamaño. Si una exportación excede el límite, registrarla como incompleta y dejarla fuera del índice de reproducciones completas.

Comprobaciones previstas para la integración:

- **Atlas.** Acordar nombres y orden exactos de observaciones y acciones, reglas locales de objetivo, métrica de progreso, horizonte y definición de estado previo y transición del fotograma.
- **Sentinel.** Fijar particiones, comparadores, presupuestos y criterios de selección y de informe antes de entrenar. Contrastar la secuencia de acciones de la reproducción con el hash del episodio original y cotejar terminal y métricas. Con entorno fijado, repetir la exportación y verificar también igualdad de estados discretos y eventos entre reproducciones. Para magnitudes flotantes definir tolerancia y registrar cualquier divergencia que cambie una acción.
- **Prism.** Validar formas, orden de protagonistas y correspondencia temporal entre valores, acción elegida y efecto. Mostrar generación, semilla y modelo de origen al comparar.
- **Darwin.** Verificar que cambiar la fila de un agente solo modifica su salida para un mismo modelo, que `act` y `decide` coinciden, que guardar y cargar preserva las decisiones y que repetir una corrida pequeña con la misma semilla y presupuesto lógico produce la misma selección. Validar que un corte por presupuesto excluye la generación parcial.

Este documento establece el diseño. La convergencia, las victorias, la cooperación y la especialización se determinarán mediante ejecuciones reales.
