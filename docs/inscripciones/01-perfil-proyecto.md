# Fase 1 — Perfil de Proyecto
## Módulo de Inscripción y Matrícula — Sistema Integral Talentos AQP

> **Estado:** borrador v0.2 (2026-12-14). Ciclo de trabajo: avance → revisión entre los integrantes del equipo → validación con el propietario → ajuste. No hay asesor externo asignado.
> **Alcance de este documento:** solo el módulo de inscripción y matrícula. Por decisión del equipo (2026-12-14), **por ahora es el único módulo del sistema integral** y se desarrolla como MVP: incluye el acceso de usuarios (registro, login y sesiones) según `docs/PLAN.md` §3. Los demás módulos de `PLAN.md` quedan para después.
> **Fuentes:** [E-01 Entrevista al propietario](fuentes/entrevista-01-estado-actual.md). Las preguntas abiertas están en [preguntas-validacion.md](preguntas-validacion.md).
> **Convención:** ⚠️ marca un dato que falta o que debe validarse con la academia o el equipo antes de cerrar la unidad.

---

## 1.1 Introducción *(borrador provisional: el libro indica redactarla al final)*

**Contexto.** Talentos AQP es una academia de vóley de Arequipa con dos sedes, Don Bosco y Cayma. Forma a niños, niñas y adolescentes de 5 a 17 años en tres niveles: básico, intermedio y avanzado. La academia atraviesa una etapa de crecimiento.

**Motivación.** Con el crecimiento, las tareas de atención y matrícula de nuevos alumnos recaen casi por completo en el propietario. Él atiende los informes, toma los datos, recibe los vouchers de pago y entrega los carnets. Esa carga le quita tiempo para dirigir la academia y para su vida personal.

**Propósito.** Este documento desarrolla el análisis, el diseño, la implementación y la validación del módulo de inscripción y matrícula del sistema integral de la academia. Sigue las tres fases del Proyecto de Fin de Carrera.

**Estructura.** El Capítulo 1 analiza el problema y planifica el proyecto. El Capítulo 2 presenta el diseño y la implementación del módulo. El Capítulo 3 documenta las pruebas, la puesta en marcha y las conclusiones.

---

## 1.2 Planteamiento y Formulación del Problema

### Planteamiento

Talentos AQP gestiona de forma manual y presencial todo el proceso por el que un interesado se convierte en alumno. El interesado pide informes, normalmente por llamada. El propietario le explica horarios, categorías y precios y anota el horario elegido junto con el nombre y la edad del alumno. Después espera el pago y, cuando el cliente se presenta con el voucher, le entrega en persona el carnet de asistencia y pagos (y el uniforme, si lo compró). Cada paso depende de que el propietario esté disponible. A medida que crece el número de alumnos, sedes y horarios, el proceso se ha convertido en una carga que el negocio no logra absorber: el personal, y sobre todo el propietario, "no se da abasto" (E-01.24) y él declara explícitamente que no quiere seguir atendiendo llamadas (E-01.23).

### Árbol de problemas

```mermaid
flowchart BT
  C1["Atención de informes manual y repetitiva,<br/>por llamada (horarios, precios, cupos)"]
  C2["Registro de inscripciones y control de cupos<br/>sin herramienta (15 por cancha, 2 sedes)"]
  C3["Verificación de pagos manual<br/>mediante voucher presencial"]
  C4["Emisión y entrega presencial<br/>de carnet de asistencia y pagos"]
  CR["CAUSA RAÍZ: proceso de inscripción y matrícula no estandarizado<br/>ni delegable, concentrado en una sola persona"]
  P["PROBLEMA CENTRAL: el proceso manual de inscripción y matrícula sobrecarga al<br/>propietario y limita la capacidad de atención de la academia en crecimiento"]
  E1["Propietario sin tiempo para<br/>dirección y vida personal"]
  E2["Demoras y respuestas tardías<br/>a los interesados"]
  E3["Riesgo de errores de cupo<br/>y de registro de pagos"]
  E4["Crecimiento limitado por el<br/>cuello de botella operativo"]
  CR --> C1 & C2 & C3 & C4
  C1 & C2 & C3 & C4 --> P
  P --> E1 & E2 & E3 & E4
```

**Tabla 4. Registro del planteamiento, árbol de problemas y formulación**

| Nivel | Elemento identificado |
|---|---|
| Síntoma | El propietario "no se da abasto" y rechaza seguir atendiendo llamadas de informes (E-01.23, E-01.24) |
| Causa directa 1 | Atención de informes manual y repetitiva, por teléfono |
| Causa directa 2 | Registro de inscripciones y control de cupos sin herramienta: 4 canchas por horario (2 por sede en la mañana, 4 en Don Bosco en la tarde) con 15 cupos cada una (E-01.7 a E-01.9) |
| Causa directa 3 | Verificación de pago mediante voucher presencial (E-01.19) |
| Causa directa 4 | Carnet de asistencia y pagos emitido y entregado en persona (E-01.19) |
| Causa raíz | Proceso no estandarizado ni delegable, concentrado en el propietario |
| Efecto 1 | Propietario sin tiempo para dirigir la academia ni para su vida personal |
| Efecto 2 | Demoras en la atención a interesados y posible pérdida de alumnos |
| Efecto 3 | Riesgo de sobrecupo y de errores en el registro de pagos |
| Efecto 4 | El crecimiento de la academia queda limitado por el cuello de botella operativo |
| Formulación | Ver abajo |

### Formulación del problema

> ¿De qué manera puede reducirse la carga operativa que el proceso de inscripción y matrícula impone al propietario de la academia Talentos AQP, sin afectar la atención a los interesados ni el control de cupos por horario?

### Evidencia de sustento

- Testimonio directo del propietario (E-01.23, E-01.24).
- **Línea base derivada de la entrevista:**

