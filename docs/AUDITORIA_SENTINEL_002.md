# Unscripted — Auditoría Científica y Protocolo de Validación Independiente (Iteración 002 · Fase 1)

**Autor:** Sentinel (investigación independiente y aseguramiento de calidad)  
**Fecha:** 2026-12-26  
**Alcance de esta fase:** Auditoría del piloto 001, borrador del protocolo experimental y de validación independiente para la Iteración 002, y requisitos de trazabilidad/congelación exigidos antes de la Fase 5.  
**Restricción cumplida:** Ningún archivo de `runs/piloto-001/`, `world/`, `learning/` ni `visual/` ha sido modificado en esta fase. Sin servicios de pago ni consumo de créditos externos.

**Documentos de referencia auditados:**
- `ESPECIFICACION_ITERACION_002.md` (SHA-256 `60d9a51777f2b9900649b68db7b613bb64d6e0c6b06cdeb2f994eea1cd08afa7`)
- `validation/INFORME_PILOTO.md` y `validation/PILOTO.md`
- `world/__init__.py` (`WORLD_REVISION = "v1"`)
- `learning/policy.py`, `learning/training.py`, `learning/evaluation.py`, `learning/artifacts.py`
- `runs/piloto-001/` (`freeze.json` SHA-256 `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`, 79 artefactos cotejados ahora con 0 discrepancias)
- `docs/AUDITORIA_ATLAS_002.md` (referencia contextual de arquitectura)

---

## 1. Auditoría científica del piloto 001

### 1.1 Integridad verificada y conservación inmutable

El piloto 001 cumplió correctamente su circuito de congelación, custodia previa y reproducibilidad técnica. Al iniciar esta Fase 1 se volvió a comprobar `runs/piloto-001/freeze.json`:

- **SHA-256 de `freeze.json`:** `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`.
- **Artefactos verificados:** 79 de 79 presentes y coincidentes bit a bit (0 discrepancias).
- **Custodia y apertura:** `validation/pilot.commitment.json` fijó previamente la huella de la reserva (`6ec0457f856ba570a351549946e1f8ff8a225dbfe03d379cae894183b9c250bc`), y `runs/piloto-001/validation/casos-abiertos.json` registró los 8 casos abiertos (4 `base`, 2 `sparse`, 2 `rush`).
- **Resultados reproducidos en reserva:** 80 de 80 episodios válidos, 80 de 80 terminados por `extinction`, 0 victorias, en 5,36 s de CPU y 5,42 s de pared.

**Regla de conservación para la Iteración 002:**
- `runs/piloto-001/` es **estrictamente inmutable** y de solo lectura.
- Los experimentos de la Iteración 002 deben escribirse en rutas nuevas (`runs/exp-<id>/` u otras acordadas) sin sobrescribir, reexportar ni mezclar datos con `runs/piloto-001/`.
- La interfaz debe permitir abrir y reproducir `piloto-001` como referencia histórica bajo su revisión original de motor (`WORLD_REVISION = "v1"`), indicando claramente si difiere de `World v2`.
- **Semillas ya quemadas:** Las 8 semillas de `runs/piloto-001/validation/casos-abiertos.json`, junto con `train`, `validation` y `replicas` de `validation/pilot.json`, y el rango técnico `0..99`, **no pueden reutilizarse como reserva virgen** en la Iteración 002.

### 1.2 Hallazgos empíricos y limitaciones metodológicas detectadas

La revisión directa de los registros congelados (`runs/piloto-001/replica-*/.../record.json` y `validation/episodios.jsonl`) confirma las conclusiones de `INFORME_PILOTO.md` y precisa las causas observables que impiden atribuir aprendizaje al piloto 001:

| Dimensión | Evidencia observada en piloto 001 | Impacto metodológico |
| --- | --- | --- |
| **Tamaño muestral y horizonte evolutivo** | 2 réplicas evolutivas, 8 equipos/generación, 4 generaciones (G0–G3), 2 casos de entrenamiento/generación, 4 de validación y 8 reservados (4 `base`, 2 `sparse`, 2 `rush`). | Potencia insuficiente para estimar tendencias, significación estadística o robustez entre escenarios. |
| **Falta de evidencia de aprendizaje** | 0/80 victorias. En la reserva (16 episodios por brazo), el modelo seleccionado promedió **5,000 oleadas** frente a **5,875** del azar uniforme (−0,875 en ambas réplicas). | Los modelos seleccionados no superaron ni al azar uniforme ni a G0 (5,062 oleadas en media global). |
| **Estancamiento por elitismo en réplica 1** | En `replica-01`, **las cuatro generaciones G0–G3 conservan el mismo `params_sha256` (`987e3dcbf4...`)** tanto en `enabled` (`val=5,75w/0,4625`) como en `disabled` (`val=5,50w/0,4530`). | Ningún mutante superó al campeón inicial de G0 en toda la corrida; el algoritmo quedó congelado en G0. |
| **Sobreajuste / deriva por semillas rotatorias en réplica 2** | En `replica-02 enabled`, G3 (`c4`, mutación) subió en entrenamiento a `6,00w/0,4810` pero bajó en validación a `4,50w/0,4287`. En `replica-02 disabled`, el campeón elegido cada generación degradó de forma monótona en validación: `0,4605 → 0,4368 → 0,4113 → 0,4095`. | Evaluar cada generación sobre un par distinto de 2 semillas introduce ruido mayor que el progreso real: una élite o mutación afortunada en 2 semillas desplaza a generalistas mejores. |
| **Colapso en acciones sin efecto (`no_effect`)** | Recuento directo sobre los 80 episodios de reserva (ver tabla siguiente): el seleccionado desperdició **79,4 %** de sus acciones, G0 **81,1 %** y el reentrenado sin transferencia **91,4 %**, frente a solo **35,1 %** del azar uniforme. | Las redes deterministas (`argmax_first`) se atascan en acciones inviables (p. ej. `melee` sin enemigo adyacente, `eat` sin comida, `give_food` deshabilitado o movimientos contra bordes). |
| **Visibilidad sensorial limitada** | `world/__init__.py` usa `nearby(a, items, 4)` (distancia Manhattan ≤ 4) en un mapa de `15×11` (distancia máxima 24). | Fuera de ese radio, las entradas de recurso, enemigo y aliados valen cero; en políticas deterministas sin memoria, esto facilita bucles locales estáticos. |
| **Falta de evidencia de cooperación aprendida** | El seleccionado logró 3 entregas efectivas de 414 intentos (0,7 %) frente a 42 de 1.048 en el azar uniforme (4,0 %). La ablación cambió el progreso en un único caso (`rush`, réplica 1: 5 vs 4 oleadas). En réplica 2, las 2 entregas ocurrieron en tick 2 con hambre 1/100 y no alteraron las oleadas. | Una entrega aislada aparece fácilmente por azar; no hay evidencia de cooperación dependiente del aprendizaje ni de especialización controlada por oportunidades. |
| **Cobertura incompleta de métricas y persistencia** | Solo se guardan campeones (no población completa ni estado RNG reanudable). No se calculan diversidad poblacional ni causas de muerte agregadas (aunque `death` incluye `actor=None` para hambre o `enemy` para lobos). | Impide reanudar entrenamientos tras cerrar la aplicación y dificulta diagnosticar estancamiento genético o letalidad dominante. |
| **Acoplamiento de RNG en `rush`** | `World._spawn` consume el mismo `self.rng` que la distribución de comida y posiciones. `rush` genera enemigos adicionales y altera los sorteos posteriores respecto a `base`. | Impide comparar `rush` y `base` como perturbaciones con el resto del azar exógeno alineado; los contrastes deben analizarse intra-familia. |

