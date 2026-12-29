# Fase 2 — Unidad 7. Seguimiento y Control del Proyecto
## Módulo de Inscripción y Matrícula (MVP)

> **Estado:** v0.2. **Corte 1:** cierre del día 1 (14-dic-2026). **Corte 2 parcial:** mañana del día 2 (15-dic-2026).
> **Plazo real:** la Entrega 1 se entrega el **15-dic-2026**. El trabajo empezó el 14-dic, así que el proyecto dura **dos días**.
> **Línea base:** el alcance de la Entrega 1 en Jira (épica VG-4, 10 historias de desarrollo) y su orden de trabajo. El cronograma de 16 semanas del Perfil (Tabla 30) **no aplica** (cambio C-08).

---

## 1. Mecanismo de seguimiento

| Elemento | Cómo se hace | Frecuencia |
|---|---|---|
| Tablero | **Jira**, proyecto VG. Estados Por hacer → En curso → En revisión → Finalizado | Continua: cada integrante mueve sus historias |
| Integración | PR a `develop` con la CI de GitHub Actions en verde (lint, tipos, migraciones y pruebas) | En cada cambio |
| Punto de control | Corte en este documento: avance planificado frente al real, cambios, riesgos y acciones | **Al cierre del día 1 y en la entrega (día 2)** |
| Bitácora técnica | Tabla 46 de la [Unidad 6](06-implementacion.md) | En cada corte |

---

## 2. Avance planificado frente al real

**Cómo se mide.** Avance de la Entrega 1 por **puntos de las historias Finalizadas**. Los puntos son estimados, porque Jira no los tiene:

| Historia | Puntos |
|---|---|
| VG-23 esqueleto | 3 |
| VG-25 acceso | 5 |
| VG-5 modelo de datos | 5 |
| VG-6 landing | 3 |
| VG-7 asistente | 5 |
| VG-8 API de inscripción | 8 |
| VG-9 pagos | 8 |
| VG-11 panel admin | 5 |
| VG-10 PDF | 3 |
| VG-24 despliegue | 5 |
| **Total** | **50** |

**Plan:** repartir los 50 puntos en los dos días: **25 al cierre del día 1 y 50 al del día 2**. Es el orden de VG-4: esqueleto → modelo → acceso y el resto en paralelo → integración → despliegue.

**Tabla 7-1. Control de avance (Tabla 49 del libro)**

| Corte | Planificado | Real | Desviación | Acción correctiva |
|---|---|---|---|---|
| 1 — cierre del día 1 (14-dic) | 25 pts (50 %) | 21 pts (**42 %**) | **−4 pts (−8 pp)** | Ver sección 5: redistribuir las historias de André y fijar la ruta crítica del día 2 |
| 2 parcial — mañana del día 2 (15-dic) | — | 37 pts (**74 %**) completos; 13 pts avanzados sin cerrar | — | Ver el detalle del corte 2 |
| 2 — entrega (15-dic) | 50 pts (100 %) | | | |

**Detalle del corte 1**

