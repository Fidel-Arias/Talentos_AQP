# Cambio C-17. Pago solo con Yape y captura revisada por la academia

**Fase 2 — Unidad 7, control de cambios.** Solicitud, análisis de impacto y diseño del cambio. Lo registra la Tabla 7-2 de [`07-seguimiento-control.md`](../07-seguimiento-control.md).

| Campo | Valor |
|---|---|
| ID | C-17 |
| Fecha | 15-dic-2026 |
| Tipo | Alcance y costo |
| Solicitante | Propietario de la academia (cliente) |
| Registra | Daniel Coila (VG-37) |
| Estado | **Aprobado por el cliente.** En implementación |
| Épica | VG-4, Entrega 1 |
| Tareas | VG-32 a VG-37 (sección 11) |
| Reemplaza | VG-9 (Checkout Pro) y VG-15 (Bricks) |

---

## 1. Solicitud

> "El porcentaje de comisión de Mercado Pago es muy extenso. Se pide usar solo Yape, que la plataforma registre los yapeos permitiendo subir la captura de dicho Yape y que desde el panel de administración sea visible por los usuarios admin. Luego de efectuado el pago, recién se proceda la matrícula como normalmente se definió."

**Decisiones del equipo con el solicitante (15-dic):**

| # | Pregunta | Decisión |
|---|---|---|
| D-1 | ¿Qué pasa con el código de Mercado Pago? | **Se borra.** Las tablas y los pagos históricos se conservan (sección 8) |
| D-2 | ¿El apoderado escribe el número de operación? | **No: solo sube la captura.** El admin lee el número en la captura al aprobar |
| D-3 | ¿Qué pasa con el cupo mientras se revisa la captura? | **Se guarda hasta que el admin decida.** Si la rechaza, el apoderado recibe una reserva nueva para subir otra |
| D-4 | ¿Se mantiene la transferencia bancaria? | **No: solo Yape** |

## 2. Justificación

- **Costo:** cada matrícula pagada por la pasarela paga la comisión de Mercado Pago. Con un Yape directo, la academia recibe el monto completo.
- **Hábito:** las familias ya yapean a la academia y le envían la captura por WhatsApp (E-01.18, E-01.27). El sistema formaliza ese hábito y lo registra.
- **Riesgos que desaparecen:**
  - la cuenta de Mercado Pago de la academia, que no llegaba (riesgo crítico del corte 1);
  - las matrículas gratis con tarjetas de prueba (N-10);
  - los contracargos (N-8).

## 3. Análisis de impacto

| Dimensión | Impacto |
|---|---|
| **Alcance** | Sale el pago en línea con confirmación automática (RF-10 original), la tarjeta y la transferencia. Entra la subida de la captura y su revisión en el panel |
| **Tiempo** | Unas 2 jornadas del equipo en paralelo (sección 11). La inscripción no se cierra mientras tanto: hoy ya se puede pagar por Yape directo con registro manual |
| **Costo** | Sin costo de desarrollo extra (dentro de los S/ 1,700). Se ahorra la comisión de cada pago. El costo nuevo es el tiempo de la secretaria (≈ 1 minuto por pago). Lo cuantifica VG-36 |
| **Calidad** | La confirmación deja de ser inmediata y depende de una persona. Se compensa guardando el cupo y mostrando siempre el estado (sección 6) |
| **Riesgos** | Nuevos: R-17a a R-17d (sección 10) |
| **Requerimientos** | RF-10 y RF-11 reescritos; RNF-03 ajustado; RNF-04 retirado; RNF-10 nuevo (sección 4) |
| **Diseño** | Nuevo estado `pago_por_revisar`, nueva tabla `capturas_yape`, endpoints nuevos y pantallas P-06, P-07, P-13 y P-14 rediseñadas |
| **Producción** | Cambiar el `.env`, el límite de Caddy en una ruta y desactivar el webhook de Mercado Pago |

## 4. Requerimientos afectados

Se actualizan en [`01-perfil-proyecto.md`](../01-perfil-proyecto.md) §1.10.

