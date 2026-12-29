# Fase 2 — Unidad 1. Diseño de la Solución
## Módulo de Inscripción y Matrícula

> **Estado:** borrador v0.3 (2026-12-14). La v0.2 incorporó E-01.26 a E-01.28: el propietario administra el catálogo, el cobro es con Yape y el nivel se define por examen después de pagar. La v0.3 aplica la auditoría del modelo de datos ([03-diseno-datos.md](03-diseno-datos.md), sección 13) y las decisiones del equipo: este es **el único módulo por ahora** e incluye el acceso de usuarios; la renovación conserva el nivel; un pago por inscripción; en 13–17 solo señoritas; basta con asignar el horario.
> **Parte de:** la alternativa seleccionada en la Fase 1 (sistema web a medida) y de la arquitectura del sistema integral ([`docs/sistema/`](../sistema/evaluacion-alternativas-y-tecnologia.md)): monolito modular, capas con adaptadores para servicios externos, FastAPI, React, PostgreSQL, Mercado Pago y VPS con Docker Compose.
> El modelo de datos detallado corresponde a la Unidad 3. Aquí solo se nombran las entidades.
>
> **Entrega 1 (Jira VG-4, entrega el 15-dic-2026):** este diseño describe el MVP completo. En la Entrega 1 el pago es con **Checkout Pro** (redirección a Mercado Pago) en lugar del formulario embebido; el pago manual acepta también **transferencia**; el carnet QR se reemplaza por un **comprobante PDF**, y no hay vista del entrenador (el admin asigna el horario). Detalle en la [Unidad 4](04-diseno-interfaces.md), sección 2.1, y en la [Unidad 7](07-seguimiento-control.md), cambios C-01 a C-04.

---

## 0. Flujo de negocio que soporta el diseño

```mermaid
flowchart LR
  A["1. Consulta la oferta<br/>(sin llamar)"] --> B["2. Inscribe al alumno:<br/>la edad define la categoría;<br/>elige sede y franja"]
  B --> C["3. Paga matrícula + plan<br/>con Yape"]
  C --> D["4. Recibe confirmación y carnet.<br/>Fecha de inicio = día del examen"]
  D --> E["5. Examen de rendimiento:<br/>el entrenador registra el nivel"]
  E --> F["6. El sistema asigna el horario<br/>(días según el nivel)"]
```

---

## 1. Estilo arquitectónico y su justificación

| Decisión | Requerimiento no funcional que la justifica |
|---|---|
| **Monolito modular.** Por ahora `inscripciones` es el único módulo: incluye el acceso de usuarios (registro, login y sesiones, según `PLAN.md` §3). Los módulos futuros se agregan a la misma API y la misma BD | RNF-02: reservar el cupo y confirmar la matrícula ocurre en **una sola transacción** de PostgreSQL, sin coordinar servicios distintos |
| **Capas: router → service → repository** | RNF-08: las reglas de negocio (cupos, estados, asignación por nivel) se prueban en el service sin pasar por HTTP ni por la BD real |
| **Adaptadores para servicios externos.** Hay un puerto de pagos (Mercado Pago) y uno de notificaciones (correo) | RNF-04 y RNF-08: los pagos se prueban con un adaptador falso, y cambiar de pasarela no toca la lógica |
| **SPA en React + API REST con contrato OpenAPI** | RNF-06 y RNF-07: experiencia móvil, ya que los apoderados pagan con Yape desde el celular. Frontend y backend se desarrollan en paralelo contra el contrato (sección 5) |

---

## 2. Componentes del módulo

