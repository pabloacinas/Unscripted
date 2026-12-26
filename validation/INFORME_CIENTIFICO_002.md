# Unscripted — Informe Científico Independiente (Iteración 002)

**Autor:** Sentinel (investigación independiente y aseguramiento de calidad)  
**Fecha:** 2026-12-26  
**Protocolo rector:** `docs/PROTOCOLO_002.md`  
**Veredicto científico de eficacia del aprendizaje:** **APROBADO CON RESERVAS**

> **Conclusión principal:** En los 40 casos vírgenes de la reserva independiente (`1.000` episodios totales, reproducidos dos veces byte a byte), las políticas neuronales entrenadas en `WorldV2` **superan de forma clara, consistente y generalizable** al azar uniforme y a la generación inicial `G0` en las cinco réplicas y en los cuatro grupos evaluados (`+3,513` oleadas medias en `base/normal`, `p = 1/32 = 0,03125`, `9/200` victorias reales `W10/4` frente a `0/200` en azar y `G0`). Se mantienen **dos reservas científicas**: (1) la tasa de acciones sin efecto (`69,0 %`) supera el umbral de alerta del 50 % por una estrategia emergente de golpear continuamente (`melee` = `52,6 %` de los intentos sin coste energético cuando no hay objetivo), y (2) **no se demuestra cooperación aprendida** según la regla predefinida de 4 criterios (`2/4` cumplidos).

---

## 1. Integridad, custodia y reproducibilidad de la evaluación ciega

| Elemento verificado | Resultado | Huella SHA-256 |
| --- | --- | --- |
| Compromiso previo `validation/holdout_002.commitment.json` | Verificado (0 solapamientos con `0..99` y 122 semillas excluidas de `piloto-001`) | `a21d66e8190f27ea9e9cf39af9310a407728ef95474df08b279bfe58de6e8f71` |
| Reserva ciega `validation/holdout_002_cases.json` | 40 casos vírgenes (`16 base/normal`, `8 sparse/normal`, `8 rush/normal`, `8 base/hard`) | `b05b52caf4d9f35526e0c1df18dc345698d2cb5be83799340a3aa83b924399c0` |
| Manifiesto de candidatos `runs/validation_candidates_002.json` | 5 réplicas emparejadas; criterio de selección recalculado 10/10 exacto | `eb1687578db9a430279659169f2bef07e3c495a44595c9601d25d08dd9dc2548` |
| Inmutabilidad `runs/piloto-001/freeze.json` | 79/79 artefactos intactos (`validation.audit_pilot` EXIT=0) | `eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af` |
| Paridad de configuración `coop` vs `nocoop` (`r1..r5`) | Únicas claves distintas: `{'cooperation', 'name'}` | Verificado en las 5 réplicas |
| Evaluación independiente `validation/eval_002_run1/episodios.jsonl` | **1.000/1.000 episodios válidos** (38,45 s CPU, 38,66 s pared), **reproducidos 2 veces byte a byte** | `9a758e5f85d1079510d9d087d62ecddb669fc59bd07112173665ad354892b400` |

Archivo cuantitativo completo: `validation/results_002.json`. Ninguna semilla privada de `holdout_002_cases.json` se expone en este informe.

---

## 2. Contraste confirmatorio primario (`known_base_normal`)

- **Contraste:** `selected − random_uniform` en media de `waves_cleared` sobre los 16 casos inéditos `base/normal` por réplica (`80` pares totales).
- **Diferencias por réplica (`r1..r5`):** `[+3,250, +3,563, +3,563, +3,625, +3,563]` oleadas.
- **Réplicas estrictamente positivas:** **`5 / 5`** (criterio: `5/5`).
- **Media:** **`+3,513`** oleadas (mediana `+3,563`, rango `[+3,250, +3,625]`; criterio: `≥ +0,5`).
- **Prueba unilateral exacta de signos:** **`p = 1/32 = 0,03125`**.
- **Resultado del criterio confirmatorio:** **CUMPLIDO (`confirmatory_criterion_met = true`)**.

