# Unscripted — Auditoría Visual/UX y Propuesta de Rediseño (Iteración 002 · Fase 1)

**Autor:** Prism  
**Fecha:** 2026-12-26  
**Alcance:** Auditoría del visor del piloto 001 (`visual/`), verificación de recursos gráficos locales sin coste, propuesta integral de dirección artística y UX, arquitectura frontend y contrato de API/streaming requerido con Atlas.  
**Restricciones respetadas:** Sin modificar `runs/piloto-001/`, `world/`, `learning/` ni `validation/`. Sin invocar herramientas con consumo de créditos de OpenBot ni servicios de pago.

---

## 1. Auditoría real del Piloto 001 frente al feedback del usuario

La revisión directa de `visual/index.html`, `visual/style.css`, `visual/app.mjs`, `visual/map.mjs`, `visual/ui.mjs`, `visual/compare.mjs`, `visual/data.mjs` y `serve.py` confirma con precisión cada problema señalado por el usuario:

| Área auditada | Evidencia actual en `visual/` | Impacto en la experiencia del usuario |
|---|---|---|
| **Pantalla de entrada y navegación** | `index.html` abre directamente el visor de reproducciones con selectores `Corrida`, `Episodio`, `Actualizar índice` y solo dos pestañas (`Reproducción` y `Comparar`). No existe menú principal ni flujo de creación o gestión de experimentos. | El usuario no sabe qué hacer al abrir la app; se siente como una herramienta interna de depuración y no como un videojuego o laboratorio interactivo. |
| **Sobrecarga de jerga técnica en portada** | La vista principal expone de inmediato `r1-enabled`, `G0`, `Caso`, `Validación`, `Transferencia habilitada`, `Modelo`, `Semilla`, `Tick`, `W10/4`, `Resolución` y `provenance` en texto corrido (`app.mjs:273-276`). | Resulta inaccesible para alguien sin formación en *machine learning*; requiere abrir un modal de ayuda para entender qué está viendo. |
| **Reproductor estático sin entrenamiento** | `serve.py` solo sirve JSON estáticos desde `runs/piloto-001/data/`. `app.mjs` únicamente reproduce trazas cerradas; no existe conexión en vivo ni distinción entre pausar el visor y pausar el entrenamiento. | Imposible iniciar un entrenamiento desde la app, acelerar la evolución u observar el aprendizaje en directo. |
| **Proporción espacial del mundo** | `.viewport` (`style.css:41`) está restringido a `clamp(300px, min(49vw, calc(100dvh - 315px)), 560px)` y comparte pantalla con cabecera, catálogo, barra de metadatos, transporte y lista de eventos. | En un monitor de escritorio 1080p el mundo ocupa ~45–55 % del área útil en lugar del 75–80 % requerido; el mapa queda encajonado. |
| **Calidad artística y lectura visual** | `map.mjs` dibuja celdas de `24×24` con 4 variantes planas de suelo, 1 arbusto fijo (`berries`), 1 lobo poligonal de 2 frames y 4 personajes idénticos diferenciados solo por una franja de `6×2` px y la etiqueta `P1`–`P4`. Los efectos son una cruz roja de `10×2` px (`damage`) y un cuadrado amarillo de `3×3` px (`give`/`gather`). | Apariencia de prototipo técnico sin atmósfera, sin identidad propia para los protagonistas, sin iluminación de fase ni animaciones expresivas de descanso, combate, alimentación o transferencia. |
| **Panel de protagonistas e inspector** | Solo hay 4 botones `P1`–`P4` sin retratos ni estado simultáneo de los cuatro. `renderAgent()` (`ui.mjs:62-102`) muestra 4 barras básicas y la acción del tick, pero carece de estadísticas acumuladas (recursos recolectados, enemigos eliminados, daño causado/recibido, recursos compartidos, historial de acciones) y de lectura comprensible de la información sensorial. | Obliga a alternar constantemente entre botones para saber cómo está el equipo y no ofrece contexto suficiente sobre el desempeño de cada protagonista. |
| **Registro de acontecimientos** | `eventLabel()` (`ui.mjs:44-60`) genera mensajes telegráficos (`Daño · Enemigo 10 · P2 · 3`, `Intento de transferencia · P3 · P2`) mezclados con eventos rutinarios sin jerarquía visual ni narración natural. | Difícil seguir la historia del episodio; los hitos relevantes (primera colaboración real, nuevo récord) se pierden entre el ruido. |
| **Laboratorio científico y red neuronal** | `compare.mjs` solo dibuja 3 métricas (`meanWavesCompleted`, `winRate`, `meanSurvivors`) en un canvas estático sin tooltips ni explicaciones. `renderNetwork()` (`ui.mjs:112-168`) muestra botones planos sin topología ni pesos de conexión, sin evolución de parámetros entre generaciones y sin comparación visual en paralelo de dos generaciones. | No permite diagnosticar ni visualizar el aprendizaje real de forma intuitiva ni comparar visualmente dos generaciones en igualdad de condiciones. |

