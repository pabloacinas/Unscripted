# Unscripted | Protocolo experimental inicial 0.1

**Estado.** Propuesta de diseño para integrar con arquitectura, aprendizaje y visualización. Los tamaños, umbrales y presupuestos de este documento son decisiones propuestas. Antes de entrenar, congelar una revisión del protocolo, el contrato del motor, la configuración, los comparadores y el plan de análisis. Toda modificación posterior al acceso a resultados se registra como exploratoria. Referencias de alcance en [ESPECIFICACION.md](../ESPECIFICACION.md) y [ARQUITECTURA.md](ARQUITECTURA.md).

## 1. Objetivo y criterio de victoria

El primer corte evalúa equipos de cuatro protagonistas inicialmente equivalentes. Las cuatro decisiones proceden de sus políticas sin roles ni reglas tácticas preasignadas. El mundo admite movimiento, espera, recolección y consumo de comida, descanso, ataque cercano y transferencia cercana. Las conclusiones corresponden a este conjunto de acciones y a la dificultad registrada. El motor y la agenda de oleadas se mantienen fijos entre generaciones.

- **Victoria por episodio.** El motor confirma la finalización de la décima oleada y, tras resolver por completo ese mismo paso, los cuatro agentes siguen vivos. Un agente que muere al resolver la décima oleada impide la victoria. Cada muerte se registra aunque el resto del equipo siga jugando.
- **Resultado del episodio.** Registrar oleadas efectivamente completadas (0 a 10), número de supervivientes (0 a 4), victoria y causa de terminación. Un límite de ticks del mundo acordado antes de entrenar es una terminación normal sin victoria. Una interrupción por presupuesto, un fallo o una traza inválida son incidencias con denominadores explícitos. El resultado W10/4 exige una ejecución válida. Las ejecuciones parciales se conservan.
- **Evidencia de que el objetivo es alcanzable.** Una victoria reproducida desde su modelo y caso congelado verifica el objetivo para ese episodio. Informar por separado si ocurrió en entrenamiento, validación, prueba conocida o prueba de generalización. La robustez se expresa mediante el rendimiento en los dos conjuntos de prueba y su variación entre réplicas y familias.
- **Cierre de fase.** Antes de la integración corresponde una revisión de diseño. Tras ejecutar, emitir APROBADO si el protocolo se ejecutó completo y se verificó la evidencia, APROBADO CON RESERVAS si se puede interpretar una parte con límites identificados, o RECHAZADO si la evidencia del resultado es inválida. El veredicto de validez y la consecución de diez oleadas son campos distintos. Una campaña válida puede terminar con cero victorias.

## 2. Semillas, particiones y unidad de análisis

Congelar un manifiesto de casos antes del primer experimento. Un caso identifica familia, parámetros del escenario, semilla del mundo, límite de ticks y configuración efectiva. Proponer el siguiente tamaño inicial:

| Partición | Casos | Uso |
| --- | ---: | --- |
| Desarrollo | 8 | Pruebas de contrato y registro. Excluir de las estimaciones. |
| Entrenamiento | 64 | Conjunto de casos del que muestrea el entrenamiento. Registrar qué caso se usa en cada episodio. |
| Validación | 16 | Seleccionar un único modelo por réplica y brazo. Pertenece a la misma familia que entrenamiento. |
| Prueba conocida | 32 | Casos nuevos de la familia usada para entrenar. |
| Generalización | 32 | Dos familias ausentes de entrenamiento y validación, 16 casos por familia. |

- **Flujos de azar.** Derivar semillas con un procedimiento versionado y estable que use una semilla maestra, un dominio y un identificador de caso o réplica. Separar mundo, inicialización de políticas, selección o mutación y muestreo de acciones de evaluación. El mundo nunca consume el flujo del entrenador o el visor. Registrar generador, versión y semillas efectivas. Comprobar que los manifiestos no duplican semillas del mundo entre particiones.
- **Prueba reservada.** Sentinel custodia casos y etiquetas de prueba y publica el identificador de sus manifiestos antes de entrenar. Abre ambos conjuntos tras congelar los modelos y scripts de análisis. El entrenador recibe desarrollo, entrenamiento y validación. Un ajuste posterior exige nuevos casos de prueba para una nueva afirmación confirmatoria.
- **Novedad de escenarios.** La prueba conocida cambia la semilla. Cada familia de generalización cambia al menos una regla parametrizable de generación del mundo, como la distribución espacial de comida o de aparición de enemigos, manteniendo las acciones y la definición de victoria. Atlas debe acordar rangos factibles y cómo identificarlos y reproducirlos. Si el primer motor admite solo un generador y una configuración, la prueba conocida será el alcance verificable y la generalización entre familias quedará pendiente.
- **Réplicas.** Cinco semillas de entrenamiento independientes, fijadas por adelantado. Todos los brazos ven los mismos casos de evaluación y se emparejan por réplica y caso. La réplica de entrenamiento es la unidad del contraste principal. Los episodios comparten modelo y entornos de prueba, y se informan como medidas repetidas en este banco fijo. Los cuatro agentes de un episodio tampoco se tratan como réplicas.
- **Selección.** Rankear los modelos candidatos por tasa de victoria en validación, luego por media de oleadas completadas, luego por supervivientes medios y finalmente por el modelo más temprano. Acordar antes de ejecutar la cadencia y máximo de candidatos por brazo. En prueba evaluar solo el modelo congelado por réplica y brazo. La selección interna del algoritmo puede usar su función de aptitud en entrenamiento.

