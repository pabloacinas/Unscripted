# Unscripted — Plan de Ejecución de la Iteración 002

**Coordinador:** Atlas  
**Fecha:** 2026-12-26  
**Referencias:** `ESPECIFICACION_ITERACION_002.md`, `docs/ARQUITECTURA_002.md`

## Fases y entregas

| Fase | Estado | Responsables | Entregables principales |
| --- | :---: | --- | --- |
| **Fase 1 · Auditoría** | Completada | Atlas, Darwin, Prism, Sentinel | `AUDITORIA_ATLAS_002.md`, `AUDITORIA_DARWIN_002.md`, `AUDITORIA_PRISM_002.md`, `AUDITORIA_SENTINEL_002.md` |
| **Fase 2 · Diseño y contratos** | Completada | Atlas (consolidación) | `docs/ARQUITECTURA_002.md`, `docs/PLAN_002.md`, `world/v2.py` + `test_world_v2.py` |
| **Fase 3 · Implementación paralela** | Completada | Atlas (`server/`), Darwin (`learning/v2_*.py`), Prism (`visual/` + assets), Sentinel (`docs/PROTOCOLO_002.md` + `validation/holdout_002.commitment.json` + scripts de auditoría) | Motor v2, entrenador v2 reanudable, backend FastAPI/WS, frontend pixel art SPA, protocolo y reserva congelada |
| **Fase 4 · Integración y campaña** | Completada | Atlas (integración E2E + lanzador Windows + `exp-demo-v2` + manual) + Darwin (campaña confirmatoria 5 réplicas × 100 gen congeladas) + Prism (9 capturas reales a 1440×900 y pulido visual/UX) | App completa funcionando en `127.0.0.1`, 10 corridas confirmatorias congeladas (`runs/validation_candidates_002.json`) y 9 capturas reales en `docs/capturas/` |
| **Fase 5 · Validación independiente** | Completada | Sentinel (evaluación reservada + matriz UX-01..UX-14 + auditoría de integridad) | `validation/INFORME_CIENTIFICO_002.md`, `validation/INFORME_VALIDACION_002.md`, `validation/results_002.json` — Veredictos: Técnico/UX **`APROBADO`**, Científico **`APROBADO CON RESERVAS`** |
| **Fase 6 · Correcciones y entrega** | Completada | Todo el equipo (coordinado por Atlas) | Pulido `M-01..M-05` (Prism + Atlas), 41/41 pruebas Python + 7/7 pruebas Node + auditorías `audit_pilot` y `audit_002` en verde, `README.md`, `docs/MANUAL_USUARIO.md`, `docs/REGISTRO.md` y `Unscripted-piloto-002.zip` verificado descomprimido |

## Reglas de integración
1. `runs/piloto-001/` y los archivos fuente v1 verificados por `validation/audit_pilot.py` permanecen 100 % intactos.
2. Ningún agente edita archivos propiedad de otro especialista sin coordinación previa.
3. Cero consumo de créditos de OpenBot, cero APIs de pago, cero LLMs controlando supervivientes.
4. La reserva independiente de Sentinel (`holdout_002`) se compromete mediante SHA-256 antes de ejecutar la campaña confirmatoria y no se abre hasta verificar la congelación de los modelos candidatos.
5. Los dos veredictos finales (técnico/UX vs eficacia científica) se emiten por separado; no se exige victoria artificial para aprobar la implementación técnica.