**Qué sí conviene preservar del piloto 001:**
- Rigor en la validación de esquemas y honestidad científica (`data.mjs`, distinción `observedTick` vs tick resuelto, no inventar datos faltantes).
- Accesibilidad de teclado y soporte para `prefers-reduced-motion`.
- Lectura intacta de `runs/piloto-001/` para consulta y comparación histórica.

---

## 2. Verificación de recursos de generación gráfica sin coste (§5)

Se ha comprobado explícitamente qué herramientas existen en este entorno local **sin invocar ninguna herramienta de pago ni que consuma créditos de OpenBot**:

1. **Herramientas nativas de generación de imágenes de Codex:** **No disponibles** en este entorno (la sesión corre sobre el entorno local de OpenBot/Antigravity, no sobre Codex CLI con generación nativa incluida en ChatGPT Plus).
2. **Herramientas de imagen de OpenBot (`openbot.generate_image`, subagente `image-generator`):** **Descartadas** por norma explícita del proyecto para no consumir créditos de OpenBot ni servicios externos de pago.
3. **Herramientas locales verificadas a coste 0 € (100 % offline):**
   - **Python 3.11.5 + Pillow 10.4.0 (`PIL`) + NumPy 1.26.0:** disponibles y verificados localmente.
   - **HTML5 Canvas 2D (`imageSmoothingEnabled = false`) + SVG nativo:** disponibles en todos los navegadores modernos de Windows sin librerías externas.
   - **Node.js v24.14.1:** disponible para pruebas automatizadas del frontend.
   - *(No hay editores externos como `aseprite`, `magick`, `blender` o `inkscape` en `PATH`.)*

### Estrategia de producción de assets para la Iteración 002 (coste 0, calidad profesional)

Se propone un **pipeline determinista de pixel art en Python (`visual/tools/build_assets.py`) con Pillow + NumPy**, ejecutado localmente para generar spritesheets PNG nítidos y reproducibles, combinado con renderizado atmosférico en Canvas 2D:

- **Resolución base:** celdas de **`32×32` px** (mejora de +77 % en área de píxel respecto a `24×24`, con siluetas, sombreado con dithering controlado y contorno oscuro coherente) y **retratos de `64×64` px** para Alpha, Beta, Gamma y Delta.
- **Activos generados en `visual/assets/`:**
  - `sprites/survivors.png`: spritesheet completo de Alpha, Beta, Gamma y Delta (4 direcciones × 4 frames de caminata + idle + recolección + comer + descanso + combate cuerpo a cuerpo + transferencia + caído).
  - `sprites/enemies.png`: depredadores (`wolf`) en 4 direcciones × 4 frames de movimiento + embestida + aparición/retirada.
  - `sprites/resources.png`: arbustos/cajas de alimento en 3 niveles visuales reales según `quantity` (3, 2, 1) para reflejar el agotamiento sin textos encima.
  - `tiles/terrain.png`: tileset orgánico con variantes de tierra seca, hierba raquítica, senderos de grava, grietas de asfalto, guijarros planos y bordes de transición (autotiling determinista por semilla de escenario).
  - `tiles/perimeter.png`: marco ambiental exterior (árboles secos, muros derrumbados, postes oxidados, vallas rotas, maleza densa) colocado **fuera** del área jugable.
  - `portraits/{alpha,beta,gamma,delta}.png`: retratos pixel art `64×64` coherentes con sus sprites.
  - `manifest.json` y `LICENSES.md`: inventario y declaración explícita de autoría 100 % original del proyecto (licencia interna del repositorio, cero dependencias remotas ni assets de terceros con licencias dudosas).
- **Verificación visual obligatoria:** en Fase 3–4 se inspeccionarán los spritesheets generados y capturas reales de todas las pantallas en navegador para pulir legibilidad, contraste y proporciones antes de cerrar la entrega.

---

## 3. Propuesta integral de Dirección Artística

### 3.1 Identidad visual y atmósfera
- **Referente estético:** videojuego de supervivencia táctico adulto, postapocalíptico y ligeramente tétrico (estética tipo *dark pixel survival* en vista cenital 2D / 3/4 ligeramente inclinada, sin estética infantil ni acabado corporativo genérico).
- **Paleta cromática coherente:**
  - Fondos de interfaz: carbón mineral `#0d1110`, pizarra bosque `#151c1a`, superficie elevada `#1e2724`, líneas sutiles `#2e3b36`.
  - Tipografía y acentos UI: hueso cálido `#ebe4d4`, ceniza legible `#9faea4`, ámbar supervivencia `#d4a259` (acción principal / hitos), carmesí seco `#c45143` (peligro / ataque / salud crítica), verde liquen `#6da377` (estado en directo / recuperación).
  - Terreno: gama terrosa y desaturada (musgo oscuro, tierra ceniza, hormigón roto) para que los protagonistas, enemigos y recursos destaquen por valor y contraste sin necesidad de bordes chillones.