| Historia | Responsable | Puntos | Estado al corte 1 |
|---|---|---|---|
| VG-23 Esqueleto | André | 3 | ✅ Finalizado (PR #2) |
| VG-25 Registro e inicio de sesión | André | 5 | ✅ Finalizado (PR #3) |
| VG-6 Landing y oferta | André | 3 | ✅ Finalizado (PR #4), **con datos simulados** |
| VG-7 Asistente de inscripción | André | 5 | ✅ Finalizado (PR #4), **con datos simulados** |
| VG-5 Modelo de datos y catálogo | Daniel | 5 | ✅ Finalizado (PR #5) |
| VG-8 API de oferta e inscripción | André | 8 | ⬜ Por hacer. **Ruta crítica**: sin ella, las pantallas no usan datos reales |
| VG-9 Pago con Checkout Pro | Fidel | 8 | ⬜ Por hacer, sin código |
| VG-11 Panel admin y pago manual | André | 5 | ⬜ Por hacer |
| VG-10 Comprobante PDF | André | 3 | ⬜ Por hacer |
| VG-24 Despliegue con HTTPS | Fidel | 5 | ⬜ Por hacer |

**Lectura.** Al cierre del día 1, la base está en `develop` y probada:
- estructura del proyecto;
- registro e inicio de sesión;
- modelo de datos y catálogo de 360 cupos;
- pantallas públicas;
- documentación de las Fases 1 y 2.

Falta el **58 % en un solo día**, y es lo más pesado: la API con control de cupos, el pago con webhook y el despliegue con HTTPS. Las pantallas de VG-6 y VG-7 cuentan como terminadas, pero solo funcionarán de verdad cuando exista VG-8.

**Documentación del libro al corte 1:**
- Fase 1 (Perfil): redactada; falta la validación del propietario.
- Fase 2: Unidades 1 a 4 y 6 redactadas, 5 no aplica y 7 es este documento.
- Fase 3: pendiente.

**Detalle del corte 2 parcial (15-dic, mañana)**

Son 37 puntos completos (74 %), igual que en Jira. VG-10 se cerró de verdad con el PR #28, que añadió la descarga del comprobante.

| Historia | Responsable | Puntos | Estado real | Qué falta |
|---|---|---|---|---|
| VG-23, VG-25, VG-5, VG-6, VG-7 | André y Daniel | 21 | ✅ Completas | — |
| VG-8 API de inscripción | André | 8 | ✅ Completa (PR #12) | Llevar la prueba de concurrencia de 20 a 100 (RNF-02) |
| VG-11 Panel admin | André | 5 | ✅ Completa (PR #13) | — |
| VG-9 Pago con Checkout Pro | Fidel | 8 | 🟡 En producción y probada de punta a punta con credenciales de **prueba** (15-dic) | Bloquear los pagos de prueba en producción y usar la cuenta de Mercado Pago de la academia |
| VG-10 Comprobante PDF | André y Daniel | 3 | ✅ Completa (PR #11 y #28) | — |
| VG-24 Despliegue | Fidel | 5 | 🟡 Sitio en línea con HTTPS, API y base sin exponer, respaldo diario y webhook registrado en modo de prueba | Registrar el webhook en modo productivo con la cuenta de la academia |

Fuera de los 50 puntos: VG-31 (diseño visual) y VG-30 finalizadas; VG-12 y VG-13 en curso.

---

## 3. Registro de cambios

**Tabla 7-2. Cambios de alcance, tiempo y costo**

| ID | Fecha | Tipo | Cambio | Justificación | Impacto | Registro |
|---|---|---|---|---|---|---|
| C-01 | 14-dic | Alcance | El MVP se divide en entregas. La **Entrega 1** incluye cuenta con correo, oferta, inscripción con reserva de cupo, Checkout Pro, pago manual, comprobante PDF y panel admin mínimo. Quedan fuera Google, Bricks, examen y vista del entrenador, correos, devoluciones y auditoría, cambio de nivel y carnet QR | Acuerdo con el cliente por S/ 1,700 y el plazo de dos días | Se postergan RF-18, RF-19 y RF-21 y la versión QR de RF-13. Los diseños 02 a 04 se conservan completos | Jira VG-4 y VG-14; Unidad 4 §2.1 |
| C-02 | 14-dic | Alcance | Pago con **Checkout Pro** (redirección) en lugar del formulario embebido (Bricks) | Menos trabajo y menos riesgo | La pantalla de pago se simplifica. Bricks pasa a VG-15. `PLAN.md` y `CLAUDE.md` ya lo reflejan | Jira VG-9 y VG-15 |
| C-03 | 14-dic | Alcance | Nuevo medio de pago manual: **transferencia** | Pedido del cliente | `pagos.medio` acepta `transferencia`; el número de operación es único por medio | Jira VG-5, PR #5 |
| C-04 | 14-dic | Alcance | **Comprobante PDF** en lugar del carnet digital con QR | Pedido del cliente | RF-13 se cumple en su versión PDF (VG-10); el QR pasa a VG-19 | Jira VG-10 y VG-19 |
| C-05 | 14-dic | Gestión | VG-8 pasa de Daniel a André | Redistribución del equipo | André concentra 7 de las 10 historias de desarrollo (riesgo N-2) | Jira VG-8 |
| C-06 | 14-dic | Gestión | El backlog se lleva en **Jira** en lugar de GitHub Projects | Herramienta del equipo | Ninguno en alcance | Unidad 6 §1 |
| C-07 | 14-dic | Costo | VPS InterServer de 3 *slices* en Nueva Jersey, desde la cuenta de un integrante: unos US$ 9 al mes, S/ 405 al año | Matriz de decisión con el costo como criterio principal | Caja: 405 + 60 (dominio) + 140 (reserva) = **S/ 605 ≤ S/ 700** | `docs/sistema/` §3.5.1 |
| C-08 | 14-dic | **Tiempo** | El proyecto se entrega el **15-dic**: dos días en lugar de las 16 semanas de la Tabla 30 del Perfil | Plazo real del curso y del cliente | Seguimiento por día y no por semana. Solo se construye la Entrega 1. El Perfil se corrigió: cronograma de dos días (Tabla 30) y evaluación económica con la inversión real del proyecto (S/ 1,700: VAN ≈ S/ 2,575, TIR ≈ 19.4 % mensual) | Perfil §1.12 y §1.14 |
| C-09 | 14-dic | Alcance | Se agrega **VG-31: diseño visual del frontend** (identidad de la academia), asignada a Daniel | El sitio es lo que ven las familias; Daniel quedó libre al cerrar VG-5 | Solo toca `frontend/`, sin cambios en la API. Logo y colores provisionales hasta que el cliente los entregue (VG-12). Debe figurar en el documento de alcance (VG-13) | Jira VG-31 |
| C-10 | 15-dic | Alcance | Tarifas nuevas: matrícula **S/ 35** y mensualidad **S/ 175** | Confirmadas por el cliente (E-02.5) | Primer pago de S/ 210. Las inscripciones anteriores conservan su precio | PR #21 |
| C-11 | 15-dic | Alcance | Franja de la tarde: niños de 6 a 11 años, 13:30–15:00 en Don Bosco | Respuesta del cliente (E-02.3) | 120 cupos más (480 en total). Un niño de esa edad puede elegir mañana o tarde | PR #24, VG-12 |
| C-12 | 15-dic | Alcance | El pago en línea excluye el **efectivo** en agentes y cajeros | Puede tardar más que los 30 minutos de la reserva | La familia paga con Yape o tarjeta | PR #25, VG-9 |
| C-13 | 15-dic | Costo ⚠️ | El VPS en uso muestra 1 CPU y unos 4 GB, no los 3 vCPU y 6 GB de C-07 | Sin explicación todavía | Alcanza para la carga actual. Verificar el plan contratado y su costo | VG-24 |
| C-14 | 15-dic | Gestión | Despliegue automático al mezclar en `main` | Los despliegues a mano dependían de una sola persona | Todo lo que llegue a `main` va a producción: hay que proteger la rama | VG-24 |
| C-15 | 15-dic | Alcance | El apoderado **elige el nivel** al matricular y los cupos se cuentan por grupo de días. Antes lo definía solo el examen (RF-06) | Pedido del cliente (E-03.6) | La inscripción nace con horario. El examen puede corregirlo | PR #38 |
| C-16 | 15-dic | Alcance | Horarios oficiales de los afiches, editables desde el panel | Afiches de la academia (E-03) | 720 cupos en la oferta. Varones 18+ se activó después (PR #41) | PR #38, VG-12 |
| **C-17** | 15-dic | **Alcance y costo** | El cobro es **solo por Yape directo, con código QR**, y la captura **se sube a la plataforma** en lugar de enviarse por WhatsApp; el admin la ve en el panel antes de registrar el pago. Mercado Pago queda apagado, sin borrar su código | Decisión del cliente por la comisión por venta | Sin comisión, pero la matrícula ya **no se confirma sola**: la academia revisa cada captura y registra el pago (RF-11). Tabla nueva `capturas_pago`, sin estados nuevos. RNF-04 en pausa y RNF-10 nuevo. Detalle en [`cambios/C-17-pago-solo-yape.md`](cambios/C-17-pago-solo-yape.md) | PR #48 (tarjeta de Yape y QR), PR #49 (captura); Jira VG-32 a VG-37 |
| C-18 | 17-dic | Alcance | Antes de pagar se pregunta si el alumno ya tiene **uniforme**. Si no, se suman **S/ 90** al primer pago (S/ 210 → S/ 300) y el comprobante lo detalla | Pedido del cliente | Cambia P-18. Tarifa nueva `uniforme`, editable en el panel, y columna `inscripciones.monto_uniforme_centimos`. El panel y los reportes Excel/PDF indican quién lo compró. Las tallas no se piden todavía | Rama `feature/uniforme-matricula` |
| C-19 | 17-dic | Alcance | El primer pago se hace **el mismo día** de la reserva, hasta las 11:59 p. m. (antes, 48 horas). Al subir la captura a tiempo, el cupo se guarda durante el plazo de revisión (`periodos.minutos_reserva`, 48 horas). Aviso destacado antes de reservar, al pagar y en Mis inscripciones: "Si no pagas, no se reserva tu cupo" | Pedido del cliente | Las reservas sin pagar liberan el cupo esa noche. Las hechas antes conservan su plazo. Responde en parte N-9 y R-17a: pagar a tiempo ya no depende de cuándo lo registre la academia, dentro de esas 48 horas | Rama `feature/plazo-pago-mismo-dia` |
| C-20 | 17-dic | Alcance | Quien compra el uniforme elige la **talla**: 12, 14, 16, S, M, L o XL, con la recomendación de pedir una más grande que la habitual | Pedido de la academia | Completa C-18. Columna `inscripciones.talla_uniforme`; la talla sale en el resumen, el comprobante, el panel y los reportes Excel/PDF | Rama `feature/talla-uniforme` |

---

## 4. Estado de los riesgos

**Tabla 7-3. Riesgos de la Fase 1 (Tabla 31) al corte 1**

| Riesgo | Estado | Evidencia | Acción |
|---|---|---|---|
| El propietario no tiene tiempo para validar | **Materializándose** | Perfil y pantallas sin validar. P-05 (paquetes), P-06 (tarde) y P-10 (primer pago) sin respuesta | VG-12 (Vladimir): un solo mensaje con todas las preguntas **hoy**, con respuesta antes de la entrega |
| El acceso consume tiempo del MVP | **Mitigado** | VG-25 terminada el día 1; Google pasó a VG-29 | — |
| La cuenta de Mercado Pago de la academia no llega a tiempo | **Abierto, crítico** | No se ha pedido formalmente. Con la entrega mañana, es muy probable que no esté | Entregar VG-9 funcionando con **credenciales de prueba** y dejar documentado el paso a producción |
| Sobrecupo por inscripciones simultáneas | **Mitigación en curso** | La base ya impone matrícula única, FK horario-franja y READ COMMITTED (PR #5) | VG-8 incluye la prueba de concurrencia del RNF-02 |
| Cambios de horarios, precios o categorías | **Materializado (parcial)** | Franjas de la mañana provisionales; tarde y paquetes pendientes | Catálogo configurable; los cambios se hacen con migraciones nuevas |
| Baja adopción digital | Sin cambios | Se mide en la Fase 3 (RNF-06) | — |
| Conflictos de integración entre ramas | **Mitigado** | 7 PR mergeados el día 1, sin conflictos y con la CI en verde | Mantener PR pequeños el día 2 |
| Exposición de datos de menores | **Mitigación parcial** | Roles, consentimiento y DNI solo del alumno; la auditoría completa pasó a VG-28 | HTTPS en VG-24; revisar los permisos de cada endpoint en VG-8 y VG-11 |

**Tabla 7-4. Riesgos nuevos**

| ID | Riesgo | Probabilidad | Impacto | Acción |
|---|---|---|---|---|
| N-1 | Un pago llega cuando la reserva ya venció y no queda cupo, pero **el cliente no acepta devoluciones** | Media | Alto | Definir la regla con el cliente (VG-12); mientras tanto, el pago queda marcado para revisión del admin |
| N-2 | **Cuello de botella:** André tiene 3 de las 5 historias pendientes (VG-8, VG-10 y VG-11), incluida la ruta crítica, para un solo día | **Alta** | **Alto** | Orden estricto VG-8 → VG-10 y VG-11; apoyo de Daniel en revisión y pruebas (sección 5) |
| N-3 | VG-24 (despliegue) queda para el final y depende del dominio, el VPS y las variables de producción | Alta | Alto | Empezar el despliegue en paralelo desde temprano, con lo que ya hay en `develop` |
| N-4 | El VPS está a nombre de un integrante | Media | Medio | Gestor de contraseñas; transferir la cuenta a la academia al entregar |

**Tabla 7-4b. Cambios en los riesgos al corte 2 parcial**

| Riesgo | Estado | Evidencia | Acción |
|---|---|---|---|
| La cuenta de Mercado Pago no llega a tiempo | **Abierto; ya no bloquea la apertura** | El cliente respondió "Está por verse" (E-02.1). Las pruebas usan la cuenta de un integrante | Abrir con Yape y transferencia. No cargar credenciales productivas de un integrante: el dinero iría a su cuenta |
| El propietario no tiene tiempo para validar | **Mitigado en parte** | Respondió los datos pendientes (E-02) | Cerrar P-25, P-26 y P-27 |
| Sobrecupo por inscripciones simultáneas | **Mitigado** | Prueba de 20 inscripciones por el último cupo, con una sola aceptada | Subirla a 100 |
| N-1 Pago que llega sin cupo | **Mitigado en el sistema** | No matricula ni ocupa cupo: queda como "Pago por revisar" en el panel | Definir con el cliente qué se hace con el dinero (P-27) |
| N-2 Cuello de botella de André | **Cerrado** | VG-8 y VG-11 terminadas el 14-dic; VG-10, con ayuda de Daniel | — |
| N-3 Despliegue al final | **Mitigado** | Sitio en línea desde la mañana del 15-dic | Pasar VG-9 a producción |
| **N-5 (nuevo)** Sitio abierto sin forma de pagar | **Mitigado** | Desde el 15-dic, producción muestra los datos de Yape y transferencia | Confirmar el titular con un pago de S/ 1 antes de difundir el enlace |
| **N-6 (nuevo)** Fecha de inicio equivocada | **Abierto, alto** | La web anuncia el 1-mar-2027; el cliente habla de enero (E-02.4). El PR #29 permite corregirla desde el panel | Confirmar el día (P-25) y cambiarlo antes de matricular |
| **N-9 (nuevo)** Una familia paga a tiempo por Yape y pierde el cupo porque la academia lo registra tarde | **Mitigado en parte** | Reproducido en la revisión del PR #29 con reservas de 30 minutos | Reservas de 48 horas (PR #54). Registrar los pagos cada día. El botón de WhatsApp para enviar el voucher está en producción desde las 11:32 |
| **N-10 (nuevo)** Matrícula gratis con una tarjeta de prueba | **Abierto, alto** | Con credenciales de prueba en producción, una tarjeta pública de prueba matricula de verdad. Comprobado el 15-dic | Cerrar las inscripciones mientras duren las pruebas, rechazar pagos de prueba en producción y vaciar `MP_ACCESS_TOKEN` al terminar |
| **N-8 (nuevo)** Contracargos: la familia desconoce el pago y conserva la matrícula | **Mitigado en parte** | Se muestra en el panel como "Pago por revisar" | La academia decide en cada caso; gestión completa en VG-28 |
| **N-7 (nuevo)** Pérdida de datos | **Mitigado en parte** | Respaldo diario en el propio VPS desde el 15-dic | Copiarlo fuera del servidor, cifrarlo y probar una restauración |

**Tabla 7-4c. Riesgos del cambio C-17** (detalle en [`cambios/C-17-pago-solo-yape.md`](cambios/C-17-pago-solo-yape.md) §8)

| ID | Riesgo | Probabilidad | Impacto | Respuesta |
|---|---|---|---|---|
| R-17a | La familia sube la captura, pero el pago se registra después de que venció la reserva y ya no hay cupo (era N-9) | Media | Alto | Reservas de 48 horas, filtro "Con captura sin registrar" y plazo de revisión acordado con el cliente (P-30) |
| R-17b | Captura editada o reutilizada | Media | Alto | Cotejo con la app de Yape, número de operación único y aviso de imagen repetida |
| R-17c | Fuga de capturas (datos personales) | Baja | Alto | RNF-10: solo el dueño y los admins, sin caché ni enlaces públicos |
| Riesgos cerrados por C-17 | Cuenta de Mercado Pago que no llega, N-8 (contracargos) y N-10 (tarjetas de prueba) | — | — | Dejan de aplicar al desactivar Mercado Pago (VG-33) |

---

## 5. Acciones correctivas para el día 2

La desviación es de **−8 pp** y queda un solo día. Acciones:

1. **Cuidar la ruta crítica de André (N-2).** Por decisión del equipo, André mantiene VG-8, VG-10 y VG-11. Empieza por **VG-8**, que desbloquea al resto; luego siguen VG-10 y VG-11. Daniel, que cerró VG-5, queda disponible para revisar los PR y apoyar la integración y las pruebas.
2. **Desplegar en paralelo (N-3).** Fidel prepara el VPS, el dominio, HTTPS y Docker Compose con lo que ya está en `develop`, sin esperar a VG-9.
3. **Pagos con credenciales de prueba.** VG-9 se entrega probado en el entorno de prueba de Mercado Pago. El paso a la cuenta real de la academia queda como tarea posterior documentada.
4. **Cliente (VG-12), hoy:** un solo mensaje con P-05, P-06, P-10, N-1 y el pedido de la cuenta de Mercado Pago.

**Tabla 7-5. Ruta del día 2 (15-dic)**

| Orden | Historia | Responsable propuesto | Depende de |
|---|---|---|---|
| 1 | VG-8 API de oferta e inscripción | André | VG-5 ✅ |
| 1 | VG-24 VPS, dominio y HTTPS | Fidel | — |
| 2 | VG-10 Comprobante PDF | André | VG-8 |
| 2 | VG-9 Checkout Pro y webhook (credenciales de prueba) | Fidel | VG-8 |
| 2 | VG-11 Panel admin y pago manual | André | VG-8 |
| 3 | Integración en `develop`, despliegue final y prueba de punta a punta | Equipo | Todo lo anterior |

**Lo que falta para la entrega, en orden (corte 2 parcial)**

Hecho el 15-dic: VPS actualizado dos veces con respaldo previo, datos de pago cargados, reserva en 24 horas, contacto por WhatsApp y pago en línea probado con credenciales de prueba.

1. Bloquear los pagos de prueba en producción (N-10).
2. Confirmar la fecha de inicio (P-25) y corregirla en el panel.
3. Confirmar el titular con un Yape y una transferencia de S/ 1.
4. Matrícula de prueba completa en producción, con pago manual.
5. Que la academia revise el texto del consentimiento, que sigue siendo provisional.
6. Borrar los datos de prueba y abrir con Yape y transferencia.
7. Activar Mercado Pago con la cuenta de la academia, cuando exista.

---

## 6. Checklist de autoevaluación (Tabla 50)

| Criterio | Cumple |
|---|---|
| Existe un mecanismo de seguimiento con frecuencia definida y aplicada de forma consistente | Sí (sección 1): un corte al cierre de cada día |
| El avance real se compara cuantitativamente contra el avance planificado | Sí (Tabla 7-1): 42 % real frente a 50 % planificado en el corte 1; 74 % en el corte 2 parcial |
| Los cambios de alcance, tiempo o costo están registrados con su justificación | Sí (C-01 a C-17) |
| Ante desviaciones significativas, se documentan acciones correctivas concretas | Sí (sección 5 y Tabla 7-5) |
