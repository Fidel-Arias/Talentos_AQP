# Fase 2 — Unidad 3. Diseño de Datos
## Módulo de Inscripción y Matrícula

> **Estado:** borrador v0.1 (2026-12-14). Reemplaza, para este módulo, el modelo preliminar de `docs/PLAN.md` (sección 5).
> **Motor:** PostgreSQL 16 (Unidad 2). **Migraciones:** Alembic.
> **Convenciones:** nombres de tablas en plural y `snake_case`, como `PLAN.md`; claves `id BIGINT GENERATED ALWAYS AS IDENTITY`; fechas y horas `TIMESTAMPTZ` en UTC; montos en **céntimos** (`INTEGER`); estados como `VARCHAR` + `CHECK` (más fáciles de migrar que los `ENUM` nativos).
> **Dependencia:** la tabla `usuarios` pertenece al módulo `auth`. Aquí solo se referencia: `usuarios.id` debe ser `BIGINT` ⚠️ coordinar con `auth` (P-15).

---

## 1. Modelo conceptual

Entidades tomadas de los sustantivos de los requerimientos (RF-01 a RF-21) y de la entrevista E-01:

| Grupo | Entidades | De dónde salen |
|---|---|---|
| Catálogo (lo administra el propietario) | Periodo, Sede, Cancha, Categoría, Franja, Grupo de días, Nivel, Horario, Tarifa | RF-14, RF-15, E-01.1 a E-01.14, E-01.26, E-01.29 |
| Inscripción y matrícula | Alumno, Inscripción, Examen de rendimiento, Pago, Cambio de nivel | RF-04 a RF-13, RF-19, RF-21 |
| Soporte | Evento de webhook, Auditoría | RNF-04, RNF-05 |
| Externa (módulo `auth`) | Usuario (apoderado, entrenador, admin) | `PLAN.md` |

**Relaciones clave:**
- Una **sede** tiene varias **canchas**. Don Bosco tiene 4 y Cayma 2.
- Una **franja** es un bloque horario de una **categoría** en una **sede** (p. ej. Don Bosco, 8:00–9:30, señoritas).
- Un **horario** es una franja con un **grupo de días** (L-M-V o M-J-S) y usa varias **canchas** (N:M). Su cupo es la suma de la capacidad de sus canchas.
- Cada **nivel** entrena en un grupo de días: avanzado en L-M-V; básico e intermedio en M-J-S.
- Un **apoderado** (usuario) registra varios **alumnos**. Cada alumno tiene una **inscripción** por **periodo**.
- La inscripción reserva cupo en una **franja** y, tras el **examen de rendimiento**, recibe **nivel** y **horario**.
- Una inscripción tiene uno o varios **pagos**, por reintentos o por Yape directo.

> **Por qué inscripción y matrícula son una sola tabla:** tienen relación 1:1 y el mismo ciclo de vida. La matrícula es la inscripción una vez pagada. Separarlas duplicaría datos y obligaría a sincronizar estados.

---

## 2. Modelo entidad-relación (lógico)

```mermaid
erDiagram
  USUARIOS ||--o{ ALUMNOS : "apoderado de"
  USUARIOS ||--o{ HORARIOS : "entrena"
  PERIODOS ||--o{ INSCRIPCIONES : "agrupa"
  SEDES ||--o{ CANCHAS : "tiene"
  SEDES ||--o{ FRANJAS : "ofrece"
  CATEGORIAS ||--o{ FRANJAS : "define"
  FRANJAS ||--|{ HORARIOS : "se divide en"
  GRUPOS_DIAS ||--o{ HORARIOS : "días de"
  GRUPOS_DIAS ||--|{ GRUPOS_DIAS_DETALLE : "contiene"
  GRUPOS_DIAS ||--o{ NIVELES : "entrena en"
  HORARIOS ||--|{ HORARIOS_CANCHAS : "usa"
  CANCHAS ||--o{ HORARIOS_CANCHAS : "asignada a"
  ALUMNOS ||--o{ INSCRIPCIONES : "tiene"
  FRANJAS ||--o{ INSCRIPCIONES : "reserva cupo en"
  HORARIOS |o--o{ INSCRIPCIONES : "asignado tras examen"
  NIVELES |o--o{ INSCRIPCIONES : "nivel vigente"
  INSCRIPCIONES ||--o| EXAMENES_RENDIMIENTO : "tiene"
  NIVELES ||--o{ EXAMENES_RENDIMIENTO : "resultado"
  INSCRIPCIONES ||--o{ PAGOS_INSCRIPCION : "se paga con"
  INSCRIPCIONES ||--o{ CAMBIOS_NIVEL : "puede tener"
  INSCRIPCIONES ||--o{ AUDITORIA_INSCRIPCIONES : "registra"

  INSCRIPCIONES {
    bigint id PK
    bigint alumno_id FK
    bigint periodo_id FK
    bigint franja_id FK
    bigint horario_id FK "null hasta el examen"
    bigint nivel_id FK "null hasta el examen"
    varchar plan
    varchar estado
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
  PAGOS_INSCRIPCION {
    bigint id PK
    bigint inscripcion_id FK
    varchar medio
    int monto_centimos
    varchar estado
    varchar mp_payment_id UK
  }
```

