# Cambio C-17. Pago por Yape con la captura subida a la plataforma

**Fase 2 — Unidad 7, control de cambios.** Solicitud, análisis de impacto y diseño del cambio. Lo registra la Tabla 7-2 de [`07-seguimiento-control.md`](../07-seguimiento-control.md).

| Campo | Valor |
|---|---|
| ID | C-17 |
| Fecha | 15-dic-2026 |
| Tipo | Alcance y costo |
| Solicitante | Propietario de la academia (cliente) |
| Registra | Daniel Coila (VG-37) |
| Estado | **Aprobado.** En implementación |
| Épica | VG-4, Entrega 1 |
| Tareas | VG-32 a VG-37 (sección 9) |

---

## 1. Solicitud

> "Mercado Pago se lleva una comisión muy grande. El flujo debe ser el mismo: el pago con Yape que ya existe se queda. Solo quiero que, en lugar de llevar a WhatsApp para enviar la captura, la captura se suba a la misma plataforma."

## 2. Qué cambia y qué no

| Se queda igual | Cambia |
|---|---|
| Los pasos 1 a 3 del asistente y la reserva del cupo (48 horas desde el PR #54) | El botón **"Enviar voucher por WhatsApp"** se reemplaza por **"Subir captura del pago"** |
| El paso de pago muestra el número de Yape (y la cuenta para transferencia) con el monto y el código de la inscripción | El admin ve la captura **dentro del panel**, junto al formulario que ya usa |
| El admin registra el pago con el número de operación ("Registrar pago manual") y la inscripción pasa a `pendiente_examen` o `matriculada` | La lista de inscripciones marca las que tienen una captura sin registrar y permite filtrarlas |
| Examen, horario, comprobante PDF y anulación | **Mercado Pago se desactiva en producción** quitando sus credenciales. La web ya oculta el botón de pago en línea cuando no hay credenciales |
| El WhatsApp sigue en la web como contacto para dudas | — |

**No hay estados nuevos ni cambios en la reserva.** La reserva y el pago tardío funcionan igual que hoy: si la reserva vence, el admin puede registrar el pago mientras quede cupo.

**El código de Mercado Pago no se borra:** queda apagado. Borrarlo no ahorra comisión y suma trabajo y riesgo justo antes de abrir la matrícula. Si se decide borrarlo, será un cambio aparte.

## 3. Justificación

- **Costo:** sin pasarela no hay comisión: la academia recibe el monto completo de cada Yape.
- **Usabilidad:** hoy la familia sale a WhatsApp, adjunta la captura a mano (el enlace no puede hacerlo) y la secretaria busca a qué inscripción corresponde. Con el cambio, la captura queda pegada a su inscripción sin salir del sitio.
- **Riesgos que desaparecen** al apagar Mercado Pago:
  - la cuenta de la academia, que no llegaba;
  - las matrículas gratis con tarjetas de prueba (N-10);
  - los contracargos (N-8).

## 4. Análisis de impacto

| Dimensión | Impacto |
|---|---|
| **Alcance** | El pago en línea se desactiva. La captura se sube a la plataforma en vez de enviarse por WhatsApp |
| **Tiempo** | Pequeño: una tabla, dos endpoints, un botón de subida y una imagen en el panel. Cabe en una jornada del equipo en paralelo |
| **Costo** | Sin costo extra de desarrollo (dentro de los S/ 1,700). Se ahorra la comisión de cada pago |
| **Calidad** | La confirmación sigue siendo manual, como hoy con Yape. La secretaria la registra más rápido: ve la captura junto al formulario |
| **Datos** | Una tabla nueva, `capturas_pago`. No cambian las tablas existentes |
| **Producción** | Quitar las variables `MP_*` del `.env`, desactivar el webhook en Mercado Pago y permitir subidas de hasta 6 MB en la ruta de capturas (Caddy) |

## 5. Requerimientos afectados

Se actualizan en [`01-perfil-proyecto.md`](../01-perfil-proyecto.md) §1.10.

| ID | Después del C-17 |
|---|---|
| RF-10 | El sistema debe mostrar al apoderado cómo pagar con **Yape** (o transferencia) a la academia y permitirle **subir la captura del pago** a su inscripción. El pago en línea con Mercado Pago queda desactivado por la comisión |
| RF-11 | El administrador **ve la captura subida** y registra el pago con el número de operación para confirmar la matrícula (como hoy) |
| RNF-04 | **En pausa:** aplica solo si se vuelve a activar Mercado Pago |
| **RNF-10** (nuevo) | Las capturas solo se aceptan como JPEG, PNG o WebP de hasta 5 MB, validados por su contenido; se guardan sin metadatos (EXIF/GPS) y solo las ven el apoderado titular y los administradores |

## 6. Diseño

### 6.1 Flujo

```mermaid
flowchart TD
  A[Reserva el cupo<br/>pasos 1 a 3, sin cambios] --> B[Paso de pago: número de Yape,<br/>monto y código, sin cambios]
  B --> C[Yapea desde su app]
  C --> D[NUEVO: sube la captura<br/>en la misma página]
  D --> E[Admin abre la inscripción<br/>y ve la captura]
  E --> F[Registra el pago con el número<br/>de operación, sin cambios]
  F --> G[Pendiente de examen o matriculada<br/>comprobante PDF]
```

### 6.2 Datos: tabla `capturas_pago`

| Columna | Tipo | Restricciones | Descripción |
|---|---|---|---|
| id | BIGINT | PK | |
| inscripcion_id | BIGINT | FK inscripciones, NOT NULL, índice | |
| subida_por | BIGINT | FK usuarios, NOT NULL | Apoderado que la subió |
| contenido | BYTEA | NOT NULL | Imagen re-codificada **en WebP** (1600 px de lado como máximo, calidad 80), sin metadatos |
| tipo_mime | VARCHAR(20) | CHECK IN ('image/jpeg', 'image/png', 'image/webp') | Hoy siempre `image/webp`; el CHECK admite los tres por si se cambia el formato |
| tamano_bytes | INTEGER | CHECK 0 < tamano_bytes ≤ 5242880 | |
| sha256 | CHAR(64) | NOT NULL | Huella de la imagen original. Si ya se usó en otra inscripción, el panel muestra un aviso |
| subida_en | TIMESTAMPTZ | DEFAULT now() | |

- Hasta **3 capturas por inscripción**, por si la primera sale borrosa.
- **Por qué en la base de datos y no en disco:** el respaldo diario ya las incluye, no hace falta otro volumen en Docker y los permisos se controlan en la misma consulta.
- **Por qué WebP:** lo pidió el equipo para que las imágenes pesen poco. Una captura de celular queda en unos 60–150 KB y el número de operación se sigue leyendo bien. Volumen estimado: ≈ 360 matrículas × hasta 3 capturas × 100 KB ≈ **100 MB al año** en el peor caso.
- Los listados nunca leen `contenido`: la imagen solo sale por su endpoint.

### 6.3 API

| Método y ruta | Rol | Qué hace | Errores |
|---|---|---|---|
| `POST /api/v1/inscripciones/{id}/capturas` | Apoderado dueño | Sube la captura: la imagen va como **cuerpo crudo** con `Content-Type: image/jpeg`, `image/png` o `image/webp` (sin `multipart`, que requeriría otra dependencia). Se permite en `pendiente_pago` o `vencida` → 201 con la inscripción | 404; 409 `ESTADO_NO_PERMITE` (ya pagada o anulada) o `LIMITE_CAPTURAS`; 422 `CAPTURA_INVALIDA` |
| `GET /api/v1/inscripciones/{id}/capturas/{cid}` | Apoderado dueño | Devuelve la imagen | 404 |
| `GET /api/v1/admin/inscripciones/{id}/capturas/{cid}` | Admin | Devuelve la imagen | 404 |

**Cambios en otras respuestas:**
- `InscripcionRespuesta` agrega `capturas: [{id, subida_en}]`.
- `InscripcionAdmin` agrega `capturas: [{id, subida_en, repetida}]`. `repetida` es verdadero si la misma imagen ya está en otra inscripción.
- El listado del admin acepta el filtro `con_captura=true`: pendientes de pago o vencidas, con captura y sin pago aprobado.
- **El registro del pago no cambia:** sigue siendo `POST /admin/inscripciones/{id}/pago-manual`.

### 6.4 Pantallas

**P-06, paso de pago (apoderado, VG-34).** El bloque de Yape queda igual: desde el PR #48 es la tarjeta con QR, titular, número, monto y código. El tercer paso pasa de "Envía la captura por WhatsApp" a "Sube aquí la captura del pago", con este bloque debajo. Si la academia solo configura transferencia, el mismo bloque aparece en los datos de pago manual:

```
│ ...número de Yape, monto y código (igual que hoy)...│
│                                                      │
│ ¿Ya pagaste? Sube la captura del Yape                │
│ [ 📷 Elegir captura ]   (vista previa)               │
│ [ Enviar captura ]                                   │
│ ✔ Captura enviada el 15-dic, 18:40. La academia      │
│   confirmará tu pago y verás tu matrícula aquí.      │
│ ¿Dudas? Escríbenos por WhatsApp                      │
```

- La foto se comprime en el navegador (JPEG, lado mayor de 1600 px) antes de enviarla; el servidor la convierte a WebP.
- "Mis inscripciones" muestra "Captura enviada" mientras el pago no está registrado.

**P-13 y P-14, panel (admin, VG-35):**
- La lista muestra la marca "📎 Captura" y tiene el filtro "Con captura sin registrar".
- El detalle muestra la captura (se amplía al hacer clic) encima del formulario "Registrar pago manual" que ya existe. Si la imagen está repetida, aparece el aviso: "Esta captura ya se subió en otra inscripción".

### 6.5 Seguridad (RNF-10)

| Amenaza | Control |
|---|---|
| Un archivo malicioso disfrazado de imagen | Se valida por los bytes iniciales, no por la extensión, y se re-codifica a WebP con Pillow (dependencia directa en `pyproject.toml`) |
| Ubicación GPS u otros metadatos en la foto | La re-codificación descarta el EXIF |
| Imagen gigante | 5 MB por archivo y un tope de píxeles en Pillow. Caddy acepta 6 MB **solo** en la ruta de capturas; el resto de la API sigue en 1 MB |
| Ver la captura de otra familia | Toda consulta filtra por el dueño; si no es suya, 404 |
| La imagen se ejecuta en el navegador | Se sirve con `nosniff`, `Cache-Control: no-store` y `Content-Security-Policy: sandbox` |
| Captura editada o reutilizada | Igual que hoy: la secretaria coteja el movimiento en la app de Yape antes de registrar. El número de operación ya es único, y el panel avisa si la imagen está repetida |
| Datos personales en los registros | Nunca se loguea el contenido de la imagen |

**Retención (Ley 29733):** se propone conservar las capturas tanto como el pago. A confirmar con el cliente (P-32).

## 7. Desactivar Mercado Pago (VG-33)

1. Comprobar en producción que no queden pagos de Mercado Pago `pendiente` ni `por_devolver`.
2. Desactivar el webhook en el panel de Mercado Pago.
3. Vaciar `MP_ACCESS_TOKEN`, `MP_PUBLIC_KEY` y `MP_WEBHOOK_SECRET` en el `.env` del VPS y reiniciar. La web oculta sola el pago en línea.
4. Comprobar en el sitio que solo aparecen Yape y transferencia.

## 8. Riesgos

| ID | Riesgo | Probabilidad | Impacto | Respuesta |
|---|---|---|---|---|
| R-17a | La familia sube la captura, pero la academia registra el pago después de que venció la reserva, y ya no hay cupo (era N-9) | Media | Alto | Las reservas duran 48 horas (PR #54). El filtro "Con captura sin registrar" ayuda a revisar cada día. Plazo de revisión acordado con el cliente (P-30) |
| R-17b | Captura editada o reutilizada | Media | Alto | Cotejo con la app de Yape, número de operación único y aviso de imagen repetida |
| R-17c | Fuga de capturas (datos personales) | Baja | Alto | RNF-10: solo el dueño y los admins, sin caché ni enlaces públicos |

## 9. Reparto de tareas (Jira)

| Clave | Tarea | Responsable | Depende de |
|---|---|---|---|
| VG-37 | Esta documentación | Daniel | — |
| VG-32 | Backend: tabla `capturas_pago`, subida, descarga, filtro del panel y tests | Fidel (reasignada el 15-dic) | VG-37 |
| VG-33 | Desactivar Mercado Pago en producción, Caddy y release | Fidel | VG-32, VG-34 y VG-35 (release) |
| VG-34 | Frontend del apoderado: "Subir captura" en lugar del botón de WhatsApp | Daniel | VG-32 (avanza con mocks) |
| VG-35 | Panel admin: ver la captura, marca y filtro | Fidel | VG-32 (avanza con mocks) |
| VG-36 | Alcance (VG-13), preguntas P-30 a P-32 y guía para secretarias | Vladimir | VG-37 |

**Avance (15-dic):** VG-32, VG-34 y VG-35 implementadas por Daniel en el **PR #49** (`feature/captura-pago`), para revisión de Fidel.

## 10. Plan de pruebas

| Caso | Resultado esperado |
|---|---|
| Subir un JPEG válido en `pendiente_pago` | 201; el admin ve la captura en el detalle |
| Subir un PDF renombrado a `.jpg`, o una imagen de más de 5 MB | 422 `CAPTURA_INVALIDA` |
| Subir un PNG de 2000 × 4000 | Se guarda como WebP de 1600 px de lado como máximo |
| Subir una cuarta captura | 409 `LIMITE_CAPTURAS` |
| Subir con la inscripción ya pagada o anulada | 409 `ESTADO_NO_PERMITE` |
| Ver la captura de otro apoderado | 404 |
| La misma imagen en dos inscripciones | Se acepta, y el panel marca `repetida` |
| La imagen guardada no trae EXIF | Sin GPS ni metadatos |
| Registrar el pago tras ver la captura | Igual que hoy: `pendiente_examen` y comprobante |
| Producción sin `MP_*` | La web no muestra el pago en línea; Yape y transferencia siguen visibles |
| Flujo completo desde el celular (360 px) | Una familia real lo completa sin salir del sitio (RNF-06) |
