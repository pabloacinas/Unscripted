# Informe científico — Demostracion Inicial v2

- **Identificador:** `exp-demo-v2`
- **Fecha de generación del informe:** `2026-12-26T14:24:11Z`
- **Estado del experimento:** `completed` (15/15 generaciones completadas)
- **Motor de simulación:** `world/v2` (protagonistas simétricos Alpha, Beta, Gamma y Delta)
- **Escenario y dificultad:** `base` / `normal` · Objetivo `10` oleadas
- **Cooperación (transferencia de alimento):** `Activada`
- **Población y arquitectura:** `16` equipos · `mlp_v2` · selección `boltzmann_seeded`

## Resumen cuantitativo (datos reales de `metrics.jsonl`)

| Métrica | Gen 0 (inicial) | Última gen (`G14`) | Mejor validación (`G13`) | Línea base azar |
| --- | ---: | ---: | ---: | ---: |
| Oleadas medias (evaluación) | 6,33 | 8,33 | 8,33 | 6,33 |
| Mejor oleada alcanzada | 7,0 | 10,0 | 10,0 | N/D |
| Tasa de victorias | 0,0 % | 0,0 % | 0,0 % | 0,0 % |
| Supervivientes al final | 0,00 | 0,17 | 0,17 | 0,00 |
| Fitness medio (evaluación) | 0,5085 | 0,6977 | 0,6977 | N/D |

## Dinámica de entrenamiento, acciones y supervivencia

- **Última generación entrenamiento:** fitness medio `0,6334`, mejor `0,7068`, oleadas medias `7,53`.
- **Acciones sin efecto (`invalidRate`):** `50,8 %` frente a `34,8 %` en política aleatoria.
- **Diversidad poblacional:** distancia genotípica L2 `7,519` (`ratioG0 = 0,31`), genomas únicos `100,0 %`.
- **Causas de muerte acumuladas en la última evaluación:** depredadores `22`, hambre `1`, otras `0`.
- **Recursos compartidos (última evaluación):** `10` entregas efectivas de `295` intentos (`8` ante necesidad real del receptor).
- **Rendimiento en CPU:** `21386` pasos/s, pasos acumulados `239868`.

> Nota de rigor científico: las métricas anteriores reflejan únicamente validación interna del experimento. La eficacia científica definitiva y la atribución de cooperación aprendida requieren evaluación independiente sobre casos reservados vírgenes.

## Hitos registrados

- **Gen 0 (`record`):** Nuevo récord en validación: 7 oleadas completadas (media 6.33).
- **Gen 0 (`first_coop`):** Primera transferencia efectiva de alimento en validación (12 entregas, 4 ante necesidad).
- **Gen 1 (`record`):** Nuevo récord en validación: 8 oleadas completadas (media 6.33).
- **Gen 2 (`record`):** Nuevo récord en validación: 9 oleadas completadas (media 7.17).
- **Gen 13 (`record`):** Nuevo récord en validación: 10 oleadas completadas (media 8.33).
