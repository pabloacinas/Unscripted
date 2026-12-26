# UNSCRIPTED — ITERACIÓN 002
## Rediseño integral de la experiencia visual, entrenamiento en tiempo real y evolución neuronal

Atlas, hemos finalizado y revisado el piloto 001 de Unscripted.

Quiero que asumas nuevamente el liderazgo del equipo y coordines una segunda iteración completa del proyecto junto con Darwin, Prism y Sentinel.

Lee íntegramente estas instrucciones antes de comenzar y delega las responsabilidades utilizando las herramientas reales de colaboración de OpenBot.

# 1. FEEDBACK DEL USUARIO

La infraestructura técnica y científica del piloto 001 constituye una buena base para continuar el proyecto.

Sin embargo, después de ejecutar la aplicación, he encontrado varios problemas fundamentales:

- La interfaz es extremadamente poco intuitiva.
- Resulta difícil comprender qué está ocurriendo.
- Existe demasiada terminología científica y técnica en la pantalla principal.
- No queda claro qué significan los diferentes experimentos, generaciones y condiciones.
- La experiencia visual resulta insuficiente.
- No puedo iniciar un entrenamiento directamente desde la aplicación.
- No puedo observar cómo los protagonistas aprenden durante el entrenamiento.
- La aplicación funciona principalmente como un reproductor de experimentos previamente exportados.
- El piloto experimental es demasiado pequeño para observar una evolución significativa.

El objetivo original es desarrollar un laboratorio interactivo de inteligencia artificial que tenga la apariencia y experiencia de usuario de un videojuego de supervivencia profesional.

Quiero poder abrir la aplicación, iniciar un experimento, observar a los personajes, acelerar el tiempo y comprobar cómo evolucionan sus comportamientos generación tras generación.

La experiencia debe ser comprensible incluso para una persona sin conocimientos de machine learning.

# 2. ORGANIZACIÓN DEL EQUIPO

Mantendremos los cuatro agentes existentes y sus especialidades.

## ATLAS — Arquitectura, simulación y coordinación

Responsabilidades:

- Liderar esta iteración.
- Analizar la implementación existente.
- Diseñar la nueva arquitectura de integración.
- Implementar la comunicación entre entrenamiento y frontend.
- Implementar la gestión de experimentos desde la interfaz.
- Mantener y mejorar el motor de simulación.
- Definir los contratos de comunicación entre componentes.
- Coordinar e integrar el trabajo del resto de agentes.
- Garantizar una ejecución sencilla de la aplicación en Windows.

## DARWIN — Inteligencia artificial y entrenamiento

Responsabilidades:

- Auditar el algoritmo de aprendizaje existente.
- Investigar por qué las políticas neuronales seleccionadas han obtenido resultados inferiores al azar.
- Revisar observaciones, acciones, recompensas, fitness, selección, mutaciones y arquitectura neuronal.
- Diseñar experimentos para identificar las causas del problema.
- Implementar entrenamiento configurable y de mayor duración.
- Optimizar el rendimiento en CPU.
- Incorporar persistencia y recuperación de entrenamientos.
- Generar métricas de aprendizaje en tiempo real.
- Evaluar enfoques alternativos si el algoritmo actual resulta insuficiente.

## PRISM — Dirección artística, frontend y experiencia de usuario

Responsabilidades:

- Rediseñar completamente la interfaz.
- Crear una identidad visual propia para Unscripted.
- Mejorar radicalmente la representación gráfica del mundo.
- Diseñar personajes, sprites, escenarios, elementos ambientales y animaciones.
- Implementar los controles y menús.
- Implementar la visualización gráfica del entrenamiento.
- Revisar visualmente todas las pantallas mediante capturas y pruebas reales.
- Garantizar una experiencia intuitiva, atractiva y profesional.

Prism tiene libertad creativa para sustituir completamente el frontend actual si lo considera necesario.

## SENTINEL — Investigación, auditoría y control de calidad

Responsabilidades:

- Definir el protocolo experimental de esta iteración.
- Verificar que el aprendizaje es real.
- Detectar comportamientos artificiales y explotación de recompensas.
- Diseñar pruebas de generalización y comparación.
- Validar la experiencia de usuario.
- Ejecutar pruebas funcionales y visuales independientes.
- Analizar los resultados.
- Elaborar el informe científico final.
- Emitir un veredicto independiente sobre la implementación.