#### Eficiencia real de acciones en la reserva de piloto 001 (16 episodios por brazo)

*Datos calculados directamente desde `runs/piloto-001/validation/episodios.jsonl` (80/80 episodios válidos, sin modificación de archivos).*

| Brazo | Oleadas medias | Ticks medios | Ticks vivo totales | Intentos | Aplicadas | % sin efecto (`no_effect`) | % `wait` | `gather` (ef./int.) | `eat` (ef./int.) | `rest` (ef./int.) | `melee` (ef./int.) | `give` (ef./int.) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Azar uniforme | 5,875 | 199,4 | 10.636 | 10.636 | 6.900 | **35,1 %** | 10,3 % | 335 / 1.072 | 378 / 1.058 | 846 / 1.058 | 125 / 1.032 | 42 / 1.048 |
| G0 (inicial) | 5,062 | 172,0 | 8.820 | 8.820 | 1.667 | **81,1 %** | 5,7 % | 56 / 809 | 38 / 680 | 56 / 752 | 138 / 2.843 | 4 / 401 |
| Seleccionado | 5,000 | 170,2 | 8.595 | 8.595 | 1.772 | **79,4 %** | 8,9 % | 55 / 748 | 41 / 731 | 56 / 746 | 137 / 2.256 | 3 / 414 |
| Ablación al evaluar | 4,938 | 168,9 | 8.617 | 8.617 | 1.782 | **79,3 %** | 8,9 % | 57 / 685 | 40 / 732 | 57 / 741 | 134 / 2.254 | 0 / 413 |
| Reentrenado sin coop. | 4,938 | 167,3 | 9.043 | 9.043 | 774 | **91,4 %** | 2,4 % | 29 / 459 | 50 / 1.851 | 67 / 1.092 | 147 / 2.654 | 0 / 1.576 |

*Observación clave:* El brazo reentrenado sin cooperación dedicó 1.576 de 9.043 ticks vivo (17,4 %) a intentar `give_food` estando explícitamente deshabilitado (`0/1.576`), y 1.851 a `eat` con solo 50 aplicaciones efectivas. Esto confirma la severidad del colapso de acción en políticas deterministas sin exploración ni señal útil contra acciones inválidas (o sin revisión de representación sensorial y función de selección).

### 1.3 Evaluación de la separación entre entrenamiento, validación y selección

En el piloto 001 la separación operativa se respetó correctamente:
- El entrenador solo recibió `train` (8 semillas) y `validation` (4 semillas), sin acceso a la ruta de custodia.
- La selección del campeón por réplica se ejecutó exclusivamente con las 4 semillas de `validation`, aplicando la regla determinista de desempate (`victorias → auxiliary_mean → generación más temprana`).
- La reserva se abrió únicamente tras verificar `freeze.json` y el acta de preapertura.

**Mejora obligatoria para la Iteración 002:** Al escalar a entrenamientos interactivos desde la UI (donde el usuario puede lanzar decenas o cientos de generaciones y experimentar con hiperparámetros), existe un riesgo elevado de **sobreajuste al banco de validación o a semillas visibles**. Por ello, en la Iteración 002:
1. Los experimentos exploratorios iniciados por el usuario desde la UI deben marcarse claramente como **exploratorios** (`run_kind: "interactive"` o `"dev"`).
2. La **campaña confirmatoria de Fase 5** debe usar un manifiesto congelado de semillas y una **nueva reserva independiente custodiada por Sentinel** antes de iniciar los entrenamientos finales.
3. Si se introduce currículo progresivo (`curriculum`), sus escenarios deben quedar registrados como parte de entrenamiento y nunca sustituir la validación ni la evaluación reservada a dificultad objetivo.

---

## 2. Borrador del Protocolo Experimental y de Validación Independiente (Iteración 002)

### 2.1 Dos planos de evaluación estrictamente separados

Conforme a la sección 12 de `ESPECIFICACION_ITERACION_002.md`, Sentinel emitirá **dos veredictos independientes**:

1. **Veredicto técnico, funcional y de experiencia de usuario:** Evalúa arquitectura, persistencia, controles en directo vs repetición, coherencia UI–disco, arte/legibilidad, ausencia de fallos críticos y reproducibilidad. *No exige que los agentes ganen oleadas.*
2. **Veredicto científico de aprendizaje:** Evalúa si existe mejora real, reproducible y generalizable respecto al azar y a G0, si hay cooperación aprendida o solo coincidencias, y qué limitaciones permanecen. *Un resultado negativo o nulo rigurosamente demostrado es científicamente válido.*

Valores posibles por plano: `APROBADO`, `APROBADO CON RESERVAS`, `RECHAZADO`.

---

### 2.2 Salvaguardas anti-trampa y anti-reward-hacking