| ID | Antes | Después (C-17) | Prioridad |
|---|---|---|---|
| RF-10 | Pagar en línea con Yape (y tarjeta) por la pasarela, con confirmación automática | El sistema debe permitir que el apoderado pague **con Yape al número de la academia** y **suba la captura** del pago. La inscripción queda en "pago por revisar" y su cupo se conserva hasta que el administrador decida | Must |
| RF-11 | El administrador registra un Yape directo con el número de operación del voucher | El sistema debe permitir que el administrador **vea la captura** y la **apruebe**, registrando el número de operación (confirma la matrícula), o la **rechace con un motivo** que ve el apoderado | Must (antes Should) |
| RNF-03 | El sistema no recibe datos de tarjeta: se tokenizan en la pasarela | El sistema **no recibe datos de tarjeta ni códigos de aprobación de Yape**. Solo recibe la imagen de la captura | — |
| RNF-04 | Webhooks con firma e idempotentes | **Retirado:** ya no hay webhooks | — |
| **RNF-10** (nuevo) | — | **Seguridad y privacidad de las capturas:** solo JPEG, PNG o WebP de hasta 5 MB, validados por su contenido; se guardan sin metadatos (EXIF/GPS); solo los ven el apoderado titular y los administradores; una misma imagen no se acepta dos veces | Must |

**Trazabilidad:** RF-10 y RF-11 → E-01.18, E-01.19 y E-01.27 (voucher de Yape) y C-17. RNF-10 → Ley 29733.

## 5. Proceso

### 5.1 Flujo de negocio

```mermaid
flowchart TD
  A[Apoderado reserva el cupo<br/>pasos 1 a 3 del asistente] --> B[Paso 4: ve el monto y el<br/>número de Yape de la academia]
  B --> C[Yapea desde su app]
  C --> D[Sube la captura]
  D --> E{¿Imagen válida<br/>y no repetida?}
  E -- No --> D
  E -- Sí --> F[Inscripción: pago por revisar<br/>cupo guardado]
  F --> G[Admin abre la bandeja<br/>Pagos por revisar]
  G --> H{¿El movimiento existe en la<br/>app de Yape de la academia<br/>y el monto coincide?}
  H -- Sí --> I[Aprueba con el número<br/>de operación]
  I --> J[Pendiente de examen<br/>o matriculada si es renovación<br/>código de carnet y comprobante PDF]
  H -- No --> K[Rechaza con motivo]
  K --> L[Pendiente de pago<br/>reserva nueva]
  L --> D
```

Después de la aprobación, todo sigue igual que antes: examen del primer día, asignación de horario y comprobante.

### 5.2 Secuencia

```mermaid
sequenceDiagram
  actor A as Apoderado
  participant FE as Frontend
  participant R as Router
  participant S as PagoYapeService
  participant DB as PostgreSQL
  actor AD as Admin
  A->>FE: Elige la captura (cámara o galería)
  FE->>FE: Comprime a JPEG, 1600 px como máximo
  FE->>R: POST /inscripciones/{id}/capturas (multipart)
  R->>S: subir_captura(apoderado, id, archivo)
  S->>S: Valida los bytes (JPEG/PNG/WebP, ≤ 5 MB) y re-codifica sin metadatos
  S->>DB: SELECT inscripción FOR UPDATE (y la franja si la reserva venció)
  alt pendiente_pago vigente, o vencida con cupo y sin otra inscripción activa
    S->>DB: INSERT captura (sha256 único). Inscripción → pago_por_revisar
    S-->>FE: 201. "Recibimos tu captura"
  else sha256 repetido
    S-->>FE: 409 CAPTURA_REPETIDA
  else Ya hay una captura por revisar
    S-->>FE: 409 CAPTURA_EN_REVISION
  end
  AD->>FE: Abre la bandeja "Pagos por revisar"
  FE->>R: GET /admin/inscripciones/{id}/capturas/{cid}
  R-->>FE: Imagen (no-store, nosniff)
  alt Aprueba
    AD->>FE: Número de operación, fecha y monto
    FE->>R: POST /admin/capturas/{cid}/aprobacion
    R->>S: aprobar(...) → registrar_pago_manual(medio = yape_directo)
    S->>DB: Pago aprobado. Captura aprobada. Inscripción → pendiente_examen o matriculada. Código de carnet
  else Rechaza
    AD->>FE: Motivo
    FE->>R: POST /admin/capturas/{cid}/rechazo
    S->>DB: Captura rechazada. Inscripción → pendiente_pago, reserva = ahora + minutos_reserva
  end
```

