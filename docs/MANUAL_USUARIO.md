# Unscripted · Iteración 003

Abre **Abrir.cmd** y elige **Nuevo experimento** o **Mis experimentos**. [Guía de la interfaz actual y comprobaciones](UX_003.md).

---

El contenido siguiente documenta la versión anterior.

# Unscripted — Manual de Usuario (Iteración 002)

Bienvenido a **Unscripted**, un laboratorio interactivo de supervivencia e inteligencia artificial que se ejecuta íntegramente en tu ordenador (sin conexión a internet, sin pagos ni servicios externos).

Cuatro protagonistas —**Alpha**, **Beta**, **Gamma** y **Delta**— comienzan en un claro postapocalíptico con exactamente las mismas capacidades físicas y sin reglas programadas ni roles fijos. Cada uno tiene su propia red neuronal que aprende por evolución generación tras generación a recolectar alimento, descansar, defenderse de las oleadas de depredadores y, si está activada la cooperación, decidir cuándo compartir comida con un compañero.

---

## 1. Cómo abrir la aplicación en Windows

1. Descomprime el paquete `Unscripted-piloto-002.zip` en cualquier carpeta de tu ordenador (por ejemplo, `C:\Unscripted`).
2. Haz doble clic en **`Abrir.cmd`**.
3. Se abrirá una ventana de consola informando de que el servidor local está en marcha en `http://127.0.0.1:<puerto>/` y tu navegador abrirá automáticamente la aplicación.
4. Mientras uses Unscripted, **mantén abierta esa ventana de consola**. Cuando termines, detén y guarda cualquier entrenamiento activo desde la interfaz y cierra la ventana.

> **Requisitos:** Windows con Python 3.11 o superior y las dependencias locales (`fastapi`, `uvicorn`, `numpy`, `pillow`). Si prefieres arrancar desde terminal, ejecuta `python serve.py --port 8765 --open`.

---

## 2. Recorrido por las pantallas

### 2.1 Menú principal
Al entrar verás una escena animada del mundo de supervivencia y seis accesos directos claros:
- **Nuevo experimento:** crea y lanza un nuevo entrenamiento en un solo clic.
- **Continuar entrenamiento:** retoma desde su último punto guardado el experimento más reciente que dejaste pausado o detenido.
- **Ver simulaciones anteriores:** explora todos tus experimentos guardados y el **Archivo histórico · Piloto 001** (solo lectura).
- **Laboratorio científico:** gráficas interactivas, visor de la red neuronal de cada protagonista y comparador visual en paralelo entre dos generaciones.
- **Informes:** consulta el informe científico generado a partir de los datos reales de cada experimento y descarga un paquete `.zip` con los resultados y modelos.
- **Configuración:** ajusta preferencias locales del visor (velocidad por defecto, zoom, seguimiento de personaje y densidad de efectos).

---

### 2.2 Nuevo experimento
Diseñado para que no necesites conocimientos de machine learning:
1. **Elige un perfil predefinido:**
   - **Experimento rápido:** 32 equipos × 40 generaciones (~1 minuto). Ideal para ver las primeras mejoras rápidamente.
   - **Experimento estándar:** 48 equipos × 120 generaciones (~3–4 minutos). Buen equilibrio entre tiempo y evolución.
   - **Experimento prolongado:** 64 equipos × 300 generaciones (~10 minutos). Para observar adaptación más profunda.
   - **Personalizado:** ajusta libremente cualquier valor.
2. **Ajusta lo básico si lo deseas:** nombre, número de generaciones, tamaño de la población, oleadas objetivo, si los protagonistas pueden compartir comida (**Cooperación**), escenario (*Estándar*, *Escasez* o *Asedio*), dificultad (*Accesible*, *Normal* o *Exigente*) y semilla aleatoria opcional para repetir exactamente el mismo mundo.
3. **Tiempo estimado:** la pantalla calcula automáticamente una duración aproximada antes de empezar.
4. **Configuración avanzada (desplegable):** si quieres afinar detalles técnicos (arquitectura estándar `mlp_v2` o con memoria corta `elman_v2`, regla de decisión probabilística o determinista, mutación, elitismo, procesos de CPU o límite máximo de tiempo), abre el panel desplegable. Cada parámetro explica en palabras sencillas qué hace.
5. Pulsa **Iniciar experimento** para abrir directamente la simulación en tiempo real.

---

### 2.3 Simulación en directo (pantalla principal)
El mapa del mundo ocupa la mayor parte de la pantalla para que puedas seguir a **Alpha**, **Beta**, **Gamma** y **Delta** cómodamente:
- **Iluminación de fase:** durante la **Preparación** el claro mantiene una luz crepuscular serena para recoger comida y recuperar energía; durante el **Ataque** la atmósfera se oscurece con un tono rojizo mientras los depredadores rodean al grupo.
- **Barra superior (HUD):** muestra la generación actual frente al total previsto, la oleada y fase actual, cuántos protagonistas siguen vivos, el récord histórico de oleadas, el equipo que estás viendo, el estado del entrenamiento, el tiempo transcurrido y la barra de progreso real.