| Riesgo prohibido | Control obligatorio de verificación por Sentinel | Prueba automatizable en Fase 5 |
| --- | --- | --- |
| **Lógica inteligente hardcodeada en protagonistas** | Inspección estática y auditoría de `world/`, `learning/` y `server/`: ninguna regla heurística, `if` táctico, ni selección de acciones fuera de la red neuronal (salvo comparadores explícitamente etiquetados como `random`). | Prueba de **política nula/aleatoria**: un equipo con pesos a cero (o uniformemente aleatorios) ejecuta únicamente `argmax`/muestreo definido por la arquitectura, sin perseguir comida ni atacar enemigos por reglas externas. |
| **Roles fijos o asimetría inicial (`Alpha`/`Beta`/`Gamma`/`Delta`)** | Verificar que los 4 agentes comparten exactamente atributos iniciales (`hp`, `energy`, `hunger`, `food`), mismo conjunto de acciones, mismas capacidades de combate/recolección/transferencia y misma arquitectura de red. | Prueba de **simetría inicial**: comprobar `World` en `tick=0` y prueba de **permutación de posiciones iniciales** e índices de política para verificar que cualquier diferencia de conducta no procede de sesgo estructural de `id` o esquina. |
| **Ventaja física por número de generación** | El motor (`World`) no debe recibir ni consultar `generation`, `experiment_id` ni `candidate_id`. | Prueba de **invarianza al metadato de generación**: inyectar la misma secuencia `rawActions` con la misma semilla en dos instancias del motor (o corridas etiquetadas G0 vs G200) y exigir identidad exacta de estados, daños, eventos y `actions_sha256`. |
| **Dificultad reducida o victoria programada** | Comparar la configuración de escenario y dificultad de entrenamiento frente a la evaluación reservada. Cualquier variación de dificultad debe ser explícita y aprobada en currículo; la evaluación final corre siempre a dificultad nominal del objetivo. | Comprobar hashes de configuración del mundo en cada fase y validar que ninguna generación especial (`if generation == ...`) altera daño enemigo, spawn, hambre o victoria. |
| **Explotación de recompensas (*reward hacking*)** | Separar estrictamente `fitness` interno de entrenamiento respecto a métricas primarias (`waves_cleared`, `won`, `alive_end`, `all_alive_steps`). | Auditoría de divergencia: marcar alerta si `fitness` sube ≥20 % mientras `waves_cleared` o `alive_end` no mejoran o caen; detectar bucles de `rest`/`eat`/`wait`/`give_food` sin efecto (>50 % de ticks), o evasión pasiva sin recolectar/atacar. |
| **Fuga de evaluación reservada** | Las semillas de prueba final se generan con entropía del sistema (`secrets.randbits(32)`), sin reemplazo, y se custodian fuera de los manifiestos de entrenamiento. Compromiso SHA-256 publicado **antes** del entrenamiento confirmatorio. | Verificar **disjunción total** de semillas respecto a: (a) `train`, (b) `validation`, (c) `curriculum` si existe, (d) `0..99` técnicas, y (e) **todas** las semillas de `runs/piloto-001/` y `validation/pilot.json` + `casos-abiertos.json`. |
| **Máscaras de acción no comparables** | Si Darwin propone enmascarar acciones inviables en la salida de la política, debe documentarse explícitamente como restricción de interfaz de acción (nunca como heurística de selección inteligente) y **replicarse exactamente igual** en el comparador aleatorio enmascarado, manteniendo además el comparador aleatorio sin máscara. | Verificar que la máscara, si existe, deriva solo de precondiciones locales inmediatas y no usa información oculta ni objetivos tácticos; correr ambos comparadores aleatorios (`random_uniform` y `random_masked`). |
| **Fuga por currículo no separado** | Si se utiliza aprendizaje curricular (permitido por la sección 7), documentar niveles, criterio de transición y semillas por nivel. La validación de selección de campeón y la reserva final deben evaluarse siempre al nivel objetivo sin ayudas. | Reconstruir desde los registros qué nivel de currículo vio cada generación y comprobar que `validation` y `holdout` operan exclusivamente en dificultad y oleadas objetivo. |
| **Atribución falsa de causalidad / pensamiento** | La UI y el registro narrativo solo pueden narrar eventos reales emitidos por el motor y activaciones/pesos reales de la red. Prohibido atribuir "Alpha decidió sacrificarse" o "Beta planea emboscar". | Revisión textual y de esquema en UI: cada entrada del log referencia un evento/tick real; la red distingue explícitamente logits de probabilidades. |
| **Manipulación por curaduría visual** | El modo `MODO AUTOMÁTICO` y los ejemplos del informe deben marcar siempre `source: "replay"` y seleccionarse por reglas reproducibles (primera victoria, nuevo récord, primera entrega efectiva, o primer caso del manifiesto). | Verificar que cualquier victoria destacada en la UI o informe se reproduce bit a bit desde su checkpoint y semilla. |

---

### 2.3 Diseño de particiones, semillas y réplicas (campaña confirmatoria)

Para la evaluación científica final de la Iteración 002 se propone distinguir:

1. **Perfiles interactivos de usuario (UI):** Rápido, Estándar y Prolongado (valores finales propuestos por Darwin según benchmark real en i7-10750H). Sirven para exploración; sus métricas deben etiquetarse como `exploratorio` salvo que se ejecuten bajo protocolo congelado.
2. **Campaña confirmatoria congelada (Fase 5):** Sujeta a presupuesto de CPU acordado en Fase 2 antes de entrenar:
   - **Réplicas evolutivas:** **5 semillas independientes** (mínimo para inferencia de signos exacta unilateral `p = 1/32` con 5/5 diferencias positivas estrictas; si el coste medido en Fase 1/2 obliga a 3 réplicas, la inferencia quedará degradada a descriptiva y se declarará explícitamente como reserva).
   - **Entrenamiento:** Semillas base fijas y documentadas (preferiblemente un banco más grande o reevaluación rotatoria equilibrada / multi-semilla fija por generación para eliminar el ruido de 2 semillas observado en piloto 001).
   - **Validación (selección de campeón):** Conjunto fijo y disjunto (propuesta: 12–16 casos `base`), nunca reutilizado para gradiente ni mutación directa.
   - **Reserva independiente (bajo custodia de Sentinel):**
     - `known/base`: 16 casos nuevos (idealmente 32 si el benchmark de CPU lo permite en <10 min de evaluación total).
     - `generalization/sparse`: 8–16 casos nuevos.
     - `generalization/rush`: 8–16 casos nuevos.
     - **Dificultades adicionales (si Atlas incorpora `difficulty` en `World v2`):** 8 casos por nivel añadido no visto en entrenamiento (p. ej. `hard`, o `easy` como control de techo/factibilidad).
   - **Disjunción obligatoria:** Todas las semillas `uint32` serán únicas entre particiones, fuera de `0..99`, y disjuntas de cualquier semilla registrada en `piloto-001`.
   - **Congelación previa:** Antes de lanzar la campaña confirmatoria, Sentinel publicará `holdout_002.commitment.json` con la huella SHA-256 de la reserva y de la revisión del protocolo.