- **Iluminación ambiental vinculada a la simulación real:**
  - **Fase de Preparación:** iluminación crepuscular gris-ámbar, sombras cortas, partículas esporádicas de polvo/esporas.
  - **Fase de Ataque:** transición suave de 400 ms hacia penumbra fría azul-verdosa con viñeteado periférico y halos de luz cálida tenues alrededor de cada protagonista vivo. El usuario percibe el cambio de fase al instante sin mirar el HUD.
- **Regla estricta de honestidad espacial:**
  - Toda celda dentro de `[0..width-1, 0..height-1]` es visualmente transitable (solo texturas rasas: tierra, caminos de grava, hierba corta, grietas planas).
  - Todos los elementos con volumen (ruinas, árboles muertos, alambradas, rocas grandes) viven exclusivamente en el **marco perimetral exterior** al tablero jugable. Jamás se dibuja un obstáculo que no bloquee movimiento real ni recursos inexistentes.

### 3.2 Identidades visuales de Alpha, Beta, Gamma y Delta
Los cuatro protagonistas mantienen **capacidades físicas y proporciones idénticas**, sin roles ni profesiones preasignadas, pero con silueta, indumentaria, retrato y color de acento inequívocos (diseñados también para ser distinguibles con daltonismo):

| Protagonista | Color de acento | Rasgo visual y silueta (pixel art `32×32` + retrato `64×64`) | Indicador de forma |
|---|---|---|---|
| **Alpha** | Turquesa pálido `#66d2c4` | Abrigo largo de campo con capucha baja y bufanda turquesa. | Rombo (`◆`) |
| **Beta** | Ámbar ocre `#e6a952` | Chaqueta corta con chaleco acolchado y pañuelo ámbar al cuello. | Círculo (`●`) |
| **Gamma** | Lavanda ceniza `#c29be6` | Poncho asimétrico de lona con broche violeta en el hombro. | Triángulo (`▲`) |
| **Delta** | Verde salvia `#a6cf6b` | Cazadora oscura con gorro de punto y mochila compacta con ribete verde. | Cuadrado (`■`) |

- En el mapa se muestra el nombre abreviado o completo al hacer hover/selección y una micro-barra de salud discreta solo cuando reciben daño o están seleccionados, evitando ruido visual sobre el escenario.

### 3.3 Animaciones y efectos discretos
- **Movimiento:** ciclo de 4 frames por dirección (N, E, S, O) con interpolación fluida entre ticks y leves motas de polvo al caminar.
- **Recolección (`gather`):** postura inclinada + partículas de alimento desplazándose del arbusto al protagonista.
- **Comer (`eat`):** gesto breve + destello verde discreto y flotante `+15 HP` (opcional según configuración).
- **Descanso (`rest`):** postura agachada/sentada + halo tenue azul-ámbar de recuperación de energía.
- **Combate (`melee` / `damage`):** estocada direccional del atacante + arco de corte/mordisco + sacudida de 1–2 px y parpadeo breve del objetivo + número discreto de daño.
- **Transferencia (`give`):** gesto orientado hacia el aliado + arco luminoso ámbar con icono de ración viajando de emisor a receptor + pulso cálido en ambos.
- **Baja (`death`):** transición a sprite caído en el suelo con saturación reducida.

---

## 4. Arquitectura de Pantallas y Experiencia de Usuario (UX)

La aplicación pasa de ser un reproductor plano a una aplicación de **7 vistas coherentes**, sin recargas de página (SPA modular en ES Modules):

```mermaid
flowchart LR
  M["Menú Principal<br/>(escena animada)"] --> N["Nuevo Experimento<br/>(básico + presets + avanzado)"]
  M --> C["Continuar Entrenamiento<br/>(reanudar checkpoint)"]
  M --> S["Simulación en Directo<br/>(75-80% mapa + 4 modos)"]
  M --> H["Simulaciones Anteriores<br/>(incluye Piloto 001)"]
  M --> L["Laboratorio Científico<br/>(gráficas + red + comparación)"]
  M --> R["Informes<br/>(científico + exportación)"]
  M --> G["Configuración<br/>(preferencias locales)"]
  N -->|"1 clic: Iniciar"| S
  C --> S
  H -->|"Abrir episodio"| S
  H -->|"Comparar"| L
  S -->|"Ver red / métricas"| L
```

### 4.1 Menú Principal
- **Fondo vivo:** Canvas a pantalla completa que renderiza una escena atmosférica en tiempo real del mundo de Unscripted (terreno, vegetación, borde en ruinas, viento en la hierba, ceniza flotante y transición lenta de luz crepuscular). No muestra métricas ni simula aprendizaje ficticio.
- **Composición:** columna izquierda sobria con el logotipo de **UNSCRIPTED**, subtítulo en una línea (*Supervivencia emergente · Inteligencia artificial local*) y 6 acciones claras con jerarquía visual:
  1. **Nuevo experimento** (acción principal destacada en ámbar).
  2. **Continuar entrenamiento** (muestra nombre, generación alcanzada y progreso del último experimento pausado/guardado; deshabilitado con explicación limpia si no hay ninguno pendiente).
  3. **Ver simulaciones anteriores** (incluye acceso directo al archivo histórico del Piloto 001).
  4. **Laboratorio científico** (métricas, red neuronal y comparación en paralelo).
  5. **Informes** (resúmenes y exportación).
  6. **Configuración**.
