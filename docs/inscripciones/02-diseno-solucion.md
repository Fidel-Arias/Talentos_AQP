# Fase 2 — Unidad 1. Diseño de la Solución
## Módulo de Inscripción y Matrícula

> **Estado:** borrador v0.2 (2026-12-14). Incorpora E-01.26 a E-01.28: el propietario administra el catálogo, el cobro es con Yape y el nivel se define por examen después de pagar.
> **Parte de:** la alternativa seleccionada en la Fase 1 (sistema web a medida) y de la arquitectura del sistema integral ([`docs/sistema/`](../sistema/evaluacion-alternativas-y-tecnologia.md)): monolito modular, capas con adaptadores para servicios externos, FastAPI, React, PostgreSQL, Mercado Pago y VPS con Docker Compose.
> El modelo de datos detallado corresponde a la Unidad 3. Aquí solo se nombran las entidades.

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
| **Monolito modular.** El módulo `inscripciones` vive dentro de la misma API que `auth` y los demás módulos, con una sola BD | RNF-02: reservar el cupo y confirmar la matrícula ocurre en **una sola transacción** de PostgreSQL, sin coordinar servicios distintos |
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
  AUTH["Módulo auth<br/>usuario actual y roles"]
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

**Dependencias con otros módulos:** `auth` provee el usuario actual y los roles (`admin`, `entrenador`, `apoderado`). Si el módulo `pagos` llega a exponer un servicio de cobro (P-14), basta con que implemente el mismo puerto de pagos.

---

## 3. Diagrama de despliegue

```mermaid
flowchart LR
  subgraph Cliente
    B["Navegador del celular o PC"]
  end
  subgraph VPS["VPS — Docker Compose"]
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

Hay un solo servidor para todo el sistema integral. Solo Caddy expone los puertos 80 y 443; la API y PostgreSQL no se publican fuera de la red interna de Docker.

---

## 4. Arquitectura de seguridad

**Tabla 34. Ficha de arquitectura de seguridad**

| Elemento | Decisión |
|---|---|
| Autenticación | La provee el módulo `auth`: Google o correo con contraseña, JWT de acceso corto y refresh rotativo en cookie httpOnly. Las páginas de oferta son públicas; inscribir exige sesión |
| Autorización (RBAC) | **Visitante:** ver la oferta. **Apoderado:** inscribir, pagar y ver solo **sus** alumnos y carnets. **Entrenador:** ver y nivelar solo a los alumnos de **sus** franjas. **Admin (propietario):** todo el módulo. Se aplica con la dependencia `require_role(...)` y, además, con un filtro por dueño del recurso en el service |
| Cifrado en tránsito | HTTPS/TLS en todo, con certificado Let's Encrypt gestionado por Caddy y HSTS |
| Cifrado en reposo | Contraseñas con Argon2id (en `auth`). Los respaldos se cifran antes de salir del servidor. **No se guardan** el código de aprobación de Yape ni datos de tarjeta: solo el id del pago en Mercado Pago |
| Datos de menores (Ley 29733) | Consentimiento del apoderado registrado con fecha y versión del texto; datos mínimos (nombres, DNI, fecha de nacimiento); acceso por rol; auditoría de cambios de estado |
| Webhooks | Solo se aceptan con firma `x-signature` válida; el evento se registra con id único (idempotencia) y el estado del pago **siempre se confirma consultando la API de Mercado Pago** |

**Revisión frente al OWASP Top 10 (2021)**

| Riesgo | Medida en el módulo |
|---|---|
| A01 Control de acceso roto | RBAC más filtro por dueño del recurso. Un apoderado que pide la inscripción de otro recibe 404; un entrenador no puede nivelar alumnos de otra franja |
| A02 Fallas criptográficas | TLS en todo, respaldos cifrados, sin códigos de Yape ni datos de tarjeta |
| A03 Inyección | ORM con consultas parametrizadas; validación estricta con Pydantic (DNI de 8 dígitos, fechas, enums) |
| A04 Diseño inseguro | Reserva de cupo con bloqueo transaccional; el monto lo calcula el **servidor**, nunca lo envía el cliente |
| A05 Configuración insegura | Secretos solo en `.env`; CORS restringido al dominio propio; cabeceras de seguridad en Caddy; documentación `/docs` desactivada en producción |
| A06 Componentes vulnerables | Dependabot y versiones fijadas en `requirements` y `package-lock` |
| A07 Fallas de autenticación | Delegado en `auth`: limitación de intentos, rotación de tokens |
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
| `POST /` | Apoderado | Crear una inscripción y reservar el cupo en la franja | RF-04 a RF-08 |
| `GET /` · `GET /{id}` | Apoderado | Mis inscripciones y su estado | RF-12 |
| `POST /{id}/pagos` | Apoderado | Pagar con el token de Yape (o tarjeta) del formulario de Mercado Pago | RF-09, RF-10 |
| `GET /{id}/carnet` | Apoderado | Datos del carnet digital con código QR | RF-13 |
| `GET /carnets/{codigo}/verificacion` | Público | Validar un carnet escaneado (muestra solo el nombre y la vigencia) | RF-13 |
| `POST /webhooks/mercadopago` | Mercado Pago | Notificación de pago | RF-10 |
| `GET /entrenador/examenes-pendientes` | Entrenador | Alumnos pagados pendientes de examen en sus franjas | RF-21 |
| `POST /entrenador/examenes` | Entrenador | Registrar el nivel y asignar el horario | RF-21 |
| `GET /entrenador/alumnos` | Entrenador | Alumnos de sus horarios | RF-18 |
| `POST /entrenador/cambios-nivel` · `PATCH /admin/cambios-nivel/{id}` | Entrenador / Admin | Sugerir y resolver cambios de nivel | RF-19 |
| `GET/POST/PATCH /admin/catalogo/...` | Admin | Sedes, canchas, niveles, categorías, franjas, horarios y precios | RF-14, RF-15 |
| `GET /admin/inscripciones?sede&franja&estado&formato=csv` | Admin | Listado filtrable y exportable (incluye *en revisión*) | RF-16 |
| `POST /admin/inscripciones/{id}/pago-yape-directo` | Admin | Confirmar con el número de operación del Yape | RF-11 |
| `POST /admin/inscripciones/{id}/horario` | Admin | Resolver una inscripción en revisión asignando otro horario | RF-21 |
| `POST /admin/inscripciones/{id}/anulacion` | Admin | Anular con motivo y liberar el cupo | RF-17 |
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
            required: [alumno, franja_id, plan, acepta_consentimiento]
            properties:
              alumno:
                type: object
                required: [nombres, apellidos, dni, fecha_nacimiento]
                properties:
                  nombres: { type: string, maxLength: 100 }
                  apellidos: { type: string, maxLength: 100 }
                  dni: { type: string, pattern: '^[0-9]{8}$' }
                  fecha_nacimiento: { type: string, format: date }
              franja_id: { type: integer }       # sede + bloque horario + categoría
              plan: { type: string, enum: [mensual, semestral, anual] }
              acepta_consentimiento: { type: boolean, const: true }
    responses:
      '201': { description: Inscripción pendiente de pago, con monto_total y reserva_expira_en }
      '409': { description: CUPO_AGOTADO o MATRICULA_DUPLICADA }
      '422': { description: Datos inválidos o franja incompatible con la categoría }
```