```mermaid
flowchart TB
  subgraph FE["Frontend React — features/inscripciones"]
    F1["Oferta pública<br/>(sedes, franjas, cupos, precios)"]
    F2["Asistente de inscripción"]
    F3["Pago con Yape<br/>(formulario embebido de Mercado Pago)"]
    F4["Mis inscripciones y carnet"]
    F5["Panel admin (propietario)"]
    F6["Vista entrenador<br/>(examen de rendimiento)"]
  end
  subgraph BE["API FastAPI — modules/inscripciones"]
    R["Routers: público · apoderado · admin · entrenador · webhook"]
    S1["OfertaService<br/>oferta, sugerencia de categoría"]
    S2["InscripcionService<br/>reserva de cupo, estados"]
    S3["MatriculaService<br/>pago, confirmación, carnet"]
    S5["NivelacionService<br/>examen, asignación de horario"]
    S4["CatalogoService<br/>sedes, franjas, horarios, precios"]
    REP["Repositories"]
    P1["Puerto de pagos"]
    P2["Puerto de notificaciones"]
    A1["Adaptador Mercado Pago"]
    A2["Adaptador de correo"]
  end
  AUTH["Acceso<br/>usuarios, sesiones y roles"]
  DB[(PostgreSQL)]
  MP[(Mercado Pago)]
  MAIL[(Servicio de correo)]
  FE -->|HTTPS / JSON| R
  F3 -->|tokeniza el Yape| MP
  R --> AUTH
  R --> S1 & S2 & S3 & S4 & S5
  S1 & S2 & S3 & S4 & S5 --> REP --> DB
  S3 --> P1 --> A1 --> MP
  S3 & S5 --> P2 --> A2 --> MAIL
  MP -->|webhook firmado| R
```

**Tabla 33. Componentes de la arquitectura y su responsabilidad**

| Componente | Responsabilidad | Tecnología |
|---|---|---|
| Oferta pública (frontend) | Mostrar sedes, franjas, cupos, niveles con sus días y precios sin iniciar sesión; sugerir categoría por edad | React + TanStack Query |
| Asistente de inscripción | Capturar los datos del alumno, mostrar franjas compatibles, elegir el plan y registrar el consentimiento | React + React Router |
| Pago con Yape (frontend) | Formulario embebido de Mercado Pago: el apoderado ingresa su celular y el código de aprobación de su app Yape; se obtiene un token en el navegador. Tarjeta, opcional | SDK de Mercado Pago para React |
| Mis inscripciones y carnet | Mostrar el estado de cada inscripción y el carnet digital con QR | React |
| Panel admin | Usado por el propietario: catálogo, precios, listas, Yape directo, inscripciones en revisión y anulaciones | React |
| Vista entrenador | Alumnos pendientes de examen por franja; registro del nivel; lista de alumnos por horario | React |
| Routers | Validar la entrada (Pydantic), verificar el rol y delegar al service. **No tocan la BD** | FastAPI |
| OfertaService | Armar la oferta con cupos libres y calcular la categoría por fecha de nacimiento | Python |
| InscripcionService | Reservar cupo en la franja con bloqueo, aplicar la regla de matrícula única y manejar los estados | Python |
| MatriculaService | Crear el cobro, procesar el webhook, confirmar la matrícula, registrar el Yape directo y emitir el carnet | Python |
| NivelacionService | Registrar el nivel del examen y asignar el horario (días del nivel) con cupo; si no hay, enviar a revisión | Python |
| CatalogoService | CRUD de sedes, canchas, niveles, categorías, franjas, horarios y precios (lo opera el propietario, E-01.26) | Python |
| Repositories | Acceso a datos y consultas con bloqueo | SQLAlchemy 2 |
| Puerto + adaptador de pagos | Crear el pago con Yape, consultar su estado y verificar la firma del webhook | SDK `mercadopago` (Python) |
| Puerto + adaptador de notificaciones | Enviar la confirmación de matrícula y del horario asignado | SMTP o API del proveedor de correo |

**Acceso y módulos futuros:** el componente de acceso (dentro de este módulo) provee el usuario actual y los roles (`admin`, `entrenador`, `apoderado`). Si en el futuro se separa un módulo `auth` o `pagos`, basta con mover ese componente o implementar el mismo puerto de pagos.

---

## 3. Diagrama de despliegue

```mermaid
flowchart LR
  subgraph Cliente
    B["Navegador del celular o PC"]
  end
  subgraph VPS["VPS InterServer, Nueva Jersey (3 slices: 3 vCPU, 6 GB) — Docker Compose"]
    C["Caddy<br/>HTTPS automático, sirve el frontend estático,<br/>proxy inverso a /api"]
    API["Contenedor API<br/>FastAPI + Uvicorn"]
    PG[("Contenedor PostgreSQL 16<br/>volumen persistente")]
    BK["Tarea de respaldo diario<br/>pg_dump cifrado"]
  end
  MP[("Mercado Pago")]
  G[("Google OAuth")]
  M[("Servicio de correo")]
  S3[("Almacenamiento externo<br/>de respaldos")]
  B -->|HTTPS 443| C
  C --> API --> PG
  B -->|formulario embebido| MP
  B -->|login| G
  API -->|HTTPS, SDK| MP
  MP -->|webhook HTTPS| C
  API -->|HTTPS| M
  BK --> PG
  BK -->|HTTPS| S3
```

