# Unscripted | Arquitectura inicial 0.1
La especificación principal es ESPECIFICACION.md. Contratos propuestos para revisión antes del código.

## Propiedad exclusiva
- Atlas mantiene raíz, world/, docs/ARQUITECTURA.md, docs/PLAN.md y docs/REGISTRO.md. Motor, integración, pruebas del mundo, exportador y servidor local.
- Sentinel mantiene validation/ y docs/PROTOCOLO.md. Validación independiente, pruebas científicas e informe.
- Darwin mantiene learning/ y docs/APRENDIZAJE.md. Políticas, entrenamiento, modelos y sus pruebas.
- Prism mantiene visual/ y docs/VISUAL.md. Arte original, reproductor, paneles y pruebas de interfaz.
- runs/<id>/ es generado por ejecución, sin sobrescritura. Subcarpetas separadas por productor. Proponer cambios de contrato a Atlas antes de aplicarlos. Sin editar archivos ajenos.

## Flujo y límites
Python 3.11 y NumPy en CPU para motor y aprendizaje. El motor desconoce generación, política y pantalla. Darwin evalúa equipos sin renderizado. Atlas reproduce con el modelo guardado, misma semilla y configuración, verifica coincidencia y exporta la traza para una aplicación web local sin red externa. Sentinel contrasta registros y repite episodios. Ningún acceso de los protagonistas a reglas de decisión auxiliares. Sin servicios de pago, créditos, APIs de lenguaje ni publicaciones.

## Motor propuesto
world.World(seed: int, cooperation: bool=True). observe() devuelve float32 [4,D] normalizado, mismo orden de agentes 0..3. step(actions) recibe cuatro índices enteros simultáneos y devuelve None. done indica fin. snapshot() y metrics() devuelven copias aptas para JSON. world.OBS_NAMES y world.ACTION_NAMES definen el orden. Azar del mundo aislado del evolutivo. Sin reloj de pared en la física.
Vista cenital discreta, preparación y ataque, diez oleadas, cuatro agentes equivalentes. Victoria solo con cuatro vivos al superar la décima. Registrar muertes aunque el equipo siga jugando. Primer corte con movimiento cardinal, espera, recolección de comida, consumo, descanso, ataque cercano y transferencia cercana. Acción inviable sin efecto. Sin autocorrección táctica. La ablación desactiva solo la transferencia. Posponer fabricación, construcción, economía y clima. Cerrar dimensiones, reglas y métricas tras las propuestas.

## Integración propuesta
Darwin expone equipo con act(obs) -> índices [4], carga desde ruta y método para obtener activaciones de la misma decisión. Separar entrenamiento de evaluación. Registro por generación con configuración, semillas, resultados y enlace al modelo. Sentinel define muestras, comparadores y criterios antes de entrenar.
Prism consume GET /data/index.json con schemaVersion, runs[] y enlaces a trazas. Cada traza JSON contiene seed, generation, width, height, actionNames, obsNames, frames[]. Cada frame incluye tick, wave, phase, agents[], enemies[], resources[], events[] y datos neuronales de la decisión si existe. Agentes con id, x, y, hp, energy, hunger, food, action. Primera posición (0,0) arriba izquierda. Sin interpolar métricas ni inventar datos ausentes. Atlas sirve visual/ en / y solo artefactos exportados en /data/ por loopback. Esquema definitivo y pruebas de compatibilidad antes de integración.
