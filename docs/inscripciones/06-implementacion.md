# Fase 2 — Unidad 6. Implementación del Proyecto
## Módulo de Inscripción y Matrícula (MVP)

> **Estado:** v0.2 (2026-12-15, mañana). Es un documento **vivo**: la bitácora (sección 6) y la ficha de calidad (sección 5) se completan al cierre de cada día. Plazo: 14 y 15 de diciembre de 2026.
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
| VG-5 | Modelo de datos, migraciones y catálogo inicial | RF-14 (carga inicial), RNF-02 | Daniel | `feature/modelo-datos` (mergeada, PR #5; corrección en PR #14) |
| VG-8 | API de oferta e inscripción con reserva de cupo | RF-01 a RF-08, RNF-02 | André (reasignada el 14-dic) | `feature/inscripciones-api` (mergeada, PR #12) |
| VG-6 | Landing y oferta pública | RF-01, RF-02, RNF-07 | André | `feature/landing-inscripcion` (mergeada, PR #4) |
| VG-7 | Asistente de inscripción (frontend) | RF-03 a RF-09, RNF-06 | André | `feature/landing-inscripcion` (mergeada, PR #4) |
| VG-9 | Pago con Checkout Pro y webhook | RF-09, RF-10, RNF-03, RNF-04 | Fidel | PR #25 y #30 (mergeadas). **Desactivada por el cambio C-17** (comisión); se apaga en producción en VG-33 |
| VG-10 | Comprobante de matrícula en PDF | RF-12, RF-13 (en su versión PDF) | André y Daniel | PR #11 (generador) y PR #28 (descarga), mergeadas |
| VG-11 | Panel admin mínimo: inscritos y pago manual | RF-11, RF-15 (parcial), RF-16, RF-17 | André | `feature/admin-basico` (mergeada, PR #13) |
| VG-24 | Despliegue con dominio y HTTPS | RNF-09 | Fidel | PR #16 y #20 (mergeadas). Sitio en línea y webhook registrado en modo de prueba |
| VG-12, VG-13 | Datos pendientes y documento de alcance con el cliente | — | Vladimir | — |
| VG-37 | Documentación del cambio C-17 (captura del Yape en la plataforma) | RF-10, RF-11, RNF-10 | Daniel | `feature/pago-solo-yape` (PR #47) |
| VG-32 | Backend: tabla `capturas_pago`, subida y descarga de la captura | RF-10, RF-11, RNF-10 | Fidel (implementada por Daniel) | `feature/captura-pago` (PR #49) |
| VG-33 | Desactivar Mercado Pago en producción y release | RNF-03 | Fidel | Por iniciar |
| VG-34 | Frontend del apoderado: "Subir captura" en lugar del WhatsApp | RF-10, RNF-06 | Daniel | `feature/captura-pago` (PR #49) |
| VG-35 | Panel admin: ver la captura, marca y filtro | RF-11 | Fidel (implementada por Daniel) | `feature/captura-pago` (PR #49) |
| VG-36 | Alcance y validación con el cliente del C-17 | — | Vladimir | Por iniciar |

**Fuera de la Entrega 1** (épica VG-14): RF-18, RF-19 y RF-21 (examen y vista del entrenador, VG-26 y VG-16), el carnet con QR (VG-19), los correos (VG-27), las devoluciones y la auditoría completa (VG-28), el login con Google (VG-29). El pago dentro del sitio con Bricks (VG-15) queda descartado por el cambio C-17.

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
  - PR #6, #8 y #9: documentos de las Fases 1 y 2. PR #7: fin de línea y dependencias.
  - PR #11 a #14: comprobante (VG-10), API de inscripción (VG-8), panel admin (VG-11) y un solo pago pendiente por inscripción (VG-30).
  - PR #15, #17 y #18: diseño visual (VG-31).
- **Evidencia al 2026-12-15 (mañana):**
  - PR #16 y #20: despliegue con Docker Compose y HTTPS, y carga del periodo (VG-24).
  - PR #21: tarifas nuevas (matrícula S/ 35, mensualidad S/ 175). PR #22: pie de página en celular.
  - PR #19 y #23: pases de `develop` a `main`.
  - PR #24: franja de la tarde para niños de 6 a 11 años (VG-12).
  - PR #25: pago con Checkout Pro y webhook firmado (VG-9). PR #30: correcciones de la auditoría.
  - PR #28: descarga del comprobante (VG-10).
  - PR #29: datos de pago manual y periodo editable. PR #31: correcciones de su revisión (reserva configurable).
  - PR #27 y #32: pases a `main`. Desplegado en el VPS a las 10:56.
  - PR #33: contacto por WhatsApp, cabecera en una sola fila y fecha completa en que vence la reserva. PR #34: pase a `main`, desplegado a las 11:32.

---

## 5. Calidad del código y CI/CD (Tabla 47)

| Elemento | Descripción |
|---|---|
| Análisis estático | **Ruff**: estilo, errores comunes, imports, modernización y simplificación. **mypy** en modo estricto. **oxlint** en el frontend. Se propone agregar a Ruff las reglas `C90` (complejidad ciclomática) y `S` (seguridad, equivalentes a Bandit), y ejecutar una vez **SonarQube** (local con Docker o SonarQube Cloud, según el plan disponible para repositorios privados) para documentar hallazgos |
| Hallazgos principales | Al 15-dic, `ruff check`, `mypy --strict` y `oxlint` no reportan problemas en `develop`. Falta ejecutar SonarQube y las reglas `C90` y `S`. La revisión manual de VG-9 encontró y corrigió tres casos: el CSV mostraba un pago rechazado igual que uno hecho, una referencia de más de 18 dígitos provocaba un error 500 y la página de resultado dejaba de esperar si la reserva acababa de vencer |
| Auditoría de seguridad del pago | 15-dic, sobre el PR #25, con la skill `security-audit` de Cloudflare (lectura del código, sin reproducir ataques). Ningún hallazgo crítico ni alto y tres medios, corregidos en `fix/auditoria-pagos`: contracargos que no se veían en el panel, conexiones a la base retenidas durante la llamada a Mercado Pago y peticiones sin tamaño máximo. La hizo el mismo asistente que diseñó el cambio, así que falta una revisión independiente. No cubrió el resto del sistema ni las dependencias |
| Pruebas del despliegue | 44 casos de `deploy/desplegar.sh` con repositorios reales y un Docker simulado: entradas inválidas, respaldo dañado, build fallido, vuelta atrás, despliegue interrumpido. Falta el primer despliegue automático real |
| Prueba real con Mercado Pago | 15-dic, en producción, con credenciales de prueba. Ver la tabla 6-2 |
| Pruebas automáticas | 348 en el backend (pytest, contra PostgreSQL 16) y 164 en el frontend (Vitest), todas en verde al 15-dic con el PR #33. La prueba de concurrencia de cupos usa 20 inscripciones; RNF-02 pide 100 |
| Integración continua | **GitHub Actions** en cada PR y push a `develop` y `main`. Backend: ruff, formato, mypy, `alembic upgrade head` contra PostgreSQL 16 y pytest. Frontend: lint, tests y build. Corridas en verde para los PR #2 a #5 |
| Despliegue | Contenedores Docker con Docker Compose. Sitio en línea en `https://talentosaqp.pe` desde el 15-dic (VG-24), con respaldo diario de la base. Al mezclar en `main` y pasar la CI, GitHub Actions ordena al VPS desplegar ese commit, con respaldo previo y vuelta atrás ([guía](../despliegue.md)). Requiere activarse una vez con los secretos de GitHub; hasta entonces la actualización es manual. Un entorno de **staging** en el mismo VPS queda como mejora si el tiempo lo permite |

**Tabla 6-2. Prueba de punta a punta del pago (15-dic-2026, credenciales de prueba)**

| Caso | Resultado |
|---|---|
| Aviso con la URL del webhook mal configurada | Mercado Pago mostró 502 y el aviso no llegó al servidor. Al corregir la URL, lo reenvió solo unos 17 minutos después |
| Firma `x-signature` de avisos reales | Válida con el SDK oficial |
| Cinco pagos rechazados de una misma inscripción | Guardados como `rechazado`, sin matricular. La reserva siguió vigente |
| Dos avisos del mismo pago | Un solo registro en `pagos` |
| Pago aprobado después de los rechazos | `aprobado` por S/ 210; la inscripción pasó sola a `pendiente_examen` |
| Comprobante tras pagar | Descargado |
| Sin probar | Yape en la pasarela, pago pendiente, pago tardío y contracargo. Solo están cubiertos por pruebas automáticas |

---

## 6. Bitácora de avance por día (Tabla 46)

El proyecto dura dos días; la bitácora se completa al cierre de cada uno.

| Día | Historias | Completado | Pendiente / desviación |
|---|---|---|---|
| Día 1 (14-dic-2026) | VG-23 esqueleto, VG-25 acceso, VG-5 modelo, VG-6 landing, VG-7 asistente | Las 5 mergeadas en `develop` (PR #2 a #5); documentación de las Fases 1 y 2 (PR #6, #8); LF y dependencias (PR #7). 21 de 50 puntos (42 %) | −8 pp frente al plan. **Cambio de alcance:** Entrega 1 (Checkout Pro, comprobante PDF, sin vista del entrenador). VG-8 pasó de Daniel a André. Ver [Unidad 7](07-seguimiento-control.md) |
| Día 2 (15-dic-2026, corte de la mañana) | VG-9 y VG-24 (Fidel), VG-12 (Daniel) | VG-8 y VG-11 se adelantaron a la noche del 14-dic. Sitio en producción con HTTPS y tarifas nuevas. Pago con Checkout Pro en `develop`. Franja de la tarde. Primer respaldo de la base y respaldo diario programado | VG-10: completada con el PR #28. Después del corte: VG-9 pasó a producción y se probó con credenciales de prueba (tabla 6-2). Falta la cuenta de la academia. Ver [Unidad 7](07-seguimiento-control.md) |

---

## 7. Fragmentos de código relevantes

Solo los que ilustran una decisión de diseño:

| # | Fragmento | Dónde | Por qué |
|---|---|---|---|
| 1 | Reserva de cupo con `SELECT … FOR UPDATE` (VG-8) | `inscripciones/service.py`, `crear_inscripcion` | Dos familias no pueden tomar el último cupo a la vez |
| 2 | Índice único parcial `ux_inscripcion_activa` (VG-5) | `inscripciones/models/inscripcion.py` | La base impide dos inscripciones activas por alumno y periodo |
| 3 | Conciliación idempotente del webhook (VG-9) | `inscripciones/pago_service.py`, `procesar_pago` | Un aviso repetido, simultáneo o atrasado no duplica ni deshace un pago |
| 4 | Rotación del refresh token con detección de reutilización (VG-25) | `auth/service.py` | Un token robado y reutilizado revoca toda la familia de sesiones |

**Fragmento 3: consultar primero, bloquear después.** La notificación es solo una señal; el estado y el monto salen de Mercado Pago:

```python
pago_mp = pasarela.consultar_pago(payment_id)   # fuera de cualquier bloqueo
repository.registrar_evento(db, evento.evento_id, "payment", payment_id, evento.payload)
if pago_mp is None:
    logger.warning("Mercado Pago no tiene el pago %s.", payment_id)
else:
    _conciliar(db, pago_mp)                     # bloquea franja → inscripción
repository.marcar_evento_procesado(db, evento.evento_id)
```

Si la consulta falla, se deshace todo, también el evento, y Mercado Pago reintenta.

---

## 8. Checklist de autoevaluación (Tabla 48)

| Criterio | Cumple |
|---|---|
| La estructura de carpetas refleja la arquitectura definida en el diseño de la solución | Sí (sección 2) |
| Existe evidencia de control de versiones con historial de commits significativos | Sí (sección 4) |
| Se ejecutó al menos una herramienta de análisis estático, con hallazgos documentados y atendidos | Parcial: Ruff, mypy y oxlint corren en cada PR; falta documentar los hallazgos (sección 5) |
| Existe un pipeline de CI que ejecuta las pruebas automáticamente y, en lo posible, un despliegue automatizado | Sí: la CI corre en cada PR, y el despliegue se dispara al mezclar en `main` (una vez activado) |
| Existe una bitácora de avance por día con desviaciones registradas | Sí, en curso (sección 6) |
| Los fragmentos de código incluidos están comentados y justificados | Sí (sección 7) |