---

## 3. Resultados completos por grupo y brazo (agregado de las 5 réplicas)

Cada grupo evalúa `5 × 16 = 80` episodios en `known_base_normal`, `5 × 8 = 40` episodios en cada familia nueva (`sparse`, `rush`, `hard`) y `5 × 40 = 200` episodios por brazo en `all`. En todos los grupos hubo `100 %` de episodios válidos (`missing = 0`, por lo que los límites de tasa de victoria coinciden con la tasa observada).

| Grupo | Brazo | Oleadas medias | Victorias `W10/4` | Supervivientes medios | Duración media (ticks) | % sin efecto (`no_effect`) | Entregas (`ef. / int.`, `nec.`) | Muertes (`enem. / hambre`) |
| --- | --- | ---: | :---: | ---: | ---: | ---: | :---: | :---: |
| **`known_base_normal`** (80 ep.) | `random_uniform` | 6,150 | 0/80 (0,0 %) | 0,000 | 207,2 | 34,5 % | 294 / 5.612 (169) | 301 / 19 |
| | `g0` | 6,388 | 0/80 (0,0 %) | 0,000 | 213,0 | 56,1 % | 158 / 4.160 (91) | 281 / 39 |
| | **`selected`** | **9,662** | **7/80 (8,8 %)** | **1,488** | **296,2** | 69,7 % | 221 / 3.181 (100) | 145 / 56 |
| | `ablation` | 9,600 | 7/80 (8,8 %) | 1,550 | 295,0 | 69,8 % | 0 / 3.133 (0) | 127 / 69 |
| | `nocoop` | 9,600 | 3/80 (3,8 %) | 1,350 | 294,9 | 66,5 % | 0 / 2.826 (0) | 146 / 66 |
| **`gen_sparse_normal`** (40 ep.) | `random_uniform` | 5,825 | 0/40 (0,0 %) | 0,000 | 198,7 | 37,3 % | 84 / 2.678 (54) | 144 / 16 |
| | `g0` | 5,775 | 0/40 (0,0 %) | 0,000 | 196,2 | 58,2 % | 76 / 2.087 (47) | 137 / 23 |
| | **`selected`** | **8,650** | 0/40 (0,0 %) | **0,500** | 276,8 | 70,3 % | 95 / 1.757 (46) | 88 / 52 |
| | `ablation` | 8,475 | 0/40 (0,0 %) | 0,175 | 273,9 | 70,7 % | 0 / 1.713 (0) | 94 / 59 |
| | `nocoop` | **8,950** | 0/40 (0,0 %) | **0,500** | **281,9** | 67,5 % | 0 / 1.462 (0) | 92 / 48 |
| **`gen_rush_normal`** (40 ep.) | `random_uniform` | 5,175 | 0/40 (0,0 %) | 0,000 | 178,9 | 32,9 % | 152 / 2.284 (92) | 158 / 2 |
| | `g0` | 5,300 | 0/40 (0,0 %) | 0,000 | 182,0 | 53,7 % | 49 / 1.754 (23) | 149 / 11 |
| | **`selected`** | **9,000** | **2/40 (5,0 %)** | **0,600** | **285,1** | 67,7 % | 86 / 1.545 (37) | 106 / 30 |
| | `ablation` | 8,875 | 0/40 (0,0 %) | 0,525 | 280,8 | 67,9 % | 0 / 1.496 (0) | 110 / 29 |
| | `nocoop` | 8,600 | 0/40 (0,0 %) | 0,350 | 273,3 | 64,3 % | 0 / 1.197 (0) | 122 / 24 |
| **`gen_base_hard`** (40 ep.) | `random_uniform` | 4,875 | 0/40 (0,0 %) | 0,000 | 168,8 | 34,9 % | 84 / 2.212 (54) | 156 / 4 |
| | `g0` | 5,125 | 0/40 (0,0 %) | 0,000 | 173,8 | 54,4 % | 80 / 1.752 (50) | 149 / 11 |
| | `selected` | 7,150 | 0/40 (0,0 %) | 0,000 | 236,8 | 67,1 % | 72 / 1.258 (31) | 144 / 16 |
| | `ablation` | **7,225** | 0/40 (0,0 %) | 0,000 | **238,1** | 67,5 % | 0 / 1.298 (0) | 137 / 23 |
| | `nocoop` | 7,100 | 0/40 (0,0 %) | 0,000 | 235,7 | 64,4 % | 0 / 1.157 (0) | 145 / 15 |
| **`all`** (200 ep.) | `random_uniform` | 5,635 | 0/200 (0,0 %) | 0,000 | 192,2 | 34,9 % | 614 / 12.786 (369) | 759 / 41 |
| | `g0` | 5,795 | 0/200 (0,0 %) | 0,000 | 195,6 | 55,8 % | 363 / 9.753 (211) | 716 / 84 |
| | **`selected`** | **8,825** | **9/200 (4,5 %)** | **0,815** | **278,2** | 69,0 % | 474 / 7.741 (214) | 483 / 154 |
| | `ablation` | 8,755 | 7/200 (3,5 %) | 0,760 | 276,5 | 69,2 % | 0 / 7.640 (0) | 468 / 180 |
| | `nocoop` | 8,770 | 3/200 (1,5 %) | 0,710 | 276,1 | 65,9 % | 0 / 6.642 (0) | 505 / 153 |