Sentinel mantendrá su independencia de criterio y no modificará directamente los componentes que esté auditando.

# 3. CONSERVACIÓN DEL PILOTO ORIGINAL

Preservad íntegramente el piloto 001, sus modelos, resultados, registros y conclusiones.

No sobrescribáis evidencias experimentales anteriores.

Utilizad el piloto como referencia para determinar qué ha mejorado en esta segunda iteración.

Podéis refactorizar o sustituir componentes de la aplicación siempre que mantengáis la posibilidad de consultar y reproducir los experimentos anteriores.

# 4. REDISEÑO DE LA EXPERIENCIA DE USUARIO

La aplicación debe reorganizarse alrededor de las siguientes pantallas.

## 4.1. Menú principal

Crear un menú principal con identidad visual propia, inspirado en la presentación de un videojuego de supervivencia.

Debe incluir:

- Nuevo experimento.
- Continuar entrenamiento.
- Ver simulaciones anteriores.
- Laboratorio científico.
- Informes.
- Configuración.

Incorporar un fondo visual atractivo, preferentemente una escena animada del propio mundo de supervivencia.

Evitar una apariencia genérica de dashboard empresarial o una sucesión de tarjetas sin personalidad.

El usuario debe comprender inmediatamente qué puede hacer.

## 4.2. Nuevo experimento

Crear una pantalla sencilla para configurar e iniciar un entrenamiento.

Configuración básica:

- Nombre del experimento.
- Número de generaciones.
- Tamaño de la población.
- Número de oleadas.
- Cooperación activada o desactivada.
- Escenario.
- Dificultad.
- Semilla aleatoria opcional.

Proporcionar configuraciones predefinidas:

- Experimento rápido.
- Experimento estándar.
- Experimento prolongado.
- Configuración personalizada.

Darwin deberá determinar valores razonables para estos perfiles mediante pruebas de rendimiento reales.

Mostrar una estimación de duración cuando existan datos suficientes para calcularla.

La configuración avanzada deberá encontrarse en un panel desplegable independiente:

- Tasa de mutación.
- Elitismo.
- Función de fitness.
- Arquitectura neuronal.
- Parámetros de selección.
- Límites de procesamiento.
- Otros hiperparámetros relevantes.

Incluir explicaciones comprensibles para cada parámetro.

El entrenamiento debe poder comenzar pulsando un único botón, sin necesidad de ejecutar comandos manualmente.

## 4.3. Simulación en directo

Esta es la pantalla más importante de toda la aplicación.

El mundo de supervivencia debe ocupar aproximadamente entre el 75 % y el 80 % del espacio disponible en escritorio.

La interfaz debe priorizar la observación de los protagonistas y sus interacciones.

Incluir como mínimo:

- Generación actual.
- Generaciones previstas.
- Oleada actual.
- Fase de preparación o ataque.
- Número de supervivientes vivos.
- Récord histórico de oleadas.
- Equipo que se está visualizando.
- Estado del entrenamiento.
- Tiempo transcurrido.
- Progreso real del experimento.

### Controles

- Iniciar.
- Pausar.
- Reanudar.
- Detener y guardar.
- Reiniciar con confirmación.
- Control de velocidad.
- Zoom.
- Desplazamiento de cámara.
- Seguimiento de personajes.
- Pantalla completa.
- Ocultar interfaz.

Diferenciar claramente entre pausar la reproducción visual y pausar el entrenamiento.

### Modos de observación

Implementar los siguientes modos:

1. EN DIRECTO

Visualizar una simulación que esté siendo ejecutada actualmente por el motor.

2. MEJOR EQUIPO

Reproducir automáticamente al mejor equipo de cada generación finalizada.

3. ENTRENAMIENTO RÁPIDO

Ejecutar el entrenamiento a la máxima velocidad razonable sin renderizar todas las partidas, manteniendo actualizadas las métricas.

4. MODO AUTOMÁTICO

Seleccionar y reproducir acontecimientos relevantes del entrenamiento, indicando siempre cuándo se trata de una repetición.

El renderizado no debe limitar innecesariamente la velocidad de entrenamiento.

Nunca presentar una reproducción anterior como si fuera una simulación en directo.

## 4.4. Panel de protagonistas

Los cuatro protagonistas deberán tener identidades visuales fácilmente reconocibles.

Sus nombres serán:

