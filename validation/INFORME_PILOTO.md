# Unscripted | Informe experimental del piloto 001

**Veredicto del piloto exploratorio: APROBADO CON RESERVAS.** El circuito de entrenamiento, congelación, reproducción y evaluación independiente funcionó. Ninguno de los 80 episodios de prueba alcanzó el objetivo de completar diez oleadas con los cuatro protagonistas vivos. Todos terminaron por extinción. Las políticas seleccionadas completaron menos oleadas que el azar en las dos réplicas y en las tres familias evaluadas.

## Auditoría previa y apertura

Cotejé los 79 artefactos con `freeze.json` y la huella anunciada antes de S03. Verifiqué el manifiesto público, el protocolo, el análisis y las fuentes de mundo y aprendizaje que constaban en los registros. La agenda de dos casos por generación y cuatro de validación coincidió en los dos brazos de cada réplica. Reconstruí las poblaciones iniciales y el linaje por torneo, elitismo y mutación. Reproduje los 256 episodios de entrenamiento y los 64 de validación sin volver a entrenar. Verifiqué la clasificación de los candidatos, los pesos de los campeones y el desempate de la selección final.

Cotejé las 16 trazas de validación, sus cuatro series y el catálogo exportado. Los 2.821 fotogramas coincidieron en estados, eventos, acciones crudas y decisiones. Las activaciones coincidieron con tolerancias relativa de 10⁻⁶ y absoluta de 10⁻⁷. Verifiqué la correspondencia entre cada decisión y el tick de la observación. La auditoría comprobó los datos que consume el visor. La interacción visual queda fuera de esta comprobación.

Después de guardar el acta previa y de fijar las huellas de los scripts de S03, cotejé la reserva con la huella publicada en S02 y comprobé la disjunción de las semillas. El archivo abierto conserva los bytes exactos de la reserva. Una segunda ejecución desde ese archivo produjo los mismos 80 registros y 15 trazas, byte a byte. Cada traza seleccionada se comprobó también inyectando solo las acciones registradas al motor. Las 29 pruebas técnicas pasaron. Volví a verificar los 79 artefactos congelados al finalizar. [Auditoría previa](../runs/piloto-001/validation/auditoria-preapertura.json) · [Acta de apertura](../runs/piloto-001/validation/apertura.json) · [Casos abiertos](../runs/piloto-001/validation/casos-abiertos.json)

## Presupuesto y modelos seleccionados

Todos los brazos completaron G0–G3 con ocho equipos, dos élites y un hilo configurado por biblioteca numérica. Ninguno alcanzó los topes de 50.000 pasos, 120 s de CPU o 180 s de pared por brazo. La evaluación reservada con las comprobaciones de reproducción consumió 5,36 s de CPU y 5,42 s de pared en la primera ejecución.

| Réplica | Transferencia al entrenar | Pasos | CPU s | Pared s | Modelo seleccionado |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Sí | 13.899 | 3,70 | 3,88 | G0, candidato 1 |
| 1 | No | 13.580 | 3,95 | 4,05 | G0, candidato 1 |
| 2 | Sí | 13.283 | 3,94 | 4,00 | G1, candidato 2 |
| 2 | No | 12.539 | 3,66 | 3,73 | G0, candidato 5 |

En la réplica 1, el seleccionado, el comparador G0 y el modelo elegido tras entrenar sin transferencia tienen los mismos pesos. En la réplica 2, el seleccionado con transferencia ganó a G0 en la puntuación auxiliar de validación, 0,438 frente a 0,43375, y empató con G2. El criterio de generación más temprana resolvió los empates.

## Resultados en la reserva

Cada celda es la media de oleadas completadas. Por cada réplica y brazo hubo 4/4 casos válidos en base y 2/2 en cada familia nueva, para un total de 8/8. En todas las filas hubo 0/8 victorias y una media de 0 supervivientes finales. En cada familia la tasa observada y sus límites por faltantes fueron 0 %. El máximo individual fue de siete oleadas, con azar en el primer caso sparse de la réplica 1. Los modelos seleccionados alcanzaron un máximo de seis en ambas réplicas.

| Réplica | Brazo | Base | Sparse | Rush | Familias nuevas | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | Azar | 6 | 6,5 | 6 | 6,25 | 6,125 |
| 1 | G0 | 5,75 | 5 | 4,5 | 4,75 | 5,25 |
| 1 | Seleccionado | 5,75 | 5 | 4,5 | 4,75 | 5,25 |
| 1 | Ablación al evaluar | 5,75 | 5 | 4 | 4,5 | 5,125 |
| 1 | Reentrenado sin transferencia | 5,75 | 5 | 4 | 4,5 | 5,125 |
| 2 | Azar | 6 | 5,5 | 5 | 5,25 | 5,625 |
| 2 | G0 | 5 | 5 | 4,5 | 4,75 | 4,875 |
| 2 | Seleccionado | 5,25 | 5 | 3,5 | 4,25 | 4,75 |
| 2 | Ablación al evaluar | 5,25 | 5 | 3,5 | 4,25 | 4,75 |
| 2 | Reentrenado sin transferencia | 5 | 5 | 4 | 4,5 | 4,75 |

