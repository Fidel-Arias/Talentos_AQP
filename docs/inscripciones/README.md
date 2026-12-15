# Módulo de Inscripción y Matrícula

Documentación del módulo dentro del sistema integral Talentos AQP. Rama de trabajo: `feature/inscripciones-matricula`.

**Alcance actual (2026-12-14):** este es, por ahora, el único módulo del sistema y se desarrolla como **MVP**. Incluye el acceso de usuarios según `docs/PLAN.md` §3.

El trabajo sigue las tres fases del libro *Proyecto de Fin de Carrera* (Torres Gamarra, UCSM, 2026). Cada unidad pasa por el ciclo **avance → revisión entre los integrantes → validación con el propietario → ajuste** y se cierra con su checklist de autoevaluación. No hay asesor externo.

Las decisiones de arquitectura, tecnología y presupuesto del sistema integral están en [`docs/sistema/`](../sistema/evaluacion-alternativas-y-tecnologia.md).

## Documentos

| Documento | Contenido |
|---|---|
| [01-perfil-proyecto.md](01-perfil-proyecto.md) | Fase 1: Perfil de Proyecto (14 unidades) |
| [02-diseno-solucion.md](02-diseno-solucion.md) | Fase 2, Unidad 1: Diseño de la solución |
| [03-diseno-datos.md](03-diseno-datos.md) | Fase 2, Unidad 3: Diseño de datos |
| [04-diseno-interfaces.md](04-diseno-interfaces.md) | Fase 2, Unidad 4: Diseño de interfaces |
| [06-implementacion.md](06-implementacion.md) | Fase 2, Unidad 6: Implementación (backlog en Jira, convenciones, CI y bitácora) |
| [07-seguimiento-control.md](07-seguimiento-control.md) | Fase 2, Unidad 7: Seguimiento y control (avance, cambios, riesgos y acciones) |
| [cambios/C-17-pago-solo-yape.md](cambios/C-17-pago-solo-yape.md) | Cambio C-17: pago solo con Yape y captura revisada por la academia (solicitud, impacto y diseño) |
| [preguntas-validacion.md](preguntas-validacion.md) | Preguntas abiertas para la academia y el equipo |
| [fuentes/](fuentes/) | Registro de entrevistas y otras fuentes, citadas como E-01, E-02… |

## Estado de la Fase 1: Perfil de Proyecto

| Unidad | Estado |
|---|---|
| 1. Introducción | Borrador provisional (se redacta al final) |
| 2. Problema | Listo. Línea base: 4 intervenciones por matrícula, ≈ 360 matrículas al año |
| 3. Objetivos y glosario | Borrador |
| 4. Justificación, alcance y limitaciones | Borrador |
| 5. Diseño metodológico | Borrador |
| 6. Stakeholders | Borrador |
| 7. Antecedentes | Omitida por decisión del equipo |
| 8. Estado del arte | Borrador |
| 9. Estándares y herramientas | Borrador |
| 10. Requerimientos y casos de uso | Borrador |
| 11. Alternativas | Listo (matrices en `docs/sistema/`) |
| 12. Evaluación económica | Listo: inversión S/ 1,700, VAN ≈ S/ 2,575, TIR ≈ 19.4 % mensual, recuperación ≈ 4.5 meses |
| 13. Trade-offs | Borrador |
| 14. Gestión del proyecto | Borrador |

## Estado de la Fase 2: Avance de Proyecto

| Unidad | Documento | Estado |
|---|---|---|
| 1. Diseño de la solución | [02-diseno-solucion.md](02-diseno-solucion.md) | Borrador v0.3 |
| 2. Selección de tecnología | [`docs/sistema/`](../sistema/evaluacion-alternativas-y-tecnologia.md) | Listo (se mantiene el stack de `PLAN.md`) |
| 3. Diseño de datos | [03-diseno-datos.md](03-diseno-datos.md) | Borrador v0.2, auditado (sección 13) |
| 4. Diseño de interfaces | [04-diseno-interfaces.md](04-diseno-interfaces.md) | v0.3: alcance de la Entrega 1 y auditoría del diseño visual (VG-31). Falta validar con el propietario |
| 5. Diseño para IA | — | No aplica (opcional en el libro) |
| 6. Implementación | [06-implementacion.md](06-implementacion.md) | En curso: 8 de 10 historias completas (74 % de los puntos); VG-9 y VG-24 en producción, pendientes de la cuenta de Mercado Pago de la academia |
| 7. Seguimiento y control | [07-seguimiento-control.md](07-seguimiento-control.md) | Corte 2 parcial (15-dic): 74 % completo; pago probado. Falta bloquear los pagos de prueba y datos del cliente |

Fase 3 (Informe Final): por iniciar.