| Indicador | Valor | Fuente |
|---|---|---|
| Intervenciones manuales del propietario por matrícula | **4**: dar informes, registrar datos y horario, verificar el voucher, entregar el carnet | E-01.16 a E-01.20 |
| Frecuencia de matrícula | 1 vez al año por alumno | E-01.12 |
| Capacidad del turno mañana | 3 bloques × 4 canchas (2 por sede) × 15 cupos × 2 grupos de días (L-M-V y M-J-S) = **360 alumnos** | E-01.2 a E-01.9 |
| Capacidad del turno tarde | 4 canchas en Don Bosco × 15 × 2 grupos de días = **120 alumnos por bloque** desde las 13:30 (la entrevista no detalla los bloques) | E-01.7, E-01.8 |
| Matrículas por año (base conservadora: solo turno mañana) | **≈ 360** | Capacidad × 1 matrícula al año |
| Intervenciones manuales por año | 360 × 4 = **≈ 1,440** | Cálculo |

**Tabla 5. Checklist — Unidad 2**

| Criterio | Cumple |
|---|---|
| Existe un planteamiento narrativo previo al árbol | Sí |
| El problema se sustenta con un árbol de problemas | Sí |
| La formulación no menciona la solución tecnológica y se deriva del problema central | Sí |
| Se distingue entre síntomas, causas y efectos | Sí |
| Existe evidencia que respalda el problema | Sí: testimonio y línea base derivada de la entrevista |

---

## 1.3 Descripción del Proyecto

**Problema en una oración.** La gestión manual y presencial de informes, inscripciones, cobros y carnets en Talentos AQP genera una sobrecarga operativa en el propietario que limita la atención a nuevos alumnos y el crecimiento de la academia.

### Objetivo general

> Implementar un módulo web de inscripción y matrícula en línea para la academia Talentos AQP que reduzca la intervención manual del propietario en el proceso de incorporación de nuevos alumnos.

### Objetivos específicos

- **OE1.** Analizar el proceso actual de informes, inscripción y matrícula para identificar las actividades que dependen del propietario y establecer la línea base de sus intervenciones manuales por matrícula.
- **OE2.** Diseñar el modelo de datos y la arquitectura del módulo: sedes, canchas, niveles, categorías, horarios, cupos, planes de pago, inscripciones y matrículas, integrados al sistema integral.
- **OE3.** Implementar el módulo con consulta pública de la oferta y cupos, registro de inscripción, pago en línea mediante pasarela y emisión de carnet digital.
- **OE4.** Validar, mediante pruebas funcionales y de aceptación con el propietario y apoderados, que el módulo reduce las intervenciones manuales del propietario por matrícula de 4 (línea base) a 0 en el flujo en línea, y a 1 cuando el pago es presencial.

```mermaid
flowchart TB
  OG["OG: Implementar un módulo web de inscripción y matrícula en línea<br/>que reduzca la intervención manual del propietario"]
  OG --> O1["OE1. Analizar el proceso<br/>y establecer la línea base"]
  OG --> O2["OE2. Diseñar datos<br/>y arquitectura"]
  OG --> O3["OE3. Implementar consulta,<br/>inscripción, pago y carnet"]
  OG --> O4["OE4. Validar la reducción de<br/>intervenciones del propietario"]
```

**Tabla 6. Matriz objetivo–resultado–capítulo**

| Objetivo específico | Resultado esperado | Capítulo donde se sustenta |
|---|---|---|
| OE1. Analizar el proceso actual | Diagnóstico con árbol de problemas, requerimientos trazados y línea base (4 intervenciones por matrícula) | Capítulo 1 |
| OE2. Diseñar datos y arquitectura | Modelo E-R, diccionario de datos, arquitectura y diseño de API del módulo | Capítulo 2 (Unidades 1–4) |
| OE3. Implementar el módulo | Módulo funcionando en el entorno de pruebas, integrado con la pasarela | Capítulo 2 (Unidad 6) |
| OE4. Validar la reducción | Casos de prueba IEEE 829, prueba de aceptación y comparación antes/después | Capítulo 3 (Unidad 1) |

**Tabla 7. Glosario de términos del dominio**

| Término | Definición |
|---|---|
| Sede | Local donde se entrena. Hoy: Don Bosco y Cayma |
| Cancha | Espacio de juego. Cada cancha admite 15 alumnos y cada horario usa 4: en la mañana, 2 en Don Bosco y 2 en Cayma; en la tarde, 4 en Don Bosco |
| Turno | Mañana o tarde. En la tarde solo opera Don Bosco |
| Nivel | Grado de rendimiento del alumno: básico, intermedio o avanzado. Lo define el examen de rendimiento y determina los días de entrenamiento (avanzado L-M-V; básico e intermedio M-J-S) |
| Examen de rendimiento | Evaluación que el alumno rinde en su primera clase, después de pagar. El entrenador registra el resultado (nivel) |
| Categoría | Grupo por edad (y sexo cuando aplica): niños de 6–9, 10–12 y 6–11 años; señoritas de 13–17, 12–14 y 15–17; varones de 18 a más (aún sin inscripción por la web, P-29). Define la franja horaria (E-03) |
| Franja horaria | Bloque de hora de una categoría en una sede (p. ej. 8:00–9:30 señoritas). Es lo que el apoderado elige al inscribirse |
| Horario | Franja + días según el nivel, con su cupo máximo. Se asigna después del examen |
| Cupo | Plaza disponible para un alumno. Se reserva en la franja al inscribirse y se asigna a un horario tras el examen |
| Interesado | Persona que pide informes y aún no se inscribe |
| Apoderado | Padre, madre o tutor que inscribe y paga por un alumno menor de edad |
| Inscripción | Registro del alumno con la sede y franja elegidas. Reserva un cupo mientras el pago está pendiente |
| Matrícula | Formalización anual del alumno en la academia. Se confirma al aprobarse el pago, habilita el carnet y deja al alumno pendiente de examen |
| Matrícula (monto) | S/ 35 al año desde 15-dic-2026 (antes S/ 30, E-01.29) |
| Mensualidad | Pago mensual por entrenamiento (S/ 175 desde 15-dic-2026; antes S/ 170), separado de la matrícula |
| Paquete | Pago adelantado de varios meses: semestral o anual |
| Voucher | Comprobante de pago (hoy, la captura del Yape) que se presenta en persona |
| Yape | Billetera digital con la que hoy cobra la academia. No hay POS para tarjetas |
| Carnet de asistencia y pagos | Documento del alumno donde se controlan asistencia y pagos. En el sistema será digital |
| Pasarela de pagos | Servicio externo que procesa el pago con Yape (y tarjeta, opcional) y avisa al sistema: Mercado Pago |
| Fecha de inicio | Primer día en que el alumno matriculado se presenta. Ese día rinde el examen de rendimiento |