- Sin tarjetas administrativas genéricas ni terminología técnica en portada.

### 4.2 Nuevo Experimento
- **Selector de perfiles predefinidos (en 1 clic):**
  - **Experimento rápido** (ideal para probar en pocos minutos).
  - **Experimento estándar** (equilibrio entre tiempo y evolución observable).
  - **Experimento prolongado** (sesión larga con checkpoints automáticos).
  - **Configuración personalizada**.
  *(Los valores concretos de población, generaciones y límites provienen de `/api/presets` según los benchmarks de Darwin.)*
- **Estimación de duración real:** bloque visible que recalcula el tiempo aproximado (`~X min`, con rango) a partir del coste medido en esta CPU y los parámetros seleccionados; si no hay datos suficientes para una combinación personalizada, lo indica honestamente.
- **Configuración básica (lenguaje llano + ayuda breve en cada campo):**
  - Nombre del experimento (con sugerencia automática editable).
  - Número de generaciones.
  - Tamaño de la población (equipos por generación).
  - Número de oleadas objetivo.
  - Cooperación (Activada / Desactivada — *"Permite que un protagonista entregue comida a un compañero cercano"*).
  - Escenario (`Estándar`, `Asedio rápido`, `Recursos escasos`).
  - Dificultad (`Normal`, `Exigente`, etc., según lo que exponga el motor).
  - Semilla aleatoria opcional (vacía = automática reproducible y registrada).
- **Panel desplegable «Configuración avanzada»** (cerrado por defecto):
  - Tasa de mutación, desviación/fuerza de mutación, elitismo, función de fitness, arquitectura neuronal, método de selección, límites de CPU/hilos y tiempo máximo, frecuencia de guardado de checkpoints. Cada parámetro incluye una explicación de 1 frase en lenguaje cotidiano.
- **Botón único:** **Iniciar experimento** → envía `POST /api/experiments`, arranca el entrenamiento en backend y navega automáticamente a **Simulación en directo**.

### 4.3 Simulación en Directo (pantalla principal de observación)
- **Distribución espacial en escritorio (≥ 1280 px):**
  - **Barra superior compacta (48 px):** botón volver al menú, nombre del experimento, **insignia de origen inequívoca** (`● EN DIRECTO` vs `↻ REPETICIÓN · Mejor equipo G14` vs `⚡ ENTRENAMIENTO RÁPIDO`), selector de los **4 modos de observación**, botón de acceso rápido al **Laboratorio científico** y botones de **Pantalla completa** y **Ocultar interfaz (`H`)**.
  - **Escenario del mundo (75–80 % del área útil):** Canvas de pixel art ocupando el bloque principal, con controles discretos de cámara en esquina inferior derecha (Zoom `-`/`+`, Encuadrar, Seguir personaje seleccionado) y barra inferior compacta de telemetría y control.
  - **Panel lateral derecho (20–25 %, ~320–360 px, plegable):**
    1. **Panel de Protagonistas** (Alpha, Beta, Gamma, Delta con retrato, barras de Salud/Hambre/Energía, acción actual y estado vital).
    2. **Inspector Detallado** (se despliega al seleccionar un protagonista, con pestañas *Resumen*, *Sentidos y decisión*, *Historial* y botón directo *Abrir red neuronal*).
    3. **Registro de Acontecimientos** en lenguaje natural con filtro opcional (*Relevantes* por defecto / *Todos*).
- **Indicadores mínimos visibles en el HUD:**
  - Generación actual / previstas (`Gen 18 / 100`) y barra de progreso real.
  - Oleada actual / objetivo (`Oleada 4 / 10`) y Fase (`Preparación` / `Ataque`).
  - Supervivientes vivos (`4 / 4`) y Récord histórico de oleadas (`Récord: 7`).
  - Equipo visualizado (p. ej. `Equipo #12 · Gen 18` o `Mejor equipo · Gen 17`).
  - Estado del entrenamiento (`Entrenando`, `En pausa`, `Guardado`, `Finalizado`) y Tiempo transcurrido (`04:12`).
- **Separación estricta de controles (Entrenamiento vs Visualización):**
  - **Control del entrenamiento** (borde/grupo propio con etiqueta *Entrenamiento*): `Iniciar` / `Pausar entrenamiento` / `Reanudar entrenamiento`, `Detener y guardar`, `Reiniciar` (con modal de confirmación explícita).
  - **Control de visualización** (grupo propio con etiqueta *Visor*): `Pausar visor` / `Reanudar visor`, selector de velocidad (`0,5×`, `1×`, `2×`, `4×`, `8×`), y en modos de repetición barra temporal + avance/retroceso paso a paso (`‹` `›`). Pausar el visor **nunca** detiene el entrenamiento en curso, y se indica explícitamente (*«Visor en pausa · El entrenamiento continúa en segundo plano»*).