Hay un solo servidor para todo el sistema integral. El proveedor se eligió con una matriz ponderada (`docs/sistema/`, 3.5.1). Solo Caddy expone los puertos 80 y 443; la API y PostgreSQL no se publican fuera de la red interna de Docker.

---

## 4. Arquitectura de seguridad

**Tabla 34. Ficha de arquitectura de seguridad**

| Elemento | Decisión |
|---|---|
| Autenticación | Componente de acceso de este módulo, según `PLAN.md` §3: Google o correo con contraseña, JWT de acceso corto y refresh rotativo en cookie httpOnly (tabla `sesiones`). Las páginas de oferta son públicas; inscribir exige sesión |
| Autorización (RBAC) | **Visitante:** ver la oferta. **Apoderado:** inscribir, pagar y ver solo **sus** alumnos y carnets. **Entrenador:** ver y nivelar solo a los alumnos de **sus** franjas. **Admin (propietario):** todo el módulo. Se aplica con la dependencia `require_role(...)` y, además, con un filtro por dueño del recurso en el service |
| Cifrado en tránsito | HTTPS/TLS en todo, con certificado Let's Encrypt gestionado por Caddy y HSTS |
| Cifrado en reposo | Contraseñas con Argon2id; refresh tokens guardados como hash. Los respaldos se cifran antes de salir del servidor. **No se guardan** el código de aprobación de Yape ni datos de tarjeta: solo el id del pago en Mercado Pago |
| Datos de menores (Ley 29733) | Consentimiento por alumno con parentesco, declaración de representación, versión y huella del texto; datos mínimos (del apoderado no se pide DNI); acceso por rol; auditoría de solo escritura; anonimización por retención (diseño de datos, 7.2) |
| Webhooks | Solo se aceptan con firma `x-signature` válida; el evento se registra con id único (idempotencia) y el estado del pago **siempre se confirma consultando la API de Mercado Pago** |

**Revisión frente al OWASP Top 10 (2021)**

| Riesgo | Medida en el módulo |
|---|---|
| A01 Control de acceso roto | RBAC más filtro por dueño del recurso en el repositorio, con una prueba de acceso indebido por endpoint. Un apoderado que pide la inscripción de otro recibe 404; un entrenador no puede nivelar alumnos de otra franja |
| A02 Fallas criptográficas | TLS en todo, respaldos cifrados, sin códigos de Yape ni datos de tarjeta |
| A03 Inyección | ORM con consultas parametrizadas; validación estricta con Pydantic (DNI de 8 dígitos, fechas, enums) |
| A04 Diseño inseguro | Reserva de cupo con bloqueo transaccional; el monto lo calcula el **servidor**, nunca lo envía el cliente |
| A05 Configuración insegura | Secretos solo en `.env`; CORS restringido al dominio propio; cabeceras de seguridad en Caddy; documentación `/docs` desactivada en producción |
| A06 Componentes vulnerables | Dependabot y versiones fijadas en `requirements` y `package-lock` |
| A07 Fallas de autenticación | Limitación de intentos en login y refresh, rotación de refresh tokens con detección de reuso |
| A08 Integridad de datos | Webhook con firma verificada y consulta del estado real a Mercado Pago antes de cambiar nada |
| A09 Registro y monitoreo | Log de auditoría para inscripción, pago, nivelación, anulación y cambio de nivel (usuario, fecha, estado anterior y nuevo). Los logs no contienen tokens |
| A10 SSRF | La API solo llama a dominios fijos (Mercado Pago, correo); ninguna URL proviene del usuario |

---

## 5. Diseño de la API

Prefijo: `/api/v1/inscripciones`. FastAPI genera el documento OpenAPI completo a partir del código; esta tabla es el contrato acordado antes de implementar.