*Nota:* Ningún candidato utilizó `action_masking=True`, por lo que `random_masked` no aplica según `PROTOCOLO_002.md` §4.

---

## 4. Desglose por réplica (`r1..r5`)

### 4.1 `known_base_normal` (16 episodios por brazo)

| Réplica | `random_uniform` | `g0` | `selected` (victorias) | `ablation` | `nocoop` (victorias) | `sel − rnd` | `sel − abl` |
| --- | ---: | ---: | :---: | ---: | :---: | ---: | ---: |
| `r1` | 6,000 | 6,188 | 9,250 (`0/16`) | 9,688 | 9,938 (`1/16`) | **+3,250** | −0,438 |
| `r2` | 6,125 | 6,438 | 9,688 (`3/16`) | 9,500 | 9,750 (`1/16`) | **+3,562** | +0,188 |
| `r3` | 6,312 | 6,375 | 9,875 (`1/16`) | 9,938 | 9,438 (`1/16`) | **+3,562** | −0,062 |
| `r4` | 6,250 | 6,750 | 9,875 (`3/16`) | 9,438 | 9,438 (`0/16`) | **+3,625** | +0,438 |
| `r5` | 6,062 | 6,188 | 9,625 (`0/16`) | 9,438 | 9,438 (`0/16`) | **+3,562** | +0,188 |

### 4.2 Total de la reserva `all` (40 episodios por brazo)

| Réplica | `random_uniform` | `g0` | `selected` (victorias · `% no_eff` · `ef./nec.`) | `ablation` | `nocoop` (victorias · `% no_eff`) | `sel − abl` | `nc − abl` |
| --- | ---: | ---: | :---: | ---: | :---: | ---: | ---: |
| `r1` | 5,550 | 5,425 | 8,400 (`0/40` · 66,2 % · 38/11) | 8,650 | 9,250 (`1/40` · 70,0 %) | −0,250 | +0,600 |
| `r2` | 5,650 | 6,050 | 9,050 (`4/40` · 69,9 % · 234/110) | 8,700 | 9,075 (`1/40` · 61,0 %) | +0,350 | +0,375 |
| `r3` | 5,675 | 5,900 | 9,100 (`1/40` · 65,9 % · 60/21) | 8,975 | 8,725 (`1/40` · 68,4 %) | +0,125 | −0,250 |
| `r4` | 5,725 | 5,975 | 8,975 (`4/40` · 74,0 % · 63/31) | 9,025 | 8,600 (`0/40` · 63,4 %) | −0,050 | −0,425 |
| `r5` | 5,575 | 5,625 | 8,600 (`0/40` · 69,0 % · 79/41) | 8,425 | 8,200 (`0/40` · 66,6 %) | +0,175 | −0,225 |