---

### 2.4 Comparadores obligatorios y escenarios de generalización

Todos los comparadores se evalúan sobre exactamente los mismos casos de la reserva, mismo `world_revision`, mismo horizonte `max_steps`, misma observación y mismo orden de agentes:

| Comparador | Descripción exacta | Transferencia al evaluar | Pregunta científica que responde |
| --- | --- | --- | --- |
| **Azar uniforme** | Elección uniforme independiente en cada tick y agente sobre todo el catálogo de acciones (incluidos inviables/muertos para fijar el flujo PCG64 + SeedSequence). | Sí | ¿Qué logra el espacio de acciones sin ningún aprendizaje? |
| **Azar enmascarado** *(condicional)* | Obligatorio **solo** si el modelo evaluado aplica máscara de viabilidad local en inferencia. Muestreo uniforme entre acciones viables. | Sí | ¿Cuánto de la mejora proviene solo de evitar acciones inválidas vs aprender a decidir? |
| **Generación 0 (inicial)** | Campeón o índice fijo predeterminado de G0 (antes de cualquier mutación/selección evolutiva posterior). | Sí | ¿Cuánto mejora el entrenamiento respecto a una red neuronal sin entrenar? |
| **Modelo seleccionado** | Único modelo elegido por réplica y brazo usando **exclusivamente** el criterio predefinido en `validation`. | Sí | Rendimiento principal de la política aprendida. |
| **Ablación de cooperación al evaluar** | Exactamente el mismo artefacto seleccionado, en los mismos casos, con `cooperation=False` (el índice `give_food` permanece, pero la transferencia no surte efecto y se registra como intento deshabilitado). | No | ¿Cuánto depende causalmente el rendimiento del modelo de poder compartir comida? |
| **Entrenamiento sin cooperación** *(donde aplique)* | Brazo reentrenado con `cooperation=False` desde la **misma población inicial** emparejada y bajo el **mismo presupuesto** efectivo (evaluaciones/generaciones/CPU). | No | ¿Puede el sistema aprender a sobrevivir igual o mejor sin disponer de transferencia? |
| **Referencia histórica piloto 001** *(opcional, controlada)* | Solo cuando se evalúe sobre `World v1` y el mismo protocolo de horizonte/dificultad; nunca mezclar resultados de `World v1` y `World v2` en la misma media sin aviso explícito. | Sí | ¿Cuánto progresó la Iteración 002 respecto al piloto 001 en igualdad de reglas? |

#### Escenarios y niveles de generalización
- **`base` (familia conocida):** Mismas reglas de distribución que entrenamiento/validación, semillas inéditas.
- **`sparse` (escasez):** Mitad de nodos de recursos (o regla equivalente parametrizada en `World v2`), prueba si los agentes aprendieron a buscar y compartir bajo presión de hambre.
- **`rush` (presión enemiga):** Mayor densidad/frecuencia de enemigos, prueba resistencia táctica y supervivencia de equipo.
- **Dificultades adicionales (si se incorporan en `World v2`):** Evaluar cada nivel por separado (`easy`, `normal`, `hard` u otros definidos en Fase 2), sin promediar niveles heterogéneos como si fuesen el mismo escenario.
- **Alineamiento de RNG exógeno:** Si `World v2` separa subflujos de azar (`rng_layout`, `rng_enemies`, `rng_resources`), verificar mediante prueba unitaria que añadir enemigos en `rush` ya no altera la posición inicial ni los recursos de `base`. Si se mantiene un único generador como en `v1`, declarar explícitamente que las comparaciones entre familias describen distribuciones distintas y los contrastes emparejados válidos son intra-familia.

#### Regla confirmatoria de mejora y reporte de negativos
- **Contraste primario:** Diferencia emparejada `Seleccionado − Azar uniforme` en media de oleadas completadas en `known/base`, calculada por réplica.
- **Criterio confirmatorio (con 5 réplicas):** 5 de 5 réplicas con diferencia estrictamente positiva (`p = 1/32` unilateral exacta de signos) y media de diferencias `≥ +0,5` oleadas. Los empates no cuentan como positivos.
- **Secundarios:** Contrastes emparejados `Seleccionado − G0`, `Seleccionado − Azar enmascarado` (si aplica), `Seleccionado − Ablación al evaluar` y `Reentrenado sin coop. − Ablación al evaluar`, informados por réplica (mediana, mínimo, máximo) y por familia.
- **Caída de generalización:** Reportar `Media(familia nueva) − Media(base)` por brazo y réplica, más tasa de victorias en cada familia.
- **Datos faltantes o cortados:** No descartar silenciosamente. Si una corrida se detiene por límite de CPU/pared/pasos, informar siempre `válidos / previstos`, presupuesto efectivo e intervalo extremo de tasa de victorias `[victorias / previstos, (victorias + ausentes) / previstos]`.

---

### 2.5 Definición exacta de métricas científicas (Laboratorio Científico e informe final)

Todas las métricas mostradas en la UI deben proceder de datos reales medidos y llevar junto al gráfico una explicación breve en lenguaje sencillo (significado + origen: entrenamiento, validación o evaluación independiente).