**Tabla 8. Checklist — Unidad 3**

| Criterio | Cumple |
|---|---|
| El OG tiene un solo verbo rector y un único propósito | Sí |
| Cada OE es medible y tiene un entregable | Sí |
| Correspondencia entre OE y capítulos | Sí |
| El problema se plantea en términos de causa y efecto | Sí |
| Existe glosario | Sí |

---

## 1.4 Justificación, Alcances y Limitaciones

### Justificación

- **Técnica:** la academia no tiene ninguna herramienta para informes, inscripción, control de cupos ni cobro. Todo se hace por teléfono y en persona. Este módulo construye también la base común (usuarios, roles y cobro) que reutilizarán los módulos futuros del sistema integral.
- **Organizacional:** se espera que el propietario deje de atender informes rutinarios y de verificar vouchers uno por uno, y que intervenga solo en excepciones (pagos presenciales, cambios de nivel). Se espera además eliminar el sobrecupo y que la atención no dependa de su disponibilidad. En cifras, se evitan hasta **≈ 1,440 intervenciones manuales al año** (360 matrículas × 4), unas **240 horas al año** si cada intervención toma 10 minutos (supuesto).
- **Social:** beneficia a los apoderados, que podrán informarse, inscribir y pagar a cualquier hora desde el celular, y a los alumnos, que tendrán su horario y fecha de inicio confirmados sin trámites presenciales.

### Alcance

**Tabla 9. Delimitación del alcance**

| Módulo o proceso | Incluido / Excluido | Justificación |
|---|---|---|
| Consulta pública de la oferta (sedes, horarios, categorías, niveles, precios, cupos) | Incluido | Reemplaza los informes por llamada (E-01.22, E-01.23) |
| Sugerencia de categoría y franja horaria según la fecha de nacimiento | Incluido | La edad define la franja (E-01.28) |
| Registro de inscripción (datos del alumno y apoderado, elección de sede y franja) | Incluido | Núcleo del módulo (E-01.16, E-01.17) |
| Control de cupos con reserva temporal | Incluido | Evita el sobrecupo (E-01.9) |
| Pago en línea de matrícula y plan con **Yape** mediante pasarela (Mercado Pago). Tarjeta, opcional | Incluido | Requisito explícito (E-01.25, E-01.27) |
| Registro de un pago por Yape directo, verificado por el administrador | Incluido | Respaldo si el apoderado yapea directo al número de la academia, como hoy (E-01.27) |
| Registro del resultado del examen de rendimiento y asignación de nivel y días | Incluido | El nivel se define por examen después de pagar (E-01.28) |
| Carnet digital de asistencia y pagos | Incluido | Reemplaza la entrega presencial (E-01.19) |
| Panel de administración: catálogo de horarios, precios, lista de inscritos y matriculados | Incluido | El propietario administra el catálogo (E-01.26) |
| Consulta de alumnos por entrenador y sugerencia de cambio de nivel o categoría | Incluido (prioridad baja) | E-01.11 |
| Cobro recurrente de mensualidades y control de morosidad | **Excluido** | Corresponde al módulo de pagos/cobranzas del sistema integral |
| Control de asistencia diaria | **Excluido** | Otro módulo del sistema integral |
| Venta de equipos y uniformes (buzos, rodilleras, mangas) | **Excluido** | Otro proceso (tienda) ⚠️ confirmar con el equipo |
| Registro e inicio de sesión (Google y correo) | Incluido (base mínima) | Por ahora no hay otro módulo que lo provea; se implementa según `PLAN.md` §3 |
| Facturación electrónica SUNAT | **Excluido** | Fuera del tiempo del curso |
| Aplicación móvil nativa | **Excluido** | Se entrega una web adaptable a celular |

**Usuarios del módulo:** visitante o interesado, apoderado, administrador (propietario o personal que él designe) y entrenador.

### Limitaciones

- Tiempo fijo del ciclo académico.
- La disponibilidad del propietario para validar es limitada, que es justamente el problema que se ataca. Se usarán sesiones cortas y validación asíncrona.
- El desarrollo y las pruebas usan credenciales de **prueba** de Mercado Pago hasta que la academia entregue su cuenta de negocio.
- Los precios de los paquetes y las franjas de la tarde están por confirmar (⚠️ P-05, P-06). El catálogo se diseña configurable para no bloquear el avance.

### Cumplimiento normativo

- **Datos personales tratados:** del alumno (nombres y apellidos, DNI, fecha de nacimiento) y del apoderado (nombres, correo y teléfono; no se pide su DNI). La mayoría de alumnos son **menores de edad**.
- **Ley N.º 29733 y su reglamento:** consentimiento informado del padre, madre o tutor antes de registrar los datos de un menor; finalidad declarada (gestión académica y de cobros de la academia); acceso restringido por rol; datos mínimos necesarios; derecho de acceso, rectificación y cancelación. ⚠️ Verificar el artículo vigente del reglamento sobre menores al redactar la versión final.
- **Datos de pago:** el pago principal es con Yape. El sistema **no recibe ni guarda** el código de aprobación de Yape, números de tarjeta ni CVV. Mercado Pago tokeniza los datos en el navegador (alcance PCI DSS SAQ-A).

**Tabla 10. Checklist — Unidad 4**

| Criterio | Cumple |
|---|---|
| Justificación técnica y al menos una de impacto | Sí |
| Alcance cerrado (módulos, procesos, usuarios) | Sí |
| Exclusiones explícitas | Sí |
| Limitaciones reales | Sí |
| Datos personales y normativa declarados | Sí |

---

## 1.5 Diseño Metodológico

**Tabla 11. Ficha técnica del diseño metodológico**