## 6. Diseño de interfaces

Reemplaza P-06 y P-07 de [`04-diseno-interfaces.md`](../04-diseno-interfaces.md) y amplía P-13 y P-14.

### P-06 Pago con Yape (VG-34)

```
┌──────────────────────────────────┐
│ Paga con Yape                    │
│ Cupo reservado hasta el 16-dic,  │
│ 14:05                            │
├──────────────────────────────────┤
│ Total: S/ 210.00                 │
│ Ana Pérez · Don Bosco 08:00      │
│                                  │
│ 1. Yapea S/ 210.00 al            │
│    9XX XXX XXX  [Copiar]         │
│    a nombre de <titular>         │
│ 2. Toma una captura de la        │
│    pantalla de "¡Yapeaste!"      │
│ 3. Súbela aquí                   │
│ ┌──────────────────────────────┐ │
│ │  [ 📷 Elegir captura ]       │ │
│ │  (vista previa)              │ │
│ └──────────────────────────────┘ │
│ [ Enviar captura ]               │
│ ¿Dudas? Escríbenos por WhatsApp  │
└──────────────────────────────────┘
```

### P-07 Pago enviado o rechazado (VG-34)

```
Por revisar                           Rechazado
┌──────────────────────────────┐ ┌──────────────────────────────┐
│ ✔ Recibimos tu captura       │ │ ✖ No pudimos validar tu pago │
│ La academia la revisa en su  │ │ Motivo: no se ve el monto    │
│ horario de atención. Tu cupo │ │ Sube otra captura antes del  │
│ está guardado.               │ │ 17-dic, 10:00                │
│ Te avisaremos aquí.          │ │ [ Subir otra captura ]       │
│ ▸ Ir a mis inscripciones     │ │ ▸ Escribir por WhatsApp      │
└──────────────────────────────┘ └──────────────────────────────┘
```

### P-13 y P-14 Bandeja y detalle del admin (VG-35)

- Contador "Pagos por revisar (n)" en la cabecera del panel y filtro del mismo nombre, de la captura más antigua a la más nueva.
- El detalle muestra la captura en grande (se puede ampliar), el monto esperado, la hora de subida y las capturas rechazadas antes, con su motivo.
- **Aprobar:** número de operación (6 a 20 dígitos), fecha (por defecto, la de subida) y monto (por defecto, el total). Antes de confirmar aparece el aviso "Verifica en la app de Yape de la academia que el movimiento existe".
- **Rechazar:** motivo obligatorio: "No se ve el monto", "El monto no coincide", "No es un Yape a la academia", "Captura ilegible" u "Otro" con texto.

### Mensajes (Tabla 42)

| Código | Mensaje al usuario |
|---|---|
| `CAPTURA_INVALIDA` (422) | "Sube una foto JPG, PNG o WebP de hasta 5 MB." |
| `CAPTURA_REPETIDA` (409) | "Esa captura ya se usó en otra inscripción. Si es un error, escríbenos por WhatsApp." |
| `CAPTURA_EN_REVISION` (409) | "Ya tienes una captura en revisión. Te avisaremos cuando la academia la revise." |
| `CUPO_AGOTADO` (409) | "Tu reserva venció y ya no quedan cupos en ese horario. Escríbenos por WhatsApp." |

## 7. Diseño de datos y API

### 7.1 Estado nuevo de la inscripción

`pago_por_revisar`:
- **Es activo:** cuenta para la matrícula única (`ux_inscripcion_activa`).
- **Ocupa cupo sin vencer:** se agrega a `_ocupa_cupo`.
- **Todavía no tiene código de carnet:** no entra en `ESTADOS_PAGADOS`.

