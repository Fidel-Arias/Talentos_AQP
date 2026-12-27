# Preguntas de validación — Módulo de Inscripción y Matrícula

Solo se incluye lo que **no** está en la entrevista E-01. Lo demás se toma de ahí. Cada respuesta nueva se registra como fuente E-02, E-03, etc.

## Resueltas con la entrevista y las aclaraciones

| ID | Tema | Respuesta |
|---|---|---|
| P-01 a P-04 | Línea base | 1 matrícula al año por alumno, ≈ 360 al año (capacidad del turno mañana) y 4 intervenciones del propietario por matrícula (E-01.2 a E-01.20) |
| P-07 | Canchas por horario | Cada horario usa 4 canchas de 15 cupos: en la mañana 2 por sede, en la tarde 4 en Don Bosco (E-01.7 a E-01.9) |
| P-08 | Días por nivel | Avanzado L-M-V; básico e intermedio M-J-S (E-01.2) |
| P-09 | Cómo se define el nivel | Examen de rendimiento después de pagar (E-01.28) |
| P-13 | Catálogo de horarios | Lo administra el propietario desde el panel admin del módulo (E-01.26) |
| P-20 | Tope de Yape | Hasta S/ 2,000 diarios. El equipo lo descarta como restricción del diseño |
| P-21 | Renovación anual | El alumno conserva su nivel y no rinde examen (decisión del equipo, 2026-12-14) |
| P-22 | Varios hijos con un solo Yape | No: cada inscripción tiene su propio pago (2026-12-14) |
| P-23 | Categoría de varones de 13 a 17 | No existe: en 13–17 solo hay señoritas (2026-12-14) |
| P-24 | ¿Cancha o grupo dentro del horario? | Basta con asignar el horario (2026-12-14) |
| P-14, P-15 | Límites con `pagos` y `auth` | Por ahora este es el único módulo: incluye el cobro y el acceso de usuarios (2026-12-14) |
| P-10 | Primer pago | Matrícula más la primera mensualidad: S/ 35 + S/ 175 = S/ 210 (E-02.5) |
| P-18 | Venta de uniformes y equipos | El uniforme se puede comprar con la matrícula por S/ 90 (C-18, 2026-12-17). Los demás equipos siguen fuera del MVP |
| P-19 | Edad y categoría | La edad define la franja horaria (E-01.4 a E-01.6). Fecha de corte configurable; por defecto, edad al inicio de clases |

## Abiertas: para el propietario

| ID | Pregunta | Por qué importa | Respuesta |
|---|---|---|---|
| P-05 | ¿Cuánto cuestan los paquetes semestral y anual? | Precios del resumen de pago. Mientras tanto son configurables | Parcial: matrícula S/ 35 y mensualidad S/ 175 (E-02.5); faltan los paquetes |
| P-06 | En la tarde (Don Bosco, desde 13:30), ¿qué categorías y franjas hay? | La entrevista solo indica la hora de inicio | Resuelta el 15-dic con los afiches (E-03.2, E-03.3): tres franjas en la tarde y una en la noche |
| P-25 | ¿Qué día exacto empieza el ciclo? El cliente respondió "Enero, ciclo vacacional" (E-02.4) | El periodo cargado en producción empieza el **1-mar-2027**. Esa fecha se muestra en la web y saldrá en el comprobante | Los afiches dicen 4 de enero (E-03.5). Falta confirmarlo y cambiarlo en el panel |
| P-26 | ¿La cuenta de Mercado Pago será de la academia o del propietario? (E-02.1) | Sin ella no se puede cobrar en línea. Las pruebas usan la cuenta de un integrante, que **no** debe recibir pagos reales | Ya no aplica: el 15-dic el cliente descartó Mercado Pago por la comisión (C-17) |
| P-27 | Si un pago en línea llega cuando la reserva ya venció y no queda cupo, ¿qué se hace con el dinero? | E-02.6 confirma que no hay matrícula, pero no qué pasa con lo pagado. El sistema lo deja como "Pago por revisar" |Ya no aplica al pago en línea (C-17). Sigue valiendo si un Yape se registra tarde |
| P-28 | ¿Qué WhatsApp o teléfono se muestra para enviar el voucher y resolver problemas de pago? | La web pide contactar a la academia | Resuelta el 15-dic: el cliente dio un WhatsApp de atención, **distinto del número de Yape**. No se copia aquí; va en `CONTACTO_WHATSAPP` |
| P-29 | ¿Los varones mayores de 18 se inscriben ellos mismos? ¿Con qué texto de consentimiento? | El texto original era para representantes de menores | Se inscriben ellos mismos con un texto propio (PR #41). Falta que la academia revise ese texto |
| P-30 | ¿Quién revisa las capturas de Yape y en qué plazo? | Sin pasarela, la matrícula se confirma a mano. Si nadie registra el pago antes de que venza la reserva, el cupo se libera | |
| P-31 | ¿El número de Yape de la academia es de persona o de negocio? ¿Tiene QR para mostrar en la web? | El paso de pago muestra el número y el titular; un QR acelera el pago | |
| P-32 | ¿Cuánto tiempo se guardan las capturas de pago? | Tienen datos personales (Ley 29733). Propuesta: tanto como el pago | |