`TARIFAS` y `WEBHOOK_EVENTOS` no tienen relaciones por clave foránea. Las tarifas se consultan por concepto y vigencia; los eventos se enlazan con el pago por `mp_payment_id` dentro del payload.

---

## 3. Diccionario de datos

**Tabla 38. Diccionario de datos**

### 3.1 Catálogo

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| periodos | id | BIGINT | PK, identidad | Identificador |
| periodos | nombre | VARCHAR(20) | UNIQUE, NOT NULL | Nombre del periodo, p. ej. "2027" |
| periodos | fecha_inicio_clases | DATE | NOT NULL | Primer día de clases (día del examen de los nuevos) |
| periodos | fecha_fin | DATE | NOT NULL, CHECK > fecha_inicio_clases | Último día del periodo |
| periodos | fecha_corte_edad | DATE | NOT NULL | Fecha a la que se calcula la edad para la categoría (decisión 7.9 del diseño) |
| periodos | inscripciones_abiertas | BOOLEAN | NOT NULL, DEFAULT false | Si se aceptan inscripciones nuevas |
| sedes | id | BIGINT | PK, identidad | Identificador |
| sedes | nombre | VARCHAR(60) | UNIQUE, NOT NULL | "Don Bosco", "Cayma" |
| sedes | direccion | VARCHAR(200) | NULL | Dirección para mostrar en la oferta |
| sedes | activa | BOOLEAN | NOT NULL, DEFAULT true | Si se muestra en la oferta |
| canchas | id | BIGINT | PK, identidad | Identificador |
| canchas | sede_id | BIGINT | FK → sedes, NOT NULL | Sede a la que pertenece |
| canchas | nombre | VARCHAR(30) | NOT NULL, UNIQUE (sede_id, nombre) | "Cancha 1" |
| canchas | capacidad | SMALLINT | NOT NULL, DEFAULT 15, CHECK > 0 | Cupos de la cancha (E-01.9) |
| canchas | activa | BOOLEAN | NOT NULL, DEFAULT true | Si puede asignarse a horarios |
| categorias | id | BIGINT | PK, identidad | Identificador |
| categorias | nombre | VARCHAR(60) | UNIQUE, NOT NULL | "Señoritas 13–17", "Niños 5–9", "10–12 años" |
| categorias | edad_min | SMALLINT | NOT NULL, CHECK ≥ 3 | Edad mínima (inclusive) |
| categorias | edad_max | SMALLINT | NOT NULL, CHECK ≥ edad_min | Edad máxima (inclusive) |
| categorias | sexo | CHAR(1) | NULL, CHECK IN ('F','M') | NULL = mixta; 'F' para señoritas |
| grupos_dias | id | BIGINT | PK, identidad | Identificador |
| grupos_dias | codigo | VARCHAR(10) | UNIQUE, NOT NULL | "LMV", "MJS" |
| grupos_dias | nombre | VARCHAR(60) | NOT NULL | "Lunes, miércoles y viernes" |
| grupos_dias_detalle | grupo_dias_id | BIGINT | PK (con dia_semana), FK → grupos_dias | Grupo |
| grupos_dias_detalle | dia_semana | SMALLINT | PK, CHECK 1..7 (ISO: 1 = lunes) | Día del grupo |
| niveles | id | BIGINT | PK, identidad | Identificador |
| niveles | nombre | VARCHAR(30) | UNIQUE, NOT NULL | "Básico", "Intermedio", "Avanzado" |
| niveles | orden | SMALLINT | UNIQUE, NOT NULL | 1, 2, 3 (para ordenar y comparar) |
| niveles | grupo_dias_id | BIGINT | FK → grupos_dias, NOT NULL | Días en que entrena el nivel (E-01.2) |
| franjas | id | BIGINT | PK, identidad | Identificador |
| franjas | sede_id | BIGINT | FK → sedes, NOT NULL | Sede |
| franjas | categoria_id | BIGINT | FK → categorias, NOT NULL | Categoría por edad que atiende |
| franjas | turno | VARCHAR(6) | NOT NULL, CHECK IN ('manana','tarde') | Turno |
| franjas | hora_inicio | TIME | NOT NULL | Inicio, p. ej. 08:00 |
| franjas | hora_fin | TIME | NOT NULL, CHECK > hora_inicio | Fin, p. ej. 09:30 |
| franjas | activa | BOOLEAN | NOT NULL, DEFAULT true | Si se ofrece |
| franjas | — | — | UNIQUE (sede_id, categoria_id, hora_inicio) | Evita duplicar una franja |
| horarios | id | BIGINT | PK, identidad; UNIQUE (id, franja_id) | Identificador. El UNIQUE compuesto permite la FK compuesta desde inscripciones |
| horarios | franja_id | BIGINT | FK → franjas, NOT NULL | Franja a la que pertenece |
| horarios | grupo_dias_id | BIGINT | FK → grupos_dias, NOT NULL, UNIQUE (franja_id, grupo_dias_id) | Días del horario |
| horarios | entrenador_id | BIGINT | FK → usuarios, NULL | Entrenador a cargo |
| horarios | activo | BOOLEAN | NOT NULL, DEFAULT true | Si recibe alumnos |
| horarios_canchas | horario_id | BIGINT | PK (con cancha_id), FK → horarios | Horario |
| horarios_canchas | cancha_id | BIGINT | PK, FK → canchas | Cancha usada. La cancha debe ser de la sede de la franja (lo valida el service) |
| tarifas | id | BIGINT | PK, identidad | Identificador |
| tarifas | concepto | VARCHAR(10) | NOT NULL, CHECK IN ('matricula','mensual','semestral','anual') | Qué se cobra |
| tarifas | monto_centimos | INTEGER | NOT NULL, CHECK > 0 | Matrícula: 3000 (S/ 30). Mensual: 17000 (S/ 170) |
| tarifas | vigente_desde | DATE | NOT NULL | Inicio de vigencia |
| tarifas | vigente_hasta | DATE | NULL, CHECK ≥ vigente_desde | Fin de vigencia; NULL = vigente |