- **Los 4 Modos de Observación:**
  1. **EN DIRECTO (`live`):** muestra frames transmitidos por el motor de una partida que se está evaluando en tiempo real. Etiqueta permanente `● EN DIRECTO`.
  2. **MEJOR EQUIPO (`best_team`):** reproduce automáticamente la partida del campeón de cada generación terminada; cuando acaba una generación nueva, transiciona suavemente al nuevo campeón. Etiqueta permanente `↻ REPETICIÓN · Mejor equipo G{n}`.
  3. **ENTRENAMIENTO RÁPIDO (`fast`):** prioriza el 100 % de CPU al entrenamiento sin enviar frames tick a tick; muestra un panel táctico limpio con progreso, generaciones/minuto, curva en vivo de oleadas/fitness y último récord, permitiendo volver a `EN DIRECTO` o `MEJOR EQUIPO` en 1 clic sin interrumpir el entrenamiento.
  4. **MODO AUTOMÁTICO (`auto`):** selecciona y reproduce automáticamente momentos destacados reales (nuevo récord de oleadas, primera cooperación efectiva, primera victoria, gran salto de fitness), indicando siempre en cabecera `↻ REPETICIÓN · Hito: <descripción>`.

### 4.4 Panel de Protagonistas e Inspector Detallado
- **Tarjetas resumidas (siempre visibles):** Alpha, Beta, Gamma y Delta con retrato `64×64`, estado vital (`Vivo` / `Caído`), 3 barras compactas (`Salud`, `Hambre`, `Energía`) y acción actual traducida (`Recolectando`, `Descansando`, `Moviéndose`, `Compartiendo comida`, `Atacando`).
- **Inspector al seleccionar un protagonista:**
  - **Desempeño acumulado en el episodio (datos reales del motor):** inventario de comida actual (`x / 4`), recursos obtenidos, enemigos eliminados, daño causado, daño recibido, comida compartida (entregada / recibida).
  - **Historial de acciones:** últimas acciones con tick y resultado (`Aplicada` / `Sin efecto`).
  - **Información sensorial:** vista estructurada y legible del entorno percibido en `observedTick` (comida detectada y dirección, amenaza más cercana y salud, aliados visibles con su estado, bordes bloqueados), sin inventar interpretaciones psicológicas ni intenciones.
  - **Decisiones neuronales:** top acciones con sus puntuaciones reales (`logits`, y probabilidades solo si aplica muestreo estocástico) + botón **Explorar red neuronal completa**.

### 4.5 Registro de Acontecimientos en lenguaje natural
- Traducción determinista exclusivamente desde `frame.events` y cambios reales de fase/generación/récord:
  - `gather` → *«Alpha ha encontrado alimento.»*
  - `eat` → *«Beta ha comido una ración y recupera salud.»*
  - `rest` (aplicado) → *«Delta está descansando.»*
  - `give` → *«Gamma ha compartido comida con Alpha.»* (resaltado si es la primera colaboración del experimento).
  - `damage` (enemigo → agente) → *«Delta ha sido atacado por un depredador (-6 salud).»*
  - `damage` (agente → enemigo) → *«Alpha ha golpeado a un depredador (-15 salud).»*
  - `death` (enemigo) → *«Alpha ha eliminado a un depredador.»*
  - `death` (agente) → *«Beta ha caído por ataque / hambre.»*
  - Cambio a `attack` → *«Comienza el ataque de la 4.ª oleada.»*
  - `wave_end` → *«Oleada 4 superada.»*
  - Hitos del experimento → *«Nuevo récord histórico: 7 oleadas superadas.»*, *«¡Primera victoria completa del experimento!»*, *«Ha finalizado la generación 25.»*
- **Control de saturación:** por defecto agrupa o filtra movimientos triviales y acciones `no_effect`, manteniendo la cronología clara y legible; un conmutador opcional permite ver el registro completo paso a paso.

### 4.6 Laboratorio Científico
Organizado en 3 sub-vistas claras:

1. **Métricas y Evolución (gráficas interactivas):**
   - Gráficas propias en Canvas/SVG con hover interactivo (línea guía y valores exactos), leyenda clicable, superposición de **política aleatoria** y distinción visual entre **entrenamiento** y **evaluación independiente**:
     - Fitness medio y mejor fitness por generación.
     - Oleadas superadas por generación (entrenamiento, evaluación independiente y línea base aleatoria).
     - Tasa de victorias.
     - Número medio de supervivientes.
     - Duración media de las partidas (ticks).
     - Diversidad poblacional.
     - Frecuencia de acciones (distribución porcentual por generación).
     - Causas de muerte (combate vs hambre).
     - Recursos compartidos y matriz de interacciones `4×4` (quién entrega comida a quién entre Alpha, Beta, Gamma y Delta).
   - Cada tarjeta de gráfica incluye un pie de 1–2 líneas con **«Qué mide»** y **«Procedencia de los datos»**.