Agregarlo exige una migración nueva que reescriba `ck_inscripciones_estado` y el índice parcial `ux_inscripcion_activa`.

```mermaid
stateDiagram-v2
  [*] --> pendiente_pago: crear (reserva cupo)
  pendiente_pago --> pago_por_revisar: sube la captura
  vencida --> pago_por_revisar: sube la captura, con cupo y sin otra inscripción activa
  pendiente_pago --> vencida: vence la reserva sin captura
  pago_por_revisar --> pendiente_examen: admin aprueba (alumno nuevo)
  pago_por_revisar --> matriculada: admin aprueba (renovación)
  pago_por_revisar --> pendiente_pago: admin rechaza (reserva nueva)
  pago_por_revisar --> anulada: anulación con motivo
  pendiente_examen --> matriculada: examen y horario con cupo
  pendiente_examen --> en_revision: examen sin cupo
  en_revision --> matriculada: el propietario asigna horario
  pendiente_examen --> anulada
  matriculada --> anulada
  en_revision --> anulada
  anulada --> [*]
```

### 7.2 Tabla `capturas_yape`

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| id | BIGINT | PK | |
| inscripcion_id | BIGINT | FK inscripciones, NOT NULL, índice | |
| subida_por | BIGINT | FK usuarios, NOT NULL | Apoderado que la subió |
| contenido | BYTEA | NOT NULL, ≤ 5 MB | Imagen re-codificada, sin metadatos |
| tipo_mime | VARCHAR(20) | CHECK IN ('image/jpeg', 'image/png', 'image/webp') | |
| tamano_bytes | INTEGER | CHECK 0 < tamano_bytes ≤ 5242880 | |
| sha256 | CHAR(64) | UNIQUE | Huella de la imagen **original**: impide reutilizarla |
| estado | VARCHAR(12) | CHECK IN ('por_revisar', 'aprobada', 'rechazada') | |
| motivo_rechazo | VARCHAR(200) | Obligatorio si `rechazada` | Lo ve el apoderado |
| pago_id | BIGINT | FK pagos. Obligatorio si `aprobada` | El pago `yape_directo` que generó |
| revisada_por | BIGINT | FK usuarios. Obligatorio si no está `por_revisar` | |
| revisada_en | TIMESTAMPTZ | Obligatorio si no está `por_revisar` | |
| subida_en | TIMESTAMPTZ | DEFAULT now() | |

- Índice único parcial `ux_capturas_por_revisar (inscripcion_id) WHERE estado = 'por_revisar'`: una sola captura pendiente por inscripción.
- **Por qué BYTEA y no archivos en disco:**
  - el respaldo diario (`pg_dump`) ya las incluye;
  - no hace falta otro volumen en Docker ni permisos de archivos;
  - los permisos se controlan en la misma consulta.
- **Volumen:** ≈ 360 matrículas al año × ~300 KB comprimidas ≈ 110 MB al año.
- La API no expone ninguna consulta que traiga `contenido` en listados: la imagen solo sale por su endpoint.

**Pagos:** se reutiliza `pagos` con `medio = 'yape_directo'`. El número de operación que escribe el admin pasa por los mismos controles: patrón de 6 a 20 dígitos y `ux_pagos_operacion`, que impide registrar el mismo voucher dos veces.

### 7.3 API

| Método y ruta | Rol | Cuerpo y respuesta | Errores |
|---|---|---|---|
| `POST /api/v1/inscripciones/{id}/capturas` | Apoderado dueño | `multipart/form-data` con `archivo` → 201 `InscripcionRespuesta` | 404, 409 `CAPTURA_EN_REVISION` / `CAPTURA_REPETIDA` / `ESTADO_NO_PERMITE` / `CUPO_AGOTADO`, 422 `CAPTURA_INVALIDA` |
| `GET /api/v1/inscripciones/{id}/capturas/{cid}` | Apoderado dueño | Imagen | 404 |
| `GET /api/v1/admin/inscripciones/{id}/capturas/{cid}` | Admin | Imagen | 404 |
| `POST /api/v1/admin/capturas/{cid}/aprobacion` | Admin | `{numero_operacion, fecha_operacion, monto_centimos}` → `InscripcionAdmin` | 409 `OPERACION_DUPLICADA` / `ESTADO_NO_PERMITE`, 422 `MONTO_NO_COINCIDE` |
| `POST /api/v1/admin/capturas/{cid}/rechazo` | Admin | `{motivo}` → `InscripcionAdmin` | 409 `ESTADO_NO_PERMITE` |