### 3.2 Inscripción y matrícula

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| alumnos | id | BIGINT | PK, identidad | Identificador |
| alumnos | apoderado_id | BIGINT | FK → usuarios, NOT NULL | Apoderado que lo registró |
| alumnos | nombres | VARCHAR(100) | NOT NULL | Nombres |
| alumnos | apellidos | VARCHAR(100) | NOT NULL | Apellidos |
| alumnos | dni | CHAR(8) | UNIQUE, NOT NULL, CHECK `~ '^[0-9]{8}$'` | DNI (E-01.17) |
| alumnos | fecha_nacimiento | DATE | NOT NULL | Para calcular la categoría (E-01.17) |
| alumnos | sexo | CHAR(1) | NOT NULL, CHECK IN ('F','M') | Necesario para la categoría "señoritas" |
| alumnos | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Fecha de registro |
| inscripciones | id | BIGINT | PK, identidad | Identificador |
| inscripciones | alumno_id | BIGINT | FK → alumnos, NOT NULL | Alumno |
| inscripciones | periodo_id | BIGINT | FK → periodos, NOT NULL | Periodo (año) de la matrícula |
| inscripciones | franja_id | BIGINT | FK → franjas, NOT NULL | Franja elegida (sede + bloque + categoría) |
| inscripciones | horario_id | BIGINT | NULL; FK (horario_id, franja_id) → horarios (id, franja_id) | Horario asignado tras el examen. La FK compuesta garantiza que pertenezca a la misma franja |
| inscripciones | nivel_id | BIGINT | FK → niveles, NULL | Nivel **vigente** (tras el examen o un cambio aprobado) |
| inscripciones | plan | VARCHAR(10) | NOT NULL, CHECK IN ('mensual','semestral','anual') | Plan elegido |
| inscripciones | monto_matricula_centimos | INTEGER | NOT NULL, CHECK ≥ 0 | Precio de matrícula **al momento** de inscribirse |
| inscripciones | monto_plan_centimos | INTEGER | NOT NULL, CHECK ≥ 0 | Precio del plan al momento de inscribirse |
| inscripciones | estado | VARCHAR(20) | NOT NULL, CHECK IN ('pendiente_pago','pendiente_examen','matriculada','vencida','en_revision','anulada') | Estado (diseño, 6.4) |
| inscripciones | reserva_expira_en | TIMESTAMPTZ | NOT NULL | Fin de la reserva de cupo mientras está pendiente de pago |
| inscripciones | consentimiento_version | VARCHAR(10) | NOT NULL | Versión del texto de consentimiento aceptado (Ley 29733) |
| inscripciones | consentimiento_aceptado_en | TIMESTAMPTZ | NOT NULL | Cuándo lo aceptó el apoderado |
| inscripciones | codigo_carnet | VARCHAR(32) | UNIQUE, NULL | Código aleatorio del QR; se genera al pagar |
| inscripciones | motivo_anulacion | VARCHAR(300) | NULL | Obligatorio si está anulada |
| inscripciones | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |
| inscripciones | actualizado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Última modificación |
| inscripciones | — | — | CHECK (estado <> 'matriculada' OR (horario_id IS NOT NULL AND nivel_id IS NOT NULL)) | Una matrícula completa siempre tiene nivel y horario |
| inscripciones | — | — | CHECK (estado <> 'anulada' OR motivo_anulacion IS NOT NULL) | Toda anulación tiene motivo (RF-17) |
| examenes_rendimiento | id | BIGINT | PK, identidad | Identificador |
| examenes_rendimiento | inscripcion_id | BIGINT | FK → inscripciones, UNIQUE, NOT NULL | Un examen por inscripción |
| examenes_rendimiento | nivel_id | BIGINT | FK → niveles, NOT NULL | Resultado del examen |
| examenes_rendimiento | entrenador_id | BIGINT | FK → usuarios, NOT NULL | Quién lo evaluó |
| examenes_rendimiento | observacion | VARCHAR(300) | NULL | Comentario del entrenador |
| examenes_rendimiento | rendido_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Fecha del examen |
| pagos_inscripcion | id | BIGINT | PK, identidad | Identificador |
| pagos_inscripcion | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Inscripción que se paga |
| pagos_inscripcion | medio | VARCHAR(20) | NOT NULL, CHECK IN ('yape_pasarela','tarjeta_pasarela','yape_directo') | Medio de pago (E-01.27) |
| pagos_inscripcion | monto_centimos | INTEGER | NOT NULL, CHECK > 0 | Monto cobrado |
| pagos_inscripcion | estado | VARCHAR(12) | NOT NULL, CHECK IN ('pendiente','aprobado','rechazado','reembolsado') | Estado del pago |
| pagos_inscripcion | mp_payment_id | VARCHAR(30) | UNIQUE, NULL | Id del pago en Mercado Pago |
| pagos_inscripcion | idempotency_key | UUID | UNIQUE, NOT NULL | Clave enviada a Mercado Pago para no cobrar dos veces |
| pagos_inscripcion | numero_operacion | VARCHAR(30) | NULL | Número de operación del Yape directo |
| pagos_inscripcion | registrado_por | BIGINT | FK → usuarios, NULL | Admin que registró el Yape directo |
| pagos_inscripcion | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |
| pagos_inscripcion | actualizado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Última modificación |
| pagos_inscripcion | — | — | CHECK (medio <> 'yape_directo' OR (numero_operacion IS NOT NULL AND registrado_por IS NOT NULL)) | Un Yape directo siempre tiene operación y responsable (RF-11) |
| cambios_nivel | id | BIGINT | PK, identidad | Identificador |
| cambios_nivel | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Alumno (vía su inscripción) |
| cambios_nivel | nivel_sugerido_id | BIGINT | FK → niveles, NOT NULL | Nivel propuesto |
| cambios_nivel | sugerido_por | BIGINT | FK → usuarios, NOT NULL | Entrenador que sugiere |
| cambios_nivel | motivo | VARCHAR(300) | NOT NULL | Justificación |
| cambios_nivel | estado | VARCHAR(10) | NOT NULL, DEFAULT 'pendiente', CHECK IN ('pendiente','aprobado','rechazado') | Estado de la sugerencia |
| cambios_nivel | resuelto_por | BIGINT | FK → usuarios, NULL | Admin que resolvió |
| cambios_nivel | resuelto_en | TIMESTAMPTZ | NULL | Cuándo se resolvió |
| cambios_nivel | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Creación |

