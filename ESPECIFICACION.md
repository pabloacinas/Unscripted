# PROYECTO: UNSCRIPTED

## Objetivo

Desarrollar un laboratorio de inteligencia artificial multiagente representado visualmente como un videojuego de supervivencia.

El propósito es observar cómo cuatro protagonistas autónomos aprenden, generación tras generación, a sobrevivir en un entorno complejo, desarrollar estrategias y cooperar.

No es un videojuego convencional. Es un experimento científico interactivo.

## Mundo y simulación

El mundo estará compuesto por un entorno de supervivencia con vista cenital en 2D o perspectiva isométrica.

Deberá incorporar progresivamente:

- Recolección de recursos naturales.
- Alimentación, salud, energía e inventario.
- Fabricación de herramientas y objetos.
- Construcción de refugios y defensas.
- Economía e intercambio de recursos.
- Combate contra enemigos.
- Ciclos de preparación y oleadas.
- Amenazas ambientales y eventos adversos.
- Posibilidad de compartir recursos y ayudar a otros protagonistas.

La primera versión deberá mantener una complejidad asumible para permitir el entrenamiento efectivo de los agentes.

## Objetivo de los protagonistas

Cada equipo estará compuesto por cuatro protagonistas con capacidades iniciales equivalentes.

Su objetivo será superar diez oleadas de dificultad progresiva manteniendo vivos a los cuatro integrantes.

Los protagonistas no tendrán roles, tácticas ni estrategias preasignadas. La cooperación y la especialización deberán surgir, si es posible, como consecuencia del aprendizaje.

Los enemigos y las reglas físicas del mundo pueden tener comportamientos programados. Las decisiones de los cuatro protagonistas deberán proceder del sistema de aprendizaje.

## Inteligencia artificial

Implementar un sistema de neuroevolución u otro enfoque de aprendizaje que resulte técnicamente adecuado y esté justificado.

Cada protagonista tendrá capacidad de decisión independiente mediante una política neuronal.

Se deberá incluir:

- Población de equipos.
- Evaluación de generaciones.
- Selección y evolución de políticas.
- Entrenamiento acelerado sin renderizado.
- Registro de métricas reales.
- Guardado de modelos.
- Reproducción de simulaciones.
- Comparación entre generaciones.
- Configuración de semillas aleatorias.
- Evaluación en escenarios desconocidos.

No existe un número predeterminado de generaciones para superar el experimento.

Está estrictamente prohibido introducir mejoras artificiales vinculadas al número de generación, estrategias preprogramadas para los protagonistas o resultados falsificados.

El entrenamiento tendrá límites configurables de tiempo y recursos. Si no alcanza el objetivo, se documentará como resultado experimental.

## Experiencia visual

La calidad visual es una prioridad.

La aplicación debe tener una estética de supervivencia inmersiva, profesional y coherente, evitando una representación limitada a círculos geométricos sobre una cuadrícula.

Incluir:

- Personajes y entorno visualmente diferenciados.
- Sprites, animaciones y efectos visuales.
- Identificación de los cuatro protagonistas.
- Cámara y controles de visualización.
- Selección individual de protagonistas.
- Inspector de salud, inventario, necesidades y acciones.
- Control de velocidad, pausa y reproducción.
- Indicador de generación y oleada actual.
- Gráficas de evolución del rendimiento.
- Visualización de las redes neuronales.
- Información sobre acciones, cooperación y uso de recursos.

La representación visual deberá estar desacoplada del motor de simulación para permitir entrenamientos acelerados sin renderizado.

Todos los datos visualizados deberán proceder de ejecuciones reales.

## Metodología científica

El proyecto deberá permitir comprobar:

- Si los protagonistas mejoran respecto a políticas aleatorias.
- Si aparece cooperación espontánea.
- Si aparece especialización entre protagonistas.
- Qué estrategias resultan eficaces.
- Si los agentes generalizan a escenarios diferentes.
- Si la mejora es reproducible con distintas semillas.
- Qué sucede al eliminar capacidades de cooperación.

Se deberán realizar experimentos comparativos y de ablación cuando la simulación sea suficientemente funcional.

El informe científico final estará basado exclusivamente en evidencias reales, incluyendo resultados negativos y limitaciones.

## Organización del equipo

Atlas será el líder técnico y responsable de la arquitectura, las reglas del mundo y la integración.

Darwin será responsable exclusivo de los sistemas de aprendizaje y entrenamiento.

Prism será responsable exclusivo de la experiencia visual, renderizado, assets, interfaz y visualizaciones.

Sentinel será responsable de la metodología experimental, validación independiente y análisis de resultados.

Atlas deberá utilizar las herramientas de delegación de OpenBot para asignar tareas reales a los demás agentes.

## Organización del trabajo

Antes de implementar:

1. Crear una carpeta Unscripted en el espacio compartido de OpenBot.
2. Guardar este documento como especificación principal.
3. Definir arquitectura, interfaces y propiedad de los componentes.
4. Solicitar a Sentinel el protocolo experimental inicial.
5. Solicitar a Darwin el diseño del sistema de aprendizaje.
6. Solicitar a Prism la propuesta visual y técnica.
7. Integrar las propuestas en un plan de implementación.

Posteriormente, implementar los componentes de forma coordinada, evitando que varios agentes modifiquen simultáneamente los mismos archivos.

Desarrollar primero un prototipo funcional de alcance reducido y ampliarlo progresivamente.

Mantener trazabilidad de tareas, decisiones, problemas, pruebas y resultados.

## Restricciones

- Priorizar ejecución local y entrenamiento en CPU.
- No utilizar servicios externos de pago.
- No consumir créditos de OpenBot.
- No utilizar APIs de modelos de lenguaje durante la simulación.
- No realizar publicaciones o contrataciones sin autorización.
- No intervenir en el aprendizaje para fabricar un resultado exitoso.

## Entregables

- Código fuente funcional.
- Instrucciones de instalación y ejecución.
- Aplicación visual interactiva.
- Sistema de entrenamiento reproducible.
- Modelos y registros generados.
- Pruebas automatizadas.
- Documentación de arquitectura.
- Informe experimental.
- Registro de colaboración entre los agentes.

Tenéis autonomía para elegir las tecnologías y resolver las decisiones técnicas. Solicitad mi intervención únicamente ante bloqueos imprescindibles.

El objetivo inicial es conseguir una primera versión ejecutable que permita iniciar y observar un experimento real. No sacrifiquéis la integridad del aprendizaje para completar rápidamente el proyecto.