---

## 5. Contrastes secundarios emparejados (5 réplicas)

Los IC 95 % por bootstrap emparejado por caso dentro de cada réplica están almacenados en `validation/results_002.json`.

| Grupo | Contraste | Media Δ oleadas | Réplicas > 0 | Mín | Máx |
| --- | --- | ---: | :---: | ---: | ---: |
| `known_base_normal` | `selected − random_uniform` | **+3,513** | **5/5** | +3,250 | +3,625 |
| | `selected − g0` | **+3,275** | **5/5** | +3,062 | +3,500 |
| | `selected − ablation` | +0,062 | 3/5 | −0,438 | +0,438 |
| | `nocoop − ablation` | 0,000 | 2/5 | −0,500 | +0,250 |
| `gen_sparse_normal` | `selected − random_uniform` | **+2,825** | **5/5** | +2,125 | +3,375 |
| | `selected − g0` | **+2,875** | **5/5** | +2,375 | +3,375 |
| | `selected − ablation` | +0,175 | 2/5 | −0,125 | +0,625 |
| | `nocoop − ablation` | +0,475 | 3/5 | −0,375 | +1,250 |
| `gen_rush_normal` | `selected − random_uniform` | **+3,825** | **5/5** | +3,375 | +4,125 |
| | `selected − g0` | **+3,700** | **5/5** | +3,500 | +3,875 |
| | `selected − ablation` | +0,125 | 3/5 | −0,875 | +0,625 |
| | `nocoop − ablation` | −0,275 | 1/5 | −1,750 | +0,875 |
| `gen_base_hard` | `selected − random_uniform` | **+2,275** | **5/5** | +2,000 | +2,625 |
| | `selected − g0` | **+2,025** | **5/5** | +1,750 | +2,125 |
| | `selected − ablation` | −0,075 | 1/5 | −0,250 | +0,125 |
| | `nocoop − ablation` | −0,125 | 2/5 | −0,625 | +0,500 |
| `all` | `selected − random_uniform` | **+3,190** | **5/5** | +2,850 | +3,425 |
| | `selected − g0` | **+3,030** | **5/5** | +2,975 | +3,200 |
| | `selected − ablation` | +0,070 | 3/5 | −0,250 | +0,350 |
| | `nocoop − ablation` | +0,015 | 2/5 | −0,425 | +0,600 |

**Caída de generalización (`selected`):** respecto a `base/normal` (`9,662`), pierde `−1,012` oleadas en `sparse`, `−0,662` en `rush` y `−2,512` en `hard`, pero **mantiene ganancias `5/5` positivas sobre azar y `G0` en las tres variantes inéditas**, incluidas `2/40` victorias reales `W10/4` en `rush`.

---

## 6. Evaluación de la alerta `no_effect` (> 50 %) y eficiencia por acción

Según `PROTOCOLO_002.md` §5.6, `selected` (`69,0 %`), `nocoop` (`65,9 %`) y `g0` (`55,8 %`) superan el umbral de alerta del 50 %. El desglose real sobre los 200 episodios de reserva explica exactamente el fenómeno:

| Acción | `random_uniform` (`% int.` · `% ef.`) | `g0` (`% int.` · `% ef.`) | `selected` (`% int.` · `% ef.`) | `nocoop` (`% int.` · `% ef.`) |
| --- | :---: | :---: | :---: | :---: |
| `wait` | 10,3 % · 100,0 % | 9,7 % · 100,0 % | 3,6 % · 100,0 % | 5,4 % · 100,0 % |
| `move_n/e/s/w` (media) | 39,8 % · 95,2 % | 33,5 % · 65,1 % | 19,2 % · 78,6 % | 19,9 % · 84,8 % |
| `gather_food` | 10,1 % · 33,4 % | 9,2 % · 23,1 % | 10,7 % · 20,9 % | 11,2 % · 21,0 % |
| `eat` | 9,9 % · 37,6 % | 9,9 % · 25,0 % | 4,9 % · **46,9 %** | 4,8 % · **50,9 %** |
| `rest` | 10,0 % · 80,2 % | 11,0 % · 52,4 % | 5,3 % · 68,5 % | 4,9 % · 64,4 % |
| **`melee`** | 10,0 % · 14,5 % (`1.853` golpes) | 19,1 % · 10,4 % (`2.532` golpes) | **52,6 % · 7,5 % (`7.966` golpes)** | **50,5 % · 7,8 % (`7.692` golpes)** |
| `give_food` | 10,0 % · 4,8 % (`614` u.) | 7,6 % · 3,7 % (`363` u.) | 3,9 % · 6,1 % (`474` u.) | 3,4 % · 0,0 % (`0` u.) |

- **Hecho observado:** En `selected`, `melee` representa **52,6 %** de los intentos (`105.559` de `200.799` ticks vivo) y genera **`97.593` de las acciones sin efecto** (`70,5 %` de todo el `no_effect`). Al mismo tiempo, los golpes efectivos por cada 1.000 ticks vivo pasan de **`14,5`** (azar) y **`19,9`** (`g0`) a **`39,7`** (`selected`, **2,7× azar**), y la eficiencia de `eat` sube de `25,0 %` (`g0`) a `46,9 %` (`selected`) / `50,9 %` (`nocoop`).
- **Interpretación (distinta del hecho):** No se trata de *reward hacking* en el sentido de subir `fitness` sin mejorar supervivencia: las oleadas suben `+3,03` a `+3,83` y aparecen victorias reales. Las políticas descubrieron una táctica emergente de **defensa estática por repetición de `melee`** (porque en `WorldV2` fallar un golpe cuesta 0 energía, mantiene al personaje en posición defensiva y golpea instantáneamente a cualquier lobo que entre a distancia 1, además del incentivo `+0,05 * active_defense` frente a `-0,04 * invalid_rate`).
- **Reserva:** Esta táctica infla `no_effect` al `69,0 %` y limita la movilidad/recolección óptima; en una futura Iteración 003 conviene evaluar un pequeño coste energético por golpe fallido o comparar explícitamente `action_masking=True` vs `False`.

---

## 7. Evaluación de cooperación aprendida (criterios `C1..C4`)

| Criterio predefinido (`PROTOCOLO_002.md` §5.7) | Evidencia observada (200 episodios `all`) | Resultado |
| --- | --- | :---: |
| **C1:** Entregas efectivas > `random_uniform` en mayoría de réplicas | `selected`: `474` u. (**`2,36` u. / 1.000 ticks vivo**) vs `random_uniform`: `614` u. (**`4,81` u. / 1.000 ticks vivo**) | **NO (`FALSE`)** |
| **C2:** Proporción de entregas con necesidad (`hunger ≥ 50` o `food == 0`) > `random_uniform` | `selected`: `214/474` (**`45,1 %`**, `1,07`/1.000 ticks) vs `random_uniform`: `369/614` (**`60,1 %`**, `2,89`/1.000 ticks) | **NO (`FALSE`)** |
| **C3:** `selected − ablation > 0` en mayoría de réplicas | `3/5` réplicas positivas en `all` (`r2 +0,350`, `r3 +0,125`, `r5 +0,175`; `r1 −0,250`, `r4 −0,050`) | **SÍ (`TRUE`)** |
| **C4:** Media global `selected − ablation > 0` | `+0,070` oleadas en `all` (`+0,062` en `base`, `+0,175` en `sparse`, `+0,125` en `rush`, `−0,075` en `hard`) | **SÍ (`TRUE`)** |