### 3.3 Soporte

| Tabla | Campo | Tipo | Restricción | Descripción |
|---|---|---|---|---|
| webhook_eventos | id | BIGINT | PK, identidad | Identificador |
| webhook_eventos | proveedor | VARCHAR(20) | NOT NULL, DEFAULT 'mercadopago' | Origen |
| webhook_eventos | evento_id | VARCHAR(60) | NOT NULL, UNIQUE (proveedor, evento_id) | Id del evento: garantiza la idempotencia (RNF-04) |
| webhook_eventos | tipo | VARCHAR(40) | NOT NULL | Tipo de notificación, p. ej. "payment" |
| webhook_eventos | payload | JSONB | NOT NULL | Cuerpo recibido, sin datos sensibles |
| webhook_eventos | recibido_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Llegada |
| webhook_eventos | procesado_en | TIMESTAMPTZ | NULL | Cuándo se procesó |
| auditoria_inscripciones | id | BIGINT | PK, identidad | Identificador |
| auditoria_inscripciones | inscripcion_id | BIGINT | FK → inscripciones, NOT NULL | Inscripción afectada |
| auditoria_inscripciones | usuario_id | BIGINT | FK → usuarios, NULL | Quién actuó; NULL = el sistema (webhook, vencimiento) |
| auditoria_inscripciones | accion | VARCHAR(40) | NOT NULL | "crear", "pago_aprobado", "examen", "anular", ... |
| auditoria_inscripciones | estado_anterior | VARCHAR(20) | NULL | Estado antes |
| auditoria_inscripciones | estado_nuevo | VARCHAR(20) | NULL | Estado después |
| auditoria_inscripciones | detalle | JSONB | NULL | Datos adicionales de la acción |
| auditoria_inscripciones | creado_en | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Momento |

