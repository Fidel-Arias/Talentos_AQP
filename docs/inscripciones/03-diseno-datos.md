# Fase 2 — Unidad 3. Diseño de Datos
## Módulo de Inscripción y Matrícula (MVP)

> **Estado:** borrador v0.2 (2026-12-14). Corrige los hallazgos de la auditoría interna del modelo (sección 13) e incorpora las decisiones del equipo de esa fecha:
> - **Este módulo es, por ahora, el único del sistema.** Sus tablas incluyen `usuarios` y `sesiones`, que siguen `docs/PLAN.md` (secciones 3 y 5). El modelo preliminar de `PLAN.md` queda reemplazado por este para todo lo que toca el MVP.
> - Al renovar al año siguiente, **el alumno conserva su nivel** y no rinde examen.
> - **Un pago por inscripción.** No se paga a varios hermanos con un solo Yape.
> - En 13–17 años **solo hay categoría de señoritas**.
> - Al alumno se le asigna **un horario**, sin cancha ni grupo dentro de él.
>
> **Implementación (VG-5, PR #5, 14-dic):** en la Entrega 1 se crearon todas las tablas salvo `examenes_rendimiento`, `cambios_sugeridos`, `notificaciones` y `auditoria`. Ajustes: `pagos.medio` acepta `transferencia`, y el voucher es único por medio (`ux_pagos_operacion`). Con Checkout Pro el pago se registra al llegar el webhook. `ux_pagos_pendiente` se quitó al inicio y se repuso en VG-30.
>
> **Motor:** PostgreSQL 16 (Unidad 2). **Migraciones:** Alembic.
> **Convenciones:**
> - Tablas en plural y `snake_case`.
> - Claves `id BIGINT GENERATED ALWAYS AS IDENTITY`.
> - Fechas y horas `TIMESTAMPTZ` en UTC.
> - Montos en **céntimos** (`INTEGER`).
> - Estados como `VARCHAR` + `CHECK`.
> - `ON DELETE RESTRICT` salvo donde se indica.

---

## 1. Modelo conceptual

Entidades tomadas de los sustantivos de los requerimientos (RF-01 a RF-21) y de la entrevista E-01:

| Grupo | Entidades | De dónde salen |
|---|---|---|
| Usuarios | Usuario (apoderado, entrenador, admin), Sesión | `PLAN.md` §3, E-01.17 |
| Catálogo (lo administra el propietario) | Periodo, Sede, Cancha, Categoría, Franja, Grupo de días, Nivel, Horario, Tarifa | RF-14, RF-15, E-01.1 a E-01.14, E-01.26, E-01.29 |
| Inscripción y matrícula | Alumno, Consentimiento, Inscripción, Examen de rendimiento, Pago, Cambio sugerido | RF-04 a RF-13, RF-19, RF-21 |
| Soporte | Evento de webhook, Notificación, Auditoría | RF-12, RNF-04, RNF-05 |

**Relaciones clave:**
- Una **sede** tiene varias **canchas**: Don Bosco 4 y Cayma 2.
- Una **franja** es un bloque horario de una **categoría** en una **sede**, por ejemplo Don Bosco, 8:00–9:30, señoritas.
- Un **horario** es una franja con un **grupo de días** (L-M-V o M-J-S). Usa varias **canchas** (relación N:M) y su cupo es la suma de sus capacidades.
- Cada **nivel** entrena en un grupo de días: avanzado L-M-V; básico e intermedio M-J-S.
- Un **apoderado** registra varios **alumnos** y acepta un **consentimiento** por cada uno.
- Cada alumno tiene como máximo **una inscripción activa por periodo**.
- La inscripción reserva cupo en la **franja** y en el **horario** del nivel que elige el apoderado (C-15). El **examen de rendimiento** puede corregir el nivel y el horario. Las inscripciones anteriores a este cambio pueden no tener horario: solo ocupan la franja.
- Una inscripción tiene uno o varios **pagos** (reintentos), pero **como máximo uno aprobado**.

> **Por qué inscripción y matrícula son una sola tabla:** su relación es 1:1 y comparten ciclo de vida. La matrícula es la inscripción ya pagada. Separarlas duplicaría datos y obligaría a sincronizar estados.

---

## 2. Modelo entidad-relación (lógico)

```mermaid
erDiagram
  USUARIOS ||--o{ SESIONES : "inicia"
  USUARIOS ||--o{ ALUMNOS : "apoderado de"
  USUARIOS ||--o{ CONSENTIMIENTOS : "otorga"
  USUARIOS |o--o{ HORARIOS : "entrena"
  USUARIOS ||--o{ EXAMENES_RENDIMIENTO : "evalúa"
  USUARIOS |o--o{ PAGOS : "registra Yape directo"
  USUARIOS ||--o{ CAMBIOS_SUGERIDOS : "sugiere / resuelve"
  USUARIOS |o--o{ AUDITORIA : "actúa"
  ALUMNOS ||--o{ CONSENTIMIENTOS : "sobre"
  ALUMNOS ||--o{ INSCRIPCIONES : "tiene"
  CONSENTIMIENTOS ||--o{ INSCRIPCIONES : "respalda"
  PERIODOS ||--o{ INSCRIPCIONES : "agrupa"
  SEDES ||--o{ CANCHAS : "tiene"
  SEDES ||--o{ FRANJAS : "ofrece"
  CATEGORIAS ||--o{ FRANJAS : "define"
  FRANJAS ||--|{ HORARIOS : "se divide en"
  GRUPOS_DIAS ||--|{ GRUPOS_DIAS_DETALLE : "contiene"
  GRUPOS_DIAS ||--o{ HORARIOS : "días de"
  GRUPOS_DIAS ||--o{ NIVELES : "entrena en"
  HORARIOS ||--|{ HORARIOS_CANCHAS : "usa"
  CANCHAS ||--o{ HORARIOS_CANCHAS : "asignada a"
  FRANJAS ||--o{ INSCRIPCIONES : "reserva cupo en"
  HORARIOS |o--o{ INSCRIPCIONES : "asignado"
  NIVELES |o--o{ INSCRIPCIONES : "nivel vigente"
  INSCRIPCIONES ||--o| EXAMENES_RENDIMIENTO : "tiene"
  NIVELES ||--o{ EXAMENES_RENDIMIENTO : "resultado"
  INSCRIPCIONES ||--o{ PAGOS : "se paga con"
  INSCRIPCIONES ||--o{ CAMBIOS_SUGERIDOS : "puede tener"
  NIVELES |o--o{ CAMBIOS_SUGERIDOS : "nivel sugerido"
  FRANJAS |o--o{ CAMBIOS_SUGERIDOS : "franja destino"
  INSCRIPCIONES ||--o{ NOTIFICACIONES : "genera"

  INSCRIPCIONES {
    bigint id PK
    bigint alumno_id FK
    bigint periodo_id FK
    bigint franja_id FK
    bigint horario_id FK "null hasta el examen"
    bigint nivel_id FK "null hasta el examen"
    bigint consentimiento_id FK
    varchar plan
    varchar estado
    date fecha_inicio
    timestamptz reserva_expira_en
  }
  ALUMNOS {
    bigint id PK
    bigint apoderado_id FK
    char dni UK
    date fecha_nacimiento
    char sexo
  }
  HORARIOS {
    bigint id PK
    bigint franja_id FK
    bigint grupo_dias_id FK
    bigint entrenador_id FK
  }
  FRANJAS {
    bigint id PK
    bigint sede_id FK
    bigint categoria_id FK
    time hora_inicio
    time hora_fin
  }
  PAGOS {
    bigint id PK
    bigint inscripcion_id FK
    varchar medio
    int monto_centimos
    varchar estado
    varchar mp_payment_id UK
    varchar numero_operacion
  }
```

`TARIFAS` y `WEBHOOK_EVENTOS` no tienen claves foráneas. Las tarifas se consultan por concepto y vigencia, y el evento se enlaza con el pago por la columna `mp_payment_id`. `AUDITORIA` es genérica: guarda la entidad y su id, así que no tiene una FK fija.

---

## 3. Diccionario de datos

**Tabla 38. Diccionario de datos**

### 3.1 Usuarios (según `PLAN.md` §3)

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| usuarios | id | BIGINT | PK, identidad | Identificador |
| usuarios | email | VARCHAR(254) | UNIQUE, NOT NULL; se guarda en minúsculas | Correo de acceso y de notificaciones |
| usuarios | email_verificado | BOOLEAN | NOT NULL, DEFAULT false | Si confirmó su correo |
| usuarios | password_hash | VARCHAR(255) | NULL | Argon2id. NULL si solo entra con Google |
| usuarios | google_sub | VARCHAR(255) | UNIQUE, NULL | Id de la cuenta de Google |
| usuarios | nombres | VARCHAR(100) | NOT NULL | Nombres |
| usuarios | apellidos | VARCHAR(100) | NOT NULL | Apellidos |
| usuarios | telefono | VARCHAR(15) | NULL, CHECK `~ '^\+?[0-9]{9,14}$'` | Celular de contacto del apoderado |
| usuarios | rol | VARCHAR(12) | NOT NULL, CHECK IN ('apoderado','entrenador','admin') | Rol (RBAC) |
| usuarios | activo | BOOLEAN | NOT NULL, DEFAULT true | Desactivar en vez de borrar |
| usuarios | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Registro |
| usuarios | — | — | CHECK (password_hash IS NOT NULL OR google_sub IS NOT NULL) | Toda cuenta tiene al menos un método de acceso |
| sesiones | id | BIGINT | PK, identidad | Identificador |
| sesiones | usuario_id | BIGINT | FK → usuarios ON DELETE CASCADE, NOT NULL | Dueño de la sesión |
| sesiones | refresh_token_hash | CHAR(64) | UNIQUE, NOT NULL | SHA-256 del refresh token. Nunca el token en claro |
| sesiones | familia_id | UUID | NOT NULL | Cadena de rotación: si se reutiliza un token viejo, se revoca toda la familia |
| sesiones | user_agent | VARCHAR(200) | NULL | Dispositivo, para "cerrar sesión en todos lados" |
| sesiones | expira_en | TIMESTAMPTZ | NOT NULL | Vencimiento |
| sesiones | revocada_en | TIMESTAMPTZ | NULL | Revocación |
| sesiones | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Emisión |

> **Datos del apoderado:** nombres, correo y teléfono. **No se pide su DNI**: no hace falta para inscribir ni para cobrar (minimización de datos, Ley 29733). El parentesco con el alumno queda en `consentimientos`.

### 3.2 Catálogo

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| periodos | id | BIGINT | PK, identidad | Identificador |
| periodos | nombre | VARCHAR(20) | UNIQUE, NOT NULL | Por ejemplo "2027" |
| periodos | fecha_inicio_clases | DATE | NOT NULL | Primer día de clases |
| periodos | fecha_fin | DATE | NOT NULL, CHECK > fecha_inicio_clases | Último día. También es el fin de la vigencia del carnet |
| periodos | fecha_corte_edad | DATE | NOT NULL | Fecha a la que se calcula la edad para la categoría |
| periodos | minutos_reserva | SMALLINT | NOT NULL, DEFAULT 2880 (48 h), CHECK BETWEEN 10 AND 2880 | Cuánto se guarda el cupo desde la primera captura, para revisar el pago (RF-07, C-19) |
| periodos | inscripciones_abiertas | BOOLEAN | NOT NULL, DEFAULT false | Si se aceptan inscripciones |
| sedes | id | BIGINT | PK, identidad | Identificador |
| sedes | nombre | VARCHAR(60) | UNIQUE, NOT NULL | "Don Bosco", "Cayma" |
| sedes | direccion | VARCHAR(200) | NULL | Para la oferta |
| sedes | activa | BOOLEAN | NOT NULL, DEFAULT true | Si se muestra |
| canchas | id | BIGINT | PK, identidad | Identificador |
| canchas | sede_id | BIGINT | FK → sedes, NOT NULL | Sede |
| canchas | nombre | VARCHAR(30) | NOT NULL, UNIQUE (sede_id, nombre) | "Cancha 1" |
| canchas | capacidad | SMALLINT | NOT NULL, DEFAULT 15, CHECK > 0 | Cupos (E-01.9) |
| canchas | activa | BOOLEAN | NOT NULL, DEFAULT true | Si se asigna |
| categorias | id | BIGINT | PK, identidad | Identificador |
| categorias | nombre | VARCHAR(60) | UNIQUE, NOT NULL | "Señoritas 13–17", "Niños 6–9", "Niños 10–12" |
| categorias | edad_min | SMALLINT | NOT NULL, CHECK ≥ 3 | Edad mínima, inclusive |
| categorias | edad_max | SMALLINT | NOT NULL, CHECK ≥ edad_min | Edad máxima, inclusive |
| categorias | sexo | CHAR(1) | NULL, CHECK IN ('F','M') | NULL = mixta. Señoritas = 'F' |
| grupos_dias | id | BIGINT | PK, identidad | Identificador |
| grupos_dias | codigo | VARCHAR(10) | UNIQUE, NOT NULL | "LMV", "MJS" |
| grupos_dias | nombre | VARCHAR(60) | NOT NULL | "Lunes, miércoles y viernes" |
| grupos_dias_detalle | grupo_dias_id | BIGINT | PK (con dia_semana), FK → grupos_dias ON DELETE CASCADE | Grupo |
| grupos_dias_detalle | dia_semana | SMALLINT | PK, CHECK 1..7 (ISO: 1 = lunes) | Día. Sirve para calcular la fecha de inicio |
| niveles | id | BIGINT | PK, identidad | Identificador |
| niveles | nombre | VARCHAR(30) | UNIQUE, NOT NULL | Básico, Intermedio, Avanzado |
| niveles | orden | SMALLINT | UNIQUE, NOT NULL | 1, 2, 3 |
| niveles | grupo_dias_id | BIGINT | FK → grupos_dias, NOT NULL | Días en que entrena el nivel (E-01.2) |
| franjas | id | BIGINT | PK, identidad | Identificador |
| franjas | sede_id | BIGINT | FK → sedes, NOT NULL | Sede |
| franjas | categoria_id | BIGINT | FK → categorias, NOT NULL | Categoría que atiende |
| franjas | hora_inicio | TIME | NOT NULL | Por ejemplo 08:00. El turno (mañana o tarde) se deduce de aquí |
| franjas | hora_fin | TIME | NOT NULL, CHECK > hora_inicio | Por ejemplo 09:30 |
| franjas | activa | BOOLEAN | NOT NULL, DEFAULT true | Si se ofrece |
| franjas | — | — | UNIQUE (sede_id, categoria_id, hora_inicio) | Sin duplicados |
| horarios | id | BIGINT | PK, identidad; UNIQUE (id, franja_id) | El UNIQUE compuesto permite la FK compuesta desde inscripciones |
| horarios | franja_id | BIGINT | FK → franjas, NOT NULL | Franja |
| horarios | grupo_dias_id | BIGINT | FK → grupos_dias, NOT NULL, UNIQUE (franja_id, grupo_dias_id) | Días |
| horarios | entrenador_id | BIGINT | FK → usuarios, NULL | Entrenador a cargo |
| horarios | activo | BOOLEAN | NOT NULL, DEFAULT true | Si recibe alumnos |
| horarios_canchas | horario_id | BIGINT | PK (con cancha_id), FK → horarios ON DELETE CASCADE | Horario |
| horarios_canchas | cancha_id | BIGINT | PK, FK → canchas | Cancha. Debe ser de la sede de la franja (lo valida el service) |
| tarifas | id | BIGINT | PK, identidad | Identificador |
| tarifas | concepto | VARCHAR(10) | NOT NULL, CHECK IN ('matricula','mensual','semestral','anual','uniforme') | Qué se cobra |
| tarifas | monto_centimos | INTEGER | NOT NULL, CHECK > 0 | Matrícula 3500 (S/ 35); mensual 17500 (S/ 175) desde 15-dic-2026 |
| tarifas | vigente_desde | DATE | NOT NULL | Inicio de vigencia |
| tarifas | vigente_hasta | DATE | NULL, CHECK ≥ vigente_desde | NULL = vigente |
| tarifas | — | — | EXCLUDE USING gist (concepto WITH =, daterange(vigente_desde, vigente_hasta, '[]') WITH &&) | Dos tarifas del mismo concepto no se superponen en el tiempo |

### 3.3 Inscripción y matrícula

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| alumnos | id | BIGINT | PK, identidad | Identificador |
| alumnos | apoderado_id | BIGINT | FK → usuarios, NOT NULL | Apoderado titular |
| alumnos | nombres | VARCHAR(100) | NULL solo si está anonimizado | Nombres |
| alumnos | apellidos | VARCHAR(100) | NULL solo si está anonimizado | Apellidos |
| alumnos | dni | CHAR(8) | UNIQUE, NULL solo si está anonimizado, CHECK `~ '^[0-9]{8}$'` | DNI (E-01.17) |
| alumnos | fecha_nacimiento | DATE | NULL solo si está anonimizado | Para la categoría |
| alumnos | sexo | CHAR(1) | NOT NULL, CHECK IN ('F','M') | Para la categoría de señoritas |
| alumnos | anonimizado_en | TIMESTAMPTZ | NULL | Fecha en que se borraron sus datos personales (sección 7.2) |
| alumnos | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Registro |
| alumnos | — | — | CHECK (anonimizado_en IS NOT NULL OR (nombres, apellidos, dni, fecha_nacimiento) IS NOT NULL) | Mientras no se anonimice, los datos son obligatorios |
| consentimientos | id | BIGINT | PK, identidad | Identificador |
| consentimientos | apoderado_id | BIGINT | FK → usuarios, NOT NULL | Quién consiente |
| consentimientos | alumno_id | BIGINT | FK → alumnos, NOT NULL | Sobre qué menor |
| consentimientos | parentesco | VARCHAR(10) | NOT NULL, CHECK IN ('madre','padre','tutor') | En calidad de qué consiente |
| consentimientos | declara_representacion | BOOLEAN | NOT NULL, CHECK = true | Declara ser el representante legal del menor |
| consentimientos | version | VARCHAR(10) | NOT NULL | Versión del texto aceptado |
| consentimientos | texto_sha256 | CHAR(64) | NOT NULL | Huella del texto exacto mostrado |
| consentimientos | aceptado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Momento |
| consentimientos | revocado_en | TIMESTAMPTZ | NULL | Si el apoderado lo retira |
| inscripciones | id | BIGINT | PK, identidad | Identificador |
| inscripciones | alumno_id | BIGINT | FK → alumnos, NOT NULL | Alumno |
| inscripciones | periodo_id | BIGINT | FK → periodos, NOT NULL | Periodo (año) |
| inscripciones | franja_id | BIGINT | FK → franjas, NOT NULL | Franja (sede + bloque + categoría) |
| inscripciones | horario_id | BIGINT | NULL; FK (horario_id, franja_id) → horarios (id, franja_id) | Horario. Para alumnos nuevos se asigna tras el examen y para renovaciones al inscribir. La FK compuesta garantiza que sea de la misma franja |
| inscripciones | nivel_id | BIGINT | FK → niveles, NULL | Nivel **vigente**: del examen, heredado del periodo anterior o por un cambio aprobado |
| inscripciones | es_renovacion | BOOLEAN | NOT NULL, DEFAULT false | true si el nivel se heredó y no rinde examen |
| inscripciones | consentimiento_id | BIGINT | FK → consentimientos, NOT NULL | Consentimiento vigente al inscribir |
| inscripciones | plan | VARCHAR(10) | NOT NULL, CHECK IN ('mensual','semestral','anual') | Plan elegido |
| inscripciones | monto_matricula_centimos | INTEGER | NOT NULL, CHECK ≥ 0 | Precio de matrícula **al inscribirse** |
| inscripciones | monto_plan_centimos | INTEGER | NOT NULL, CHECK ≥ 0 | Precio del plan al inscribirse |
| inscripciones | monto_uniforme_centimos | INTEGER | NOT NULL, DEFAULT 0, CHECK ≥ 0 | Precio del uniforme **al inscribirse**; 0 = no lo compró (C-18) |
| inscripciones | talla_uniforme | VARCHAR(2) | CHECK IN ('12','14','16','S','M','L','XL') | Talla del uniforme comprado; NULL = no lo compró (C-20) |
| inscripciones | fecha_inicio | DATE | NOT NULL | Primer día que se presenta (RF-12, E-01.20). Para alumnos nuevos es el día del examen |
| inscripciones | estado | VARCHAR(20) | NOT NULL, CHECK IN ('pendiente_pago','pendiente_examen','matriculada','vencida','en_revision','anulada') | Estado (sección 4.3) |
| inscripciones | reserva_expira_en | TIMESTAMPTZ | NOT NULL | Fin de la reserva mientras está pendiente de pago: las 23:59:59 de Lima del día en que se reserva; la primera captura lo extiende `minutos_reserva` (C-19) |
| inscripciones | codigo_carnet | VARCHAR(32) | UNIQUE, NULL, CHECK (length = 22) | `secrets.token_urlsafe(16)`, es decir 128 bits. Se genera al pagar |
| inscripciones | motivo_anulacion | VARCHAR(300) | NULL | Obligatorio si está anulada |
| inscripciones | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |
| inscripciones | actualizado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now(); trigger | Se actualiza solo (sección 4) |
| examenes_rendimiento | id | BIGINT | PK, identidad | Identificador |
| examenes_rendimiento | inscripcion_id | BIGINT | FK → inscripciones, UNIQUE, NOT NULL | Un examen por inscripción |
| examenes_rendimiento | nivel_id | BIGINT | FK → niveles, NOT NULL | Resultado |
| examenes_rendimiento | entrenador_id | BIGINT | FK → usuarios, NOT NULL | Quién evaluó |
| examenes_rendimiento | observacion | VARCHAR(300) | NULL | Solo deportiva. La interfaz advierte que no se registren lesiones ni datos de salud |
| examenes_rendimiento | rendido_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Fecha |
| pagos | id | BIGINT | PK, identidad | Identificador |
| pagos | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Inscripción |
| pagos | medio | VARCHAR(20) | NOT NULL, CHECK IN ('yape_pasarela','tarjeta_pasarela','yape_directo') | Medio (E-01.27) |
| pagos | monto_centimos | INTEGER | NOT NULL, CHECK > 0 | Monto **esperado**, calculado por el servidor |
| pagos | monto_confirmado_centimos | INTEGER | NULL | Monto que reporta Mercado Pago o que registra el admin |
| pagos | estado | VARCHAR(12) | NOT NULL, CHECK IN ('pendiente','aprobado','rechazado','por_devolver','devuelto') | Estado del pago (sección 4.3) |
| pagos | mp_payment_id | VARCHAR(30) | UNIQUE, NULL | Id del pago en Mercado Pago |
| pagos | mp_status_detail | VARCHAR(60) | NULL | Motivo del rechazo, para mostrarlo al apoderado |
| pagos | idempotency_key | UUID | UNIQUE, NOT NULL, DEFAULT gen_random_uuid() | Clave enviada a Mercado Pago para no cobrar dos veces |
| pagos | numero_operacion | VARCHAR(20) | NULL, CHECK `~ '^[0-9]{6,20}$'` | Número de operación del Yape directo, solo dígitos |
| pagos | fecha_operacion | DATE | NULL | Fecha del Yape directo según el voucher |
| pagos | registrado_por | BIGINT | FK → usuarios, NULL | Admin que registró el Yape directo |
| pagos | aprobado_en | TIMESTAMPTZ | NULL | Momento de la aprobación |
| pagos | motivo_devolucion | VARCHAR(200) | NULL | Por qué se devuelve |
| pagos | operacion_devolucion | VARCHAR(30) | NULL | Id del reembolso en Mercado Pago o número de operación del Yape devuelto |
| pagos | devuelto_por | BIGINT | FK → usuarios, NULL | Quién registró la devolución |
| pagos | devuelto_en | TIMESTAMPTZ | NULL | Cuándo |
| pagos | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |
| pagos | actualizado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now(); trigger | Se actualiza solo |
| cambios_sugeridos | id | BIGINT | PK, identidad | Identificador |
| cambios_sugeridos | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Alumno, vía su inscripción |
| cambios_sugeridos | nivel_sugerido_id | BIGINT | FK → niveles, NULL | Nuevo nivel propuesto |
| cambios_sugeridos | franja_destino_id | BIGINT | FK → franjas, NULL | Otra franja o categoría propuesta (E-01.11) |
| cambios_sugeridos | sugerido_por | BIGINT | FK → usuarios, NOT NULL | Entrenador |
| cambios_sugeridos | motivo | VARCHAR(300) | NOT NULL | Justificación deportiva |
| cambios_sugeridos | estado | VARCHAR(10) | NOT NULL, DEFAULT 'pendiente', CHECK IN ('pendiente','aprobado','rechazado') | Estado |
| cambios_sugeridos | comentario_resolucion | VARCHAR(300) | NULL | Respuesta del admin |
| cambios_sugeridos | resuelto_por | BIGINT | FK → usuarios, NULL | Admin |
| cambios_sugeridos | resuelto_en | TIMESTAMPTZ | NULL | Cuándo |
| cambios_sugeridos | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |

### 3.4 Soporte

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| webhook_eventos | id | BIGINT | PK, identidad | Identificador |
| webhook_eventos | proveedor | VARCHAR(20) | NOT NULL, DEFAULT 'mercadopago' | Origen |
| webhook_eventos | evento_id | VARCHAR(60) | NOT NULL, UNIQUE (proveedor, evento_id) | Id de la notificación |
| webhook_eventos | tipo | VARCHAR(40) | NOT NULL | Por ejemplo "payment" |
| webhook_eventos | mp_payment_id | VARCHAR(30) | NULL | Pago al que se refiere |
| webhook_eventos | payload | JSONB | NOT NULL | **Solo** `id`, `type`, `action`, `data.id`, `live_mode` y `date_created`. No se guarda la respuesta de `GET /v1/payments`, porque trae datos del pagador |
| webhook_eventos | recibido_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Llegada |
| webhook_eventos | procesado_en | TIMESTAMPTZ | NULL | Procesado con éxito |
| notificaciones | id | BIGINT | PK, identidad | Identificador |
| notificaciones | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Inscripción |
| notificaciones | tipo | VARCHAR(30) | NOT NULL | "matricula_confirmada", "horario_asignado", "revision_pendiente", "pago_por_devolver" |
| notificaciones | destinatario | VARCHAR(254) | NOT NULL | Correo |
| notificaciones | estado | VARCHAR(10) | NOT NULL, CHECK IN ('pendiente','enviada','fallida') | Resultado |
| notificaciones | error | VARCHAR(300) | NULL | Motivo del fallo |
| notificaciones | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |
| notificaciones | enviado_en | TIMESTAMPTZ | NULL | Envío |
| auditoria | id | BIGINT | PK, identidad | Identificador |
| auditoria | entidad | VARCHAR(30) | NOT NULL | "inscripciones", "pagos", "tarifas", "franjas", ... |
| auditoria | entidad_id | BIGINT | NOT NULL | Id de la fila afectada |
| auditoria | accion | VARCHAR(40) | NOT NULL | "crear", "pago_aprobado", "examen", "anular", "exportar_csv", "editar_tarifa", ... |
| auditoria | usuario_id | BIGINT | FK → usuarios, NULL | Quién actuó. NULL = el sistema (webhook, vencimiento) |
| auditoria | antes | JSONB | NULL | Valores previos. Solo ids, estados y montos: **sin** nombres ni DNI |
| auditoria | despues | JSONB | NULL | Valores nuevos, con la misma regla |
| auditoria | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Momento |

---

## 4. Reglas de integridad y normalización

### 4.1 Normalización: Tercera Forma Normal (3FN)

- **1FN:** todos los atributos son atómicos. Los días de un grupo están en `grupos_dias_detalle`, no en un arreglo.
- **2FN:** en las tablas con clave compuesta (`grupos_dias_detalle`, `horarios_canchas`) ningún atributo depende de una parte de la clave.
- **3FN:** no se guardan datos derivables:
  - el **cupo** (suma de `canchas.capacidad`);
  - la **categoría** del alumno (edad a `fecha_corte_edad` y sexo);
  - el **turno** (`hora_inicio`);
  - el **monto total** (matrícula + plan).

**Redundancias controladas, declaradas a propósito:**

| Dato | Por qué se guarda |
|---|---|
| `inscripciones.monto_*_centimos` y `pagos.monto_centimos` | Es una **foto del precio** al inscribirse: si cambia la tarifa, lo cobrado no cambia |
| `inscripciones.franja_id` cuando ya hay `horario_id` | La franja se deduce del horario, pero se necesita **antes** del examen, cuando aún no hay horario. La FK compuesta `(horario_id, franja_id)` impide que se contradigan |
| `inscripciones.nivel_id` frente a `examenes_rendimiento.nivel_id` | Son hechos distintos: el **resultado del examen** es histórico y el **nivel vigente** puede cambiar (RF-19) o heredarse |

### 4.2 Reglas que impone la base de datos

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;  -- para el EXCLUDE de tarifas
CREATE EXTENSION IF NOT EXISTS pgcrypto;    -- gen_random_uuid() (nativa desde PG 13; se deja por claridad)

-- Matrícula única: una inscripción activa por alumno y periodo (RF-05)
CREATE UNIQUE INDEX ux_inscripcion_activa ON inscripciones (alumno_id, periodo_id)
  WHERE estado IN ('pendiente_pago','pendiente_examen','matriculada','en_revision');

-- El horario asignado pertenece a la franja reservada
ALTER TABLE inscripciones ADD CONSTRAINT fk_inscripciones_horario_franja
  FOREIGN KEY (horario_id, franja_id) REFERENCES horarios (id, franja_id);

-- Coherencia del ciclo de vida
ALTER TABLE inscripciones ADD CONSTRAINT ck_inscripciones_matriculada
  CHECK (estado <> 'matriculada' OR (horario_id IS NOT NULL AND nivel_id IS NOT NULL));
ALTER TABLE inscripciones ADD CONSTRAINT ck_inscripciones_revision
  CHECK (estado <> 'en_revision' OR nivel_id IS NOT NULL);
ALTER TABLE inscripciones ADD CONSTRAINT ck_inscripciones_carnet
  CHECK (estado NOT IN ('pendiente_examen','matriculada','en_revision') OR codigo_carnet IS NOT NULL);
ALTER TABLE inscripciones ADD CONSTRAINT ck_inscripciones_renovacion
  CHECK (NOT es_renovacion OR nivel_id IS NOT NULL);
ALTER TABLE inscripciones ADD CONSTRAINT ck_inscripciones_anulada
  CHECK (estado <> 'anulada' OR btrim(coalesce(motivo_anulacion, '')) <> '');

-- Pagos: como máximo uno aprobado por inscripción; un voucher de Yape no se usa dos veces
CREATE UNIQUE INDEX ux_pagos_aprobado ON pagos (inscripcion_id) WHERE estado = 'aprobado';
CREATE UNIQUE INDEX ux_pagos_pendiente ON pagos (inscripcion_id) WHERE estado = 'pendiente';  -- evita el doble clic
CREATE UNIQUE INDEX ux_pagos_yape_operacion ON pagos (numero_operacion) WHERE medio = 'yape_directo';
ALTER TABLE pagos ADD CONSTRAINT ck_pagos_yape_directo
  CHECK (medio <> 'yape_directo' OR (numero_operacion IS NOT NULL AND fecha_operacion IS NOT NULL AND registrado_por IS NOT NULL));
ALTER TABLE pagos ADD CONSTRAINT ck_pagos_pasarela
  CHECK (medio = 'yape_directo' OR estado IN ('pendiente','rechazado') OR mp_payment_id IS NOT NULL);
ALTER TABLE pagos ADD CONSTRAINT ck_pagos_devuelto
  CHECK (estado <> 'devuelto' OR (devuelto_por IS NOT NULL AND devuelto_en IS NOT NULL AND operacion_devolucion IS NOT NULL));

-- Cambios sugeridos: al menos un destino y uno pendiente por inscripción
ALTER TABLE cambios_sugeridos ADD CONSTRAINT ck_cambios_destino
  CHECK (nivel_sugerido_id IS NOT NULL OR franja_destino_id IS NOT NULL);
ALTER TABLE cambios_sugeridos ADD CONSTRAINT ck_cambios_resolucion
  CHECK ((estado = 'pendiente') = (resuelto_por IS NULL AND resuelto_en IS NULL));
CREATE UNIQUE INDEX ux_cambios_pendiente ON cambios_sugeridos (inscripcion_id) WHERE estado = 'pendiente';

-- actualizado_en automático (también en UPDATE masivos y SQL directo)
CREATE FUNCTION fn_actualizado_en() RETURNS trigger AS $$
BEGIN NEW.actualizado_en = now(); RETURN NEW; END $$ LANGUAGE plpgsql;
CREATE TRIGGER tg_inscripciones_actualizado BEFORE UPDATE ON inscripciones
  FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();
CREATE TRIGGER tg_pagos_actualizado BEFORE UPDATE ON pagos
  FOR EACH ROW EXECUTE FUNCTION fn_actualizado_en();

-- La auditoría solo se escribe: el rol de la aplicación no puede modificarla ni borrarla
REVOKE UPDATE, DELETE, TRUNCATE ON auditoria FROM app_talentos;
```

**Roles de base de datos:** `migrador` es dueño del esquema y lo usa Alembic. `app_talentos` es el que usa la API: tiene `SELECT/INSERT/UPDATE` en las tablas y solo `INSERT/SELECT` en `auditoria`. Ninguno de los dos es superusuario.

**Reglas que valida el service** (cruzan varias tablas; cada una tiene su test):
- La franja corresponde a una categoría del alumno, según su edad a `fecha_corte_edad` y su sexo. En 13–17 solo hay señoritas. Las categorías pueden superponerse en edad: de 6 a 11 años, el alumno puede elegir la mañana ("Niños 6–9" o "Niños 10–12") o la tarde ("Niños 6–11") (E-02.3, E-03).
- Quien tiene 18 años o más a esa fecha no se inscribe por la web (`MAYOR_DE_EDAD`): el consentimiento es para representantes de menores (P-29).
- Una cancha no puede estar en dos franjas activas los mismos días a horas que se cruzan (`HORARIO_INVALIDO`). Terminar a las 09:30 y empezar a las 09:30 no es cruzarse. Los cambios del panel bloquean primero la sede.
- Las canchas de un horario son de la sede de su franja.
- El horario asignado tiene el grupo de días del nivel del alumno.
- Una franja u horario que ya tiene inscripciones **no cambia** su sede, categoría, horas ni grupo de días. Para cambiarlos se crea uno nuevo y se desactiva el anterior; así no se altera la historia de periodos pasados.
- Solo se aprueba un pago si `monto_confirmado = monto`, en moneda `PEN` y con `external_reference = inscripcion_id`.

### 4.3 Estados y transiciones

> **Cambio C-17 (15-dic-2026):** los estados no cambian. Se agrega la tabla `capturas_pago` (captura del Yape subida por el apoderado). Ver [`cambios/C-17-pago-solo-yape.md`](cambios/C-17-pago-solo-yape.md) §6.2.

**Inscripción**

```mermaid
stateDiagram-v2
  [*] --> pendiente_pago: crear (reserva cupo en franja; y en horario si es renovación)
  pendiente_pago --> pendiente_examen: pago aprobado, alumno nuevo
  pendiente_pago --> matriculada: pago aprobado, renovación (ya tiene nivel y horario)
  pendiente_pago --> vencida: vence la reserva sin pago
  vencida --> pendiente_examen: pago tardío aprobado, con cupo y sin otra inscripción activa
  vencida --> matriculada: ídem, renovación
  pendiente_examen --> matriculada: examen registrado y horario con cupo
  pendiente_examen --> en_revision: examen registrado y horario sin cupo
  en_revision --> matriculada: el propietario asigna horario (puede ser en otra franja)
  en_revision --> anulada: el propietario anula y devuelve el pago
  pendiente_examen --> anulada: anulación con motivo
  matriculada --> anulada: anulación con motivo
  anulada --> [*]
```

- **`en_revision` tiene un solo origen:** el examen sin cupo en el horario del nivel. Por eso siempre tiene nivel (`ck_inscripciones_revision`).
- **Pago tardío sin cupo, o con otra inscripción activa del mismo alumno:** la inscripción **se queda en `vencida`** y el pago pasa a `por_devolver`. Se avisa al propietario, que devuelve el dinero y lo registra (`devuelto`). Así el pago nunca choca con `ux_inscripcion_activa` ni ocupa un cupo que no existe.
- **Monto que no coincide o segundo pago aprobado** (por ejemplo, pasarela más Yape directo): el pago pasa a `por_devolver`.

**Pago:** `pendiente → aprobado | rechazado`, `aprobado → por_devolver` (al anular) y `por_devolver → devuelto`.

### 4.4 Concurrencia

- **Nivel de aislamiento:** `READ COMMITTED`, fijado explícitamente en la conexión. Con él, el conteo que sigue a un `FOR UPDATE` ve las inserciones ya confirmadas por otras transacciones. En `REPEATABLE READ` no las vería y habría sobrecupo silencioso.
- **Orden único de bloqueo:** **franja → horario → inscripción**. Lo siguen todos los caminos que ocupan cupo: inscribir, pago tardío, examen, resolver una revisión y aprobar un cambio sugerido.
- **Inscribir (una transacción):**
  1. `UPDATE inscripciones SET estado = 'vencida' WHERE alumno_id = :a AND periodo_id = :p AND estado = 'pendiente_pago' AND reserva_expira_en <= now()`. Así una reserva vencida, que aún no pasó por la limpieza diaria, no bloquea el reintento.
  2. `SELECT … FROM franjas WHERE id = :f FOR UPDATE` y conteo de la ocupación (4.5). Si es renovación, además `SELECT … FROM horarios WHERE id = :h FOR UPDATE` y su conteo.
  3. `INSERT`. Si dos peticiones del mismo alumno llegan a la vez, `ux_inscripcion_activa` hace fallar la segunda, y el service lo traduce a `409 MATRICULA_DUPLICADA`.
- **Webhook (una transacción):**
  1. `INSERT INTO webhook_eventos … ON CONFLICT DO NOTHING`. Si ya existía y tiene `procesado_en`, se responde 200 sin efectos.
  2. `GET` del pago a Mercado Pago, fuera de cualquier bloqueo.
  3. `SELECT … FROM inscripciones WHERE id = :id FOR UPDATE`. Si la reserva ya venció, primero se bloquea la franja (respetando el orden) y se vuelve a contar.
  4. La transición se hace con un `UPDATE … WHERE id = :id AND estado IN ('pendiente_pago','vencida')`. Si no afecta filas, otro worker ya la hizo.
  5. Se marca `procesado_en` y se hace `COMMIT`. Si algo falla, el `ROLLBACK` deshace también el registro del evento, y el reintento de Mercado Pago lo vuelve a procesar.

  Mercado Pago puede enviar varias notificaciones distintas para un mismo pago. La idempotencia real la dan el paso 4 y `ux_pagos_aprobado`, no solo el id del evento.

### 4.5 Consulta de ocupación

```sql
-- Ocupación de la franja (RF-02 y bloqueo al inscribir)
SELECT count(*) FROM inscripciones
WHERE franja_id = :franja_id AND periodo_id = :periodo_id
  AND (estado IN ('pendiente_examen','matriculada','en_revision')
       OR (estado = 'pendiente_pago' AND reserva_expira_en > now()));

-- Ocupación de un horario (examen, renovación, revisión, cambio sugerido)
-- Misma condición, filtrando por horario_id = :horario_id
```

- **Capacidad de la franja:** la suma de `canchas.capacidad` de todos sus horarios activos. La de un horario, la de sus canchas.
- **`en_revision` cuenta en la franja:** ya pagó y ocupa su lugar en ella mientras el propietario le busca horario. No puede superar la capacidad, porque solo llega ahí quien ya tenía cupo reservado en la franja.

---

## 5. Relacional frente a no relacional

**Tabla 39. Comparación de modelo relacional vs. no relacional (NoSQL)**

| Criterio | Modelo relacional | Modelo no relacional (NoSQL) |
|---|---|---|
| Estructura de los datos | Usuarios, catálogo, alumnos, inscripciones y pagos: estructura fija y conocida | Payload de webhooks y valores de auditoría: semiestructurados |
| Transacciones complejas | **Alta necesidad**: reservar cupo y confirmar el pago deben ser atómicos (RNF-02) | Baja necesidad |
| Volumen | Bajo (sección 9) | Bajo: miles de eventos al año |
| Ejemplo en el proyecto | Todo el módulo | Candidatos: `webhook_eventos`, `auditoria` |

**Decisión: todo en PostgreSQL, sin base NoSQL aparte.** Los dos candidatos tienen poco volumen y se resuelven con columnas `JSONB`, que dan flexibilidad e indexación. Un motor documental aparte, como MongoDB, sumaría otro servicio que operar, respaldar y pagar con un presupuesto de S/ 700, sin beneficio a esta escala. La elección se basa en las características de los datos, como pide el libro.

---

## 6. Estrategia de indexación

PostgreSQL ya indexa las PK y los UNIQUE. Los índices adicionales salen de las consultas frecuentes:

| Índice | Consulta que lo justifica |
|---|---|
| `inscripciones (franja_id, periodo_id, estado)` | Ocupación de la franja en cada inscripción y en la oferta pública (RF-02). Es la consulta más frecuente |
| `inscripciones (horario_id, estado)` | Ocupación del horario y listas del entrenador (RF-18, RF-21) |
| `inscripciones (alumno_id)` | Historial del alumno y nivel del periodo anterior al renovar |
| `inscripciones (reserva_expira_en) WHERE estado = 'pendiente_pago'` | Limpieza diaria de reservas vencidas (índice parcial, pequeño) |
| `ux_inscripcion_activa` (parcial, 4.2) | Matrícula única (RF-05) |
| `alumnos (apoderado_id)` | "Mis alumnos y mis inscripciones" (RF-12) |
| `pagos (inscripcion_id)` | Pagos de una inscripción |
| `pagos (estado) WHERE estado = 'por_devolver'` | Bandeja de devoluciones del propietario |
| `horarios (entrenador_id)` | Horarios y pendientes de examen del entrenador |
| `horarios_canchas (cancha_id)` | Qué horarios usan una cancha, al editarla |
| `franjas (sede_id) WHERE activa` | Oferta por sede (RF-01) |
| `cambios_sugeridos (inscripcion_id)` | Sugerencias de un alumno |
| `webhook_eventos (mp_payment_id)` | Eventos de un pago |
| `notificaciones (estado) WHERE estado = 'fallida'` | Reintentos de correo |
| `auditoria (entidad, entidad_id, creado_en)` | Historial de una fila |
| `sesiones (usuario_id)` | Cerrar todas las sesiones de un usuario |

Ya están indexados por ser UNIQUE: `usuarios.email`, `alumnos.dni`, `inscripciones.codigo_carnet` (verificación del QR), `pagos.mp_payment_id`, `pagos.idempotency_key` y `webhook_eventos (proveedor, evento_id)`.

---

## 7. Respaldo, restauración y retención

### 7.1 Respaldo y restauración

| Elemento | Decisión |
|---|---|
| Qué | Base completa con `pg_dump` (formato custom, comprimido) |
| Frecuencia | Diario a las 03:00 (Lima) y **antes de cada migración** de Alembic |
| Cifrado y llaves | Se cifra con `age` usando una **llave pública** que está en el VPS. La **llave privada** no está en el servidor: la guarda el propietario, con una copia sellada en otro lugar. Si roban el VPS, los respaldos no se pueden leer |
| Dónde | Almacenamiento de objetos externo al VPS (capa gratuita). La credencial del VPS **solo puede escribir**, no borrar |
| Retención | 7 diarios y 4 semanales. Los previos a una migración se conservan 30 días |
| Objetivos | Pérdida máxima (RPO): 24 h. Tiempo de recuperación (RTO): 2 h |
| Restauración | 1) Descargar y descifrar el último respaldo. 2) `pg_restore` en una base limpia. 3) Verificar conteos de alumnos, inscripciones y pagos. 4) Recuperar los pagos de la pasarela posteriores al respaldo consultando a Mercado Pago por `external_reference`. 5) Recuperar los Yape directos con el historial de la app Yape de la academia. 6) Volver a aplicar las anonimizaciones hechas después del respaldo, según la bitácora de `auditoria` |
| Prueba | Restauración completa en un entorno de prueba **antes de la puesta en marcha** y luego una vez al mes. Cada prueba queda registrada (fecha, respaldo usado, resultado) y el entorno se destruye al terminar |

### 7.2 Retención y supresión de datos personales (Ley 29733)

| Dato | Se conserva | Luego |
|---|---|---|
| Alumno con solo inscripciones vencidas (nunca pagó) | 60 días | Se **anonimiza** |
| Alumno que no renueva | Hasta el fin del periodo siguiente, para que pueda volver conservando su nivel | Se anonimiza |
| Pagos | 5 años, sin datos personales (obligación tributaria; plazo ⚠️ a verificar con la SUNAT) | Se pueden borrar |
| Sesiones vencidas | 30 días | Se borran |
| `webhook_eventos` | 1 año (no tienen datos personales) | Se borran |

**Anonimizar** significa poner en NULL `nombres`, `apellidos`, `dni` y `fecha_nacimiento` del alumno y llenar `anonimizado_en`. Las inscripciones, pagos y estadísticas se conservan sin identificar a nadie. Un job mensual lo hace y lo registra en `auditoria`.

Las solicitudes del apoderado (acceso, rectificación, cancelación u oposición) llegan por correo a la academia en el MVP. El propietario las atiende desde el panel con las mismas funciones: editar y anonimizar. Los datos anonimizados siguen en los respaldos hasta que estos vencen (≤ 35 días). Esto se informa en el texto del consentimiento.

---

## 8. Carga inicial de datos

La academia no tiene un sistema previo (llamadas, vouchers y carnets físicos), así que no hay migración de otro sistema.

**8.1 Datos estables: migración de Alembic.** Se insertan con `op.bulk_insert` sobre tablas declaradas con `sa.table()`, sin importar los modelos ORM, y las FK se resuelven por nombre con subconsultas. Así la migración no se rompe cuando los modelos cambien.

| Entidad | Datos | Fuente |
|---|---|---|
| sedes | Don Bosco, Cayma | E-01.3 |
| canchas | Don Bosco: 4. Cayma: 2. Capacidad 15 cada una | E-01.7 a E-01.9 |
| categorias | Señoritas 13–17 (F) · Niños 5–9 (mixta) · Niños 10–12 (mixta) | E-01.4 a E-01.6 y la decisión de que en 13–17 solo hay señoritas |
| grupos_dias | LMV (1, 3, 5) · MJS (2, 4, 6) | E-01.2 |
| niveles | Básico (MJS) · Intermedio (MJS) · Avanzado (LMV) | E-01.1, E-01.2 |
| franjas (mañana, por sede) | 08:00–09:30 señoritas · 09:30–11:00 niños 5–9 · 11:00–11:30 niños 10–12 | E-01.4 a E-01.6 |
| horarios (mañana) | Cada franja × {LMV, MJS} = 12 horarios, con las canchas 1 y 2 de su sede | E-01.8 |
| franja de la tarde (migración `7b3d1e9a2c64`) | Don Bosco 13:30–15:00, categoría "Niños 6–11" × {LMV, MJS}, con sus 4 canchas | E-01.7, E-01.8, E-02.3 |
| horarios oficiales (migraciones `9e4c2b7a5d13` y `c3a8f1d64b27`) | "Niños 5–9" pasa a "Niños 6–9"; la franja de 10–12 termina a las 12:30; direcciones de las sedes. Nuevas en Don Bosco, con 4 canchas: señoritas 12–14 (15:00–16:30), señoritas 15–17 (16:30–18:00) y varones 18+ (18:00–19:30, **inactiva** hasta resolver P-29) | E-03 |
| usuarios | Un admin inicial (el propietario). El correo se toma de `.env`; la contraseña la define él en el primer ingreso | — |

**8.2 Datos provisionales: desde el panel o con un script idempotente** (no se ponen en una migración, porque cambiarán y `CLAUDE.md` prohíbe editar migraciones ya mergeadas):
- tarifas: matrícula 3500 y mensual 17500 (desde 15-dic-2026; antes 3000 y 17000); semestral y anual ⚠️ P-05;
- cambios de horas, canchas y franjas: desde el panel, pestaña Franjas;
- el periodo y sus fechas.

**Verificación:** con 8.1, la capacidad de la mañana es 3 franjas × 2 sedes × 2 horarios × 2 canchas × 15 = **360**, igual que la línea base del Perfil (1.2). La tarde suma 3 franjas × 2 horarios × 4 canchas × 15 = **360**. En total se ofrecen **720** cupos; la noche sumaría 120 al activarse.

**8.3 Alumnos actuales:** no se cargan por planilla. En su primera renovación, el apoderado los inscribe en línea, crea su cuenta y acepta el consentimiento. Como el sistema aún no conoce su nivel, rinden examen esa única vez. Desde el año siguiente conservan el nivel. Así ningún dato entra sin consentimiento.

**Tabla 40. Ficha de indexación, respaldo y migración de datos**

| Elemento | Decisión |
|---|---|
| Índices | Ocupación por franja y horario, matrícula activa única, por alumno, apoderado, entrenador y sede; parciales para limpieza, devoluciones y correos fallidos (sección 6) |
| Respaldo | Diario cifrado y antes de cada migración, fuera del VPS, llave privada en manos del propietario, 7 diarios + 4 semanales, restauración probada antes de producción y luego mensual |
| Migración | Sin sistema previo. Catálogo estable por migración de Alembic (validado contra los 360 cupos); datos provisionales desde el panel; alumnos actuales se inscriben en línea |

---

## 9. Volumetría y crecimiento

| Tabla | Filas por año (estimado) | Base |
|---|---|---|
| usuarios | ~ 300 a 500 | Un apoderado por familia, más el personal |
| alumnos | ~ 360 a 600 | Capacidad de la mañana más parte de la tarde |
| inscripciones | ~ 400 a 700 | Una por alumno y periodo, más las vencidas |
| pagos | ~ 500 a 900 | 1 o 2 intentos por inscripción |
| webhook_eventos | ~ 1,500 a 3,000 | 2 o 3 notificaciones por pago |
| auditoria | ~ 3,000 a 5,000 | 4 a 6 acciones por inscripción, más los cambios del catálogo |
| notificaciones | ~ 800 a 1,500 | 2 correos por inscripción |
| Catálogo | < 100 en total | Casi fijo |

Son **menos de 15,000 filas al año**, unos pocos MB. No hace falta particionar ni archivar.

---

## 10. Notas de implementación (SQLAlchemy 2 + Alembic)

| Tema | Decisión |
|---|---|
| Nombres de restricciones | Ya definidos en `backend/app/db/base.py` del esqueleto (`NAMING_CONVENTION`). Como la plantilla de CHECK es `ck_%(table_name)s_%(constraint_name)s`, en el código el CHECK se nombra **corto** (`name="matriculada"`) y PostgreSQL lo guarda como `ck_inscripciones_matriculada`, el nombre usado en 4.2 |
| Clave primaria | `IdMixin` del esqueleto (`BIGINT GENERATED ALWAYS AS IDENTITY`) |
| Registro de modelos | Cada modelo se importa en `backend/app/db/models.py` para que Alembic lo detecte |
| Estados | Un `enum.StrEnum` de Python por cada lista de estados. El CHECK, los índices parciales y las consultas se generan desde ese enum. Agregar un estado = editar el enum + **migración manual**, porque `autogenerate` no detecta cambios en CHECK ni en el WHERE de índices parciales |
| FK compuesta horario-franja | `relationship("Horario", foreign_keys=[horario_id], overlaps="franja")`. Se asigna `horario_id`, no `inscripcion.horario = h`, y hay un test que comprueba que `franja_id` no cambia |
| Índices parciales y EXCLUDE | `Index(..., postgresql_where=...)` y `ExcludeConstraint` de `sqlalchemy.dialects.postgresql` |
| Pruebas | Contra **PostgreSQL real** (contenedor de `docker compose`), no SQLite: hay regex, JSONB, índices parciales, EXCLUDE y bloqueos. Incluye la prueba de 100 inscripciones concurrentes de RNF-02 |
| Aislamiento | `isolation_level="READ COMMITTED"` explícito en `create_engine` de `backend/app/db/session.py` (hoy usa el valor por defecto, que coincide, pero conviene fijarlo) |
| Transacción por request | El esqueleto hace `commit` al cerrar la dependencia `get_db`. En las operaciones de cupo y pago, el service hace `flush()` antes de responder para que una violación de restricción devuelva 409 y no un 201 seguido de un error (⚠️ verificar en qué momento corre el cierre de las dependencias en la versión de FastAPI instalada) |
| Triggers y roles | Se crean en migraciones con `op.execute(...)` |

---

## 11. Cambios respecto al modelo preliminar de `PLAN.md`

| `PLAN.md` | Este diseño | Motivo |
|---|---|---|
| Módulos `auth`, `alumnos`, `horarios`, `pagos` | Un solo módulo de inscripción y matrícula que incluye sus usuarios | Decisión del equipo: por ahora es el único módulo |
| `usuarios.nombre`, `mp_customer_id` | `nombres`, `apellidos`, `telefono`; sin `mp_customer_id` | Se paga con Yape; las tarjetas guardadas quedan fuera del MVP |
| `sesiones (... ip ...)` | Sin IP | Minimización: no se necesita para rotar ni revocar |
| `alumnos.categoria_id` | Se elimina; se agrega `sexo` | La categoría se deduce de la edad y el sexo (3FN) |
| `horarios` (día, hora, sede/cancha, cupo) | `franjas` + `horarios` + `horarios_canchas` + `grupos_dias` | La edad define la franja y el nivel define los días (E-01.28); el cupo sale de las canchas |
| `inscripciones (alumno, horario, estado, fecha_inicio)` | Se mantiene `fecha_inicio` y se agregan periodo, franja, nivel, renovación, plan, montos, reserva y consentimiento | Flujo en dos pasos, renovación y Ley 29733 |
| `planes` | `tarifas` con vigencia | Precios que el propietario cambia en el tiempo |
| `pagos (usuario_id, plan_id, metodo …)` | `pagos` ligados a la inscripción, con devolución y Yape directo | El plan y el pagador se obtienen desde la inscripción |
| `webhook_eventos.mp_event_id` | `(proveedor, evento_id)` + `mp_payment_id` | Idempotencia por evento y búsqueda por pago |
| — | Nuevas: `periodos`, `sedes`, `canchas`, `niveles`, `consentimientos`, `examenes_rendimiento`, `cambios_sugeridos`, `notificaciones`, `auditoria` | RF-12, RF-14, RF-19, RF-21, RNF-05, Ley 29733 |

---

## 12. Validación del modelo contra los requerimientos ("consulta mental")

| RF | Resultado | Cómo |
|---|---|---|
| RF-01 | Sí | sedes + franjas + categorias + niveles/grupos_dias + tarifas vigentes |
| RF-02 | Sí | Ocupación (4.5) frente a la capacidad de horarios_canchas |
| RF-03 | Sí | Edad a `fecha_corte_edad` y sexo → categorias → franjas |
| RF-04 | Sí | alumnos + consentimientos + inscripciones. Varios hijos = varias inscripciones, **cada una con su propio pago** (decisión del equipo) |
| RF-05 | Sí | `ux_inscripcion_activa`, con vencimiento previo en la misma transacción (4.4) |
| RF-06, RF-07 | Sí | franja_id (y horario_id en renovaciones) + reserva_expira_en + `periodos.minutos_reserva` |
| RF-08 | Sí | consentimientos (parentesco, declaración, versión, huella del texto) |
| RF-09 | Sí | plan + tarifas → montos fotografiados |
| RF-10 | Sí | pagos (yape_pasarela) + webhook_eventos + verificación del monto |
| RF-11 | Sí | pagos (yape_directo, numero_operacion único, fecha_operacion, registrado_por) |
| RF-12 | Sí | inscripciones.fecha_inicio + franja + sede, y el registro de envío en notificaciones |
| RF-13 | Sí | codigo_carnet (128 bits) + alumno, franja, nivel y estado del pago; vigente hasta `periodos.fecha_fin` |
| RF-14, RF-15 | Sí | Tablas del catálogo y tarifas (sin superposición por EXCLUDE) |
| RF-16 | Sí | inscripciones filtradas por franja (sede y categoría), horario y estado. Excel y PDF comparten datos y filtros; ambos excluyen el DNI salvo que se solicite |
| RF-17 | Sí | estado anulada + motivo + pago por_devolver → devuelto + auditoría |
| RF-18 | Sí | horarios.entrenador_id → inscripciones.horario_id |
| RF-19 | Sí | cambios_sugeridos (nivel o franja destino) → actualiza nivel_id, horario_id y franja_id con bloqueo |
| RF-20 | Sí | Ocupación agrupada por franja, horario y sede |
| RF-21 | Sí | Pendientes de examen = inscripciones `pendiente_examen` de franjas donde el entrenador tiene algún horario (el admin ve todas). examenes_rendimiento + nivel → grupo_dias → horario de la misma franja |
| RNF-02 | Sí | 4.4: aislamiento, orden de bloqueo y restricciones únicas |
| RNF-04 | Sí | webhook en una transacción + UPDATE condicional + `ux_pagos_aprobado` |
| RNF-05 | Sí | auditoria genérica de solo escritura (inscripciones, pagos, catálogo, tarifas, exportaciones) |

---

## 13. Auditoría interna del modelo (v0.1 → v0.2)

El 2026-12-14 la v0.1 se auditó desde cuatro ángulos: integridad y concurrencia, cobertura de requisitos, seguridad y privacidad, y cumplimiento del libro con implementabilidad. Hallazgos principales y su corrección:

| # | Hallazgo en la v0.1 | Corrección en la v0.2 |
|---|---|---|
| 1 | Un pago tardío podía quedar cobrado sin estado posible (chocaba con la matrícula única) y la confirmación no bloqueaba la franja | Pago tardío sin cupo → `por_devolver`; webhook en una transacción con orden de bloqueo (4.3, 4.4) |
| 2 | Un mismo voucher de Yape servía para dos matrículas; no se limitaba a un pago aprobado ni se verificaba el monto | `ux_pagos_yape_operacion`, `ux_pagos_aprobado`, `monto_confirmado_centimos` (4.2) |
| 3 | Las tablas chocaban con los módulos de `PLAN.md` | Este módulo es el único e incluye `usuarios` y `sesiones` (sección 11) |
| 4 | No había fecha de inicio por inscripción (RF-12) | `inscripciones.fecha_inicio` |
| 5 | La API no enviaba `sexo` y no se podía renovar | Se corrigen en el diseño de la solución v0.3; `es_renovacion` y el nivel heredado |
| 6 | `en_revision` tenía dos orígenes y podía atascarse | Un solo origen (examen sin cupo) con nivel obligatorio |
| 7 | RF-19 solo cubría el nivel | `cambios_sugeridos` con nivel o franja destino |
| 8 | No había datos del apoderado ni un consentimiento verificable | Teléfono en `usuarios`; tabla `consentimientos` |
| 9 | La auditoría solo cubría inscripciones y se podía alterar | `auditoria` genérica de solo escritura |
| 10 | No había datos de devolución ni política de retención | Campos de devolución; sección 7.2 |
| 11 | El webhook podía perder eventos | Registro y procesamiento en la misma transacción |
| 12 | Reglas que podía imponer la BD; `actualizado_en`; `ON DELETE`; catálogo sin versión | EXCLUDE, CHECKs, trigger, RESTRICT por defecto, regla de no editar franjas usadas |
| 13 | Diagrama E-R incompleto, índices faltantes y checklist demasiado generoso | Diagrama completo, sección 6 ampliada y checklist con pendientes explícitos |

**Fuera del MVP (backlog):**
- Carné de extranjería como documento alternativo al DNI.
- Tarjetas guardadas (`mp_customer_id`).
- Encadenamiento por hash de la auditoría.
- Row Level Security: con un solo rol de aplicación no compensa. Se usa un filtro por dueño en el repositorio, con pruebas de acceso indebido en cada endpoint.
- Tabla de solicitudes de derechos ARCO.

---

## 14. Checklist de autoevaluación (Tabla 41)

| Criterio | Cumple |
|---|---|
| El modelo E-R refleja las entidades y relaciones de los requerimientos | Sí (secciones 1 y 2) |
| El diccionario de datos está completo: tipo, restricción y descripción de cada campo | Sí (sección 3) |
| La normalización es adecuada y está justificada | Sí: 3FN, con las redundancias controladas declaradas (4.1) |
| Hay estrategia de indexación | Sí (sección 6) |
| Hay política de respaldo y restauración, y plan de migración validado | Sí (secciones 7 y 8) |
| La decisión sobre NoSQL se justifica por los datos | Sí: no se usa; JSONB cubre los casos (sección 5) |
| Cada RF se resuelve con el modelo | Sí (sección 12). **Pendiente:** los datos de la tarde (P-06) y los precios de los paquetes (P-05) no cambian el modelo, solo la carga provisional |