| Métrica | Definición / fórmula exacta | Unidad y rango | Nivel y procedencia | Explicación breve sugerida para la UI |
| --- | --- | --- | --- | --- |
| **Fitness medio** | Media aritmética de la puntuación interna de aptitud sobre todos los equipos evaluados en la generación `g`. | Adimensional (escala explícita según `fitness_fn`) | Por generación (`training`) | Puntuación media que usó el entrenador para ordenar a los equipos de esta generación. |
| **Mejor fitness** | Máximo `fitness` observado entre los candidatos de la generación `g` (registrar aparte el campeón reevaluado en `validation`). | Adimensional | Por generación (`training`) | Puntuación del mejor equipo de la generación; no garantiza por sí sola que generalice. |
| **Oleadas superadas** | `waves_cleared` (entero `0..W_target`) y progreso continuo `waves_cleared + wave_fraction`. En extinción exacta en frontera de oleada (`tick % fase_total == 0` con 0 vivos), no se cierra esa oleada y `wave_fraction = (fase_total - 1) / fase_total`. | Oleadas (`0..W_target`) | Episodio, media por gen., familia y partición | Cuántas oleadas completas resistió el equipo antes de caer o terminar el tiempo. |
| **Tasa de victorias** | `wins / valid` donde `won = (waves_cleared == W_target) and (alive_end == 4)`. Reportar siempre `wins/valid`, `valid/planned` e intervalo `[wins/planned, (wins+missing)/planned]`. | % (`0–100 %`) o fracción | Generación (`val`) y reserva | Porcentaje de partidas donde los cuatro protagonistas completan todas las oleadas con vida. |
| **Supervivientes finales** | `alive_end` (`0..4` agentes con `hp > 0` al final) y `all_alive_steps` (ticks donde siguen vivos los 4). | Agentes (`0..4`) / ticks | Episodio, media por gen. y familia | Cuántos protagonistas siguen en pie al terminar la partida y cuánto tiempo duró el equipo completo. |
| **Duración de las partidas** | `steps` hasta `done=True`, desglosado por `end_reason` (`victory`, `horizon`, `extinction`, `stopped`/`error`). | Ticks (`1..max_steps`) | Episodio y media/mediana | Cuántos pasos duró cada partida y por qué motivo terminó. |
| **Diversidad poblacional** | **Genotípica:** media de distancia L2 (y coseno opcional) entre pares de vectores de parámetros de la población `P` (o muestreo fijo si `P > 64`, declarado) y fracción de genotipos únicos (hash de pesos). **Fenotípica (recomendada):** entropía de Shannon media de las distribuciones de acciones entre equipos. | L2 ≥ 0; % únicos (`0–100 %`); entropía `0..log2(K)` | Por generación (`population`) | Mide qué tan distintos son los equipos entre sí; si cae a casi cero, el entrenamiento se estanca. |
| **Frecuencia de acciones** | Para cada acción `a`: `attempted[a]`, `applied[a]`, `no_effect[a] = attempted[a] - applied[a]`, y tasas normalizadas por `live_ticks` (y por agente). | Recuento y % | Episodio, agente, gen. y brazo | Qué acciones intentan los personajes y qué porcentaje realmente funciona o se desperdicia. |
| **Causas de muerte** | Conteo de eventos `death` sobre agentes clasificado por `actor`: `enemy` (ataque de lobo/enemigo, con `enemy_kind` si existe), `hunger` (`actor=None` y hambre=100), `other` si el motor añade causas. Incluir `first_death_tick` (censurado al tick final si nadie murió). | Recuento, % y tick | Agente, episodio, gen. y reserva | Qué mató a cada protagonista y en qué momento cayó el primero del equipo. |
| **Recursos compartidos** | `give_attempts`, `give_effective` (eventos `give`), `food_given` (suma de `payload.amount`), tasa de éxito `give_effective / give_attempts`, más contexto previo (`donor_food`, `recipient_food`, `recipient_hunger`). | Recuento, unidades y % | Episodio, par donante→receptor, gen. | Veces que intentaron pasar comida, entregas reales logradas y si el receptor realmente la necesitaba. |
| **Interacciones entre protagonistas** | Matriz `4×4` de entregas efectivas `donor → recipient`, distancia Manhattan media entre agentes vivos, coocurrencia adyacente (`d ≤ 1`) y, si el motor lo expone, foco de daño compartido sobre un mismo enemigo (`damage` a mismo `enemy.id` en la misma ventana/oleada). | Recuento, celdas y tasa/100 ticks | Episodio, par de agentes y brazo | Cómo se relacionan físicamente y con recursos Alpha, Beta, Gamma y Delta. |
| **Rendimiento entrenamiento vs evaluación** | Curva lado a lado de `train` (score del campeón / media poblacional), `validation` (campeón) y puntos finales `holdout` (con barras de dispersión entre réplicas). Brecha `train − val`. | Oleadas / `auxiliary` / % | Por generación y cierre | Permite detectar si el equipo aprende de verdad o solo memoriza las partidas de entrenamiento. |
| **Comparación vs azar** | Diferencia `modelo − azar` sobre exactamente los mismos casos y familia (`mean_delta_waves`, `delta_win_rate`, `% no_effect`). | Δ oleadas / pp | Validación / reserva | Muestra cuánto aporta el entrenamiento frente a elegir acciones al azar. |
| **Rendimiento de cómputo** | `steps_per_second`, `episodes_per_second`, `cpu_seconds`, `wall_seconds`, `peak_rss_mb`, `workers`. | Tasa, s, MB | En vivo y resumen de corrida | Velocidad real del entrenamiento en este ordenador y recursos usados. |

#### Regla científica obligatoria: distinguir coincidencia de cooperación aprendida

Ni en la UI ni en el informe científico se puede etiquetar una entrega de comida como **"cooperación aprendida"** sin contrastar **los cuatro criterios** siguientes:

1. **Superación de línea base:** Tasa de entregas efectivas contextuales superior a `Azar uniforme` (y distinta en frecuencia/efecto a `G0`), normalizada por `live_ticks` y oportunidades disponibles (p. ej. ticks con `donor.food > 0`, `recipient.food < cap` y distancia `d ≤ 1`).
2. **Sensibilidad al estado (necesidad):** Diferencia estadísticamente o descriptivamente clara en la probabilidad condicionada de entregar cuando el receptor tiene necesidad real (p. ej. `recipient.hunger ≥ 50` o `recipient.food == 0` y `donor.food ≥ 2`) frente a entregas sin necesidad (como las del tick 2 con hambre 1/100 en piloto 001).
3. **Estabilidad entre réplicas:** El patrón se repite en la mayoría de réplicas independientes y no en un único episodio aislado.
4. **Impacto causal en ablación:** La comparación emparejada `Seleccionado (coop=True) − Ablación (coop=False)` muestra una ganancia consistente en `waves_cleared`, `alive_end` o `won` (y/o el brazo reentrenado sin cooperación no iguala ese rendimiento con el mismo presupuesto).