**Cambios en otras respuestas:**
- `InscripcionRespuesta` y `InscripcionAdmin` agregan `capturas: [{id, estado, motivo_rechazo, subida_en}]`.
- `GET /inscripciones/pago-manual` devuelve solo `titular` y `yape`.
- `GET /inscripciones/sitio` reemplaza `pago_en_linea` y `pago_manual` por `pago_yape: bool`.

**Retirados:** `POST /inscripciones/{id}/pagos`, `POST /inscripciones/{id}/pagos/verificar`, `POST /webhooks/mercadopago` y `POST /admin/inscripciones/{id}/pago-manual`. El último lo reemplaza la aprobación de la captura.

## 8. Retiro de Mercado Pago (VG-33)

| Se borra | Se conserva |
|---|---|
| `pasarela.py`, `webhook_router.py`, la parte de Mercado Pago de `pago_service.py`, el SDK `mercadopago` y sus tests | Tablas `pagos` (columnas `mp_*`) y `webhook_eventos` con sus datos |
| Variables `MP_*` y los datos de transferencia (`PAGO_BANCO`, `PAGO_CUENTA`, `PAGO_CCI`) | Los valores `yape_pasarela`, `tarjeta_pasarela` y `transferencia` de `MedioPago`: los pagos ya registrados los usan |
| Frontend: botón de pago en línea, `BotonVerificarPago`, `ResultadoPagoPage` y su ruta | Comprobante PDF: sigue mostrando el medio de cada pago histórico |

**Por qué no se borran tablas:** son registros contables de pagos reales o de prueba. Borrarlos es irreversible y no aporta nada. Las columnas sin uso no cuestan.

**Orden en producción:**
1. Comprobar que no haya pagos de Mercado Pago `pendiente` ni `por_devolver`.
2. Desactivar el webhook en el panel de Mercado Pago.
3. Desplegar.
4. Quitar las variables del `.env`.

## 9. Seguridad (RNF-10)

| Amenaza | Control |
|---|---|
| Un archivo malicioso disfrazado de imagen (HTML, SVG, políglota) | Se valida por los bytes iniciales (JPEG `FF D8 FF`, PNG `89 50 4E 47`, WebP `RIFF…WEBP`), no por la extensión ni por el `Content-Type`. Se abre y re-codifica con Pillow (ya está en `requirements.lock` como dependencia de ReportLab; fijarlo en `pyproject.toml`) |
| Ubicación GPS u otros metadatos en la foto | La re-codificación descarta el EXIF |
| Imagen gigante o "bomba de descompresión" | 5 MB por archivo; `Image.MAX_IMAGE_PIXELS` en 40 MP; Caddy acepta 6 MB **solo** en `/api/v1/inscripciones/*/capturas` |
| Ver la captura de otra familia (IDOR) | Toda consulta filtra por `apoderado_id`; si no es suya, 404 |
| La imagen se ejecuta en el navegador | Se sirve con `X-Content-Type-Options: nosniff`, `Content-Disposition: inline`, `Cache-Control: no-store` y `Content-Security-Policy: sandbox` |
| Reutilizar una captura | `sha256` único y número de operación único al aprobar |
| Captura editada (monto o fecha falsos) | El admin **siempre** coteja el movimiento en la app de Yape de la academia antes de aprobar; el panel se lo recuerda |
| Abuso de la subida | 10 subidas por hora por usuario |
| Datos personales en los registros | Nunca se loguea el contenido; solo id, tamaño y sha256 |

**Retención (Ley 29733):** las capturas aprobadas se conservan tanto como el pago. Las rechazadas se borran a los 90 días. Plazo a confirmar con el cliente (P-32).

## 10. Riesgos nuevos