| Método y ruta | Rol | Descripción | RF |
|---|---|---|---|
| `GET /oferta` | Público | Sedes, franjas con cupos libres, categorías, niveles con sus días y precios vigentes | RF-01, RF-02 |
| `GET /oferta/sugerencias?fecha_nacimiento&sexo` | Público | Categoría y franjas compatibles con cupo | RF-03 |
| `POST /auth/registro` · `POST /auth/login` · `POST /auth/google` · `POST /auth/refresh` · `POST /auth/logout` | Público / Autenticado | Acceso, según `PLAN.md` §3 (prefijo `/api/v1/auth`) | — |
| `GET /alumnos` | Apoderado | Mis alumnos, con su nivel vigente (para renovar) | RF-04 |
| `POST /` | Apoderado | Crear una inscripción (alumno nuevo o `alumno_id` para renovar) y reservar el cupo | RF-04 a RF-08 |
| `GET /` · `GET /{id}` | Apoderado | Mis inscripciones y su estado | RF-12 |
| `POST /{id}/pagos` | Apoderado | Entrega 1: crea la preferencia de Checkout Pro y devuelve `init_point` (VG-9). Versión 2: pagar con el token del formulario (VG-15) | RF-09, RF-10 |
| `GET /{id}/comprobante` | Apoderado | Entrega 1: comprobante en PDF, en lugar del carnet QR (VG-10) | RF-13 |
| `GET /pago-manual` | Apoderado | Dónde yapear o transferir y si el pago en línea está activo | RF-11 |
| `GET /sitio` | Público | WhatsApp de la academia y si hay pago en línea o manual. No incluye datos de pago | RF-01 |
| `GET /{id}/carnet` | Apoderado | Datos del carnet digital con código QR | RF-13 |
| `GET /carnets/{codigo}/verificacion` | Público | Validar un carnet escaneado (muestra solo el nombre y la vigencia) | RF-13 |
| `POST /api/v1/webhooks/mercadopago` (fuera del prefijo) | Mercado Pago | Notificación de pago firmada | RF-10 |
| `GET /entrenador/examenes-pendientes` | Entrenador | Alumnos pagados pendientes de examen en sus franjas | RF-21 |
| `POST /entrenador/examenes` | Entrenador | Registrar el nivel y asignar el horario | RF-21 |
| `GET /entrenador/alumnos` | Entrenador | Alumnos de sus horarios | RF-18 |
| `POST /entrenador/cambios-sugeridos` · `PATCH /admin/cambios-sugeridos/{id}` | Entrenador / Admin | Sugerir y resolver cambios de nivel o de franja | RF-19 |
| `GET/POST/PATCH /admin/catalogo/...` | Admin | Sedes, canchas, niveles, categorías, franjas, horarios y precios | RF-14, RF-15 |
| `GET/POST /admin/categorias` · `PATCH /admin/categorias/{id}` · `GET/POST /admin/franjas` · `PATCH /admin/franjas/{id}` · `PATCH /admin/horarios/{id}` · `GET /admin/canchas` | Admin | Construido en la Entrega 1: editar nombre, edades y sexo de las categorías, crear franjas y cambiar horas, canchas y estado. Rechaza cruces de cancha y cupos por debajo de los inscritos | RF-14 |
| `GET /admin/inscripciones?sede_id&franja_id&estado&con_captura&incluir_anuladas` | Admin | Listado filtrable: muestra matrícula, pensión y uniforme; oculta las anuladas salvo que se pidan | RF-16 |
| `GET /admin/inscripciones.xlsx` | Admin | Excel con los mismos filtros del listado, resumen por estado y datos de pago; el DNI se incluye solo si se solicita | RF-16 |
| `GET /admin/inscripciones.pdf` | Admin | PDF A4 horizontal con los mismos datos y filtros, resumen por estado y DNI opcional | RF-16 |
| `POST /admin/inscripciones/{id}/pago-yape-directo` | Admin | Confirmar con el número y la fecha de operación del Yape y el monto recibido | RF-11 |
| `GET /admin/pagos?estado=por_devolver` · `POST /admin/pagos/{id}/devolucion` | Admin | Bandeja de devoluciones y registro de la devolución | RF-17 |
| `POST /admin/inscripciones/{id}/horario` | Admin | Resolver una inscripción en revisión asignando un horario (`horario_id` y, si cambia, `franja_id`) | RF-21 |
| `POST /admin/inscripciones/{id}/anulacion` | Admin | Anular con motivo y liberar el cupo | RF-17 |
| `POST /admin/inscripciones/{id}/archivar` | Admin | Retirar del listado una reserva vencida o duplicada sin pagos ni capturas; conserva la inscripción anulada como historial | RF-16 |
| `GET/PATCH /admin/periodo` | Admin | Fechas, apertura y duración de la reserva. Si cambia el inicio, mueve el primer día de quien aún no empezó | RF-14 |
| `GET /admin/ocupacion` | Admin | Ocupación por franja, horario y sede | RF-20 |

