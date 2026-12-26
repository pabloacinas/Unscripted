# Unscripted · Iteración 003

Abre **Abrir.cmd** y elige **Nuevo experimento** o **Mis experimentos**. [Guía de la interfaz actual y comprobaciones](docs/UX_003.md).

---

El contenido siguiente documenta la versión anterior.

# Unscripted — Iteración 002 | Laboratorio interactivo de supervivencia e IA

Unscripted es un laboratorio local de inteligencia artificial con estética y experiencia de videojuego de supervivencia 2D en pixel art. Cuatro protagonistas —**Alpha**, **Beta**, **Gamma** y **Delta**— arrancan con capacidades físicas idénticas, sin reglas programadas ni roles fijos, y entrenan sus propias redes neuronales por evolución directamente en tu CPU.

Todo se ejecuta en local sobre Windows, sin conexión a internet, sin pagos ni llamadas a modelos externos.

---

## 1. Inicio rápido en Windows

1. Descomprime `Unscripted-piloto-002.zip` en una carpeta local (por ejemplo, `C:\Unscripted`).
2. Haz doble clic en **`Abrir.cmd`**.
   - Detecta automáticamente Python 3.11+ y las dependencias locales (`fastapi`, `uvicorn`, `numpy`).
   - Arranca el servidor en un puerto libre de `127.0.0.1` y abre la aplicación en tu navegador.
3. También puedes lanzarlo desde PowerShell:

```powershell
python serve.py --port 8765 --open
```

Mantén abierta la consola mientras usas la aplicación y pulsa `Ctrl+C` al terminar (después de pulsar **Detener y guardar** en el entrenamiento si deseas reanudarlo más adelante).

### Requisitos de entorno (verificados en Windows)

- **Python 3.11+** (probado en `3.11.5`)
- **Dependencias Python:** `fastapi`, `uvicorn`, `numpy`, `pillow` (opcional `scipy` / `numba`)
- **Opcional (solo pruebas del frontend):** Node.js 24+

```powershell
python -m pip install fastapi uvicorn numpy pillow
```

---

## 2. Qué incluye la aplicación

- **Menú principal:** escena animada en pixel art y 6 accesos claros (*Nuevo experimento*, *Continuar entrenamiento*, *Ver simulaciones anteriores*, *Laboratorio científico*, *Informes* y *Configuración*).
- **Nuevo experimento sin consola:** perfiles predefinidos (*Rápido* 32×40, *Estándar* 48×120, *Prolongado* 64×300 y *Personalizado*), estimación dinámica de duración y panel desplegable de hiperparámetros avanzados en lenguaje claro.
- **Simulación en directo:** el mundo ocupa ~75–80 % del escritorio, con iluminación diferenciada entre fase de **Preparación** y **Ataque**, controles de visor desacoplados del entrenamiento, 4 modos de observación (`EN DIRECTO`, `MEJOR EQUIPO`, `ENTRENAMIENTO RÁPIDO`, `MODO AUTOMÁTICO`), insignia explícita `EN DIRECTO` vs `REPETICIÓN`, registro narrativo de acontecimientos reales e inspector detallado de **Alpha**, **Beta**, **Gamma** y **Delta**.
- **Laboratorio científico:** gráficas interactivas con tooltips y explicaciones, visualizador de red neuronal (`53→32→16→10`) distinguiendo puntuaciones (`logits`) de probabilidades reales y cambio generacional (delta L2), y **Comparación visual sincronizada** en paralelo bajo idéntica semilla y escenario.
- **Persistencia y exportación:** puntos de control atómicos en disco (`checkpoints/latest.json`) que permiten detener, cerrar el servidor y reanudar sin perder progreso, además de generación de informes Markdown y exportación `.zip`.
- **Conservación del Piloto 001:** `runs/piloto-001/` se conserva intacto en modo solo lectura y es navegable desde *Simulaciones anteriores*.

---

## 3. Resultados científicos de la Iteración 002 (evaluación ciega independiente)

La campaña confirmatoria ejecutó **5 réplicas independientes emparejadas** (`r1`–`r5`), brazos `coop` y `nocoop` desde idéntica población `G0`, con **48 equipos × 100 generaciones** (54,7 millones de pasos en CPU local). Sentinel auditó las 10 corridas congeladas y las evaluó de forma ciega sobre **40 casos vírgenes reservados** (`validation/holdout_002_cases.json`), con reproducibilidad verificada byte a byte en **1.000/1.000 episodios**.