## 3. Comparativas, ablación y lectura de conducta

Comparar en los mismos casos y con iguales observaciones, orden de agentes, horizonte y semántica de acciones. Congelar el criterio sobre acciones legalmente disponibles. Si el motor solo acepta índices y resuelve las acciones inviables sin efecto, el azar uniforme usa el catálogo completo, incluido esperar. Toda aleatoriedad en evaluación se fija por caso y réplica cuando proceda.

| Brazo | Política o condición | Pregunta |
| --- | --- | --- |
| Evolucionado | Modelo seleccionado con transferencia habilitada | ¿Mejora respecto al azar y a la inicialización? |
| Azar uniforme | Cuatro elecciones independientes por tick, una por agente | ¿Qué rendimiento ofrece el espacio de acciones sin aprendizaje? |
| Inicial congelado | Equipo neuronal de generación 0, elegido por índice fijo antes de ver su rendimiento | ¿Cuánto cambia el rendimiento frente a una política neuronal sin entrenamiento? |
| Ablación en prueba | Mismo modelo evolucionado, con transferencia sin efecto | ¿Cuánto depende lo aprendido de la transferencia disponible al actuar? |
| Ablación con reentrenamiento | Entrenar desde la misma población inicial emparejada, con transferencia sin efecto desde el comienzo y durante prueba | ¿Puede aprender un equipo con el mismo presupuesto bajo esa restricción? |

Para la ablación, `cooperation=False` afecta solo al efecto de transferencia. Se conserva su índice, dimensiones, observaciones y resto de reglas. Cualquier señal del selector de acciones debe tener la misma semántica entre brazos, salvo los estados que resulten de trayectorias distintas. Verificar primero con acciones guionizadas de QA fuera de las políticas de los protagonistas: ambos motores coinciden antes del primer efecto de transferencia, y el caso de transferencia solo cambia los saldos y eventos previstos por el contrato. Aislar el generador del mundo de las decisiones del entrenador. Para interpretar diferencias causales por eventos, acordar cómo se mantiene el azar exógeno alineado cuando divergen las trayectorias. Si se usan subflujos por tipo de evento o sorteos por tick, registrar su contrato y probarlo.

Para el reentrenamiento, igualar tope de transiciones, CPU, trabajadores y reglas de selección y registrar el consumo real de ambos brazos. Tratar un corte desigual como comparación bajo el presupuesto efectivo, con reserva sobre equivalencia entre cantidades de entrenamiento. La transferencia es la capacidad intervenida. La ablación deja abierta la cooperación que pueda surgir por presencia, posicionamiento o reparto de ataques.

Medir transferencias intentadas y efectivas, cantidad, donante, receptor y contexto previo. Para especialización, describir la distribución por agente de recolecciones, consumo, ataques y donaciones efectivas, normalizada por ticks vivos y, si el motor las expone, por oportunidades disponibles. Contrastar las diferencias con generación 0 y azar. Evaluar estabilidad por episodios y réplicas y controlar posición inicial, orden de resolución y exposición. Cuando el contrato permita permutar posiciones, comprobar si el patrón sigue a la política o a la posición. Para identificar estrategias candidatas, contrastar secuencias registradas y casos de éxito y fallo. Las secuencias observadas y las diferencias entre agentes son evidencia descriptiva. El efecto de la ablación mide dependencia de la capacidad intervenida.

## 4. Métricas y reglas de interpretación