**Extracto OpenAPI de la operación crítica**

```yaml
/api/v1/inscripciones:
  post:
    summary: Crear inscripción y reservar cupo en la franja
    security: [{ bearerAuth: [] }]   # rol apoderado
    requestBody:
      content:
        application/json:
          schema:
            type: object
            required: [franja_id, plan, consentimiento]
            oneOf:                             # alumno nuevo o renovación
              - required: [alumno]
              - required: [alumno_id]
            properties:
              alumno:
                type: object
                required: [nombres, apellidos, dni, fecha_nacimiento, sexo]
                properties:
                  nombres: { type: string, maxLength: 100 }
                  apellidos: { type: string, maxLength: 100 }
                  dni: { type: string, pattern: '^[0-9]{8}$' }
                  fecha_nacimiento: { type: string, format: date }
                  sexo: { type: string, enum: [F, M] }
              alumno_id: { type: integer }       # renovación: conserva el nivel
              franja_id: { type: integer }       # sede + bloque horario + categoría
              plan: { type: string, enum: [mensual, semestral, anual] }
              consentimiento:
                type: object
                required: [parentesco, declara_representacion, version]
                properties:
                  parentesco: { type: string, enum: [madre, padre, tutor] }
                  declara_representacion: { type: boolean, const: true }
                  version: { type: string }
    responses:
      '201': { description: Inscripción pendiente de pago, con monto_total, fecha_inicio y reserva_expira_en }
      '409': { description: CUPO_AGOTADO, MATRICULA_DUPLICADA o ALUMNO_YA_REGISTRADO }
      '422': { description: Datos inválidos o franja incompatible con la categoría }
```

**Formato único de error:** `{"codigo": "CUPO_AGOTADO", "mensaje": "La franja ya no tiene cupos disponibles."}`. Códigos previstos: `CUPO_AGOTADO` (409), `MATRICULA_DUPLICADA` (409), `ALUMNO_YA_REGISTRADO` (409: el DNI pertenece a otro apoderado; el mensaje es genérico, "comuníquese con la academia", y el propietario verifica y reasigna), `OPERACION_YAPE_DUPLICADA` (409), `MONTO_NO_COINCIDE` (422), `RESERVA_VENCIDA` (410), `CATEGORIA_INCOMPATIBLE` (422) y `PAGO_RECHAZADO` (402).

---

## 6. Procesos críticos

### 6.1 Inscripción con reserva de cupo (CU-02)

```mermaid
sequenceDiagram
  actor A as Apoderado
  participant FE as Frontend
  participant R as Router
  participant S as InscripcionService
  participant DB as PostgreSQL
  A->>FE: Datos del alumno, nivel, sede, franja y plan
  FE->>R: POST /inscripciones
  R->>R: Valida el esquema y el rol apoderado
  R->>S: crear_inscripcion(...)
  S->>S: Edad → categoría. ¿La franja corresponde a la categoría?
  S->>DB: BEGIN
  S->>DB: Marca vencidas sus reservas expiradas (no bloquean el reintento)
  S->>DB: SELECT franja ... FOR UPDATE (bloquea la fila)
  S->>DB: Cuenta ocupación de la franja (ver decisión 7.1)
  S->>DB: SELECT horario del nivel elegido ... FOR UPDATE y cuenta su ocupación (C-15)
  alt Sin cupo
    S-->>R: CupoAgotado
    R-->>FE: 409 CUPO_AGOTADO
  else Ya tiene matrícula vigente
    S-->>R: MatriculaDuplicada
    R-->>FE: 409 MATRICULA_DUPLICADA
  else Hay cupo
    S->>DB: INSERT consentimiento e inscripción (pendiente_pago, fecha_inicio, reserva_expira_en = fin del día en Lima)
    S->>DB: COMMIT (libera el bloqueo)
    S-->>R: Inscripción y monto calculado por el servidor
    R-->>FE: 201
    FE-->>A: Pasa al pago con Yape
  end
```

### 6.2 Pago con Yape y confirmación por webhook (CU-03 y CU-04)

> **Cambio C-17 (15-dic-2026):** Mercado Pago se desactiva por la comisión. El pago se hace por Yape (o transferencia) y la captura se sube a la plataforma en lugar de enviarse por WhatsApp. Esta sección queda como diseño del pago en línea, por si se reactiva. Ver [`cambios/C-17-pago-solo-yape.md`](cambios/C-17-pago-solo-yape.md).