Si solo se cumplen 1 o 0 criterios, la etiqueta correcta en UI/informe es **"Transferencia ocasional / coincidencia observada (cooperación aprendida no demostrada)"**.

---

### 2.6 Plan de validación funcional y visual independiente (Criterios de aceptación Sección 12)

En la Fase 5, Sentinel ejecutará pruebas automatizadas de API/integridad **y** probará la aplicación real en Windows y navegador (además de revisar las capturas reales aportadas por Prism), cubriendo uno a uno todos los criterios de aceptación:

| ID | Criterio (Sección 12) | Método de verificación independiente de Sentinel | Evidencia exigida para aprobar |
| --- | --- | --- | --- |
| **UX-01** | Abrir fácilmente desde Windows | Ejecutar el lanzador (`Abrir.cmd` o equivalente) en Windows desde la carpeta del proyecto (y luego desde la copia descomprimida del ZIP en Fase 6). Comprobar puerto libre, apertura automática en navegador y mensaje claro ante falta de dependencias. | Log de arranque, código de salida, URL activa en `127.0.0.1` sin errores en consola/red. |
| **UX-02** | Menú principal comprensible | Navegar al inicio sin usar terminal. Comprobar las 6 opciones (Nuevo experimento, Continuar entrenamiento, Ver simulaciones anteriores, Laboratorio científico, Informes, Configuración), presencia de escena animada del mundo y ausencia de jerga técnica excesiva en portada. | Captura real + checklist de navegación y comprensión para usuario no técnico. |
| **UX-03** | Iniciar entrenamiento sin consola | Desde `Nuevo experimento`, probar un preset (`Experimento rápido`) y configuración personalizada (nombre, generaciones, población, oleadas, cooperación, escenario, dificultad, semilla opcional). Verificar que la estimación de duración aparece cuando hay datos reales y que los hiperparámetros avanzados están en panel desplegable con explicaciones breves. | ID de experimento creado en `runs/exp-<id>/` y primeras generaciones registradas solo desde la UI. |
| **UX-04** | Observar a los 4 protagonistas | Verificar que el mundo ocupa ~75–80 % del área en escritorio, que `Alpha`, `Beta`, `Gamma` y `Delta` son visualmente distinguibles (sin círculos/cuadrados genéricos), con animaciones coherentes y sin decoración engañosa (sin obstáculos ni recursos falsos). | Cotejo visual contra estado JSON del tick + capturas en preparación y ataque. |
| **UX-05** | Acelerar, pausar y reanudar | Probar controles de velocidad, pausa, reanudación, detener y guardar, reiniciar con confirmación, zoom, pan, seguir personaje, pantalla completa y ocultar UI. Comprobar explícitamente que **pausa visual ≠ pausa de entrenamiento** (en pausa visual, el entrenamiento continúa si sigue activo; en pausa de entrenamiento, no avanzan generaciones). | Registro de `generation` y `steps` en backend antes/después de pausar solo la reproducción vs pausar el entrenamiento. |
| **UX-06** | Distinguir repetición de directo | Probar los 4 modos: `EN DIRECTO`, `MEJOR EQUIPO`, `ENTRENAMIENTO RÁPIDO`, `MODO AUTOMÁTICO`. Confirmar indicador inequívoco `source: "live"` vs `source: "replay"` (más tipo de replay/hito), y verificar que en `ENTRENAMIENTO RÁPIDO` los ticks/s crecen frente a renderizar cada tick y las métricas siguen actualizándose. | Capturas de los 4 modos + comparación de rendimiento (`steps_per_second`) y validación del campo `source` en API/WS. |
| **UX-07** | Consultar progreso del entrenamiento | Confirmar visibilidad en pantalla principal de: generación actual/prevista, oleada, fase, supervivientes vivos, récord histórico, equipo visualizado, estado, tiempo transcurrido y barra de progreso real. | Cotejo exacto contra `metrics.jsonl` / endpoint de estado en un instante dado. |
| **UX-08** | Seleccionar e inspeccionar protagonistas | Clic en `Alpha`, `Beta`, `Gamma`, `Delta`. Verificar panel resumen (retrato, salud, hambre, energía, acción, estado vital) e inspector completo (inventario, recursos obtenidos, enemigos eliminados, daño causado/recibido, recursos compartidos, historial de acciones, información sensorial, decisiones neuronales, acceso a la red). Confirmar ausencia de pensamientos/sentimientos inventados. | Cotejo tick a tick de cada campo del inspector contra snapshot/evento del motor. |
| **UX-09** | Red neuronal con pesos y logits reales | Abrir el visualizador neuronal de un protagonista en un tick concreto. Verificar capas de entrada, ocultas y salida, activaciones, pesos de conexiones, acción seleccionada y evolución entre generaciones (si disponible). **Distinguir claramente logits (puntuaciones sin normalizar) de probabilidades (`softmax`)**. Recalcular independientemente el forward pass desde `params.npz` + `obs` y comparar. | Diferencia numérica `≤ 1e-6` rel / `1e-7` abs (o la tolerancia fijada en Fase 2) y misma acción `argmax`. |
| **UX-10** | Comparar generaciones visualmente | Abrir la vista de comparación sincronizada (p. ej. G0 vs última generación, entrenado vs azar, cooperación ON vs OFF). Comprobar que ambos lados usan **la misma semilla y escenario**, reproducción sincronizada, pausa/avance tick a tick y métricas comparadas consistentes con el motor. | Verificación de `seed`, `scenario_id`, `actions_sha256` y estados alineados en ambos paneles. |
| **UX-11** | Guardar, cerrar y recuperar entrenamiento | Pausar/detener un entrenamiento a mitad (p. ej. gen. 5 de 12), **cerrar realmente el proceso del servidor**, reiniciarlo, abrir `Continuar entrenamiento` y reanudar. Verificar que continúa en gen. 6 sin perder historial, población ni determinismo. | Comparación de continuidad de `generation`, hashes de población/RNG y resultado final vs ejecución sin cierre (en modo determinista). |
| **UX-12** | Experiencia visual coherente y profesional | Inspeccionar todas las pantallas y capturas reales en resoluciones de escritorio estándar (p. ej. 1366×768 y 1920×1080): sin textos truncados, sin solapamientos, contraste legible, registro de eventos en lenguaje natural sin spam y documentación de origen/licencia de los assets gráficos (cero consumo de créditos OpenBot). | Revisión de capturas + inventario/licencias de assets + prueba offline sin red externa. |
| **UX-13** | Coherencia UI–disco y métricas reales | Para cada gráfica del Laboratorio Científico y del informe generado, cotejar puntos seleccionados contra los archivos en disco (`metrics.jsonl`, `run.json`, `resultados.json`) y confirmar que incluye `piloto-001` en solo lectura sin alterar sus 79 hashes. | Script de verificación cruzada API/disco con 0 discrepancias + verificación final de `runs/piloto-001/freeze.json`. |
| **UX-14** | Evaluación independiente del aprendizaje | Ejecutar `evaluate` independiente sobre la reserva virgen congelada de Iteración 002 con todos los comparadores obligatorios y repetir la ejecución para verificar determinismo byte a byte. | Informe científico final + `episodios.jsonl` + `resultados.json` + acta de apertura. |