- **Primarias.** Media de oleadas completadas por episodio en prueba conocida para el contraste evolucionado frente a azar, y tasa exacta de W10/4 por brazo y partición para el objetivo de juego. Mostrar el recuento de victorias sobre episodios válidos y el total previsto. Si hay observaciones ausentes, presentar también los límites de tasa contando todos los pendientes primero como derrotas y luego como victorias.
- **Secundarias.** Supervivientes al final, fracción de episodios que completa cada oleada, tick y oleada de primera muerte (censurados al cierre si nadie murió), ticks del episodio y causa de terminación. Para diagnóstico, salud, comida, acciones intentadas frente a efectivas y transferencias. Mostrar coste de entrenamiento y evaluación en segundos de CPU, segundos de pared, memoria pico, generaciones completas, episodios y transiciones.
- **Contraste de mejora reproducible.** En cada réplica, calcular la diferencia media emparejada de oleadas en los 32 casos conocidos. Fijar como criterio confirmatorio inicial cinco diferencias estrictamente positivas de cinco previstas y una media de diferencias de al menos 0,5 oleadas. Las cinco del mismo signo corresponden a una prueba unilateral exacta de signos con p = 1/32 bajo signos independientes equiprobables. Los empates no satisfacen el criterio. La inferencia queda condicionada al banco fijo de casos. Si falta una de las cinco réplicas completas, el contraste queda sin resolver.
- **Resto de comparaciones.** Para el comparador neuronal inicial, las ablaciones y generalización, informar diferencias emparejadas, resultados de las cinco réplicas (mediana y rango), recuentos por familia y casos válidos. Informar una caída de generalización como diferencia entre tasas y medias por banco; el contraste dentro de cada familia usa los mismos casos para ambos brazos. Con cinco réplicas, interpretar estas estimaciones como descriptivas. Evitar inferir una estrategia general a partir de un solo episodio o de un resumen sobre generaciones seleccionadas.
- **Curvas de aprendizaje.** Informar métricas por generación completa y consumo acumulado, incluida generación 0. Distinguir rendimiento de entrenamiento, validación y prueba. Reportar también ejecuciones sin mejora, sin victorias o con interrupciones. Registrar la aptitud usada por el entrenador aparte de las métricas de evaluación.

## 5. Límites locales de CPU

Propuesta inicial por campaña confirmatoria: **180 minutos de CPU agregada, 4 horas de pared, 2 hilos de cómputo y 2 GiB de memoria residente agregada**. Una campaña comprende las cinco réplicas y los dos brazos entrenados. Ejecutar corridas en serie, en CPU local y sin renderizado. Contabilizar los procesos hijos y limitar el paralelismo de las bibliotecas numéricas. La CPU consumida es la suma del tiempo de ejecución de los procesos, aunque varios hilos trabajen a la vez.

| Uso | Tope de CPU propuesto |
| --- | ---: |
| Diez entrenamientos, incluida selección en validación | 12 min cada uno |
| Evaluación de casos reservados y comparadores | 40 min |
| Validación independiente, reproducción y exportación | 20 min |

Aplicar además el mismo tope configurable de transiciones por entrenamiento y un horizonte fijo por episodio, ambos pendientes de fijar con el contrato del motor y el ensayo de coste en desarrollo. Registrar el presupuesto efectivo, hardware, sistema, versiones, hilos y consumo. Congelar los valores tras el ensayo de desarrollo y antes de abrir pruebas. El objetivo es avanzar con el presupuesto disponible, sin una generación de victoria predeterminada. Cortar al alcanzar el primer límite, conservar el último modelo completo y marcar los episodios, generaciones o pruebas incompletos. No extrapolar victorias a partidas interrumpidas. Registrar cualquier reejecución y conservar ambos artefactos.

## 6. Validación independiente de trazas

1. **Paquete verificable.** Cada corrida tiene identificador, versión del esquema, revisión del código, versiones de dependencias, configuración efectiva, semillas, modelo y resúmenes vinculados por identificadores y huellas SHA-256. Los artefactos de `runs/<id>/` se conservan sin sobrescritura, con procedencia por productor. Definir formato canónico y exclusiones justificadas para huellas lógicas de estado.
2. **Contrato temporal.** Proponer un frame inicial de tick 0 antes de actuar. El frame de tick t > 0 representa el estado después del paso, y sus acciones, eventos y activaciones corresponden a la decisión sobre la observación previa. Fijar ticks, fases, coordenadas, orden de IDs y la representación de campos ausentes. Distinguir índice solicitado y efecto aplicado si una acción queda sin efecto. Decisión, frontera de frame y regla de muestreo deben ser explícitas en el esquema.
3. **Comprobaciones.** Validar esquema, tamaño y límites de observaciones según contrato, índices y orden, ticks estrictamente crecientes, cuatro IDs persistentes, coordenadas válidas y eventos referentes a entidades existentes. Comprobar transiciones de oleada y fase, muerte única por agente, coherencia entre salud y vida, transferencias y saldos de inventario, y terminalidad. Recomputar victoria, supervivientes, oleadas completadas y transferencias a partir de eventos y estados registrados, y cotejarlo con el resumen exportado. Para este cotejo se necesita traza íntegra de los episodios seleccionados o un registro completo de eventos asociado.
4. **Repetición local.** Reejecutar desde modelo, semilla y configuración en la misma revisión. Comparar acciones, estados discretos, eventos y terminalidad en cada tick. Acordar precisión y tolerancia para valores neuronales antes de ejecutar, con coincidencia de la acción como requisito. Realizar también un replay que inyecte solo acciones registradas al motor y coteje huellas de estado para localizar si una divergencia procede de la simulación o de la política. Documentar primer tick divergente y versión del entorno.
5. **Muestreo y visor.** Reproducir al menos un caso de cada brazo y conjunto de prueba, elegidos de antemano por su primera posición en el manifiesto y usando la primera réplica. Añadir la primera victoria, la primera terminación sin victoria y la primera transferencia efectiva observadas, en orden de manifiesto, si existen. Toda victoria que se muestre como ejemplo requiere reproducción. Verificar que cambiar velocidad, pausar, navegar o inspeccionar conserva los datos y que los valores de la interfaz coinciden con la traza, incluidos campos ausentes. Comparar los mismos eventos entre la corrida sin renderizado y su reproducción exportada.