```mermaid
sequenceDiagram
  actor A as Apoderado
  participant FE as Frontend
  participant MP as Mercado Pago
  participant R as Router
  participant S as MatriculaService
  participant DB as PostgreSQL
  A->>FE: Celular y código de aprobación de su app Yape
  FE->>MP: Tokeniza (el código nunca pasa por nuestro servidor)
  MP-->>FE: token
  FE->>R: POST /inscripciones/{id}/pagos {token}
  R->>S: pagar(id, token)
  S->>MP: Crea el pago con Yape (monto del servidor, X-Idempotency-Key, external_reference = id)
  MP-->>S: Estado inicial
  S->>DB: Registra el intento de pago
  S-->>FE: Estado. El frontend muestra "procesando" o el resultado
  MP->>R: POST /webhooks/mercadopago (x-signature)
  R->>S: procesar_webhook(evento)
  S->>S: Verifica la firma. Si es inválida → 401
  S->>DB: BEGIN. INSERT evento ON CONFLICT DO NOTHING. Si ya estaba procesado → 200 sin efectos
  S->>MP: GET pago (estado real, monto, moneda, external_reference)
  S->>DB: SELECT inscripción ... FOR UPDATE (y antes la franja si la reserva venció)
  alt Aprobado, monto correcto y reserva vigente (o vencida con cupo y sin otra inscripción activa)
    S->>DB: Pago → aprobado. Inscripción → pendiente_examen (renovación: matriculada); genera el código de carnet
    S->>S: Envía la confirmación (sede, franja, fecha de inicio)
  else Aprobado pero sin cupo, con otra inscripción activa, monto distinto o segundo pago
    S->>DB: Pago → por_devolver. La inscripción no cambia
    S->>S: Avisa al propietario para que devuelva el dinero
  else Rechazado
    S->>DB: Pago → rechazado. La inscripción sigue en pendiente_pago (puede reintentar dentro del plazo)
  end
  S->>DB: Marca el evento como procesado. COMMIT (si algo falla, ROLLBACK y Mercado Pago reintenta)
  R-->>MP: 200
```

#### Entrega 1: Checkout Pro (VG-9)

El diagrama anterior describe el formulario embebido. En la Entrega 1 cambian estos puntos:

| Tema | Decisión | Motivo |
|---|---|---|
| Inicio del pago | `POST /{id}/pagos` crea la preferencia y el navegador va a `init_point` | Checkout Pro es una redirección |
| Fila en `pagos` | Se crea al llegar la notificación, no al iniciar el pago | Antes de pagar no se sabe si será Yape o tarjeta |
| Vencimiento | La preferencia vence junto con la reserva y excluye el pago en efectivo | Reduce los pagos tardíos |
| Firma | La valida el SDK oficial con `x-signature`, `x-request-id` y `data.id` de la **URL** | El cuerpo no está firmado: nunca se usa para decidir |
| Idempotencia | El evento se registra con `ON CONFLICT DO NOTHING`, pero el pago **siempre** se vuelve a consultar y conciliar | Conciliar dos veces no tiene efecto; saltarse un evento sí podría perder una aprobación |
| Notificaciones fuera de orden | Un pago aprobado o por devolver no vuelve a un estado anterior | Mercado Pago no garantiza el orden |
| Pago que no se puede aplicar | Queda `por_devolver` y el panel admin lo muestra como "Pago por revisar" | Sin cupo, monto distinto, segundo pago o inscripción anulada. La regla final depende de VG-12 |
| Página de retorno | Muestra el estado de la inscripción, no el que trae la URL | La URL la puede escribir cualquiera |
| Pago en línea activo | Solo si están `MP_ACCESS_TOKEN` **y** `MP_WEBHOOK_SECRET`. Si falta uno, la web oculta el botón y muestra los datos de Yape y transferencia | Con el token solo, se cobraría sin confirmar la matrícula |
| Contracargo, reembolso o disputa | El pago sigue `aprobado` con un motivo y el panel lo muestra como "Pago por revisar". La matrícula no se anula sola | La academia decide. La gestión completa es VG-28 |
| Límites | 5 intentos de pago por minuto por usuario; la conexión a la base se libera antes de llamar a Mercado Pago; 1 MB por petición en Caddy y 64 KB en el webhook, cuyo cuerpo solo se lee con la firma ya verificada | Evita que una cuenta o un anónimo detenga el sitio |