**Formato único de error:** `{"codigo": "CUPO_AGOTADO", "mensaje": "La franja ya no tiene cupos disponibles."}`. Códigos previstos: `CUPO_AGOTADO` (409), `MATRICULA_DUPLICADA` (409), `RESERVA_VENCIDA` (410), `CATEGORIA_INCOMPATIBLE` (422), `PAGO_RECHAZADO` (402), `MONTO_EXCEDE_LIMITE_YAPE` (422).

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
  A->>FE: Datos del alumno, sede, franja y plan
  FE->>R: POST /inscripciones
  R->>R: Valida el esquema y el rol apoderado
  R->>S: crear_inscripcion(...)
  S->>S: Edad → categoría. ¿La franja corresponde a la categoría?
  S->>DB: BEGIN
  S->>DB: SELECT franja ... FOR UPDATE (bloquea la fila)
  S->>DB: Cuenta ocupación de la franja (ver decisión 7.1)
  alt Sin cupo
    S-->>R: CupoAgotado
    R-->>FE: 409 CUPO_AGOTADO
  else Ya tiene matrícula vigente
    S-->>R: MatriculaDuplicada
    R-->>FE: 409 MATRICULA_DUPLICADA
  else Hay cupo
    S->>DB: INSERT inscripción (pendiente_pago, reserva_expira_en = ahora + 30 min)
    S->>DB: COMMIT (libera el bloqueo)
    S-->>R: Inscripción y monto calculado por el servidor
    R-->>FE: 201
    FE-->>A: Pasa al pago con Yape
  end