2. **Visualizador de Red Neuronal:**
   - Representación gráfica de nodos y conexiones (Entradas agrupadas por bloque: Estado propio, Entorno/Oleada, Comida, Amenaza, Aliados → Capas ocultas `H1`, `H2` → Salidas de las 10 acciones).
   - **Activaciones:** intensidad y signo de color por nodo (positivo cian-verde, negativo óxido-coral).
   - **Pesos de conexiones:** líneas filtrables (p. ej. top conexiones más fuertes o las incidentes al nodo seleccionado) con grosor proporcional a `|w|` y color por signo, evitando espagueti ilegible.
   - **Salida clara:** barras horizontales de **Puntuaciones neuronales (`logits`)** con la acción elegida destacada. Si la política es determinista (`argmax`), se muestra una nota explícita: *«Estas son puntuaciones sin normalizar (logits), no probabilidades. El personaje elige la puntuación más alta.»* Si Darwin habilita muestreo estocástico (`softmax`), se muestran ambas columnas claramente diferenciadas (`Logit` vs `Probabilidad %`).
   - **Evolución de parámetros entre generaciones:** selector de dos generaciones (p. ej. G0 vs G50) para visualizar cuánto han cambiado los pesos por capa (`ΔL2`, distribución de pesos y conexiones más modificadas) del mismo protagonista.
   - Prohibido generar textos narrativos que atribuyan «razones» o «intenciones» a la red.

3. **Comparación Visual de Generaciones (paralelo sincronizado):**
   - Dos viewports completos lado a lado (**Escenario A** y **Escenario B**) usando exactamente la **misma semilla y escenario**:
     - Atajos de 1 clic: *Gen 0 vs Mejor actual*, *Mejor entrenado vs Azar*, *Cooperación ON vs OFF*, o selección libre.
   - Controles sincronizados únicos: Reproducir/Pausar ambos a la vez, barra de tick común, velocidad común, paso a paso sincronizado y tabla diferencial en directo (oleadas, supervivientes, comida recolectada, transferencias, enemigos abatidos, resultado final).

### 4.7 Ver Simulaciones Anteriores, Informes y Configuración
- **Ver simulaciones anteriores:** tabla/lista limpia con todos los experimentos guardados en `runs/exp-*` más el **Piloto 001** (etiquetado `Archivo histórico · Solo lectura`), mostrando fecha, generaciones completadas, récord de oleadas, cooperación y acciones: *Reproducir*, *Continuar entrenamiento* (si procede), *Abrir en Laboratorio*, *Comparar*.
- **Informes:** visor del informe científico real del experimento seleccionado (y del informe del Piloto 001), con botones para **Generar/Actualizar informe**, **Descargar informe (.md / .json)** y **Exportar modelos y resultados (.zip)**.
- **Configuración:** ajustes locales persistidos en `localStorage` (intensidad de efectos visuales, reducir movimiento, mostrar números flotantes de daño/curación, FPS de streaming en modo directo, límite de hilos CPU sugerido por defecto).

---

## 5. Contrato de API REST y Streaming requerido con Atlas

Para que Fase 3 pueda ejecutarse en paralelo sin bloqueos entre Atlas (backend FastAPI/Uvicorn) y Prism (frontend `visual/`), se propone el siguiente contrato mínimo y limpio, 100 % local en `http://127.0.0.1:<port>`:

### 5.1 Endpoints REST (`/api/*`)

| Método y ruta | Propósito | Campos clave de respuesta / petición |
|---|---|---|
| `GET /api/health` | Estado del servidor y hardware detectado | `{ status, version, cpuThreads, activeExperimentId }` |
| `GET /api/presets` | Perfiles predefinidos calibrados por Darwin + escenarios + dificultades | `{ presets: [{ id, label, description, config, estimatedSeconds, estimationBasis }], scenarios, difficulties, advancedSchema }` |
| `POST /api/estimate` | Estima duración para configuración personalizada | Body: `config` → Respuesta: `{ estimatedSeconds, rangeSeconds, confident, note }` |
| `GET /api/experiments` | Lista todos los experimentos (`runs/exp-*` + `piloto-001` solo lectura) | `{ experiments: [{ id, name, createdAt, updatedAt, status, readOnly, isPilot001, config, progress, bestWaves, winRate, resumable }] }` |
| `POST /api/experiments` | Crea un experimento y opcionalmente lo inicia (`autoStart: true`) | Body: `{ name, presetId, config, autoStart }` → `201 { experiment }` |
| `GET /api/experiments/{id}` | Detalle completo de un experimento, checkpoints y episodios disponibles | `{ experiment, generationsAvailable, milestones, episodes }` |
| `POST /api/experiments/{id}/control` | Control del entrenamiento (desacoplado del visor) | Body: `{ action: "start" \| "pause_training" \| "resume_training" \| "stop_and_save" \| "reset" }` → `{ status, checkpointSaved }` |
| `GET /api/experiments/{id}/metrics` | Series históricas completas para el Laboratorio científico | `{ experimentId, generations: [{ gen, train, eval, randomBaseline, diversity, actionFreq, deathCauses, sharedFood, interactionMatrix4x4, cpuSeconds }], metadata }` |
| `GET /api/experiments/{id}/episodes/{epId}` | Traza completa de un episodio guardado (incluye piloto 001 adaptado al formato v2 o compatibilidad v1) | `{ schemaVersion, source: "replay", episodeMeta, width, height, actionNames, obsNames, frames, result }` |
| `GET /api/experiments/{id}/network/{gen}/{agentId}` | Pesos y arquitectura del protagonista `0..3` en una generación (para grafo y delta entre generaciones) | `{ generation, agentId, agentName, architecture, outputKind, samplingMode, weights: { W1, b1, W2, b2, W3, b3 }, layerStats }` |
| `POST /api/compare/sync` | Ejecuta o sirve dos episodios emparejados bajo exactamente la misma semilla y escenario | Body: `{ left: { experimentId, generation, kind }, right: { experimentId, generation, kind }, scenarioId, seed }` → `{ seed, scenarioId, leftTrace, rightTrace, summaryDiff }` |
| `GET /api/experiments/{id}/report` | Devuelve el informe científico real en Markdown + resumen estructurado | `{ markdown, generatedAt, metricsSnapshot }` |
| `GET /api/experiments/{id}/export` | Descarga paquete `.zip` con modelos, configuración, métricas e informe | `application/zip` |