| Elemento | Descripción |
|---|---|
| Tipo de investigación | Aplicada / tecnológica: produce un artefacto de software a partir de un diagnóstico |
| Diseño | No experimental, descriptivo-propositivo: se describe el proceso actual y se propone una solución sin manipular variables |
| Enfoque | Mixto: cualitativo para el diagnóstico (entrevistas, observación) y cuantitativo para el resultado (intervenciones manuales del propietario por matrícula, antes y después) |
| Población / unidad de análisis | Proceso de inscripción y matrícula de Talentos AQP y sus participantes: propietario, apoderados y entrenadores |
| Técnicas e instrumentos | Entrevista semiestructurada al propietario (E-01, realizada); observación del proceso actual; análisis documentario de vouchers y carnets |
| Procesamiento | Síntesis cualitativa en el árbol de problemas y la matriz de requerimientos; comparación antes/después de las intervenciones manuales del propietario por matrícula (Fase 3, Unidad 1) |

---

## 1.6 Stakeholders y sus Roles

**Tabla 13. Registro de stakeholders y sus roles**

| Stakeholder | Poder / Interés | Estrategia | Rol en el proyecto |
|---|---|---|---|
| Propietario / director de la academia | Alto / Alto | Gestionar de cerca | Patrocinador. Aprueba el alcance y el Perfil y valida los requerimientos y la aceptación final |
| Apoderados (padres o tutores) | Bajo / Alto | Mantener informados | Usuarios principales. Participan en las pruebas de usabilidad y aceptación |
| Entrenadores | Bajo / Alto | Mantener informados | Toman el examen de rendimiento y registran el nivel. Consultan listas y sugieren cambios de nivel |
| Personal administrativo (si existe) ⚠️ | Bajo / Alto | Mantener informado | Usuario administrador delegado. Recibe capacitación |
| Equipo de desarrollo (integrantes del proyecto) | Alto / Alto | Gestionar de cerca | Desarrolla el módulo, revisa el código por PR y los entregables de cada fase |
| Mercado Pago | Alto / Bajo | Monitorear | Proveedor de la pasarela. Sus reglas condicionan el diseño del pago |
| Alumnos | Bajo / Medio | Monitorear | Beneficiarios finales |

```mermaid
quadrantChart
  title Matriz Poder–Interés
  x-axis Bajo interés --> Alto interés
  y-axis Bajo poder --> Alto poder
  quadrant-1 Gestionar de cerca
  quadrant-2 Mantener satisfecho
  quadrant-3 Monitorear
  quadrant-4 Mantener informado
  Propietario: [0.9, 0.9]
  Mercado Pago: [0.2, 0.75]
  Equipo integral: [0.8, 0.55]
  Apoderados: [0.85, 0.25]
  Entrenadores: [0.7, 0.3]
  Alumnos: [0.45, 0.15]
```

---

## 1.7 Antecedentes del Proyecto — *omitida*

Por decisión del equipo (2026-12-14), esta unidad se omite en el proyecto. El sustento del enfoque se apoya en el estado del arte (1.8) y en la evaluación de alternativas (1.11).

---

## 1.8 Estado del Arte *(borrador)*

**Panorama.** Las soluciones de inscripción para academias y clubes deportivos se dividen en: (a) herramientas genéricas sin código (formularios, hojas de cálculo, mensajería) combinadas con links de pago; (b) plataformas SaaS de gestión deportiva o de gimnasios con suscripción mensual (por ejemplo, TeamSnap, Mindbody, Glofox); (c) desarrollos a medida integrados a los procesos propios. La tendencia de los últimos años es el autoservicio desde el celular y el cobro con billeteras digitales. En Perú destaca Yape.

**Tabla 17. Cuadro comparativo de enfoques** *(criterios a ponderar en la Unidad 11)*

| Criterio | A. Formularios + hoja de cálculo + link de pago | B. Módulo web a medida en el sistema integral | C. SaaS de gestión deportiva |
|---|---|---|---|
| Automatización del cupo y la confirmación | Baja: control manual | Alta | Alta |
| Integración con los demás módulos de la academia | Nula | Total | Limitada (API o exportaciones) |
| Costo | Muy bajo | Desarrollo propio, sin licencias | Suscripción mensual, por lo general en USD |
| Adaptación local (PEN, Yape, categorías propias) | Media | Alta | Baja a media |
| Tiempo de puesta en marcha | Inmediato | Ciclo del curso | Corto |

**Pasarelas disponibles en Perú:** Mercado Pago, Culqi, Niubiz e Izipay. ⚠️ Comparar comisiones y requisitos con los tarifarios vigentes. El equipo ya eligió Mercado Pago para el sistema integral (`docs/PLAN.md`) porque ofrece checkout embebido con tokenización y **Yape**, que es el único medio con el que hoy cobra la academia (sin POS, E-01.27).

**Conclusión orientadora:** el carácter transaccional del proceso (cupos limitados y pagos) y la necesidad de integrarse con los demás módulos apuntan a una solución web con base de datos relacional. La decisión se formaliza en la Unidad 11.

---

## 1.9 Estándares, Metodologías, Técnicas y Herramientas

- **Estándares:** ISO/IEC/IEEE 29148:2018 para los requerimientos; ISO/IEC 25010 para clasificar los RNF; OWASP Top 10 para seguridad web; PCI DSS en alcance SAQ-A, porque los pagos se tokenizan en Mercado Pago; IEEE 829 para el plan de pruebas (Fase 3); Ley N.º 29733 para datos personales.
- **Metodología de gestión:** Scrum adaptado a un plazo de **dos días** (14 y 15 de diciembre de 2026) con el equipo integral de 4: un backlog priorizado en Jira, historias pequeñas que se cierran por PR y un corte de control al final de cada día. Se justifica porque el plazo es fijo, los requisitos del cliente cambian y la disponibilidad del propietario exige incrementos cortos y validables.
- **Proceso de desarrollo:** iterativo incremental, con monolito modular (router → service → repository), Git Flow, Conventional Commits y PR con revisión (`CONTRIBUTING.md`).

**Tabla 19. Mapeo etapa – técnica – herramienta**