```

### 6.2 Pago con Yape y confirmación por webhook (CU-03 y CU-04)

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
  S->>DB: INSERT evento (id único). Si ya existía → 200 sin efectos
  S->>MP: GET pago (estado real)
  alt Aprobado y reserva vigente
    S->>DB: Inscripción → pendiente_examen; genera el código de carnet
    S->>S: Envía la confirmación (sede, franja, fecha de inicio = día del examen)
  else Aprobado pero la reserva venció y no hay cupo
    S->>DB: Inscripción → en_revision (el propietario decide otra franja o la devolución)
  else Rechazado
    S->>DB: Se mantiene pendiente_pago (puede reintentar dentro del plazo)
  end
  R-->>MP: 200
```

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
  [*] --> pendiente_pago: crear (reserva cupo en la franja)
  pendiente_pago --> pendiente_examen: pago aprobado (Yape vía pasarela o Yape directo)
  pendiente_pago --> vencida: vence el plazo sin pago
  vencida --> pendiente_examen: pago tardío aprobado con cupo
  vencida --> en_revision: pago tardío aprobado sin cupo
  pendiente_examen --> matriculada: examen registrado y horario con cupo
  pendiente_examen --> en_revision: examen registrado y horario sin cupo
  en_revision --> matriculada: el propietario asigna horario
  en_revision --> anulada: el propietario devuelve el pago
  matriculada --> anulada: anulación con motivo
  anulada --> [*]
```

---

## 7. Decisiones de diseño

| # | Decisión | Detalle | Motivo |
|---|---|---|---|
| 7.1 | **Cupo en dos pasos** | Al inscribirse se reserva cupo en la **franja** (sede + bloque), cuya capacidad es la suma de sus horarios: 2 grupos de días × canchas de la sede en ese bloque × 15 (mañana: 2 canchas por sede; tarde: 4 en Don Bosco). Tras el examen se asigna el **horario** concreto (días del nivel), que tiene su propia capacidad | El nivel, y por lo tanto los días, no se conoce hasta el examen (E-01.28) |
| 7.2 | Ocupación de la franja | Matriculados + pendientes de examen + reservas vigentes (`reserva_expira_en > ahora`) | Nadie paga por una franja llena |
| 7.3 | Bloqueo pesimista | `SELECT ... FOR UPDATE` sobre la franja al inscribir y sobre el horario al nivelar | RNF-02: cero sobrecupos con operaciones simultáneas |
| 7.4 | Vencimiento "perezoso" de reservas | Una reserva vencida simplemente deja de contar; una limpieza diaria solo cambia el estado a `vencida` | Sin procesos programados extra |
| 7.5 | Plazo de reserva configurable | 30 minutos por defecto | Tiempo suficiente para yapear sin bloquear cupos |
| 7.6 | **Yape como medio principal** | Pago con Yape vía Mercado Pago (se confirma solo). Respaldo: Yape directo al número de la academia, registrado por el propietario con el número de operación | E-01.27: la academia cobra con Yape y no tiene POS |
| 7.7 | Límite de Yape por operación | Si el total (p. ej. matrícula + paquete anual) supera el límite de Yape, el sistema lo avisa y sugiere otro plan o el Yape directo en partes ⚠️ confirmar el límite (P-20) | Evitar pagos rechazados por monto |
| 7.8 | Monto calculado por el servidor | Matrícula anual + plan según los precios vigentes; el cliente nunca envía el monto | OWASP A04 |
| 7.9 | Montos en céntimos enteros (PEN) | `17000` = S/ 170.00 | Evita errores de redondeo con decimales |
| 7.10 | Edad para la categoría | Edad cumplida a la fecha de inicio de clases del periodo (configurable) ⚠️ P-19 | Regla única y predecible |
| 7.11 | Matrícula única | Un DNI no puede tener dos matrículas vigentes en el mismo periodo (restricción en la BD) | RF-05 |
| 7.12 | Carnet digital | Página imprimible con QR hacia una URL de verificación con código aleatorio. Se emite al pagar con "nivel: por evaluar" y se completa tras el examen | E-01.19. El QR no expone datos personales |
| 7.13 | Errores de dominio | El service lanza excepciones propias (`CupoAgotado`, ...) y un manejador global las traduce al formato único de error | Routers delgados y errores consistentes |
| 7.14 | Zona horaria | Se guarda en UTC y se muestra en America/Lima | `CLAUDE.md` |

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

**Pendientes que no bloquean:** P-14 (servicio de cobro compartido con `pagos`), P-19 (fecha de corte de edad) y P-20 (límite de Yape por operación).