### 5.2 Streaming en tiempo real (`/ws/experiments/{id}`)

- **Transporte principal:** WebSocket `ws://127.0.0.1:<port>/ws/experiments/{id}` (con fallback automático a polling ligero `GET /api/experiments/{id}` si un entorno restringe WS).
- **Mensajes Cliente → Servidor:**
  ```json
  { "type": "set_mode", "mode": "live" | "best_team" | "fast" | "auto" }
  { "type": "set_options", "targetFps": 12, "inspectAgentId": 0, "includeNeural": true }
  ```
- **Mensajes Servidor → Cliente:**
  1. **`training_status`** (cada ~500 ms o al cambiar estado):
     ```json
     {
       "type": "training_status",
       "state": "running" | "paused" | "saving" | "completed" | "stopped" | "error",
       "generation": 18,
       "generationsPlanned": 100,
       "evaluationsDone": 42,
       "evaluationsTotal": 64,
       "elapsedSeconds": 145.2,
       "etaSeconds": 620.0,
       "bestWavesEver": 7,
       "victoriesEver": 0,
       "mode": "live"
     }
     ```
  2. **`sim_frame`** (solo en `live`, `best_team` o `auto`; **nunca** en `fast`):
     ```json
     {
       "type": "sim_frame",
       "source": "live" | "replay",
       "replayKind": null | "best_team" | "milestone_record" | "milestone_coop" | "milestone_victory",
       "replayReason": "Primera cooperación efectiva detectada (Gen 14)",
       "teamLabel": "Equipo #12 · Gen 18",
       "generation": 18,
       "seed": "1042",
       "scenarioId": "base",
       "width": 15,
       "height": 11,
       "wavesTarget": 10,
       "frame": {
         "tick": 84,
         "wave": 3,
         "phase": "attack",
         "wavesCompleted": 2,
         "done": false,
         "agents": [
           {
             "id": 0,
             "name": "Alpha",
             "x": 7,
             "y": 5,
             "hp": 88,
             "energy": 74,
             "hunger": 32,
             "food": 2,
             "alive": true,
             "action": 5,
             "stats": {
               "gathered": 4,
               "kills": 1,
               "damageDealt": 30,
               "damageTaken": 12,
               "sharedGiven": 1,
               "sharedReceived": 0,
               "deathCause": null
             },
             "decision": {
               "observedTick": 83,
               "resolution": "applied",
               "reason": null,
               "neural": { "input": [], "layers": [[], []], "output": [], "probabilities": null }
             }
           }
         ],
         "enemies": [{ "id": 30, "kind": "wolf", "x": 9, "y": 5, "hp": 16, "maxHp": 16 }],
         "resources": [{ "id": 4, "kind": "berries", "x": 7, "y": 4, "quantity": 2, "maxQuantity": 3 }],
         "events": [{ "type": "gather", "actor": {"type":"agent","id":0}, "target": {"type":"resource","id":4}, "payload": {"amount": 1} }]
       }
     }
     ```
     *Nota de rendimiento:* `decision.neural` solo necesita enviarse completo para `inspectAgentId` cuando `includeNeural === true` (o al abrir el inspector/red), manteniendo el tráfico ligero en tiempo real.
  3. **`generation_complete`** (al cerrar cada generación): entrega el punto nuevo de métricas para actualizar las gráficas del Laboratorio en tiempo real sin recargar todo el historial.
  4. **`milestone`** (al ocurrir un hito real): `{ kind, generation, message, episodeId }`.

### 5.3 Compatibilidad con Piloto 001
- El backend expone `runs/piloto-001/` como experimento de solo lectura (`id: "piloto-001"`, `readOnly: true`) o bien el frontend mantiene un adaptador ligero (`piloto001Adapter`) que mapea `P1..P4` → `Alpha..Delta` (mostrando también su etiqueta original `P1–P4` en nota de archivo histórico) y rellena contadores faltantes como `"No registrado en Piloto 001"`, jamás inventando números.