**Criterio de fallo bloqueante en validación:** Cualquier simulación en repetición presentada como `EN DIRECTO`, pérdida de progreso al cerrar y recuperar un entrenamiento, divergencia entre valores mostrados en UI y archivos en disco, alteración de `runs/piloto-001/`, dependencia externa/crédito no autorizado o lógica hardcodeada en protagonistas implicará veredicto `RECHAZADO` hasta su corrección y revalidación completa.

---

## 3. Requisitos de trazabilidad, checkpoints y congelación para Atlas y Darwin (antes de Fase 5)

Antes de que Sentinel pueda abrir la reserva de la Iteración 002 y emitir la validación final en Fase 5, Atlas y Darwin deben entregar los artefactos siguientes con contratos congelados y estables.

### 3.1 Estructura de almacenamiento por experimento (`runs/exp-<id>/`)

Se recomienda una estructura compacta (sin guardar trazas frame a frame de todas las partidas de entrenamiento, cumpliendo la sección 8 de la especificación):

```text
runs/exp-<id>/
  manifest.json            # Metadatos, versiones, estado, entorno y hashes de código
  config.json              # Configuración completa (escenario, dificultad, hiperparámetros, fitness, currículo)
  metrics.jsonl            # 1 línea JSON por generación completada (métricas exactas de 2.5)
  events_highlights.jsonl  # Hitos relevantes reales (primera entrega, récords, primera victoria, cortes)
  checkpoints/
    latest.json            # Puntero atómico al último checkpoint completo y su SHA-256
    gen-XXXX/
      population.npz       # Pesos de TODOS los equipos de la población (no solo el campeón)
      rng_state.json       # Estado serializado exacto del RNG evolutivo (y currículo si aplica)
      state.json           # Gen completada, linaje (parent_id, origin), índices, mejores históricos, CPU/pared acum.
  champions/
    gen-XXXX/
      manifest.json        # Contrato de modelo (world_revision, obs/action_names, arquitectura, activation, sha256)
      params.npz           # Pesos float32 del campeón de esa generación (cadencia configurable + G0 + mejor global)
  replays/                 # Muestras ligeras bajo demanda o hitos (opcional, nunca todas las partidas)
    <replay_id>.json
  freeze.json              # Huellas SHA-256 de todos los artefactos inmutables de la corrida (al congelar)
```

### 3.2 Requisitos obligatorios de `config.json` / `manifest.json` (Atlas + Darwin)

- Identificador único `experiment_id`, `run_kind` (`"interactive"`, `"benchmark"`, `"confirmatorio"`).
- Versiones explícitas: `schema_version`, `world_revision` (p. ej. `"v2"`, manteniendo `"v1"` intacto para `piloto-001`), `observation_version`, `action_version`, `model_format`.
- Definición exacta de `obs_names`, `action_names`, `hidden_sizes`, activaciones (`hidden_activation`, `output_activation`), regla de selección (`argmax_first` o estocástica con temperatura/semilla documentada) y existencia/regla de máscara de viabilidad si se adopta.
- Función de `fitness` completa (nombre, versión y coeficientes numéricos exactos).
- Política de currículo (si existe): tabla de niveles, condiciones de cambio y garantía de que `validation` y `holdout` usan dificultad objetivo.
- Semillas y particiones: `evolution_seed`, `train_seeds` (o generador/agenda determinista por generación), `validation_seeds`, algoritmo RNG (`PCG64`, `SeedSequence`, `spawn_key`).
- `cooperation` efectivo (booleano), `scenario_id`, `difficulty`, `waves_target`, `max_steps`.
- Entorno y reproducibilidad: versiones de Python, NumPy, Torch, Numba, FastAPI, Uvicorn, OS, CPU, RAM, hilos configurados (`OMP_NUM_THREADS`, etc.) y **SHA-256 de los archivos fuente** de `world/`, `learning/` y `server/` usados al lanzar el experimento.
- Para cada generación `g`, `source_sha256` o revisión debe permitir detectar si el código cambió al reanudar un entrenamiento (en cuyo caso advertir o rechazar la reanudación incompatible).

### 3.3 Requisitos de checkpoints reanudables (Darwin + Atlas)