| Etapa | Técnica | Herramienta |
|---|---|---|
| Elicitación | Entrevista semiestructurada, observación, análisis documentario | Guía de entrevista, registro de tiempos |
| Especificación | RF/RNF ISO 29148, casos de uso, Given-When-Then, MoSCoW | Markdown en el repo, diagramas Mermaid |
| Gestión | Product backlog, sprints, bitácora | Jira (proyecto VG) |
| Diseño | Arquitectura en capas, modelo E-R, OpenAPI | Mermaid / draw.io, OpenAPI de FastAPI |
| Implementación | TDD en servicios críticos (cupos, pagos) | Python 3.12 + FastAPI, SQLAlchemy 2 + Alembic, PostgreSQL 16, React + Vite + TS, Docker Compose |
| Pagos | Checkout Pro en la Entrega 1 (Bricks después), webhooks idempotentes | Mercado Pago + SDK Python, credenciales de prueba |
| Calidad / CI | Análisis estático, pruebas automatizadas | Ruff, mypy, pytest, ESLint, Vitest, GitHub Actions |
| Pruebas | Caja negra y blanca, carga, aceptación | pytest, k6, OWASP ZAP |

---

## 1.10 Especificación de Requerimientos y Casos de Uso

### Requerimientos funcionales

| ID | Requerimiento | Prioridad (MoSCoW) |
|---|---|---|
| **Informes (público)** | | |
| RF-01 | El sistema debe permitir que cualquier visitante consulte, sin registrarse, las sedes, turnos, franjas horarias, categorías, niveles (con sus días) y precios vigentes | Must |
| RF-02 | El sistema debe mostrar en tiempo real los cupos disponibles de cada franja por sede | Must |
| RF-03 | El sistema debe sugerir la categoría y las franjas compatibles a partir de la fecha de nacimiento del alumno (y del sexo cuando la categoría lo requiera) | Must |
| **Inscripción** | | |
| RF-04 | El sistema debe permitir que el apoderado inscriba a uno o más alumnos registrando nombres completos, DNI, fecha de nacimiento y sexo de cada uno (cada alumno con su propia inscripción y su propio pago), y renovar a un alumno ya registrado conservando su nivel | Must |
| RF-05 | El sistema debe validar el formato del DNI (8 dígitos) y rechazar la inscripción si el alumno ya tiene una matrícula vigente en el periodo | Must |
| RF-06 | El sistema debe permitir que el apoderado elija sede y franja horaria, mostrando solo las compatibles con la categoría del alumno y con cupo disponible. El apoderado elige el nivel, que fija los días; el examen del primer día puede corregirlo (cambio C-15) | Must |
| RF-07 | El sistema debe reservar el cupo mientras el pago está pendiente y liberarlo automáticamente si no se paga dentro del plazo configurado | Must |
| RF-08 | El sistema debe exigir que el apoderado acepte el consentimiento de tratamiento de datos personales antes de enviar la inscripción | Must |
| **Matrícula y pago** | | |
| RF-09 | El sistema debe permitir elegir el plan (mensual, semestral o anual) y mostrar el resumen a pagar: matrícula anual más el plan | Must |
| RF-10 | El sistema debe permitir que el apoderado pague **con Yape al número de la academia** y **suba la captura** del pago. La inscripción queda en "pago por revisar" y su cupo se conserva hasta que el administrador decida (cambio C-17; antes: pago en línea por la pasarela) | Must |
| RF-11 | El sistema debe permitir que el administrador **vea la captura** del Yape y la **apruebe** registrando el número de operación (confirma la matrícula) o la **rechace con un motivo** que ve el apoderado (cambio C-17) | Must |
| RF-12 | El sistema debe informar al apoderado, al confirmarse la matrícula, la sede, la franja y la fecha de inicio (día del examen de rendimiento), en pantalla y por correo | Must |
| RF-13 | El sistema debe generar un carnet digital de asistencia y pagos (datos del alumno, sede, franja, nivel cuando se asigne y código QR) descargable por el apoderado | Should |
| RF-21 | El sistema debe permitir que el entrenador registre el resultado del examen de rendimiento (nivel) y asignar al alumno el horario con los días de ese nivel, en su sede y franja, si hay cupo. Si no hay, pasa a revisión del administrador | Must |
| **Administración** | | |
| RF-14 | El sistema debe permitir que el administrador (propietario) gestione sedes, canchas, niveles (con sus días), categorías (rango de edad, sexo), franjas y horarios (canchas, cupo) | Must |
| RF-15 | El sistema debe permitir que el administrador configure los precios de matrícula, mensualidad y paquetes | Must |
| RF-16 | El sistema debe permitir que el administrador consulte y exporte la lista de inscritos y matriculados, filtrando por sede, horario, categoría y estado | Must |
| RF-17 | El sistema debe permitir que el administrador anule una inscripción o matrícula, liberando el cupo y dejando registro del motivo | Should |
| RF-18 | El sistema debe permitir que el entrenador consulte los alumnos matriculados en sus horarios | Should |
| RF-19 | El sistema debe permitir que el entrenador sugiera un cambio de nivel o categoría y que el administrador lo apruebe, reasignando el horario si hay cupo | Could |
| RF-20 | El sistema debe mostrar al administrador la ocupación de cupos por horario y sede | Could |

### Requerimientos no funcionales (ISO/IEC 25010)

