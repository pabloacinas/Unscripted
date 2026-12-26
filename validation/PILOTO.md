# Unscripted | Piloto exploratorio v1

Rige [PLAN.md](../docs/PLAN.md). El [protocolo amplio](../docs/PROTOCOLO.md) queda para una campaña posterior. El objetivo del piloto es comprobar el circuito completo bajo un presupuesto local y describir el rendimiento observado.

## Congelación y ejecución

- `pilot.json` contiene ocho semillas base de entrenamiento, cuatro base de validación y dos evolutivas. Orden fijo. Para G0–G3 usar los pares consecutivos de `train` en ese orden en todos los brazos y réplicas. Las semillas evolutivas se reutilizan por par de brazos; verificar agenda e identidad de las poblaciones iniciales con los registros de Darwin.
- La reserva contiene base conocida (4), sparse (2) y rush (2), sin duplicados entre particiones y fuera de 0–99. Cada semilla es un entero sin signo de 32 bits. Se genera una vez con el azar del sistema y se conserva fuera del espacio compartido. `pilot.commitment.json` contiene la huella SHA-256 de los bytes exactos de la reserva y de los insumos públicos y de análisis. El piloto no recibe la ruta de custodia. La separación es operativa en una máquina de usuario compartido.
- Cada uno de los cuatro entrenamientos previstos usa ocho equipos, dos élites, G0–G3, dos casos de entrenamiento por generación y cuatro de validación por campeón. Topes de 120 s de CPU, 180 s de pared, 50 000 pasos y un hilo de cálculo. Conservar causas de corte, generaciones completas, pasos, tiempos y artefactos. No admitir candidatos parciales. Si un brazo termina antes que su par, registrar la diferencia de exposición y comparar a presupuesto efectivo.
- Antes de abrir la reserva en S03, fijar por réplica las rutas, huellas, generación y candidato de cada modelo G0 y seleccionado, comprobar configuración, agenda, controles y registros de validación, y congelar esta revisión del análisis. La apertura se verificará contra la huella previa registrada en S02. El orden de casos será base, sparse, rush y el orden dentro de cada lista. Una vez abierta, conservar todas las incidencias y episodios previstos.
- Selección según APRENDIZAJE. Para cada generación, Darwin nomina al campeón en entrenamiento y lo evalúa en los cuatro casos de validación. Entre campeones elegibles gana el de más victorias de validación, luego mayor media del auxiliar y luego la generación más temprana. El auxiliar pondera progreso 0,60, pasos con cuatro vivos respecto a 300 en 0,30 y salud final media en 0,10. La extinción en frontera conserva 29/30 en la oleada en curso. El límite de 300 ticks evalúa normalmente el episodio.

## Comparadores congelados

Todos los brazos reciben los ocho casos reservados en cada réplica. Las observaciones, orden, catálogo de acciones y resolución motora son comunes.

| Brazo | Modelo | Transferencia en evaluación |
| --- | --- | --- |
| Azar | Elección uniforme independiente entre los diez índices para cada agente y tick, incluidos índices de acciones inviables y agentes muertos | Sí |
| G0 | Campeón de G0 elegido en entrenamiento con transferencia habilitada | Sí |
| Seleccionado | Campeón elegido mediante la validación del entrenamiento con transferencia habilitada | Sí |
| Ablación al evaluar | Mismo artefacto seleccionado y mismo caso | No |
| Reentrenado | Campeón elegido mediante la validación del entrenamiento con transferencia deshabilitada | No |

Para el azar, registrar semilla de episodio derivada de réplica, escenario y semilla de mundo según `random_seed`. Usar PCG64 con SeedSequence por tick observado. La secuencia queda fijada aunque el episodio termine temprano. La ablación conserva el mismo índice de transferencia y registra intentos deshabilitados.

## Análisis fijado antes de la prueba

1. Un registro por réplica, brazo y caso, con ID, escenario, semilla, configuración efectiva, revisión, digest de acciones y, cuando se aplique, huella de modelo. Registrar victoria, oleadas completadas, fracción, pasos con cuatro vivos, supervivientes, salud final y razón terminal. Cuando exista cobertura íntegra de eventos, anotar primera muerte, intentos y transferencias, y cantidad. Si no muere nadie, primera muerte queda censurada al tick final.
2. Presentar por réplica y brazo el denominador previsto, válido y victorias, tasa sobre válidos e intervalo extremo contando faltantes como derrotas o como victorias. Mostrar medias de oleadas y supervivientes por familia. Una interrupción técnica, un modelo ausente o una traza inválida dejan la observación como ausente y requieren motivo. Separar ausencia de resultado y derrota.
3. Dentro de cada réplica y familia, comparar oleadas medias emparejadas por caso para seleccionado menos azar, seleccionado menos G0, seleccionado menos ablación y reentrenado menos ablación. Mostrar número de pares y victorias por condición. Presentar diferencias de medias y tasas entre bancos por brazo como contraste descriptivo de escenarios. Cada réplica se muestra individualmente. No se usarán pruebas de significación ni se aplicará el criterio confirmatorio de cinco réplicas.
4. Informar victorias verificadas por repetición y desempeño bajo los topes. Identificar cuándo G0 y seleccionado comparten artefacto. Los cambios al quitar la transferencia miden dependencia de esa capacidad en estas condiciones. Cooperación y especialización se describen con evidencia de eventos y exposición, incluidas las limitaciones de comparación con dos réplicas.
5. Contrastar las trazas completas elegidas con las métricas registradas y verificar la huella de acciones siguiendo APRENDIZAJE. Para cada brazo y familia reproducir el primer caso, en la primera réplica, y toda victoria presentada como ejemplo. Mantener fecha, versión y primer tick divergente cuando algo falle.

Las funciones de comparación y reconstrucción de métricas están en `pilot_analysis.py`. Las pruebas de S02 usan exclusivamente semillas técnicas y datos sintéticos.