1. **Escritura atómica:** Todo checkpoint, `metrics.jsonl` (append + flush seguro) y `manifest.json` debe escribirse vía archivo temporal `.tmp` + `replace` en el mismo directorio, evitando corrupción si el usuario cierra la aplicación abruptamente.
2. **Completitud para reanudar:** Guardar `population.npz` con **todos** los equipos (no solo élites), `parent_id`/linaje, estado del RNG evolutivo (y estado de evaluación de semillas), acumulados de `cpu_seconds`, `wall_seconds`, `steps` y `best_so_far`.
3. **Verificación de integridad:** Cada checkpoint incluye `population_sha256` y `state_sha256`; al cargar, el backend valida compatibilidad de `world_revision`, `obs_names`, `action_names` y arquitectura.
4. **Criterio de no pérdida:** Detener y reanudar una corrida determinista en generación `k` debe producir métricas y `params_sha256` idénticos (o dentro de la tolerancia documentada si hay multiproceso no determinista, en cuyo caso explicarlo en Fase 2) respecto a una ejecución continua.

### 3.4 Requisitos de contrato de trazas, streaming y comparación (Atlas + Prism)

Para que Sentinel pueda auditar automáticamente los datos del visor y la API:

- **Frame canónico (`tick = 0` inicial + `tick = 1..T`):**
  - `tick == 0`: estado inicial sin eventos y con los 4 agentes vivos (`Alpha`..`Delta`, IDs `0..3`).
  - `tick > 0`: estado posterior al paso; cada decisión del agente contiene `observedTick` (`tick - 1`), `rawAction` (siempre los 4 índices crudos, incluidos agentes muertos), `resolution` (`"applied"` o `"no_effect"`), `reason` (`null`, `"boundary"`, `"energy"`, `"unavailable"`, `"empty"`, `"full"`, `"disabled"`, etc.), y opcionalmente `neural` (`h1`, `h2`, `logits`, y si se expone `probs`, etiquetadas como softmax/probabilidades distintas de `logits`).
  - **Eventos estructurados:** `gather`, `depleted`, `eat`, `damage`, `death` (con `actor` y causa explícita: `"enemy"` / `"hunger"` / etc.), `give_attempt`, `give` (`amount` y saldos previos o reconstruibles desde `tick - 1`), `spawn`, `retreat`, `wave_end`, `end`.
  - **Contadores por agente (sin alterar física):** `gathered`, `kills`, `damage_dealt`, `damage_taken`, `shared_given`, `shared_received`, `death_cause`, `death_tick`.
  - **Hash canónico de acciones:** `actions_sha256` (little-endian `int32` de los 4 `rawAction` por tick, compatible con la lógica de `learning/evaluation.py`).
- **Etiquetado obligatorio de origen en API / WebSocket:**
  - Todo paquete visual debe incluir `source: "live" | "replay"` y, si es `"replay"`, `replayKind: "best_team" | "auto_highlight" | "history" | "comparison"`.
- **Endpoint/función de evaluación determinista para comparación sincronizada:**
  - Dado `(model_a, model_b, scenario_id, seed, difficulty, waves_target, cooperation_a, cooperation_b)`, ambas ejecuciones deben compartir exactamente la semilla y estado inicial y devolver trazas alineadas por tick más `actions_sha256` de cada lado.
- **API de solo lectura de auditoría (o acceso directo en disco):**
  - Permitir listar experimentos, leer `manifest.json`, `config.json`, `metrics.jsonl`, cargar campeones y consultar `runs/piloto-001/` sin alterar bytes.

### 3.5 Artefactos de congelación previos a la validación final (Fase 5)

Antes de solicitar la apertura de la reserva de la Iteración 002 y la evaluación final de Sentinel:

1. **Verificación de `runs/piloto-001/`:** Confirmar los 79 SHA-256 intactos (`freeze.json` = `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af`).
2. **Congelación de código y contratos (`docs/ARQUITECTURA_002.md`, `docs/APRENDIZAJE_002.md`, `docs/PROTOCOLO_002.md`):** Versiones definitivas de `World v2`, arquitectura neuronal, fitness, currículo (si existe), presets de UI y contrato API/WS.
3. **Compromiso de reserva (`validation/holdout_002.commitment.json`):** Generado y publicado por Sentinel *antes* de ejecutar la campaña confirmatoria final.
4. **Manifiesto de candidatos congelados (`validation_candidates.json`):** Rutas exactas, `generation`, `candidate_id` y `params_sha256` de cada modelo `G0`, `seleccionado` (con cooperación) y `reentrenado` (sin cooperación) por cada réplica de la campaña confirmatoria, junto con `runs/<exp>/freeze.json` completo.
5. **Evidencia de rendimiento y límites:** Resumen real de `cpu_seconds`, `wall_seconds`, `steps`, `peak_rss_mb`, `stop_reason` y motivo de cualquier corrida interrumpida.
6. **Paquete de capturas reales y licencias (Prism):** Capturas actuales de Menú principal, Nuevo experimento, Simulación en directo (indicando modo), Inspector y Red neuronal, Laboratorio Científico, Comparación de dos generaciones, Simulaciones anteriores, Informes y Configuración; más documento de procedencia/licencia de assets y confirmación de 0 créditos adicionales.
7. **Pruebas técnicas previas en verde:** Suite de `world`, `learning`, `server`, `visual` y `test_world` v1 pasando antes de abrir la reserva.

---

## 4. Decisiones abiertas para cerrar en Fase 2

Para evitar ambigüedades antes de implementar en Fase 3, Fase 2 deberá acordar y congelar por escrito:

1. **Revisión de `world` (`v1` vs `v2`):** Qué cambios exactos propone Darwin sobre observación (radio de visión, normalización, sensores adicionales), si se mantiene compatibilidad total con `World v1` para reproducir `piloto-001`, y si `World v2` separa subflujos de RNG para alinear `base`/`sparse`/`rush`.
2. **Regla de selección e inferencia:** ¿Permanece `argmax_first` o se introduce política estocástica / ruido en exploración / máscara de acciones inviables? (Determina si hace falta comparador `Azar enmascarado` y tolerancia numérica de replay).
3. **Parámetros de fitness y currículo:** Fórmula exacta de fitness, justificación científica de cada término y criterio de parada anti-reward-hacking.
4. **Dimensiones exactas de la campaña confirmatoria:** Presupuesto de CPU/pared realista tras el benchmark de Darwin en i7-10750H (32–64 equipos, 100–500 generaciones si es viable, y número final de réplicas y casos reservados).
5. **Esquema JSON definitivo de `metrics.jsonl`, `checkpoints/` y `WS/SSE`** para automatizar los scripts de auditoría independiente de Sentinel antes de llegar a Fase 5.