> `webhook_eventos` también figura en `docs/PLAN.md` para el módulo `pagos`. Se comparte una sola tabla para todo el sistema ⚠️ coordinar con P-14.

---

## 4. Reglas de integridad y normalización

**Nivel alcanzado: Tercera Forma Normal (3FN).**
- **1FN:** todos los atributos son atómicos. Los días de un grupo van en `grupos_dias_detalle` y no en un arreglo.
- **2FN:** las tablas con clave compuesta (`grupos_dias_detalle`, `horarios_canchas`) no tienen atributos que dependan de una parte de la clave.
- **3FN:** no hay dependencias transitivas.
  - El **cupo** de un horario no se guarda: se calcula como la suma de `canchas.capacidad` de sus canchas.
  - La **categoría** del alumno no se guarda: se deduce de su fecha de nacimiento, del periodo y de la franja.
  - El **monto total** no se guarda: es `monto_matricula_centimos + monto_plan_centimos`.

**Datos que parecen redundantes pero no lo son (justificados):**

| Dato | Por qué se guarda |
|---|---|
| `inscripciones.monto_*_centimos` | Es una **foto del precio** al inscribirse. Si el propietario cambia la tarifa después, lo que pagó el apoderado no debe cambiar |
| `inscripciones.nivel_id` frente a `examenes_rendimiento.nivel_id` | Son hechos distintos: el **resultado del examen** (histórico) y el **nivel vigente** (puede cambiar por RF-19) |

**Reglas de integridad que impone la BD:**

```sql
-- Matrícula única: un alumno no puede tener dos inscripciones activas en el mismo periodo (RF-05)
CREATE UNIQUE INDEX ux_inscripcion_activa
  ON inscripciones (alumno_id, periodo_id)
  WHERE estado IN ('pendiente_pago', 'pendiente_examen', 'matriculada', 'en_revision');

-- El horario asignado debe pertenecer a la franja reservada
ALTER TABLE inscripciones
  ADD CONSTRAINT fk_inscripcion_horario_franja
  FOREIGN KEY (horario_id, franja_id) REFERENCES horarios (id, franja_id);
```