| Familia en reserva ciega (40 casos) | Azar uniforme | G0 inicial | Seleccionado (`coop`) | Ablación (`coop` sin entrega) | Entrenado sin coop. (`nocoop`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `known_base_normal` (16 casos) | 6,150 | 6,388 | **9,662** | 9,600 | 9,600 |
| `gen_sparse_normal` (8 casos) | 5,825 | 5,775 | **8,650** | 8,475 | 8,950 |
| `gen_rush_normal` (8 casos) | 5,175 | 5,300 | **9,000** | 8,875 | 8,600 |
| `gen_base_hard` (8 casos) | 4,875 | 5,125 | **7,150** | 7,225 | 7,100 |
| **Total (40 casos, media de oleadas)** | **5,635** | **5,795** | **8,825** | **8,755** | **8,770** |
| **Victorias completas `W10/4` (de 200)** | 0 | 0 | **9 (4,5 %)** | 7 (3,5 %) | 3 (1,5 %) |

- **Veredicto Técnico, Funcional y UX (Sentinel):** **`APROBADO`** (0 bloqueantes; 14/14 criterios `UX-01..UX-14` cumplidos).
- **Veredicto Científico (Sentinel):** **`APROBADO CON RESERVAS`**:
  - Contraste confirmatorio primario superado: **5/5 réplicas positivas** (`p = 0,03125`), **`+3,513` oleadas** sobre el azar en `base/normal`, con generalización positiva en las 4 familias y **9 victorias `W10/4`** en casos nunca vistos (frente a 0 victorias y 5,0 oleadas vs 5,875 del azar en el Piloto 001 en `World v1`).
  - **Reservas declaradas con rigor:** (1) tasa de acciones sin efecto del **69,0 %** (> 50 %), originada por una táctica emergente de defensa estática con `melee` (que eleva los golpes efectivos a 2,7× frente al azar al no tener coste energético en fallo); (2) la cooperación aprendida cumple **2 de 4 criterios** (`C3`, `C4`, pero no `C1`, `C2`), por lo que se clasifica honestamente como **transferencia ocasional / efecto marginal no confirmado**.

---

## 4. Estructura del proyecto y documentación

- [docs/MANUAL_USUARIO.md](docs/MANUAL_USUARIO.md) — Guía paso a paso para usar todas las pantallas sin conocimientos previos de IA.
- [docs/ARQUITECTURA_002.md](docs/ARQUITECTURA_002.md) — Arquitectura técnica, contratos REST/WebSocket y almacenamiento.
- [docs/APRENDIZAJE_002.md](docs/APRENDIZAJE_002.md) — Diseño de redes neuronales (`mlp_v2` / `elman_v2`), `fitness_v2`, evolución y determinismo.
- [docs/PROTOCOLO_002.md](docs/PROTOCOLO_002.md) — Protocolo experimental, salvaguardas anti-trampa y criterios `UX-01..UX-14`.
- [validation/INFORME_CIENTIFICO_002.md](validation/INFORME_CIENTIFICO_002.md) — Análisis completo de los 40 casos vírgenes reservados y `validation/results_002.json`.
- [validation/INFORME_VALIDACION_002.md](validation/INFORME_VALIDACION_002.md) — Auditoría independiente, pruebas reales y veredictos separados.
- [docs/REGISTRO.md](docs/REGISTRO.md) — Registro completo de colaboración entre agentes, tareas delegadas, hallazgos y correcciones.
- [docs/capturas/](docs/capturas/) — Capturas reales de todas las pantallas de la aplicación (`01` a `09`).
- [visual/assets/LICENSES.md](visual/assets/LICENSES.md) — Origen y licencia de todos los recursos pixel art locales.
- `world/` (`__init__.py` v1 intacto + `v2.py`), `learning/` (v1 intacto + `v2_*.py`), `server/` (FastAPI + WebSocket), `visual/` (SPA pixel art), `validation/` (v1 intacto + auditoría/evaluación v2), `runs/` (`piloto-001/` inmutable, `exp-demo-v2/`, `exp-confirm-r{1..5}-{coop|nocoop}/` congelados y `validation_candidates_002.json`).

---

## 5. Verificación y reproducción desde consola

```powershell
# 1. Suites completas de pruebas (v1 + v2 + servidor + validación)
python -m unittest test_world test_world_v2 test_server learning.test_learning learning.test_learning_v2 validation.test_validation_002 -v

# 2. Pruebas unitarias del frontend (Node.js)
node --test visual/tests/*.mjs

# 3. Auditoría criptográfica de integridad (Piloto 001 + Campaña confirmatoria 002)
python -m validation.audit_pilot --out audit_pilot_check.json
python -m validation.audit_002 --exp runs/exp-confirm-r1-coop --exp runs/exp-confirm-r1-nocoop --exp runs/exp-confirm-r2-coop --exp runs/exp-confirm-r2-nocoop --exp runs/exp-confirm-r3-coop --exp runs/exp-confirm-r3-nocoop --exp runs/exp-confirm-r4-coop --exp runs/exp-confirm-r4-nocoop --exp runs/exp-confirm-r5-coop --exp runs/exp-confirm-r5-nocoop

# 4. Reproducir la evaluación ciega completa sobre la reserva independiente
python -m validation.evaluate_002 --candidates runs/validation_candidates_002.json --out validation/results_002_check.json
```

*Alcance preservado:* la economía avanzada, construcción de refugios, fabricación de herramientas y clima quedan preparados a nivel de arquitectura para iteraciones posteriores.
# Unscripted