Códigos nuevos: `PAGO_NO_DISPONIBLE` (503), `ERROR_PASARELA` (502) y `FIRMA_INVALIDA` (401).

### 6.3 Examen de rendimiento y asignación de horario (CU-11)

```mermaid
sequenceDiagram
  actor E as Entrenador
  participant FE as Vista entrenador
  participant R as Router
  participant S as NivelacionService
  participant DB as PostgreSQL
  E->>FE: Abre los pendientes de examen de su franja
  FE->>R: GET /entrenador/examenes-pendientes
  E->>FE: Registra nivel (básico, intermedio o avanzado)
  FE->>R: POST /entrenador/examenes {inscripcion_id, nivel}
  R->>S: registrar_examen(...)
  S->>DB: BEGIN
  S->>DB: Busca el horario: misma sede y franja, días del nivel. SELECT ... FOR UPDATE
  alt Hay cupo en ese horario
    S->>DB: Asigna nivel y horario. Inscripción → matriculada
    S->>S: Avisa al apoderado (nivel y días). Actualiza el carnet
  else Sin cupo
    S->>DB: Guarda el nivel. Inscripción → en_revision
    S->>S: Avisa al propietario
  end
  S->>DB: COMMIT
```

### 6.4 Estados de una inscripción

```mermaid
stateDiagram-v2
  [*] --> pendiente_pago: crear (reserva cupo en franja; y en horario si es renovación)
  pendiente_pago --> pendiente_examen: pago aprobado, alumno nuevo
  pendiente_pago --> matriculada: pago aprobado, renovación
  pendiente_pago --> vencida: vence la reserva sin pago
  vencida --> pendiente_examen: pago tardío aprobado, con cupo
  vencida --> matriculada: pago tardío aprobado, renovación con cupo
  pendiente_examen --> matriculada: examen registrado y horario con cupo
  pendiente_examen --> en_revision: examen registrado y horario sin cupo
  en_revision --> matriculada: el propietario asigna horario (puede ser en otra franja)
  en_revision --> anulada: el propietario anula y devuelve el pago
  pendiente_examen --> anulada: anulación con motivo
  matriculada --> anulada: anulación con motivo
  anulada --> [*]
```

Un pago tardío **sin cupo** no mueve la inscripción: queda `vencida` y el pago pasa a `por_devolver`. Las reglas completas de estados de inscripción y de pago están en el diseño de datos, sección 4.3.

---

## 7. Decisiones de diseño