| ID | Característica | Requerimiento y criterio de aceptación |
|---|---|---|
| RNF-01 | Eficiencia de desempeño | Las páginas de consulta y de inscripción responden en menos de 2 s (p95) con 50 usuarios concurrentes |
| RNF-02 | Fiabilidad (integridad) | Cero sobrecupos en una prueba de 100 inscripciones concurrentes sobre un horario con 15 cupos (control transaccional) |
| RNF-03 | Seguridad | El sistema no recibe ni almacena datos de tarjeta ni códigos de aprobación de Yape: solo la imagen de la captura (cambio C-17) |
| RNF-04 | Seguridad | ~~Los webhooks de la pasarela se aceptan solo con firma válida y se procesan de forma idempotente~~ **Retirado por el cambio C-17:** ya no hay pasarela ni webhooks |
| RNF-05 | Seguridad / privacidad | Solo el administrador y el apoderado titular acceden a los datos de un alumno, y el entrenador solo a los de sus horarios. Los cambios de estado de matrículas y pagos quedan auditados (usuario y fecha) |
| RNF-06 | Usabilidad | Un apoderado completa la inscripción y el pago desde el celular en 10 minutos o menos sin ayuda. Éxito de al menos 80 % en una prueba con 5 apoderados |
| RNF-07 | Compatibilidad | Funciona en navegadores móviles actuales (Android e iOS) desde 360 px de ancho |
| RNF-08 | Mantenibilidad | Respeta la arquitectura router → service → repository, CI en verde (lint y tipos) y cobertura de al menos 70 % en los servicios de inscripción y pagos |
| RNF-09 | Disponibilidad | Al menos 99 % de disponibilidad mensual durante la temporada de matrícula |
| RNF-10 | Seguridad / privacidad | Las capturas de Yape solo se aceptan como JPEG, PNG o WebP de hasta 5 MB, validados por su contenido; se guardan sin metadatos (EXIF/GPS); solo las ven el apoderado titular y los administradores, y una misma imagen no se acepta dos veces (cambio C-17) |

### Matriz de trazabilidad

**Tabla 21. Requerimiento – objetivo – fuente**

| Requerimiento | Objetivo específico | Fuente |
|---|---|---|
| RF-01, RF-02 | OE3 | E-01.22, E-01.23 (landing page, no llamadas) |
| RF-03 | OE3 | E-01.3 a E-01.6, E-01.28 (la edad define la franja) |
| RF-04, RF-05 | OE3 | E-01.17 (nombre, DNI, fecha de nacimiento) |
| RF-06, RF-07, RF-02 | OE2, OE3 | E-01.7 a E-01.9 (4 canchas por horario, 15 cupos por cancha) |
| RF-08 | OE3 | Ley N.º 29733 |
| RF-09 | OE3 | E-01.12 a E-01.14, E-01.29 (matrícula anual S/ 30, mensualidad S/ 170, paquetes) |
| RF-10 | OE3 | E-01.25, E-01.27 (cobro con Yape); cambio C-17 (sin pasarela por la comisión) |
| RF-11 | OE3 | E-01.18, E-01.19, E-01.27 (voucher de Yape); cambio C-17 (captura revisada en el panel) |
| RF-21 | OE3 | E-01.2, E-01.28 (examen de rendimiento, días por nivel) |
| RF-12 | OE3 | E-01.20 (fecha de inicio) |
| RF-13 | OE3 | E-01.19 (carnet de asistencia y pagos) |
| RF-14, RF-15 | OE2, OE3 | E-01.1 a E-01.14, E-01.26 (el propietario administra el catálogo) |
| RF-16, RF-17, RF-20 | OE3, OE4 | E-01.24 (delegar y reducir carga) |
| RF-18, RF-19 | OE3 | E-01.11 (sugerir cambio de nivel o categoría) |
| RNF-01 a RNF-10 | OE3, OE4 | Restricción del negocio, Ley 29733 (RNF-04 retirado por C-17) |

### Diagrama de casos de uso

```mermaid
flowchart LR
  V((Visitante))
  A((Apoderado))
  AD((Administrador))
  EN((Entrenador))
  MP((Pasarela<br/>Mercado Pago))
  subgraph S[Módulo de Inscripción y Matrícula]
    CU1([CU-01 Consultar oferta y cupos])
    CU2([CU-02 Registrar inscripción])
    CU3([CU-03 Pagar matrícula en línea])
    CU4([CU-04 Confirmar pago])
    CU5([CU-05 Registrar pago por Yape directo])
    CU6([CU-06 Descargar carnet digital])
    CU7([CU-07 Gestionar catálogo y precios])
    CU8([CU-08 Consultar inscritos y matriculados])
    CU9([CU-09 Sugerir cambio de nivel])
    CU10([CU-10 Resolver cambio de nivel])
    CU11([CU-11 Registrar examen de rendimiento])
  end
  V --> CU1
  A --> CU1 & CU2 & CU3 & CU6
  MP --> CU4
  AD --> CU5 & CU7 & CU8 & CU10
  EN --> CU8 & CU9 & CU11
```

### Casos de uso críticos

**Tabla 22. CU-02 Registrar inscripción**

| Elemento | Descripción |
|---|---|
| Actor principal | Apoderado |
| Precondición | El apoderado inició sesión y existe al menos una franja con cupo |
| Flujo normal | 1. El apoderado ingresa los datos del alumno (nombres, DNI, fecha de nacimiento y sexo) o elige uno ya registrado para renovar. 2. El sistema calcula la edad y propone la categoría y las franjas compatibles con cupo. 3. El apoderado elige sede, franja y plan. 4. Acepta el consentimiento de datos. 5. El sistema registra la inscripción en estado *pendiente de pago*, reserva el cupo en la franja y redirige al pago (CU-03) |
| Flujo alternativo A1 | En el paso 2 no hay franjas con cupo para la categoría: el sistema lo informa y no permite continuar |
| Flujo alternativo A2 | En el paso 5 otro usuario tomó el último cupo: el sistema rechaza la reserva y pide elegir otro horario |
| Flujo alternativo A3 | El DNI ya tiene matrícula vigente: el sistema rechaza el registro |
| Postcondición | Inscripción pendiente de pago con cupo reservado hasta el vencimiento del plazo |

**Criterios de aceptación (Given-When-Then)**
- *Dado* una franja con 1 cupo libre, *cuando* el apoderado confirma la inscripción en esa franja, *entonces* el sistema registra la inscripción como pendiente de pago y el cupo disponible pasa a 0.
- *Dado* una franja con 0 cupos, *cuando* el apoderado intenta inscribirse en ella, *entonces* el sistema rechaza la operación e informa que no hay cupo.
- *Dado* una inscripción pendiente cuyo plazo de pago venció, *cuando* el proceso de vencimiento se ejecuta, *entonces* la inscripción pasa a *vencida* y el cupo se libera.

**CU-03 / CU-04 Pagar matrícula en línea y confirmar el pago**