| ID | Riesgo | Probabilidad | Impacto | Respuesta |
|---|---|---|---|---|
| R-17a | La academia tarda en revisar y las familias se impacientan o pagan dos veces | Alta en temporada | Medio | El cupo queda guardado, el estado está a la vista y hay un contador en el panel. Se acuerda un plazo de revisión con el cliente (P-30) |
| R-17b | Captura falsificada o editada | Media | Alto | Cotejo obligatorio con la app de Yape, número de operación único y sha256 único |
| R-17c | Las capturas pendientes retienen cupos indefinidamente | Media | Medio | Bandeja ordenada por antigüedad. El admin puede rechazar o anular, y eso libera el cupo |
| R-17d | Fuga de las capturas (datos personales) | Baja | Alto | RNF-10: solo el dueño y los admins, sin caché, sin enlaces públicos |

## 11. Reparto de tareas (Jira)

| Clave | Tarea | Responsable | Depende de |
|---|---|---|---|
| VG-37 | Esta documentación y su reflejo en el Perfil y los diseños | Daniel | — |
| VG-32 | Backend: `capturas_yape`, estado `pago_por_revisar`, endpoints y tests | André | VG-37 |
| VG-33 | Retiro de Mercado Pago (código y producción), Caddy y release | Fidel | VG-32 (release conjunto) |
| VG-34 | Frontend del apoderado: P-06, P-07 y "Mis inscripciones" | Daniel | VG-32 (avanza con mocks) |
| VG-35 | Frontend del panel admin: bandeja, aprobar y rechazar | Fidel | VG-32 (avanza con mocks) |
| VG-36 | Alcance (VG-13), Perfil económico, preguntas P-30 a P-32, guía para secretarias y prueba de aceptación | Vladimir | VG-37 |

**Orden:**
1. VG-37 fija el contrato.
2. VG-32, VG-34 y VG-35 van en paralelo; los frontends usan mocks del contrato de la §7.3.
3. VG-33 retira Mercado Pago y despliega todo junto.
4. VG-36 valida con el cliente.

## 12. Plan de pruebas

| Caso | Tipo | Resultado esperado |
|---|---|---|
| Subir un JPEG válido con la reserva vigente | API | 201; `pago_por_revisar`; el cupo sigue ocupado después de `reserva_expira_en` |
| Subir un PDF renombrado a `.jpg` | API | 422 `CAPTURA_INVALIDA` |
| Subir una imagen de 6 MB | API | 422 (y 413 en Caddy si pasa de 6 MB) |
| Subir la misma imagen en otra inscripción | API | 409 `CAPTURA_REPETIDA` |
| Subir una segunda captura mientras hay una por revisar | API | 409 `CAPTURA_EN_REVISION` |
| Subir con la reserva vencida y con cupo | API | 201 |
| Subir con la reserva vencida y sin cupo | API | 409 `CUPO_AGOTADO` |
| Ver la captura de otro apoderado | API | 404 |
| Aprobar con el monto correcto | API | Pago `aprobado`; `pendiente_examen`; código de carnet; comprobante descargable |
| Aprobar con un número de operación ya usado | API | 409 `OPERACION_DUPLICADA` |
| Rechazar sin motivo | API | 422 |
| Rechazar con motivo | API | `pendiente_pago` con una reserva nueva; el apoderado ve el motivo |
| La foto sale sin EXIF | Unitaria | La imagen guardada no trae GPS |
| Flujo completo desde el celular (360 px) | Aceptación (VG-36) | Una familia real lo completa en ≤ 10 minutos (RNF-06) |
| No queda rastro de Mercado Pago | Regresión | No existen `/pagos` ni `/webhooks/mercadopago` (404); el sitio no muestra ningún botón de pago en línea |

## 13. Aprobación

| Rol | Nombre | Fecha | Estado |
|---|---|---|---|
| Cliente (propietario) | Academia Talentos AQP | 15-dic-2026 | Pedido del cliente |
| Equipo | Daniel, André, Fidel, Vladimir | 15-dic-2026 | Tareas asignadas en Jira |
| Alcance firmado | — | — | Pendiente (VG-36) |
