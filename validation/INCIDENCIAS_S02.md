# S02 | Validación técnica e incidencias para Atlas

**Veredicto del alcance técnico S02: APROBADO CON RESERVAS.** La congelación pública y las comprobaciones del motor y evaluador se completaron. La integración con el entrenador, la exportación y la evaluación reservada son verificaciones posteriores.

## Evidencia observada

- `python -B -m unittest -v validation.test_pilot test_world` pasó 17 pruebas en Python 3.11.5 y NumPy 1.26.0. Doce son independientes y cinco son las del motor. Se usaron semillas técnicas 0–99; no se entrenó. Las comprobaciones incluyeron cambio de fase y variante de escenario, prioridad rotatoria, objetivos anteriores al movimiento, aislamiento de la transferencia, repetición por tick, reconstrucción de métricas desde estados y eventos, digest del evaluador y descarte del episodio cortado por límite.
- La extinción en los ticks 30, 60 y 300 conserva 29/30, no emite cierre de esa oleada y termina por extinción. Si alguien sobrevive en el tick 300 se cierra la décima, pero la victoria exige cuatro vivos.
- Se cotejaron tamaños, unicidad y rango del manifiesto público y las tres huellas de archivos públicos. La reserva se creó separadamente y su huella se calculó antes de publicar `pilot.json`, sobre los bytes que se escribieron. La reserva real no se abrió para comprobarla en esta fase.

## Pendientes de integración

| Estado | Hallazgo y efecto | Criterio de cierre |
| --- | --- | --- |
| Pendiente antes del entrenamiento | S02 fija los cuatro pares consecutivos de `train`. Hace falta cotejar que el entrenador use ese orden, los topes de PLAN y las mismas poblaciones iniciales y agenda en los brazos emparejados. | Atlas y Darwin verifican configuración y ejemplo técnico con semillas 0–99. El registro o manifiesto de ejecución refleja las cuatro generaciones, 8 equipos, 2 élites, dos casos de entrenamiento por generación y 4 casos de validación del campeón. |
| Pendiente antes de S03 | Se necesitan los registros de validación por episodio, una ruta y huella verificable por artefacto G0 y seleccionado de cada réplica y brazo, y los límites efectivos, incluidos cortes. | Atlas comprueba procedencia y congelación. Sentinel coteja elección y custodia antes de abrir la reserva. |
| Pendiente para aceptar trazas de integración | Verificado el snapshot del motor y el digest del evaluador con acciones técnicas. Falta cotejar exportación completa, las activaciones y el estado temporal del visor. Los índices ignorados por muerte cuentan en el digest y se necesitan los índices crudos aportados por el exportador. | Atlas conserva cuatro `rawActions` por decisión, incluidos los de muertos, y Sentinel coteja digest y métricas con reproducción desde el mismo modelo y mundo. |
| Límite de interpretación | El motor usa el mismo generador para varios sorteos de enemigos. Rush consume un sorteo adicional al crear el enemigo extra, así que a partir de ahí el azar de aparición puede divergir del caso base. | Analizar por familia según el diseño. El resultado entre familias caracteriza distribuciones distintas, no la contribución aislada de un enemigo adicional con el resto de apariciones alineadas. |

No se detectaron fallos bloqueantes en las reglas y métricas cubiertas por estas pruebas.