| Elemento | Descripción |
|---|---|
| Actores | Apoderado (principal) y Pasarela Mercado Pago (secundario) |
| Precondición | Existe una inscripción pendiente de pago con el cupo reservado vigente |
| Flujo normal | 1. El sistema muestra el resumen (matrícula más el plan). 2. El apoderado paga con Yape (celular y código de aprobación de su app) en el formulario embebido de la pasarela. 3. La pasarela procesa el pago y notifica al sistema por webhook firmado. 4. El sistema verifica la firma, consulta el estado del pago en la pasarela y, si está aprobado, cambia la inscripción a *pendiente de examen*. 5. El sistema muestra y envía por correo la confirmación con la sede, la franja y la fecha de inicio (día del examen) y habilita el carnet |
| Flujo alternativo A1 | Pago rechazado: la inscripción sigue pendiente y el apoderado puede reintentar dentro del plazo |
| Flujo alternativo A2 | La pasarela reenvía el mismo evento: el sistema lo ignora sin duplicar la matrícula |
| Postcondición | Matrícula pagada, alumno pendiente de examen y carnet disponible |

- *Dado* una inscripción pendiente, *cuando* la pasarela notifica un pago aprobado con firma válida, *entonces* la inscripción pasa a *pendiente de examen* y se envía la confirmación.
- *Dado* un webhook con firma inválida, *cuando* llega al sistema, *entonces* se rechaza y no cambia ningún estado.
- *Dado* un evento de pago ya procesado, *cuando* llega de nuevo, *entonces* el sistema responde con éxito sin efectos duplicados.

**CU-11 Registrar examen de rendimiento**

| Elemento | Descripción |
|---|---|
| Actor principal | Entrenador |
| Precondición | El alumno tiene la matrícula pagada (*pendiente de examen*) en una franja del entrenador |
| Flujo normal | 1. El entrenador abre la lista de alumnos pendientes de examen de su franja. 2. Registra el nivel obtenido (básico, intermedio o avanzado). 3. El sistema busca el horario de esa sede y franja con los días del nivel (avanzado L-M-V; básico e intermedio M-J-S) y verifica el cupo. 4. Asigna el horario y la inscripción pasa a *matriculada*. 5. El carnet se actualiza con el nivel y los días, y se avisa al apoderado |
| Flujo alternativo A1 | El horario de ese nivel no tiene cupo: la inscripción pasa a *en revisión* y el administrador decide (otra sede, otra franja o esperar cupo) |
| Postcondición | Alumno matriculado con nivel y horario asignados |

- *Dado* un alumno pendiente de examen y un horario de su nivel con cupo, *cuando* el entrenador registra el nivel, *entonces* el sistema le asigna ese horario y la inscripción pasa a *matriculada*.
- *Dado* un horario del nivel sin cupo, *cuando* el entrenador registra el nivel, *entonces* la inscripción pasa a *en revisión* y el administrador es notificado.

---

## 1.11 Análisis y Evaluación de Alternativas *(puntajes preliminares, a validar por el equipo)*

> La evaluación de alternativas, arquitectura y tecnología del **sistema integral** (con el presupuesto de S/ 700) está en [`docs/sistema/evaluacion-alternativas-y-tecnologia.md`](../sistema/evaluacion-alternativas-y-tecnologia.md). Esta sección aplica la misma decisión desde la perspectiva del módulo.

- **A.** Formularios en línea, hoja de cálculo y link de pago, con atención por WhatsApp.
- **B.** Módulo web a medida integrado al sistema integral (FastAPI + React + PostgreSQL + Mercado Pago).
- **C.** Suscripción a un SaaS de gestión de academias o gimnasios.

**Tabla 24. Matriz de evaluación ponderada (escala 1–5)**

| Criterio | Peso | A | B | C |
|---|---|---|---|---|
| Reducción de la carga del propietario (automatización) | 30 % | 2 | 5 | 4 |
| Integración con los demás módulos del sistema integral | 20 % | 1 | 5 | 2 |
| Costo total para la academia | 20 % | 5 | 3 | 2 |
| Viabilidad en el tiempo del curso | 15 % | 5 | 3 | 4 |
| Adaptación al proceso local (PEN, Yape, categorías propias) | 15 % | 3 | 5 | 2 |
| **Puntaje ponderado** | 100 % | **3.00** | **4.30** | **2.90** |

**Conclusión:** se selecciona la **alternativa B**. Es la única que elimina el control manual de cupos y pagos y se integra con los demás módulos del sistema integral. Su desventaja en tiempo se gestiona con priorización MoSCoW (Unidad 13).

---

## 1.12 Evaluación Económica, Financiera y Técnica

**Evaluación técnica:** viabilidad alta. El equipo domina Python y React y el stack es de código abierto (costo de licencias S/ 0). Mercado Pago no cobra costo fijo, solo una comisión por transacción.

**Presupuesto de caja del sistema integral:** S/ 700. La infraestructura estimada para 12 meses es de S/ 410–560 (ver el Nivel 1-bis del [documento del sistema](../sistema/evaluacion-alternativas-y-tecnologia.md)). El módulo no requiere gasto de caja adicional.

**Supuestos declarados**

| Supuesto | Valor |
|---|---|
| Matrículas por año | 360 (línea base, 1.2) |
| Tiempo por intervención manual del propietario | 10 min |
| Valor de la hora del propietario | S/ 20 |
| Inversión total del proyecto | **S/ 1,700**, monto acordado con la academia para todo el proyecto (Jira VG-13). Construido en 2 días por el equipo de 4 |
| Tasa de descuento referencial | 10 % anual (≈ 0.80 % mensual) |
| Horizonte | 12 meses |

**Tabla 26. Evaluación técnica, económica y financiera**

| Criterio | Tipo | Resultado |
|---|---|---|
| Competencias del equipo, licencias, infraestructura | Técnico | Viable. Stack de código abierto que el equipo domina |
| Inversión inicial: total del proyecto | Económico | **S/ 1,700** |
| Costo operativo mensual (VPS) | Económico | ≈ S/ 25 al mes. Las comisiones de Mercado Pago las asume la academia en cada cobro |
| Beneficio anual: 360 × 4 intervenciones × 10 min = 240 h × S/ 20 | Económico | **S/ 4,800 al año** (S/ 400 al mes) |
| VAN a 12 meses (flujo neto de S/ 375 al mes) | Financiero | **≈ S/ 2,575 (positivo)** |
| TIR | Financiero | **≈ 19.4 % mensual**, por encima de la tasa de descuento |
| Periodo de recuperación | Financiero | **≈ 4.5 meses** |