**Reglas que valida el service** (requieren datos de varias tablas):
- La franja corresponde a la categoría del alumno (edad a `fecha_corte_edad` y sexo).
- Las canchas de un horario son de la sede de su franja.
- El horario asignado tiene el grupo de días del nivel del alumno.
- Las tarifas de un mismo concepto no se superponen en sus fechas de vigencia.

**Consulta de ocupación** (base de RF-02 y del bloqueo de la decisión 7.3):

```sql
-- Cupo de la franja = suma de la capacidad de las canchas de todos sus horarios
-- Ocupación = inscripciones que ya ocupan o reservan lugar
SELECT count(*) FROM inscripciones
WHERE franja_id = :franja_id
  AND periodo_id = :periodo_id
  AND (estado IN ('pendiente_examen', 'matriculada', 'en_revision')
       OR (estado = 'pendiente_pago' AND reserva_expira_en > now()));
```

---

## 5. Relacional frente a no relacional

**Tabla 39. Comparación de modelo relacional vs. no relacional (NoSQL)**

| Criterio | Modelo relacional | Modelo no relacional (NoSQL) |
|---|---|---|
| Estructura de los datos | Catálogo, alumnos, inscripciones y pagos: estructura fija y bien conocida | Payload de webhooks y detalle de auditoría: semiestructurados |
| Transacciones complejas | **Alta necesidad**: reservar cupo y confirmar pago deben ser atómicos (RNF-02) | Baja necesidad |
| Volumen | Bajo (sección 9) | Bajo: miles de eventos al año |
| Ejemplo en el proyecto | Todo el módulo | Candidatos: `webhook_eventos`, `auditoria_inscripciones` |

**Decisión: todo en PostgreSQL, sin base NoSQL aparte.** Los dos candidatos tienen volumen bajo y se resuelven con columnas `JSONB` dentro de PostgreSQL, que combinan esquema flexible e indexación. Agregar un motor documental (p. ej. MongoDB) sumaría otro servicio que operar, respaldar y pagar, frente a un presupuesto de S/ 700, sin ningún beneficio real a esta escala. Es la elección por las características de los datos que pide el libro, no por preferencia.

---

## 6. Estrategia de indexación

PostgreSQL crea índices automáticos para PK y UNIQUE. Los adicionales se derivan de las consultas frecuentes:

| Índice | Consulta que lo justifica |
|---|---|
| `inscripciones (franja_id, periodo_id, estado)` | Ocupación de la franja en cada inscripción y en la oferta pública (RF-02); es la consulta más frecuente |
| `inscripciones (horario_id, estado)` | Ocupación del horario al asignar tras el examen (RF-21) y listas del entrenador (RF-18) |
| `ux_inscripcion_activa` (parcial, sección 4) | Matrícula única (RF-05) |
| `inscripciones (estado, reserva_expira_en)` | Limpieza diaria de reservas vencidas |
| `alumnos (apoderado_id)` | "Mis inscripciones" del apoderado (RF-12) |
| `pagos_inscripcion (inscripcion_id)` | Pagos de una inscripción |
| `horarios (entrenador_id)` | Horarios de un entrenador (RF-18, RF-21) |
| `franjas (sede_id, activa)` | Armar la oferta por sede (RF-01) |
| `auditoria_inscripciones (inscripcion_id, creado_en)` | Historial de una inscripción |
| `tarifas (concepto, vigente_desde)` | Tarifa vigente al inscribir |

Los UNIQUE ya indexados son: `alumnos.dni` (búsqueda por DNI), `inscripciones.codigo_carnet` (verificación del QR), `pagos_inscripcion.mp_payment_id` (webhook), `pagos_inscripcion.idempotency_key` y `webhook_eventos (proveedor, evento_id)`.

---

## 7. Política de respaldo y restauración