#### Diferencia entre `EN DIRECTO` y `REPETICIÓN`
En la esquina superior del visor verás siempre una insignia visible:
- **`EN DIRECTO`:** el simulador está ejecutando paso a paso un equipo de la generación que se está entrenando en este mismo instante.
- **`REPETICIÓN`:** estás viendo una grabación o reproducción de un campeón anterior, un acontecimiento destacado o un archivo histórico, acompañada siempre del motivo exacto (por ejemplo, *«Repetición del mejor equipo (Generación 24)»*). Unscripted nunca presenta una repetición como si fuera una simulación en directo.

#### Los 4 modos de observación
1. **EN DIRECTO:** observa en tiempo real una partida activa de la generación actual.
2. **MEJOR EQUIPO:** reproduce automáticamente al mejor equipo de cada generación completada conforme avanza el entrenamiento.
3. **ENTRENAMIENTO RÁPIDO:** apaga el renderizado del mapa para dedicar toda la CPU a entrenar más rápido, manteniendo actualizados el progreso y los récords.
4. **MODO AUTOMÁTICO:** selecciona y reproduce acontecimientos destacados (como la primera colaboración real, nuevos récords o una victoria), indicando siempre que es una repetición.

#### Controles separados: Entrenamiento vs Visor
- **Controles de entrenamiento:** *Iniciar*, *Pausar entrenamiento*, *Reanudar entrenamiento*, *Detener y guardar* (crea un punto de control seguro en disco para retomarlo incluso tras cerrar la app) y *Reiniciar* (pide confirmación).
- **Controles del visor:** *Pausar/Reanudar visor* (congela la pantalla para inspeccionar un instante **sin detener el entrenamiento en segundo plano**), selector de velocidad (`0.5×` a `8×`), zoom (`+` / `-` / rueda del ratón), arrastrar la cámara con el ratón, seguir a un protagonista, pantalla completa y ocultar interfaz.

#### Panel de protagonistas e inspector
- A la derecha verás a **Alpha**, **Beta**, **Gamma** y **Delta** con su retrato, estado vital, acción actual y barras de **Salud**, **Hambre** y **Energía**.
- Haz clic en cualquiera (en su tarjeta o directamente sobre el mapa) para abrir su **Inspector detallado**: inventario, comida recogida, depredadores eliminados, daño causado y recibido, raciones compartidas, historial reciente de acciones, lecturas sensoriales reales, puntuaciones neuronales de la última decisión y un botón directo para abrir su red neuronal.

#### Registro de acontecimientos
En lugar de códigos internos, el registro narra en español los hechos reales del simulador (*«Alpha ha encontrado alimento»*, *«Gamma ha compartido comida con Beta»*, *«Comienza la oleada 4»*) y resalta automáticamente hitos como nuevos récords, primera colaboración o victorias.

---

### 2.4 Laboratorio científico
Organizado en tres pestañas independientes:
1. **Métricas y gráficas:** evolución interactiva del fitness medio y mejor, oleadas frente a política aleatoria, tasa de victorias, supervivientes, duración, diversidad poblacional, frecuencia de acciones (intentadas frente a aplicadas y tasa sin efecto), causas de muerte, comida compartida (total frente a necesidad real), comparación entrenamiento vs evaluación vs azar y matriz `4×4` de interacciones entre protagonistas. Cada gráfica incluye una explicación clara y tooltips al pasar el cursor.
2. **Red neuronal:** inspecciona las neuronas de entrada, capas ocultas, salidas y pesos de las conexiones de Alpha, Beta, Gamma o Delta en cualquier generación guardada. Distingue siempre entre **Puntuaciones sin normalizar (`logits`)** y **Probabilidades reales** (o indica *Determinista* si el modelo usa `argmax`), y calcula cuánto han cambiado los pesos respecto a una generación de referencia (por ejemplo, `Gen 0`).
3. **Comparación visual sincronizada:** coloca dos simulaciones lado a lado bajo **exactamente la misma semilla, escenario y dificultad** (por ejemplo, *Gen 0 vs Gen 100*, *Mejor modelo vs Azar*, o *Con cooperación vs Sin cooperación*). Puedes reproducirlas, pausarlas o avanzarlas paso a paso al mismo tiempo y comparar sus resultados en una tabla en vivo.

---

### 2.5 Simulaciones anteriores, Informes y Piloto 001
- En **Simulaciones anteriores** puedes reanudar cualquier experimento v2 interrumpido, abrirlo en el visor o en el Laboratorio, y consultar el **Piloto 001 (Archivo histórico)** en modo de solo lectura para comparar cómo ha mejorado la segunda iteración.
- En **Informes** puedes leer el resumen cuantitativo generado exclusivamente con los datos reales de `metrics.jsonl` y descargar un archivo `.zip` con configuración, métricas, informe y modelos campeones.

---

## 3. Cómo interpretar los resultados con rigor

- Que un equipo entregue comida una vez en pantalla no basta por sí solo para afirmar que aprendió a cooperar: incluso las decisiones al azar producen entregas ocasionales.
- En Unscripted, el aprendizaje real se comprueba comparando la evolución frente a la **Generación 0** y frente a una **política aleatoria**, y verificando el comportamiento sobre escenarios nuevos que el entrenador nunca vio durante el aprendizaje.
- Conseguir una victoria completa (10 oleadas con los 4 protagonistas vivos) es un reto exigente y nunca se manipula artificialmente la dificultad ni la física del mundo para forzarla.