**Conclusión:** el módulo es técnica, económica y financieramente viable bajo los supuestos declarados. El gasto de caja cabe en el presupuesto de S/ 700 del sistema integral.

---

## 1.13 Trade-offs del Proyecto

**Tabla 28. Registro de trade-offs aceptados**

| Tensión identificada | Variable protegida | Variable ajustada | Justificación |
|---|---|---|---|
| Alcance vs. tiempo | Tiempo (ciclo académico) | Alcance: se recortan primero los RF *Could*, luego los *Should* | La fecha de entrega no es negociable |
| Automatización total vs. costo de comisión | Adopción y costo del cliente | Se mantiene el registro del Yape directo verificado por el administrador (RF-11) | El Yape vía pasarela cobra comisión y se confirma solo; el Yape directo no cobra comisión pero requiere verificación manual. La academia elige |
| Varias pasarelas vs. simplicidad | Costo y simplicidad | Una sola pasarela (Mercado Pago) | Ya decidida por el equipo; cubre Yape, el medio que usa la academia |
| Facilidad de inscripción vs. seguridad | Seguridad de datos de menores | Se exige cuenta (Google o correo), creada dentro del mismo flujo | Datos personales de menores bajo la Ley 29733 |

**Criterio declarado:** ante cualquier nueva tensión, el tiempo es innegociable. Se ajusta el alcance según MoSCoW y, en último caso, el nivel de pulido de la interfaz. Nunca se ajusta la seguridad de los pagos ni de los datos.

---

## 1.14 Gestión del Proyecto

### EDT

1. **Análisis:** 1.1 Diagnóstico y línea base · 1.2 Requerimientos y casos de uso · 1.3 Alternativas y evaluación · 1.4 Perfil aprobado
2. **Desarrollo (Entrega 1):** 2.1 Diseño (arquitectura, datos, interfaces) · 2.2 Base: esqueleto, acceso, modelo de datos y catálogo, landing y asistente · 2.3 API de oferta e inscripción con cupos, comprobante PDF y despliegue · 2.4 Pago con Checkout Pro y webhook, panel admin y pago manual
3. **Cierre:** 3.1 Pruebas y aceptación · 3.2 Implantación piloto · 3.3 Manuales · 3.4 Informe final y sustentación

**Tabla 30. Cronograma general** *(plazo real: 14 y 15 de diciembre de 2026; responsables según Jira)*

| Actividad | Fecha | Predecesora | Responsable |
|---|---|---|---|
| 1.1–1.3 Diagnóstico, requerimientos, alternativas y evaluación | 14-dic (día 1) | — | Daniel y Vladimir |
| 1.4 Perfil (hito; falta la validación del propietario) | 14-dic | 1.3 | Equipo / propietario |
| 2.1 Diseño (arquitectura, datos, interfaces) | 14-dic | 1.4 (parcial) | Daniel |
| 2.2 Base: esqueleto (VG-23), acceso (VG-25), modelo (VG-5), landing (VG-6) y asistente (VG-7) | 14-dic | 2.1 (parcial) | André y Daniel |
| 2.3 API de inscripción (VG-8), comprobante PDF (VG-10) y despliegue (VG-24) | 15-dic, mañana | 2.2 | André y Fidel |
| 2.4 Checkout Pro y webhook (VG-9), panel admin y pago manual (VG-11) | 15-dic, mediodía | 2.3 | Fidel y André |
| 3.1 Integración y pruebas de punta a punta | 15-dic, tarde | 2.4 | Equipo |
| 3.2 Despliegue final | 15-dic, tarde | 3.1 | Fidel |
| 3.3–3.4 Manuales, informe y entrega | 15-dic, cierre | 3.2 | Equipo |

**Costos:** inversión total del proyecto S/ 1,700 (monto acordado); VPS ≈ S/ 25 al mes (compartido con el sistema integral); licencias S/ 0; comisiones de la pasarela variables, a cargo de la academia. Detalle en 1.12.

**Tabla 31. Matriz de riesgos inicial**

| Riesgo | Categoría | Probabilidad | Impacto | Mitigación |
|---|---|---|---|---|
| El propietario no tiene tiempo para validar requerimientos ni pruebas | Negocio | Alta | Alto | Sesiones de 20 min agendadas; validación asíncrona con capturas o prototipos por mensaje; validar con personal delegado |
| El acceso de usuarios (incluido ahora en el módulo) consume tiempo del MVP | Gestión | Media | Medio | Hacer primero correo y contraseña; Google como ampliación (VG-29) |
| La academia no entrega su cuenta de Mercado Pago a tiempo | Técnico | Media | Alto | Desarrollar y probar con credenciales de prueba; solicitar la cuenta el día 1 (VG-12) |
| Sobrecupo por inscripciones simultáneas | Técnico | Media | Alto | Bloqueo transaccional al reservar el cupo y prueba de concurrencia (RNF-02) |
| Cambios de horarios, precios o categorías | Negocio | Alta | Medio | Catálogo configurable por el administrador (RF-14, RF-15) |
| Baja adopción digital de los apoderados | Negocio | Media | Medio | Interfaz móvil simple, pago presencial alternativo (RF-11), prueba de usabilidad |
| Conflictos de integración entre ramas del equipo | Gestión | Media | Medio | Ramas cortas, rebase frecuente sobre `develop`, revisión por PR |
| Exposición de datos personales de menores | Técnico / legal | Baja | Alto | Control por rol, consentimiento, auditoría y HTTPS |

---

## Pendientes para cerrar la Fase 1

1. Confirmar con el propietario los datos que no están en la entrevista (P-05, P-06, P-10). No bloquean: el catálogo y los precios son configurables.
2. Revisión entre los integrantes y validación del Perfil con el propietario.
3. Redactar la introducción definitiva al cierre del proyecto.