## 7. Amenazas a la validez

| Amenaza | Control o límite de interpretación |
| --- | --- |
| Fuga de prueba o selección de la mejor semilla | Prueba reservada, cinco réplicas registradas, selección solo por validación y nueva prueba tras ajustes. |
| Diferencias del motor confundidas con aprendizaje | Congelar reglas, observaciones y dificultad. El mundo desconoce la generación. Verificar equivalencia ante una misma secuencia de acciones. |
| Azar exógeno alterado por el orden de consumo | Flujos aislados y casos emparejados. Declarar límites del emparejamiento cuando las trayectorias diverjan. |
| Ventajas por índice, posición u orden de turno | Auditar simetría inicial y desempates. Permutar posiciones e índices en pruebas de diagnóstico cuando el motor lo permita. |
| Optimización de un indicador sin progreso real | Separar aptitud, oleadas, supervivencia y victoria. Inspeccionar eventos y horizontes terminales. |
| Presupuesto desigual o exclusión de fallos | Registrar consumo y resultados de todas las réplicas, motivos de corte, denominadores y límites por datos ausentes. |
| Especialización aparente por supervivencia o exposición | Normalizar por ticks vivos y oportunidades disponibles, contrastar con comparadores y comprobar estabilidad. |
| Inferencia excesiva con pocos modelos o escenarios | Unidad de análisis por réplica, prueba de signos predefinida, resultados por familia y conclusiones limitadas al prototipo y bancos evaluados. |
| Diferencias de plataforma o perturbación por instrumentación | Congelar entorno y orden de decisión, capturar precisión acordada y comprobar pasos equivalentes con y sin instrumentación. |
| Curaduría visual o registros incompletos | Selección de trazas por regla previa, cotejo con datos íntegros, verificación de victorias mostradas y exposición explícita de fallos y ausencias. |

## 8. Contratos pendientes para la integración

- **Atlas, motor y exportación.** Definir configuración versionada de escenarios y dar acceso reproducible a las familias reservadas. Confirmar D, orden de observaciones y acciones, horizonte, reglas de avance y último paso de oleada, equivalencia inicial, desempates, causas de fin, semántica de acciones inviables y aislamiento del azar. Especificar eventos de oleada, muerte, transferencia y terminalidad con tick, IDs y cantidades aplicables, y el significado de `done`, `snapshot()` y `metrics()`. Congelar el esquema de trazas, su forma íntegra de auditoría y el índice de artefactos.
- **Darwin, aprendizaje.** Fijar aptitud, entradas y salidas de `act(obs)`, política de desempates y azar de inferencia, formato y carga del equipo, captura de activaciones de la misma decisión y distinción entre orden del mundo y de las políticas. Exportar modelo inicial y candidatos, configuración, manifiestos de semillas, estados de finalización y costes, y exponer evaluación sin entrenamiento con cada condición del motor. Acordar cadencia de selección, tope de transiciones y medición de presupuesto con procesos hijos.
- **Prism, visor.** Acordar el consumo del esquema, correspondencia entre ticks, observaciones, acciones y activaciones, tratamiento de datos ausentes y su procedencia. El visor muestra datos exportados sin modificar la simulación y permite cotejar estado inicial, eventos y resultado terminal.
- **Sentinel, evaluación.** Congelar casos reservados, comparadores, criterios, reglas de exclusión y análisis antes del entrenamiento. Validar de forma independiente los registros, el aislamiento de la ablación, la reproducción y el informe. Los cambios de alcance, escenarios o presupuesto quedan registrados al integrar las tres propuestas.