- Alpha.
- Beta.
- Gamma.
- Delta.

Cada uno tendrá una apariencia original y diferenciada, manteniendo capacidades iniciales equivalentes.

No asignar profesiones ni roles predefinidos.

Mostrar de forma resumida:

- Retrato.
- Salud.
- Hambre.
- Energía.
- Acción actual.
- Estado vital.

Al seleccionar un personaje se abrirá un inspector detallado con:

- Inventario.
- Recursos obtenidos.
- Enemigos eliminados.
- Daño causado y recibido.
- Recursos compartidos.
- Historial de acciones.
- Información sensorial.
- Decisiones neuronales.
- Acceso a la visualización de su red neuronal.

Evitar atribuir pensamientos, sentimientos o intenciones que no puedan deducirse de los datos disponibles.

## 4.5. Registro de acontecimientos

Sustituir los mensajes técnicos de la vista principal por acontecimientos narrados en lenguaje natural.

Ejemplos:

- Alpha ha encontrado alimento.
- Beta está descansando.
- Gamma ha compartido comida con Alpha.
- Delta ha sido atacado.
- Comienza la cuarta oleada.
- El equipo ha superado su récord anterior.
- Ha finalizado la generación.

Estos acontecimientos deben proceder exclusivamente de eventos reales del simulador.

Resaltar visualmente acontecimientos especialmente relevantes, como la primera colaboración observada, nuevos récords o la primera victoria.

Evitar saturar la pantalla con mensajes repetitivos.

# 5. DIRECCIÓN ARTÍSTICA

La parte gráfica es una prioridad fundamental de esta iteración.

Quiero que Unscripted resulte entretenido de observar incluso cuando el usuario no esté consultando estadísticas.

La dirección artística propuesta es:

- Vista cenital 2D o ligeramente isométrica.
- Pixel art detallado y de alta calidad.
- Ambientación de supervivencia adulta.
- Estética postapocalíptica ligeramente tétrica.
- Paleta de colores coherente.
- Iluminación ambiental.
- Vegetación, caminos, rocas y elementos decorativos.
- Personajes de proporciones adecuadas respecto al entorno.
- Animaciones de movimiento, descanso, combate y recolección.
- Efectos visuales discretos.
- Transiciones fluidas entre estados.

Evitar:

- Personajes representados mediante simples círculos o cuadrados.
- Gráficos infantiles.
- Mapas excesivamente vacíos.
- Apariencia de prototipo técnico sin terminar.
- Interfaces genéricas de aplicaciones administrativas.
- Exceso de tarjetas, bordes y elementos decorativos innecesarios.

## Generación de assets

Prism deberá comprobar si dispone de las herramientas nativas de generación de imágenes de Codex.

Si están disponibles dentro de la suscripción existente, deberá aprovecharlas para generar assets originales, sprites, retratos, texturas, elementos del entorno y fondos.

No utilizar herramientas que consuman créditos adicionales de OpenBot.

Si la generación nativa no está disponible, buscar alternativas mediante recursos gráficos con licencias adecuadas o creación procedural de suficiente calidad.

Documentar el origen y licencia de los recursos utilizados.

La decoración visual no debe introducir obstáculos, recursos ni comportamientos inexistentes en la simulación.

Prism deberá ejecutar la aplicación, inspeccionar capturas reales de todas las pantallas y corregir los defectos visuales antes de considerar finalizada su implementación.

# 6. LABORATORIO CIENTÍFICO

Crear una sección independiente para acceder a la información técnica y científica.

Esta sección incluirá:

- Evolución del fitness medio.
- Evolución del mejor fitness.
- Oleadas superadas por generación.
- Tasa de victorias.
- Número de supervivientes.
- Duración de las partidas.
- Diversidad poblacional.
- Frecuencia de acciones.
- Causas de muerte.
- Recursos compartidos.
- Interacciones entre protagonistas.
- Comparación con políticas aleatorias.
- Rendimiento de entrenamiento y evaluación independiente.

Las gráficas deberán ser interactivas y comprensibles.

Cada métrica deberá incluir una explicación breve de su significado y procedencia.

## Visualización neuronal

Implementar una representación gráfica de la red neuronal de cada protagonista.

Mostrar, cuando los datos estén disponibles:

- Neuronas de entrada.
- Capas ocultas.
- Neuronas de salida.
- Activaciones.
- Pesos de las conexiones.
- Acción seleccionada.
- Evolución de los parámetros entre generaciones.

