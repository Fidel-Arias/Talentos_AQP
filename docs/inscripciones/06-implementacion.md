# Fase 2 — Unidad 6. Implementación del Proyecto
## Módulo de Inscripción y Matrícula (MVP)

> **Estado:** v0.1 (2026-12-14). Es un documento **vivo**: la bitácora (sección 6) y la ficha de calidad (sección 5) se completan al cierre de cada sprint.
> **Unidad 5 (Diseño para IA):** no aplica, porque el módulo no usa modelos de IA. El chatbot (VG-21) está fuera del alcance.

---

## 1. Gestión del trabajo: backlog en Jira

El backlog del equipo está en **Jira** (proyecto **VG**, "Talentos Academica - Sistema de Gestión"). Reemplaza a GitHub Projects, que figuraba en el Perfil.

- **Épica VG-4, Entrega 1 – Matrícula en línea:** lo mínimo para que una familia se matricule y pague en línea. Acordada con el cliente por S/ 1,700.
- **Épica VG-14, Ampliaciones futuras:** lo que queda fuera de la Entrega 1. Cada ampliación se cotiza aparte.

**Tabla 6-1. Historias de la Entrega 1 y su trazabilidad**

| Historia | Qué entrega | Requerimientos | Responsable | Rama |
|---|---|---|---|---|
| VG-23 | Esqueleto del repositorio | RNF-08 | André | `feature/esqueleto-base` (mergeada, PR #2) |
| VG-25 | Registro e inicio de sesión con correo y contraseña | RNF-05, acceso (`PLAN.md` §3) | André | `feature/auth` (mergeada, PR #3) |
| VG-5 | Modelo de datos, migraciones y catálogo inicial | RF-14 (carga inicial), RNF-02 | Daniel | `feature/modelo-datos` (mergeada, PR #5) y `fix/vg5-pagos-pendiente` |
| VG-8 | API de oferta e inscripción con reserva de cupo | RF-01 a RF-08, RNF-02 | André (reasignada el 14-dic) | `feature/inscripciones-api` |
| VG-6 | Landing y oferta pública | RF-01, RF-02, RNF-07 | André | `feature/landing-inscripcion` (mergeada, PR #4) |
| VG-7 | Asistente de inscripción (frontend) | RF-03 a RF-09, RNF-06 | André | `feature/landing-inscripcion` (mergeada, PR #4) |
| VG-9 | Pago con Checkout Pro y webhook | RF-09, RF-10, RNF-03, RNF-04 | Fidel | `feature/pagos-mercadopago` |
| VG-10 | Comprobante de matrícula en PDF | RF-12, RF-13 (en su versión PDF) | André | `feature/comprobante-pdf` |
| VG-11 | Panel admin mínimo: inscritos y pago manual | RF-11, RF-15 (parcial), RF-16, RF-17 | André | `feature/admin-basico` |
| VG-24 | Despliegue con dominio y HTTPS | RNF-09 | Fidel | `feature/despliegue` |
| VG-12, VG-13 | Datos pendientes y documento de alcance con el cliente | — | Vladimir | — |

**Fuera de la Entrega 1** (épica VG-14): RF-18, RF-19 y RF-21 (examen y vista del entrenador, VG-26 y VG-16), el carnet con QR (VG-19), los correos (VG-27), las devoluciones y la auditoría completa (VG-28), el login con Google (VG-29) y el pago dentro del sitio con Bricks (VG-15).

**Definición de "terminado"** (aplica a toda historia):
1. Cumple sus criterios de aceptación en Jira.
2. Tiene tests (pytest o vitest) y la CI está en verde: lint, formato, tipos, migraciones y tests.
3. Entró a `develop` por PR, con al menos una aprobación de otro integrante.
4. Si cambia el diseño, el documento correspondiente (02, 03 o 04) se actualiza en el mismo PR o en uno de `docs/`.
5. No incluye secretos y `.env.example` está al día.

---

## 2. Organización del proyecto

La estructura sigue la arquitectura del Diseño de la solución: un monolito modular en el que cada módulo tiene router → service → repository.

```
Talentos_AQP/
├── backend/
│   ├── app/
│   │   ├── core/            configuración y errores de dominio {codigo, mensaje}
│   │   ├── db/              Base, NAMING_CONVENTION, IdMixin, sesión (READ COMMITTED)
│   │   ├── modules/
│   │   │   ├── auth/        router, service, repository, models, schemas, seguridad
│   │   │   └── inscripciones/   (VG-5 y VG-8)
│   │   └── main.py
│   ├── alembic/versions/    una migración por cambio; nunca se edita una ya mergeada
│   └── tests/
├── frontend/src/
│   ├── api/                 cliente HTTP con Bearer y reintento tras refresh
│   ├── features/{auth,inscripciones,admin}/
│   └── routes/
├── docs/                    PLAN.md, inscripciones/ (fases del libro), sistema/
├── docker-compose.yml       api, web y db (PostgreSQL 16)
└── .github/workflows/ci.yml
```

---

## 3. Convenciones de codificación

| Aspecto | Convención | Cómo se controla |
|---|---|---|
| Idioma | Dominio del negocio en español (`inscripciones`, `franja_id`); términos técnicos en inglés cuando son estándar (`router`, `service`) | Revisión del PR |
| Python | PEP 8, líneas de 100, tipado estricto | `ruff check`, `ruff format`, `mypy --strict` |
| TypeScript | Componentes en PascalCase, hooks `useX` | `oxlint`, `prettier` |
| Base de datos | Tablas en plural y snake_case; restricciones con la `NAMING_CONVENTION`; estados como `VARCHAR` + `CHECK` generados desde un `StrEnum` | Revisión del PR y `alembic upgrade head` en la CI |
| Errores | Subclases de `ErrorDominio` con un código estable (`CUPO_AGOTADO`, …) | Tests |
| Commits | Conventional Commits con la clave de Jira: `feat(inscripciones): reserva de cupo (VG-8)` | Revisión del PR |
| Fin de línea | LF en todo el repositorio (`.gitattributes`) | Git |

**Clean Code y SOLID en lo crítico:**
- **Responsabilidad única:** el router solo traduce HTTP, el service aplica las reglas y el repository solo consulta.
- **Inversión de dependencias:** Mercado Pago y el correo se usan detrás de un puerto (adaptador), y en los tests se reemplazan por uno falso.
- **Funciones cortas:** la reserva de cupo se divide en bloquear, verificar, vencer reservas viejas e insertar.

---

## 4. Control de versiones

- **Git Flow** del `CONTRIBUTING.md`: `main` (producción) ← `develop` (integración) ← `feature/*`, `fix/*`, `docs/*`. Nunca se sube directo a `main` ni a `develop`.
- **Una rama y un PR por historia de Jira**, con commits pequeños.
- **Evidencia al 2026-12-14:**
  - PR #1: guía de contribución.
  - PR #2: esqueleto (VG-23).
  - PR #3: acceso (VG-25).
  - PR #4: landing y asistente con datos simulados (VG-6 y VG-7).
  - PR #5: modelo de datos y catálogo inicial (VG-5), con CI en verde.
  - Rama `fix/lf-y-dependencias`: fin de línea LF, `requirements.lock` y sin `egg-info` (compilaba distinto en Windows y Mac).
  - Rama `fix/vg5-pagos-pendiente`: índice `ux_pagos_pendiente` que faltó en el PR #5 y comando para crear el periodo.
  - Rama `feature/inscripciones-matricula`: documentos de las Fases 1 y 2.

---

## 5. Calidad del código y CI/CD (Tabla 47)

| Elemento | Descripción |
|---|---|
| Análisis estático | **Ruff**: estilo, errores comunes, imports, modernización y simplificación. **mypy** en modo estricto. **oxlint** en el frontend. Se propone agregar a Ruff las reglas `C90` (complejidad ciclomática) y `S` (seguridad, equivalentes a Bandit), y ejecutar una vez **SonarQube** (local con Docker o SonarQube Cloud, según el plan disponible para repositorios privados) para documentar hallazgos |
| Hallazgos principales | *(Se completa al ejecutar el análisis en el Sprint 2)* |
| Integración continua | **GitHub Actions** en cada PR y push a `develop` y `main`. Backend: ruff, formato, mypy, `alembic upgrade head` contra PostgreSQL 16 y pytest. Frontend: lint, tests y build. Corridas en verde para los PR #2 a #5 |
| Despliegue | Contenedores Docker con Docker Compose. El despliegue al VPS de InterServer (Nueva Jersey) es la historia VG-24. Un entorno de **staging** en el mismo VPS queda como mejora si el tiempo lo permite |

---

## 6. Bitácora de avance por sprint (Tabla 46)

Sprints de 2 semanas. Se completa al cierre de cada sprint.

| Sprint | Historias | Completado | Pendiente / desviación |
|---|---|---|---|
| Sprint 1 (desde el 14-dic-2026) | VG-23 esqueleto, VG-25 acceso, VG-5 modelo, VG-6 landing, VG-7 asistente | VG-23, VG-25, VG-6, VG-7 y VG-5 mergeadas el 14-dic. En la revisión de VG-5 faltaba `ux_pagos_pendiente`; se agrega en una migración nueva | **Cambio de alcance:** el equipo y el cliente acordaron la Entrega 1 (Checkout Pro en vez de Bricks, comprobante PDF en vez de carnet QR, sin vista del entrenador). Los diseños 02 a 04 se mantienen completos y la Unidad 4 marca qué entra (sección 2.1). VG-8 pasó de Daniel a André |

---

## 7. Fragmentos de código relevantes

Se agregan a medida que se implementan. Solo los que ilustran una decisión de diseño:
1. Reserva de cupo con `SELECT … FOR UPDATE` en el orden franja → horario → inscripción (VG-8).
2. Índice único parcial `ux_inscripcion_activa`, que impide dos inscripciones activas por alumno y periodo (VG-5).
3. Procesamiento idempotente del webhook en una sola transacción (VG-9).
4. Rotación del refresh token con detección de reutilización (VG-25).

---

## 8. Checklist de autoevaluación (Tabla 48)

| Criterio | Cumple |
|---|---|
| La estructura de carpetas refleja la arquitectura definida en el diseño de la solución | Sí (sección 2) |
| Existe evidencia de control de versiones con historial de commits significativos | Sí (sección 4) |
| Se ejecutó al menos una herramienta de análisis estático, con hallazgos documentados y atendidos | Parcial: Ruff, mypy y oxlint corren en cada PR; falta documentar los hallazgos (sección 5) |
| Existe un pipeline de CI que ejecuta las pruebas automáticamente y, en lo posible, un despliegue automatizado | CI: sí. Despliegue automatizado: pendiente (VG-24) |
| Existe una bitácora de avance por sprint con desviaciones registradas | Sí, en curso (sección 6) |
| Los fragmentos de código incluidos están comentados y justificados | Pendiente (sección 7) |