**Etiqueta obligatoria:** **Transferencia ocasional / efecto marginal no confirmado (cooperación aprendida no demostrada).**  
El brazo entrenado sin cooperación (`nocoop`: `8,770` oleadas medias) prácticamente igualó a `selected` (`8,825`) y `ablation` (`8,755`), llegando incluso a superarlo en `sparse` (`8,950` vs `8,650`).

**Matriz `4×4` agregada de transferencias efectivas (`selected`, 200 episodios, filas = donante → columnas = receptor `[Alpha, Beta, Gamma, Delta]`):**

| Donante \ Receptor | Alpha | Beta | Gamma | Delta |
| --- | ---: | ---: | ---: | ---: |
| **Alpha** | 0 | 21 | 35 | 19 |
| **Beta** | 25 | 0 | 35 | 48 |
| **Gamma** | 44 | 53 | 0 | 58 |
| **Delta** | 38 | 57 | 41 | 0 |

*Hipótesis abierta (no conclusión confirmada):* En la cola superior del rendimiento, `selected` logró `9/200` victorias (`4,5 %`, incl. 2 en `rush`) frente a `7/200` en `ablation` (`3,5 %`) y `3/200` en `nocoop` (`1,5 %`). Con solo 9 victorias totales, no hay potencia estadística para atribuir esa diferencia a cooperación aprendida; se recomienda estudiarlo con más réplicas o escenarios de mayor dependencia cooperativa.

---

## 8. Comparación contextual con el Piloto 001 (motores distintos)

*Advertencia metodológica: `Piloto 001` usó `World v1` (36 obs, radio 4, `argmax_first`, 2 réplicas, 4 gen, 8 casos reservados). La Iteración 002 usó `WorldV2` (53 obs, visión global del claro, `boltzmann_seeded`, 5 réplicas, 100 gen, 40 casos reservados distintos). No se mezclan sus medias ni se interpretan como un único contraste emparejado.*

| Aspecto | Piloto 001 (`World v1`, `runs/piloto-001/`) | Iteración 002 (`WorldV2`, `holdout_002`) |
| --- | --- | --- |
| Presupuesto evolutivo | 2 réplicas × 4 gen × 8 equipos | 5 réplicas × 100 gen × 48 equipos × 2 brazos |
| Azar uniforme (media total reserva) | 5,875 oleadas (16 ep.) | 5,635 oleadas (200 ep.) |
| Modelo seleccionado (media total reserva) | 5,000 oleadas (**−0,875** vs azar) | **8,825 oleadas (+3,190** vs azar; **+3,513** en `base`) |
| Victorias reales `W10/4` en reserva | `0 / 80` (0,0 %) | **`9 / 200` `selected` (4,5 %) · `7 / 200` `ablation` · `3 / 200` `nocoop`** |
| `%` acciones sin efecto (`selected`) | 79,4 % (`91,4 %` en `reentrenado`) | 69,0 % (pero con golpes/1.000 ticks 2,7× azar) |
| Cooperación aprendida demostrada | No | No (`2/4` criterios; `C1=FALSE`, `C2=FALSE`) |

---

## 9. Veredicto científico final

**Veredicto científico de eficacia del aprendizaje: `APROBADO CON RESERVAS`.**
- **Aprobado:** Aprendizaje real, reproducible bit a bit, significativo según el protocolo (`5/5`, `p = 0,03125`, `+3,513` oleadas en `base/normal`), con generalización `5/5` positiva en `sparse`, `rush` y `hard` y primeras victorias reales `W10/4` en escenarios inéditos.
- **Reservas:** (1) `no_effect_rate = 69,0 % > 50 %` debido a la táctica de repetición de `melee` sin coste energético en vacío; (2) la cooperación aprendida (`give_food`) no queda demostrada (`2/4` criterios cumplidos).