| Elemento | Decisión |
|---|---|
| Qué | Base de datos completa con `pg_dump` (formato custom, comprimido) |
| Frecuencia | Diario a las 03:00 (hora de Lima), más un respaldo **antes de cada migración** de Alembic |
| Cifrado | Se cifra en el servidor antes de enviarse |
| Dónde | Almacenamiento de objetos externo al VPS (capa gratuita, sección 1-bis del documento del sistema) |
| Retención | 7 respaldos diarios y 4 semanales |
| Objetivos | Pérdida máxima de datos (RPO): 24 h. Tiempo de recuperación (RTO): 2 h |
| Restauración | 1) Descargar y descifrar el último respaldo. 2) `pg_restore` en una base limpia. 3) Verificar conteos de alumnos, inscripciones y pagos. 4) Conciliar con Mercado Pago los pagos posteriores al respaldo usando `mp_payment_id` |
| Prueba | Restauración completa en un entorno de prueba **antes de la puesta en marcha** y luego una vez al mes |

Por qué el paso 4: los pagos aprobados después del último respaldo existen en Mercado Pago aunque se pierdan en la BD, así que se recuperan consultando su API.

---

## 8. Migración y carga inicial de datos

La academia no tiene un sistema previo: hoy todo se maneja por llamadas, vouchers y carnets físicos. Por eso no hay migración de un sistema, sino:

**8.1 Carga inicial del catálogo (obligatoria).** Se hace con una migración de datos de Alembic tomada de la entrevista E-01. El propietario la revisa y la ajusta después desde el panel.

| Entidad | Datos iniciales | Fuente |
|---|---|---|
| sedes | Don Bosco, Cayma | E-01.3 |
| canchas | Don Bosco: 4 canchas. Cayma: 2. Capacidad 15 cada una | E-01.7 a E-01.9 |
| categorias | Señoritas 13–17 (F) · Niños 5–9 · 10–12 años | E-01.4 a E-01.6 |
| grupos_dias | LMV (1, 3, 5) · MJS (2, 4, 6) | E-01.2 |
| niveles | Básico (MJS) · Intermedio (MJS) · Avanzado (LMV) | E-01.1, E-01.2 |
| franjas (mañana, por sede) | 08:00–09:30 señoritas · 09:30–11:00 niños 5–9 · 11:00–11:30 de 10–12 años | E-01.4 a E-01.6 |
| horarios (mañana) | Cada franja × {LMV, MJS} = 12 horarios. Usan las canchas 1 y 2 de su sede | E-01.8 |
| franjas y horarios (tarde) | Don Bosco desde 13:30 con las 4 canchas. Bloques y categorías por confirmar | E-01.7, ⚠️ P-06 |
| tarifas | Matrícula 3000 · Mensual 17000 · Semestral y anual por confirmar | E-01.13, E-01.29, ⚠️ P-05 |
| periodos | Periodo siguiente con sus fechas | ⚠️ las define el propietario |

**Verificación:** con esta carga, la capacidad del turno mañana es 3 franjas × 2 sedes × 2 horarios × 2 canchas × 15 = **360**, que coincide con la línea base del Perfil (1.2).

**8.2 Alumnos actuales (opcional).** Si el propietario tiene una lista de alumnos (cuaderno o Excel), se transcribe a una plantilla CSV con nombres, apellidos, DNI, fecha de nacimiento, sexo y datos del apoderado. Se limpia (DNI de 8 dígitos, sin duplicados) y se carga con un script. **Validación:** se revisa manualmente una muestra del 10 % de los registros contra la fuente. Si no hay lista, los alumnos actuales se registran al renovar su matrícula anual.

**Tabla 40. Ficha de indexación, respaldo y migración de datos**

| Elemento | Decisión |
|---|---|
| Índices | Ocupación por franja y por horario, matrícula activa única, búsqueda por apoderado, entrenador y sede (sección 6) |
| Respaldo | Diario cifrado y antes de cada migración, fuera del VPS, 7 diarios + 4 semanales; restauración probada antes de salir a producción |
| Migración | Catálogo inicial desde la entrevista (obligatoria); alumnos actuales desde una plantilla CSV (opcional), validando el 10 % |

---

## 9. Volumetría y crecimiento

| Tabla | Filas por año (estimado) | Base |
|---|---|---|
| alumnos | ~ 360 a 600 | Capacidad de la mañana más parte de la tarde |
| inscripciones | ~ 400 a 700 | 1 por alumno y periodo, más las vencidas |
| pagos_inscripcion | ~ 500 a 900 | 1 a 2 intentos por inscripción |
| webhook_eventos | ~ 1,500 a 3,000 | 2 a 3 notificaciones por pago |
| auditoria_inscripciones | ~ 2,500 a 4,000 | 4 a 6 acciones por inscripción |
| Catálogo | < 100 en total | Casi fijo |

