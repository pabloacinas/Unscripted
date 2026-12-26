# Unscripted — Dirección Artística Pixel Art y Frontend SPA (Iteración 002)

Responsable: **Prism**  
Contrato de referencia: `docs/ARQUITECTURA_002.md` (§1, §2 y §6).

## 1. Pipeline local de assets pixel art (coste 0, 100 % local)

Todos los sprites, tiles y retratos se generan localmente con Python 3.11 + Pillow + NumPy, sin CDNs, fuentes remotas ni servicios de pago:

```bash
python visual/tools/build_assets.py
```

Salidas generadas en `visual/assets/`:
- `sprites/survivors.png` (`352×128`, 4 filas × 11 frames de `32×32`): **Alpha**, **Beta**, **Gamma** y **Delta** con indumentaria y siluetas diferenciadas (sin roles fijos), cubriendo reposo, caminar, recolectar, comer, descansar, combatir, compartir y caído.
- `sprites/enemies.png` (`128×64`, `32×32`): depredadores/lobos postapocalípticos con frames de acecho y ataque.
- `sprites/resources.png` (`96×32`, 3 estados de `32×32`): arbustos de bayas silvestres según cantidad restante.
- `tiles/terrain.png` (`256×32`, 8 variantes de `32×32`): suelo agrietado, tierra seca, musgo apagado y senderos.
- `tiles/perimeter.png` (`256×32`, 8 piezas de `32×32`): marco ambiental exterior decorativo (ruinas, árboles muertos, vallas oxidadas, niebla), dibujado **siempre fuera** del tablero jugable `15×11` para no introducir obstáculos falsos.
- `portraits/{alpha,beta,gamma,delta}.png` (`64×64`): retratos pixel art expresivos.
- `manifest.json` y `LICENSES.md`: catálogo de frames y declaración de autoría original local.

## 2. Arquitectura del frontend SPA (`visual/`)

HTML5 + CSS modular + ES Modules nativos (sin bundlers externos), servido por el backend FastAPI en `http://127.0.0.1:<port>/`:

- `index.html`: contenedor de las 7 pantallas, diálogo modal de confirmación y región de notificaciones.
- `styles/{tokens,base,menu,simulation,lab}.css`: sistema visual postapocalíptico legible, tipografía del sistema y diseño responsivo.
- `js/api.mjs`: cliente REST (`/api/*`) + `ExperimentSocket` (`/ws/experiments/{id}`) con reconexión automática y respaldo ligero por HTTP.
- `js/constants.mjs`: identidad de protagonistas, etiquetas en español, modos de observación, preferencias locales (`localStorage`) y utilidades puras (`describeFrameSource`, `computeControlFlags`).
- `js/narrative.mjs`: traductor de acontecimientos reales del simulador a lenguaje natural con control antispam (`NarrativeLog`), sin inventar pensamientos ni intenciones.
- `js/pilot001_compat.mjs`: adaptador solo lectura para trazas históricas v1 (`Piloto 001`), preservando `P1..P4` y mostrando explícitamente `"No registrado en Piloto 001"` cuando faltan contadores de v2.
- `js/render/{menu_backdrop,sprites,world_renderer}.mjs`: fondo animado del menú principal, cargador de spritesheets y motor Canvas 2D pixel-crisp con iluminación por fase (Preparación/Ataque), cámara con zoom/pan/seguimiento y partículas discretas.
- `js/components/{protagonists,charts,network_viz}.mjs`: panel lateral e inspector detallado de protagonistas, gráficas interactivas Canvas 2D con tooltips y visualizador de red neuronal (distinguiendo explícitamente *Puntuaciones (logits)* frente a *Probabilidades reales* o *Determinista*, más delta evolutivo).
- `js/screens/{menu,new_experiment,simulation,lab,history,reports,settings}.mjs` y `js/main.mjs`:
  1. **Menú principal** con identidad de videojuego y acceso directo a todas las áreas.
  2. **Nuevo experimento** conectado a `GET /api/presets`, `POST /api/estimate` y `POST /api/experiments` (`autoStart: true`).
  3. **Simulación en directo** (75–80 % del espacio en escritorio para el mundo), 4 modos (`live`, `best_team`, `fast`, `auto`), insignia permanente `EN DIRECTO` vs `REPETICIÓN`, controles de entrenamiento y visor desacoplados, protagonistas + inspector y registro narrativo.
  4. **Laboratorio científico** con pestañas de *Métricas y evolución* (incl. matriz 4×4 y comparación vs línea base aleatoria), *Red neuronal* y *Comparación sincronizada* en paralelo (`POST /api/compare/sync`).
  5. **Simulaciones anteriores** con reanudación v2 y acceso en solo lectura a *Archivo histórico · Piloto 001*.
  6. **Informes** con renderizado Markdown seguro (`GET /api/experiments/{id}/report`) y descarga ZIP (`GET /api/experiments/{id}/export`).
  7. **Configuración** con preferencias locales (FPS, zoom inicial, seguimiento, densidad de efectos, texto ampliado y movimiento reducido).

## 3. Verificación automatizada (Node)

```bash
node --test visual/tests/test_narrative.mjs visual/tests/test_modes.mjs visual/tests/test_pilot001_compat.mjs
```

Los archivos del visor v1 (`app.mjs`, `compare.mjs`, `data.mjs`, `map.mjs`, `style.css`, `ui.mjs`, `test_data.mjs`) no afectan a la nueva SPA y se conservan sin alterar `runs/piloto-001/` ni el backend.