El usuario debe poder comprender qué información recibe el personaje y cómo se distribuyen las puntuaciones de sus posibles acciones.

Distinguir puntuaciones neuronales de probabilidades reales.

No inventar explicaciones causales sobre las decisiones de una red neuronal.

## Comparación visual de generaciones

Implementar una funcionalidad para comparar dos generaciones simultáneamente.

Por ejemplo:

- Generación 0 frente a generación 100.
- Generación inicial frente al mejor modelo histórico.
- Equipo entrenado frente a decisiones aleatorias.
- Cooperación activada frente a desactivada.

Mostrar ambas simulaciones en paralelo, utilizando escenarios y condiciones iniciales equivalentes.

Permitir reproducción sincronizada, pausa, avance y comparación de métricas.

Esta funcionalidad es especialmente importante para visualizar si realmente existe aprendizaje.

# 7. REVISIÓN DEL SISTEMA DE APRENDIZAJE

El piloto 001 ha producido los siguientes resultados:

- Cuatro generaciones evaluadas.
- Ocho equipos por generación.
- Cero victorias en la evaluación independiente.
- Media de 5,875 oleadas para decisiones aleatorias.
- Media de 5 oleadas para las políticas seleccionadas.

Estos resultados no demuestran aprendizaje efectivo.

Darwin deberá investigar las causas antes de ampliar indiscriminadamente el presupuesto de entrenamiento.

Evaluar especialmente:

- Calidad y normalización de las observaciones.
- Información disponible para identificar amenazas.
- Frecuencia de acciones inválidas o inútiles.
- Arquitectura de las redes neuronales.
- Presión selectiva.
- Diversidad genética.
- Estancamiento evolutivo.
- Diseño de recompensas.
- Dificultad progresiva.
- Capacidad de aprendizaje colectivo.
- Contribución individual al rendimiento del equipo.

Tomar decisiones técnicas justificadas mediante experimentos comparativos.

Explorar poblaciones y números de generaciones significativamente mayores cuando resulte viable.

Como referencia inicial, estudiar experimentos de 32 a 64 equipos y entre 100 y 500 generaciones, ajustándolos según el rendimiento medido.

No ejecutar entrenamientos prolongados sin establecer límites de tiempo, consumo de CPU y guardado periódico.

## Requisitos de integridad experimental

Está estrictamente prohibido:

- Programar comportamientos inteligentes directamente en los protagonistas.
- Introducir roles preasignados.
- Mejorar las capacidades físicas según el número de generación.
- Reducir artificialmente la dificultad para aparentar aprendizaje.
- Programar una generación determinada para conseguir la victoria.
- Fabricar resultados o métricas.
- Confundir una coincidencia con cooperación aprendida.
- Utilizar los escenarios reservados de evaluación para ajustar repetidamente el modelo.

Se permite utilizar aprendizaje curricular si está correctamente documentado, separado de la evaluación final y justificado científicamente.

Las decisiones de los protagonistas deben proceder de sus políticas aprendidas.

El objetivo es investigar el aprendizaje real, incluso cuando los resultados sean negativos.

# 8. ENTRENAMIENTO Y GESTIÓN DE EXPERIMENTOS

El usuario deberá poder realizar desde la interfaz:

- Crear experimentos.
- Iniciar entrenamientos.
- Consultar el progreso.
- Pausar y reanudar.
- Guardar y recuperar entrenamientos.
- Consultar experimentos anteriores.
- Reproducir generaciones seleccionadas.
- Exportar modelos y resultados.
- Generar informes científicos.

Implementar persistencia suficiente para continuar un entrenamiento después de cerrar la aplicación.

Registrar las semillas, configuraciones, poblaciones, mejores modelos e información necesaria para reproducir los resultados.

Gestionar el almacenamiento de manera eficiente, evitando guardar innecesariamente todas las acciones de todas las simulaciones.

# 9. ALCANCE DE ESTA ITERACIÓN

No quiero que la incorporación de nuevas mecánicas comprometa el aprendizaje ni retrase el rediseño visual.

En esta iteración, las prioridades son:

1. Experiencia de usuario intuitiva.
2. Entrenamiento controlable desde la interfaz.
3. Observación en tiempo real.
4. Calidad artística.
5. Mejora y validación del aprendizaje.
6. Comparación visual entre generaciones.
7. Informes científicos.