Son **menos de 10,000 filas al año**, unos pocos MB. No hace falta particionar ni archivar. El VPS de 2–4 GB de RAM sobra durante años.

---

## 10. Cambios respecto al modelo preliminar de `PLAN.md`

| `PLAN.md` | Este diseño | Motivo |
|---|---|---|
| `alumnos.categoria_id` | Se elimina | La categoría se deduce de la edad (3FN) |
| `categorias (edad_min, edad_max)` | Se agrega `sexo` | Categoría "señoritas" |
| `horarios` (día, hora, sede/cancha, cupo) | Se divide en `franjas` + `horarios` + `horarios_canchas` + `grupos_dias` | La edad define la franja y el nivel los días (E-01.28); el cupo depende de las canchas |
| `inscripciones (alumno, horario, estado, fecha_inicio)` | Se agregan periodo, franja, nivel, plan, montos, reserva y consentimiento | Flujo en dos pasos y Ley 29733 |
| `planes` | `tarifas` con vigencia | Precios que el propietario cambia en el tiempo |
| `pagos` | `pagos_inscripcion` | Pagos de matrícula. Unificar con `pagos` si ese módulo lo provee ⚠️ P-14 |
| — | Nuevas: `periodos`, `sedes`, `canchas`, `niveles`, `examenes_rendimiento`, `cambios_nivel`, `auditoria_inscripciones` | RF-14, RF-19, RF-21, RNF-05 |

---

## 11. Validación del modelo contra los requerimientos ("consulta mental")

| RF | ¿Se resuelve con el modelo? | Cómo |
|---|---|---|
| RF-01 | Sí | sedes + franjas + categorias + niveles/grupos_dias + tarifas vigentes |
| RF-02 | Sí | Consulta de ocupación (sección 4) contra la capacidad de horarios_canchas |
| RF-03 | Sí | categorias filtradas por la edad a `periodos.fecha_corte_edad` y por sexo → franjas |
| RF-04, RF-05 | Sí | alumnos (DNI único) + `ux_inscripcion_activa` |
| RF-06, RF-07 | Sí | inscripciones.franja_id + reserva_expira_en |
| RF-08 | Sí | consentimiento_version + consentimiento_aceptado_en |
| RF-09 | Sí | plan + tarifas → montos fotografiados |
| RF-10 | Sí | pagos_inscripcion (yape_pasarela) + webhook_eventos |
| RF-11 | Sí | pagos_inscripcion (yape_directo, numero_operacion, registrado_por) |
| RF-12 | Sí | inscripciones + franjas + sedes + periodos.fecha_inicio_clases |
| RF-13 | Sí | codigo_carnet + datos del alumno, la franja y el nivel |
| RF-14, RF-15 | Sí | Tablas del catálogo y tarifas |
| RF-16 | Sí | inscripciones con filtros por franja → sede, categoría y estado |
| RF-17 | Sí | estado = anulada + motivo_anulacion + auditoría |
| RF-18 | Sí | horarios.entrenador_id → inscripciones.horario_id |
| RF-19 | Sí | cambios_nivel → actualiza inscripciones.nivel_id y horario_id |
| RF-20 | Sí | Ocupación agrupada por franja, horario y sede |
| RF-21 | Sí | examenes_rendimiento + nivel → grupo_dias → horario de la misma franja |

---

## 12. Checklist de autoevaluación (Tabla 41)

| Criterio | Cumple |
|---|---|
| El modelo E-R refleja las entidades y relaciones de los requerimientos | Sí (secciones 1 y 2) |
| El diccionario de datos está completo: tipo, restricción y descripción de cada campo | Sí (sección 3) |
| La normalización es adecuada y está justificada | Sí: 3FN, con las fotos de precio justificadas (sección 4) |
| Hay estrategia de indexación | Sí (sección 6) |
| Hay política de respaldo y restauración, y plan de migración validado | Sí (secciones 7 y 8) |
| La decisión sobre NoSQL se justifica por los datos | Sí: no se usa; JSONB cubre los casos (sección 5) |
| Cada RF se resuelve con el modelo | Sí (sección 11) |