---

## 6. Estructura propuesta de archivos en `visual/`

Arquitectura 100 % estática en **HTML5 + CSS moderno + JavaScript ES Modules**, cero dependencias remotas (sin CDN, sin npm runtime obligatorio), totalmente funcional offline en Windows:

```text
visual/
├── index.html                    # Contenedor SPA y carga de módulos locales
├── README.md                     # Documentación del frontend y pruebas visuales
├── tools/
│   └── build_assets.py           # Generador determinista Pillow/NumPy de spritesheets y retratos
├── assets/
│   ├── manifest.json             # Índice de sprites, tamaños y frames
│   ├── LICENSES.md               # Procedencia 100 % original y licencia
│   ├── sprites/
│   │   ├── survivors.png         # Alpha, Beta, Gamma, Delta (32x32, todas las animaciones)
│   │   ├── enemies.png           # Depredadores (32x32, direcciones + ataque)
│   │   └── resources.png         # Recursos en 3 estados de cantidad (32x32)
│   ├── tiles/
│   │   ├── terrain.png           # Variantes de suelo, caminos y vegetación rasa (32x32)
│   │   └── perimeter.png         # Marco ambiental exterior no jugable (32x32)
│   └── portraits/
│       ├── alpha.png             # 64x64 pixel art
│       ├── beta.png              # 64x64 pixel art
│       ├── gamma.png             # 64x64 pixel art
│       └── delta.png             # 64x64 pixel art
├── styles/
│   ├── tokens.css                # Paleta postapocalíptica, tipografía y espaciado
│   ├── base.css                  # Reset, accesibilidad, botones, modales y controles
│   ├── menu.css                  # Menú principal y pantalla de nuevo experimento
│   ├── simulation.css            # Layout 75-80 % del mundo, HUD, protagonistas e inspector
│   └── lab.css                   # Gráficas científicas, red neuronal y comparador dual
├── js/
│   ├── main.mjs                  # Arranque, enrutador de vistas y estado global
│   ├── api.mjs                   # Cliente REST + gestor WebSocket con reconexión/fallback
│   ├── store.mjs                 # Estado reactivo ligero (entrenamiento, visor, selección)
│   ├── narrative.mjs             # Traductor determinista de eventos reales a lenguaje natural
│   ├── render/
│   │   ├── sprites.mjs           # Carga de spritesheets y recorte pixel-crisp
│   │   ├── effects.mjs           # Iluminación de fase, partículas, arcos y números flotantes
│   │   ├── world_renderer.mjs    # Motor Canvas 2D del mundo (cámara, zoom, pan, hit-test)
│   │   └── menu_backdrop.mjs     # Escena animada atmosférica del menú principal
│   ├── components/
│   │   ├── hud.mjs               # Barra superior, insignia live/replay y controles separados
│   │   ├── protagonists.mjs      # Tarjetas de Alpha, Beta, Gamma y Delta + inspector
│   │   ├── charts.mjs            # Gráficas interactivas Canvas/SVG con tooltips y leyendas
│   │   ├── neural_view.mjs       # Grafo neuronal, pesos, logits vs probs y delta generacional
│   │   └── sync_compare.mjs      # Reproductor dual sincronizado (dos world_renderer en paralelo)
│   └── screens/
│       ├── menu.mjs
│       ├── new_experiment.mjs
│       ├── simulation.mjs
│       ├── lab.mjs
│       ├── history.mjs
│       ├── reports.mjs
│       └── settings.mjs
└── tests/
    ├── test_narrative.mjs        # Pruebas unitarias del traductor narrativo y antispam
    ├── test_modes.mjs            # Pruebas de separación live/replay y pausa desacoplada
    └── test_pilot001_compat.mjs  # Pruebas de lectura intacta de runs/piloto-001/
```

---

## 7. Riesgos identificados y dependencias con el equipo

1. **Coordinación con Atlas:** acordar en Fase 2 los nombres exactos de endpoints (`/api/*`, `/ws/experiments/{id}`), los contadores por agente en `World` v2 (`stats`) y la política de throttling del stream `sim_frame` para no frenar el entrenamiento en CPU.
2. **Coordinación con Darwin:** recibir el catálogo final de presets (`rápido`, `estándar`, `prolongado`), la fórmula/datos de estimación de duración, el esquema exacto de `advancedSchema`, si las políticas usan `argmax` puro o muestreo con probabilidades, y la forma de exportar `weights` para la vista de evolución de parámetros.
3. **Coordinación con Sentinel:** alinear las métricas exactas del Laboratorio científico (incluyendo separación entrenamiento vs evaluación independiente y línea base aleatoria) para que ninguna gráfica induzca a confusión científica.
4. **Calidad visual verificada:** dado que los assets se producirán mediante nuestro pipeline determinista de pixel art en Pillow + Canvas 2D, reservar tiempo explícito en Fase 3–4 para capturar todas las pantallas reales en navegador y refinar siluetas, contraste y densidad visual hasta lograr un acabado de videojuego profesional.