| # | Decisión | Detalle | Motivo |
|---|---|---|---|
| 7.1 | **Cupo en dos pasos** | Al inscribirse se reserva cupo en la **franja** (sede + bloque), cuya capacidad es la suma de sus horarios: 2 grupos de días × canchas de la sede en ese bloque × 15 (mañana: 2 canchas por sede; tarde: 4 en Don Bosco). Tras el examen se asigna el **horario** concreto (días del nivel), que tiene su propia capacidad | El nivel, y por lo tanto los días, no se conoce hasta el examen (E-01.28) |
| 7.2 | Ocupación de la franja | Matriculados + pendientes de examen + en revisión + reservas vigentes (`reserva_expira_en > ahora`) | Nadie paga por una franja llena |
| 7.3 | Bloqueo pesimista | `SELECT ... FOR UPDATE` siempre en el orden franja → horario → inscripción: al inscribir, al confirmar un pago tardío, al nivelar, al resolver una revisión y al aprobar un cambio | RNF-02: cero sobrecupos con operaciones simultáneas, sin bloqueos mutuos |
| 7.4 | Vencimiento "perezoso" de reservas | Una reserva vencida simplemente deja de contar; una limpieza diaria solo cambia el estado a `vencida` | Sin procesos programados extra |
| 7.5 | Plazo de reserva configurable | Hasta las 11:59 p. m. del día en que se reserva. La primera captura guarda el cupo 48 horas más para revisar el pago (`periodos.minutos_reserva`, editable en el panel de 10 minutos a 48 horas) (C-19) | El pago manual cuenta cuando la academia lo registra. A cambio, quien no paga bloquea el cupo más tiempo |
| 7.6 | **Yape como medio principal** | Pago con Yape vía Mercado Pago (se confirma solo). Respaldo: Yape directo al número de la academia, registrado por el propietario con el número de operación | E-01.27: la academia cobra con Yape y no tiene POS |
| 7.7 | Monto calculado por el servidor | Matrícula anual + plan según los precios vigentes; el cliente nunca envía el monto | OWASP A04 |
| 7.8 | Montos en céntimos enteros (PEN) | `17000` = S/ 170.00 | Evita errores de redondeo con decimales |
| 7.9 | Edad para la categoría | Edad cumplida a la fecha de inicio de clases del periodo (configurable) ⚠️ P-19 | Regla única y predecible |
| 7.10 | Matrícula única | Un DNI no puede tener dos matrículas vigentes en el mismo periodo (restricción en la BD) | RF-05 |
| 7.11 | Carnet digital | Página imprimible con QR hacia una URL de verificación con código aleatorio. Se emite al pagar con "nivel: por evaluar" y se completa tras el examen | E-01.19. El QR no expone datos personales |
| 7.12 | Errores de dominio | El service lanza excepciones propias (`CupoAgotado`, ...) y un manejador global las traduce al formato único de error | Routers delgados y errores consistentes |
| 7.13 | Zona horaria | Se guarda en UTC y se muestra en America/Lima | `CLAUDE.md` |
| 7.14 | **Renovación** | Al renovar, el alumno conserva el nivel del periodo anterior y no rinde examen. El horario (franja de su nueva edad + días de su nivel) se reserva al inscribirse y queda matriculado al pagar. Los alumnos actuales, que aún no están en el sistema, rinden examen solo la primera vez | Decisión del equipo (2026-12-14) |
| 7.15 | Un pago por inscripción | Cada hijo es una inscripción con su propio pago. Como máximo un pago aprobado por inscripción (restricción en la BD) | Decisión del equipo; conciliación simple |
| 7.16 | Pago tardío sin cupo | No se fuerza la matrícula: el pago queda `por_devolver` y el propietario lo devuelve desde su bandeja | Evita sobrecupo y estados imposibles |
| 7.17 | Monto verificado | Un pago solo se aprueba si el monto, la moneda (PEN) y la referencia coinciden con la inscripción. Si no, queda `por_devolver` | OWASP A04 y A08 |

---

## 8. Trazabilidad requerimiento – componente

| RF | Componente(s) |
|---|---|
| RF-01, RF-02, RF-03 | Oferta pública · OfertaService · `GET /oferta` y `GET /oferta/sugerencias` |
| RF-04 a RF-08 | Asistente de inscripción · InscripcionService · `POST /` |
| RF-09, RF-10 | Pago con Yape · MatriculaService · puerto y adaptador de pagos · webhook |
| RF-11 | Panel admin · MatriculaService · `pago-yape-directo` |
| RF-12 | MatriculaService · puerto de notificaciones · Mis inscripciones |
| RF-13 | Mis inscripciones y carnet · MatriculaService · `carnet` y `verificacion` |
| RF-14, RF-15 | Panel admin · CatalogoService |
| RF-16, RF-17, RF-20 | Panel admin · InscripcionService |
| RF-18, RF-19 | Vista entrenador · InscripcionService |
| RF-21 | Vista entrenador · NivelacionService · `examenes` · panel admin (`horario`) |

| RNF | Cómo lo atiende el diseño |
|---|---|
| RNF-02 | Cupo en dos pasos con bloqueo pesimista + restricciones en la BD |
| RNF-03, RNF-04 | Tokenización en el navegador, firma del webhook, idempotencia |
| RNF-05 | RBAC + filtro por dueño + auditoría |
| RNF-08 | Capas + adaptadores falsos para pruebas |

---

## 9. Checklist de autoevaluación (Tabla 35)

| Criterio | Cumple |
|---|---|
| El estilo arquitectónico está justificado por los RNF | Sí (sección 1) |
| Cada componente tiene una responsabilidad clara | Sí (Tabla 33) |
| Hay un diagrama de despliegue | Sí (sección 3) |
| La seguridad define autenticación, RBAC y cifrado, revisada contra el OWASP Top 10 | Sí (sección 4) |
| El contrato de la API está documentado (OpenAPI) | Sí: tabla de endpoints y extracto; el documento completo lo genera FastAPI |
| Los procesos críticos están modelados | Sí: inscripción, pago, examen y estados |
| Hay trazabilidad requerimiento – componente | Sí (sección 8) |

**Pendientes que no bloquean:** P-05 (precios de los paquetes) y P-06 (franjas de la tarde); solo cambian la carga del catálogo.