Diferencias en media de oleadas, siempre sobre los mismos casos dentro de cada réplica y familia. Hay cuatro pares en base, dos en sparse y dos en rush. Ambos brazos de cada comparación tuvieron cero victorias.

| Réplica | Familia | Seleccionado − azar | Seleccionado − G0 | Seleccionado − ablación | Reentrenado − ablación |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Base | −0,25 | 0 | 0 | 0 |
| 1 | Sparse | −1,5 | 0 | 0 | 0 |
| 1 | Rush | −1,5 | 0 | +0,5 | 0 |
| 2 | Base | −0,75 | +0,25 | 0 | −0,25 |
| 2 | Sparse | −0,5 | 0 | 0 | 0 |
| 2 | Rush | −1,5 | −1 | 0 | +0,5 |

En las ocho partidas de cada réplica, el seleccionado completó en promedio 0,875 oleadas menos que el azar. La ventaja de G1 sobre G0 en validación en la réplica 2 no se sostuvo en el conjunto reservado completo. Allí la diferencia fue de −0,125 oleadas, con +0,25 en base y −1 en rush. Las dos réplicas seleccionadas promediaron una oleada menos en el banco de familias nuevas que en base. La tasa de victoria siguió en cero.

## Conducta y transferencia

- **Transferencia observada.** El seleccionado hizo 1 entrega efectiva de 304 intentos en la réplica 1 y 2 de 110 en la réplica 2. El azar hizo 26 de 525 y 16 de 523, respectivamente. Son recuentos de acciones, con distinta exposición temporal y espacial por brazo. La existencia de entregas en el comparador uniforme muestra que una entrega por sí sola puede aparecer sin aprendizaje.
- **Efecto de la ablación.** En rush, réplica 1, el único cambio en oleadas se concentró en el segundo caso. Hubo una entrega en el tick 71 a un receptor con hambre 70/100 y sin comida en el estado previo. El episodio completó cinco oleadas con transferencia y cuatro al deshabilitarla. La primera muerte sucedió en el tick 60 en ambas condiciones. En la réplica 2, las dos entregas ocurrieron en sparse, en el tick 2 y con hambre 1/100 en el estado previo de ambos receptores. Deshabilitarlas dejó igual el recuento de oleadas. El reentrenado empató con la ablación en la media total de ambas réplicas, con diferencias de distinto signo por familia en la réplica 2.
- **Diferencias entre protagonistas.** En el seleccionado de la réplica 1, el agente 0 ejecutó 27 recolecciones en 1.170 ticks vivo y el agente 2 aplicó 60 ataques en 1.223 ticks vivo. Ese patrón ya estaba en el comparador G0 con los mismos pesos. En el seleccionado de la réplica 2, el agente 1 esperó 663 de 886 ticks vivo y el agente 0 aplicó 58 ataques en 1.249 ticks vivo. Son perfiles de acción observados. Falta evidencia de especialización aprendida que se mantenga al controlar la posición y las oportunidades disponibles.

## Límites de interpretación y reproducción

El piloto tiene dos semillas evolutivas y ocho casos reservados compartidos entre brazos, con solo dos casos por familia nueva. El entrenador llegó a cuatro generaciones y la selección retuvo G0 en tres de cuatro brazos. Las comparaciones evalúan este banco, esta agenda y estos modelos. El azar exógeno de rush diverge del caso base por el consumo adicional al generar enemigos y se compara por familia. No se estimó significación ni se aplicó el criterio confirmatorio del protocolo amplio. Los 80 episodios son observaciones emparejadas de dos réplicas.

Los registros por episodio incluyen huella de acciones, métricas, primer fallecimiento, exposiciones por protagonista y contexto previo de las entregas. Las 15 trazas comprimidas cubren la primera réplica, los cinco comparadores y el primer caso de cada familia. No hubo victorias que añadieran casos a esa muestra. [Episodios](../runs/piloto-001/validation/episodios.jsonl) · [Agregados, contrastes y huellas](../runs/piloto-001/validation/resultados.json) · [Trazas](../runs/piloto-001/validation/trazas)

Desde la raíz del proyecto, la repetición escribe en una carpeta nueva. El script de auditoría se limita a leer el piloto congelado. Se reutilizan las semillas ahora abiertas.

```powershell
$repeticion = Join-Path ([IO.Path]::GetTempPath()) "unscripted-s03-repeticion"
New-Item -ItemType Directory -Path $repeticion -ErrorAction Stop | Out-Null
python -B -m validation.audit_pilot --out "$repeticion/auditoria.json"
if ($LASTEXITCODE -ne 0) { throw "Falló la auditoría previa" }
python -B -m validation.evaluate_pilot --opened runs/piloto-001/validation/casos-abiertos.json --audit "$repeticion/auditoria.json" --out $repeticion
if ($LASTEXITCODE -ne 0) { throw "Falló la evaluación" }
Get-FileHash "$repeticion/episodios.jsonl", "runs/piloto-001/validation/episodios.jsonl"
```

El expediente incluye [el script de auditoría](audit_pilot.py), [el evaluador](evaluate_pilot.py) y [el diseño predefinido](PILOTO.md).