La economía compleja, construcción de refugios, fabricación de herramientas y nuevos sistemas de supervivencia se abordarán en iteraciones posteriores.

Preparar la arquitectura para admitir estas ampliaciones.

# 10. EQUIPO Y RECURSOS DISPONIBLES

El usuario dispone de:

- Windows.
- Intel Core i7-10750H.
- 16 GB de memoria RAM.
- NVIDIA GTX 1650 Ti de 4 GB.
- Suscripción ChatGPT Plus.
- Suscripción Google AI Pro.

Priorizar compatibilidad con este equipo.

No depender de servidores externos ni servicios de pago.

La simulación y el entrenamiento deben utilizar algoritmos ejecutados localmente. No utilizar llamadas a LLM para controlar a los supervivientes.

# 11. METODOLOGÍA DE TRABAJO MULTIAGENTE

Atlas deberá coordinar las siguientes fases:

FASE 1 — Auditoría independiente.

Cada especialista revisará su componente del piloto 001 y presentará sus conclusiones, problemas y propuesta de mejora.

FASE 2 — Diseño.

Definir la arquitectura, experiencia de usuario, dirección artística, estrategia de aprendizaje y protocolo experimental.

Guardar las decisiones en documentos compartidos.

FASE 3 — Implementación paralela.

Asignar a cada agente la propiedad de sus componentes.

Permitir el trabajo simultáneo utilizando contratos de datos acordados previamente.

Evitar modificaciones concurrentes sobre los mismos archivos.

FASE 4 — Integración.

Conectar todos los componentes y ejecutar la aplicación completa.

FASE 5 — Validación independiente.

Sentinel deberá utilizar la aplicación, realizar pruebas, detectar incidencias y solicitar correcciones a los responsables.

Prism deberá aportar capturas reales de la interfaz.

Darwin deberá aportar evidencias del entrenamiento.

FASE 6 — Entrega.

Resolver las incidencias críticas, ejecutar las pruebas finales y preparar una distribución funcional.

No detenerse después de elaborar el plan.

Continuar autónomamente con la implementación, integración y validación.

# 12. CRITERIOS DE ACEPTACIÓN

La iteración se considerará funcional cuando:

- Pueda abrir la aplicación fácilmente desde Windows.
- Exista un menú principal comprensible.
- Pueda iniciar un entrenamiento sin utilizar la consola.
- Pueda observar a los cuatro protagonistas.
- Pueda acelerar, pausar y reanudar la simulación.
- Pueda distinguir una repetición de una simulación en directo.
- Pueda consultar el progreso del entrenamiento.
- Pueda seleccionar e inspeccionar individualmente a los protagonistas.
- Pueda comparar generaciones visualmente.
- Pueda guardar, cerrar y recuperar un entrenamiento.
- Exista una experiencia visual coherente y profesional.
- Las métricas se obtengan de datos reales.
- Exista una evaluación independiente del aprendizaje.

Conseguir una victoria no será un requisito artificial para aprobar la implementación técnica.

La eficacia del aprendizaje se evaluará por separado.

# 13. ENTREGABLES

Preparar:

- Unscripted-piloto-002.zip.
- Código fuente completo.
- Lanzador sencillo para Windows.
- README actualizado.
- Manual de usuario.
- Documentación de arquitectura.
- Documentación del algoritmo de aprendizaje.
- Capturas reales de las pantallas.
- Resultados experimentales.
- Modelos entrenados.
- Informe científico.
- Informe de validación.
- Registro de colaboración entre agentes.

Incluir también un resumen del trabajo de cada agente, las tareas delegadas, los problemas encontrados y las correcciones realizadas.

# 14. INSTRUCCIÓN FINAL

Atlas, comienza ahora la ejecución de esta segunda iteración.

Delega explícitamente tareas en Darwin, Prism y Sentinel mediante las herramientas de OpenBot. No asumas personalmente las responsabilidades de los demás especialistas.

Trabajad de forma autónoma y coordinada.

No necesito aprobar cada decisión técnica ni cada fase del proyecto. Tomad las decisiones necesarias dentro de las restricciones establecidas y continuad hasta disponer de una versión funcional, comprobada y empaquetada.

Solicitad mi intervención únicamente ante bloqueos reales que no podáis resolver, permisos imprescindibles o decisiones que impliquen costes adicionales.