# Evaluación de alternativas, arquitectura y tecnología — Sistema Integral Talentos AQP

> **Estado:** borrador v0.1 (2026-12-14), **propuesta para el equipo de 4**. Afecta decisiones comunes a todos los módulos. Según `CLAUDE.md`, ninguna decisión de `docs/PLAN.md` cambia sin consenso del equipo.
> **Método:** el del libro del PFC, aplicado en tres niveles de decisión, cada uno con su matriz ponderada:
>
> | Nivel | Pregunta | Unidad del libro |
> |---|---|---|
> | 1 | ¿Qué **solución** adoptar? | Cap. 1, U11 (alternativas) y U12 (viabilidad, presupuesto) |
> | 2 | ¿Con qué **arquitectura** construirla? | Cap. 2, U1 (diseño de la solución) |
> | 3 | ¿Con qué **tecnología** en cada categoría? | Cap. 2, U2 (evaluación y selección de tecnología) |
>
> El modelo de datos (Cap. 2, U3) se hace después; el de `PLAN.md` es solo preliminar.

---

## 0. Reglas de evaluación

- **Escala de puntaje (1–5):** 1 = no cumple o riesgo crítico · 2 = cumple mal · 3 = cumple con limitaciones · 4 = cumple bien · 5 = cumple plenamente.
- **Puntaje ponderado** = Σ (peso × puntaje). El máximo es 5.00.
- **Pesos:** cada uno se justifica con un requerimiento no funcional (RNF), una restricción o el problema central, como exige el libro (U11, guía 3). Los valida el equipo (no hay asesor externo).
- **Al menos 3 opciones reales por decisión**, incluidas las que ya estaban en el stack y otras de afuera, para evitar "alternativas de paja".
- **Análisis de sensibilidad** cuando la diferencia entre las dos primeras opciones es de 0.3 o menos. Indica qué supuesto haría cambiar la decisión.
- Las decisiones de **bajo impacto** se resuelven con criterio simple (U2: "no evaluar todo con el mismo detalle").

## 1. Restricciones y supuestos declarados

| ID | Restricción o supuesto | Origen |
|---|---|---|
| R-01 | **Presupuesto inicial de caja: S/ 700** para infraestructura y servicios. Horizonte asumido: 12 meses de operación ⚠️ confirmar quién lo financia y para qué periodo | Equipo / academia |
| R-02 | **Plazo fijo: la Entrega 1 se construye en dos días (14 y 15 de diciembre de 2026)** | Equipo y cliente |
| R-03 | Equipo de 4 desarrolladores trabajando en paralelo en módulos distintos | `CONTRIBUTING.md` |
| R-04 | Escala: cada horario usa 4 canchas de 15 cupos (mañana: 2 en Don Bosco y 2 en Cayma; tarde: 4 en Don Bosco). En la mañana caben 180 alumnos por grupo de días (3 bloques × 60) y hay 2 grupos de días (L-M-V y M-J-S), más 120 por cada bloque de la tarde. Total: **cientos de usuarios, no miles**, con picos en temporada de matrícula | E-01 |
| R-05 | Datos personales de **menores de edad** (Ley N.º 29733) y pagos con tarjeta o Yape | E-01, RNF-03 a RNF-05 |
| S-01 | **Supuesto: el equipo domina Python y React/TypeScript.** `PLAN.md` justifica FastAPI y React por "experiencia del equipo". ⚠️ Cada integrante debe confirmar su nivel en Python, Django, FastAPI, Node, PHP y React | `PLAN.md` |
| S-02 | Tipo de cambio referencial: **S/ 3.75 por US$** ⚠️ actualizar a la fecha de compra | Supuesto |
| S-03 | Los precios de proveedores son **referenciales** y deben verificarse en su web antes de contratar | Supuesto |

---

## NIVEL 1 — Alternativa de solución (Cap. 1, Unidad 11)

### Alternativas: caminos genuinamente distintos

| ID | Alternativa | Descripción |
|---|---|---|
| A | Herramientas sin código | Formularios en línea + hoja de cálculo + WhatsApp Business + link de pago de Mercado Pago |
| B | Plataforma low-code | App armada en una plataforma de desarrollo visual (p. ej. Bubble, Glide, AppSheet) |
| C | SaaS de gestión deportiva | Suscripción a un software existente para academias o gimnasios (p. ej. Mindbody, Glofox, TeamSnap) |
| D | Sistema web a medida | Desarrollo propio por módulos, integrado con pasarela de pagos |

### Criterios y pesos

| Criterio | Peso | Justificación del peso |
|---|---|---|
| C1. Reducción de la carga operativa (automatización de cupos, pagos y confirmación) | 25 % | Es el **problema central**: el dueño no se da abasto |
| C2. Costo de 12 meses dentro de S/ 700 | 20 % | Restricción dura R-01 |
| C3. Adaptación a las reglas propias (edad → categoría, nivel → días, cupo por cancha, matrícula + mensualidad, PEN/Yape) | 15 % | RF-03, RF-06, RF-09 |
| C4. Capacidad de crecer como sistema integral de varios módulos | 15 % | Visión del sistema integral |
| C5. Control y protección de datos de menores | 10 % | RNF-05, Ley 29733 |
| C6. Viabilidad en el ciclo y validez como PFC de Ingeniería de Sistemas | 15 % | R-02. El PFC exige desarrollar una solución (libro, Cap. 2) |

### Tabla 24. Matriz de evaluación ponderada

| Criterio | Peso | A. Sin código | B. Low-code | C. SaaS | D. A medida |
|---|---|---|---|---|---|
| C1. Reducción de carga | 25 % | 2 | 4 | 4 | 5 |
| C2. Costo ≤ S/ 700 | 20 % | 5 | 2 | 1 | 4 |
| C3. Reglas propias | 15 % | 2 | 3 | 2 | 5 |
| C4. Sistema integral | 15 % | 1 | 2 | 2 | 5 |
| C5. Datos de menores | 10 % | 2 | 3 | 3 | 5 |
| C6. Viabilidad y PFC | 15 % | 3 | 3 | 2 | 3 |
| **Total ponderado** | | **2.60** | **2.90** | **2.40** | **4.50** |

Por qué cada puntaje:
- **A:** es casi gratis e inmediata, pero el cupo y la conciliación de pagos siguen siendo manuales (C1 = 2). Una hoja de cálculo compartida no controla accesos por rol a datos de menores.
- **B:** automatiza bastante, pero los planes que permiten dominio propio y varios usuarios se cobran por mes en US$ y superan con facilidad S/ 700 al año (⚠️ S-03). Además genera dependencia del proveedor.
- **C:** resuelve el flujo general, pero la suscripción en US$ excede el presupuesto, se adapta mal a las reglas locales y no constituye un desarrollo propio válido como PFC.
- **D:** su costo de caja es solo infraestructura (ver Nivel 1-bis) y el trabajo lo aporta el equipo. Su punto débil es el tiempo (C6 = 3), que se gestiona con MoSCoW.

```mermaid
xychart-beta
  title "Figura 13. Resultado de la matriz de alternativas (sobre 5)"
  x-axis ["A. Sin código", "B. Low-code", "C. SaaS", "D. A medida"]
  y-axis "Puntaje ponderado" 0 --> 5
  bar [2.60, 2.90, 2.40, 4.50]
```

**Análisis cualitativo de riesgos**

| Alternativa | Riesgo principal |
|---|---|
| A | El dueño sigue siendo el cuello de botella. El problema no se resuelve, solo cambia de canal |
| B | Dependencia del proveedor y alza de precios en US$; migrar después cuesta caro |
| C | Costo recurrente fuera de presupuesto; procesos forzados a un modelo ajeno |
| D | Riesgo de plazo y responsabilidad de operar la infraestructura. Mitigación: MoSCoW, CI y despliegue simple (ver Nivel 3) |

**Conclusión del Nivel 1:** se selecciona **D, sistema web a medida (4.50)**. Es la única alternativa que ataca la causa raíz (automatiza cupos y pagos sin intervención del dueño), cabe en el presupuesto y puede crecer como sistema integral. La diferencia con la segunda opción (1.60) hace innecesario el análisis de sensibilidad. **Confirma la decisión implícita de `PLAN.md`.**

---

## NIVEL 1-bis — Viabilidad y presupuesto de S/ 700 (Cap. 1, Unidad 12)

### Evaluación técnica
- **Recursos:** todo el software es de código abierto (licencias S/ 0). El desarrollo se hace en las PC del equipo con Docker. GitHub Free incluye repositorios privados y minutos de CI.
- **Competencias:** según S-01 no hay brechas críticas. La brecha probable es la **operación de un servidor (VPS)**, que se cubre con Docker Compose, un proxy con HTTPS automático y una guía de despliegue en el manual técnico.

### Presupuesto de caja: 12 meses, valores referenciales

| Concepto | Supuesto | Costo estimado (S/) |
|---|---|---|
| Servidor VPS de 2 vCPU y 2–4 GB de RAM (API + PostgreSQL + frontend). Proveedor elegido en 3.5.1: InterServer, 3 slices, ≈ S/ 405 | US$ 5–8 al mes × 12 | 225 – 360 |
| Dominio `.com` por 1 año (`.pe` es más caro ⚠️) | US$ 12–16 | 45 – 60 |
| Certificado TLS (Let's Encrypt) | Gratuito | 0 |
| Correo transaccional para confirmaciones (capa gratuita: Brevo, Resend o similar) | Menos de 100 correos al día | 0 |
| Respaldo externo de la BD (almacenamiento de objetos, capa gratuita) | Menos de 10 GB | 0 |
| GitHub (repos privados y Actions, plan Free) | Dentro de los minutos gratuitos | 0 |
| Mercado Pago | Sin costo fijo; comisión por transacción descontada de cada cobro | 0 (costo operativo de la academia) |
| **Subtotal** | | **270 – 420** |
| Contingencia (~20 % del presupuesto) | Alza de precios o tipo de cambio, servicio adicional | 140 |
| **Total** | | **410 – 560 ≤ 700 ✓** |

**Punto de equilibrio simple.** El gasto de caja anual (como máximo S/ 560, unos S/ 47 al mes) se recupera si el sistema libera unas **2.5 horas al mes** del dueño, con su hora valorizada en S/ 20 (⚠️ supuesto). El VAN y la TIR se calculan por módulo. Para inscripción y matrícula: VAN ≈ S/ 2,575, TIR ≈ 19.4 % mensual y recuperación en ≈ 4.5 meses (ver `docs/inscripciones/01-perfil-proyecto.md`, 1.12).

**Conclusión de viabilidad:** técnicamente viable, viable en caja dentro de S/ 700 y financieramente viable en el módulo ya evaluado.

---

## NIVEL 2 — Arquitectura (Cap. 2, Unidad 1)

El libro pide partir de los **atributos de calidad**, no de la tecnología preferida (*attribute-driven design*), y advierte contra elegir microservicios en proyectos pequeños sin justificarlo.

### 2.1 Estilo arquitectónico: ¿por qué monolito modular?

| Opción | Descripción |
|---|---|
| E1. Monolito tradicional | Una sola aplicación y una BD, sin fronteras internas entre módulos |
| E2. Monolito modular | Una sola aplicación desplegable y una BD, dividida en módulos con fronteras explícitas (`PLAN.md`) |
| E3. Microservicios | Un servicio y una BD por módulo, comunicados por red |
| E4. Serverless / BaaS | Backend como servicio (p. ej. Supabase o Firebase) con reglas en la BD y funciones en la nube |

| Criterio | Peso | Justificación | E1 | E2 | E3 | E4 |
|---|---|---|---|---|---|---|
| Integridad transaccional (cupo y pago en una sola transacción) | 20 % | RNF-02, RNF-04 | 5 | 5 | 2 | 4 |
| Mantenibilidad y trabajo en paralelo de 4 desarrolladores | 20 % | RNF-08, R-03 | 2 | 4 | 4 | 3 |
| Costo de infraestructura ≤ S/ 700 | 20 % | R-01 | 5 | 5 | 1 | 4 |
| Complejidad operativa y curva (tiempo) | 20 % | R-02 | 5 | 4 | 1 | 4 |
| Evolución del sistema integral (nuevos módulos) | 10 % | Visión | 2 | 4 | 5 | 3 |
| Seguridad (superficie de ataque y control) | 10 % | RNF-03 a RNF-05 | 4 | 4 | 2 | 3 |
| **Total** | | | **4.00** | **4.40** | **2.30** | **3.60** |

**Justificación.**
- **Microservicios (2.30):** resuelven un problema de escala que no existe (R-04). Obligan a usar transacciones distribuidas justo en el punto crítico (reservar cupo y confirmar pago) y multiplican servidores y costos.
- **BaaS (3.60):** es barato al inicio, pero la lógica de cupos y pagos queda repartida entre reglas de la BD y funciones sueltas. Los planes gratuitos se suspenden por inactividad y los pagos superan el presupuesto.
- **Monolito modular frente a tradicional (+0.40):** ambos tienen la misma integridad y costo. Gana por **mantenibilidad con 4 personas en paralelo** y por la **evolución por módulos**: cada pareja trabaja dentro de su frontera sin pisar a los demás, y un módulo podría extraerse en el futuro si hiciera falta.

**Decisión:** monolito modular. **Confirma `PLAN.md`.**

### 2.2 Organización interna de cada módulo: ¿por qué capas?

| Opción | Descripción |
|---|---|
| P1. Transaction script / MVC simple | La lógica vive en los controladores, que acceden directo a la BD |
| P2. Capas estrictas | router → service → repository (`PLAN.md`) |
| P3. Capas + adaptadores para servicios externos | P2, más una interfaz propia (puerto) para Mercado Pago y el correo, con una implementación real y una falsa para pruebas |
| P4. Hexagonal / Clean Architecture completa | Dominio aislado; puertos y adaptadores para BD, web y servicios externos |

| Criterio | Peso | Justificación | P1 | P2 | P3 | P4 |
|---|---|---|---|---|---|---|
| Tiempo y curva de aprendizaje | 30 % | R-02: el tiempo es la variable innegociable (trade-off 1.13) | 5 | 4 | 4 | 2 |
| Testabilidad de las reglas críticas (cupos, pagos) | 25 % | RNF-02, RNF-08 | 2 | 4 | 4 | 5 |
| Separación de responsabilidades / mantenibilidad | 25 % | RNF-08 | 2 | 4 | 4 | 5 |
| Aislamiento de servicios externos (pasarela, correo) | 20 % | RNF-04. Probar sin depender de Mercado Pago | 1 | 2 | 5 | 5 |
| **Total** | | | **2.70** | **3.60** | **4.20** | **4.10** |

**Sensibilidad.** P3 y P4 difieren en apenas **0.10**. Si el peso del tiempo bajara de 30 % a 25 % (y testabilidad subiera a 30 %), ganaría la hexagonal completa (4.25 frente a 4.20). La decisión depende de declarar el tiempo como variable protegida, algo que el Perfil ya hace (Unidad 13).

**Decisión:** **capas con adaptadores para servicios externos (P3)**. **Refina `PLAN.md`:** se mantiene router → service → repository y se agrega un puerto para la pasarela de pagos y el correo. Así las pruebas de cupos y pagos corren sin depender de Mercado Pago y un cambio de pasarela no toca la lógica de negocio.

```mermaid
flowchart TB
  UI["Presentación (React)"] -->|HTTPS / JSON| R["Router: valida entrada y autorización"]
  R --> S["Service: reglas de negocio (cupos, matrícula)"]
  S --> RP["Repository: acceso a datos"]
  S --> PG["Puerto de pagos (interfaz)"]
  PG --> MPA["Adaptador Mercado Pago"]
  PG -.pruebas.-> FK["Adaptador falso"]
  RP --> DB[(PostgreSQL)]
```

---

## NIVEL 3 — Selección de tecnología por categoría (Cap. 2, Unidad 2)

Categorías de **alto impacto**, con matriz completa: backend, frontend, base de datos, autenticación, hosting y pasarela. Las de **bajo impacto** se resuelven con criterio simple en 3.7.

### 3.1 Framework de backend

| Criterio | Peso | Justificación | FastAPI (Py) | Django + DRF (Py) | NestJS (TS) | Laravel (PHP) |
|---|---|---|---|---|---|---|
| Dominio del equipo | 25 % | R-02, S-01 | 5 | 4 | 3 | 2 |
| Productividad en CRUD y panel de administración | 20 % | RF-14 a RF-17: el dueño debe administrar sin ayuda | 3 | 5 | 3 | 5 |
| Seguridad incorporada (auth, CSRF, hashing, permisos) | 15 % | RNF-04, RNF-05, OWASP | 3 | 5 | 4 | 5 |
| Contrato OpenAPI automático | 10 % | El libro exige contrato de API (U1) | 5 | 3 | 4 | 2 |
| ORM, migraciones y transacciones | 10 % | RNF-02 | 4 | 5 | 4 | 5 |
| SDK oficial de Mercado Pago | 10 % | RF-10 | 5 | 5 | 5 | 5 |
| Ecosistema y consumo en un VPS pequeño | 10 % | R-01 | 4 | 5 | 4 | 4 |
| **Total** | | | **4.10** | **4.55** | **3.65** | **3.85** |

**Hallazgo: aquí la decisión de `PLAN.md` no sale favorecida.** Django gana por dos motivos ligados al problema del cliente:
- Trae un **panel de administración listo**, que cubre gran parte de RF-14 a RF-17 (catálogo de sedes, horarios, precios, listas de inscritos) sin programar pantallas.
- Trae **autenticación, permisos y protección CSRF** ya resueltos.

FastAPI gana en contrato OpenAPI y en el dominio supuesto del equipo.

**Sensibilidad.** Con FastAPI en 5 de dominio, Django supera a FastAPI mientras el dominio del equipo en Django sea **3 o más**. Con 2 queda prácticamente empatado (4.05 frente a 4.10). Si el panel de administración se hiciera en React de todos modos (productividad de Django en 4), Django seguiría arriba (4.35). Es decir, **la decisión depende de S-01**: si el equipo ya conoce FastAPI y no Django, la ventaja se reduce a casi cero.

**Decisión del equipo (2026-12-14): se mantiene FastAPI.** Se aparta del mayor puntaje con esta justificación, como exige el libro (U11, errores comunes): el equipo ya estableció y domina FastAPI, y priorizar lo establecido reduce el riesgo de plazo (R-02, el tiempo es la variable protegida). La ventaja de Django en el panel de administración se compensa construyendo esas pantallas en React (RF-14 a RF-17).

### 3.2 Frontend

| Criterio | Peso | Justificación | React + Vite + TS (SPA) | Vue 3 + Vite | Next.js (React con servidor) | Plantillas del servidor + HTMX |
|---|---|---|---|---|---|---|
| Dominio del equipo | 25 % | S-01 | 5 | 3 | 4 | 3 |
| Experiencia móvil interactiva (elegir horario, pagar) | 20 % | RNF-06, RNF-07 | 5 | 5 | 5 | 3 |
| Integración con el formulario de pago de Mercado Pago | 15 % | RF-10 (hay SDK oficial para React) | 5 | 4 | 5 | 4 |
| Costo y simplicidad de despliegue | 15 % | R-01: una SPA es estática y se sirve desde el mismo VPS | 5 | 5 | 3 | 5 |
| SEO de la página pública | 10 % | E-01.22 (landing page) | 2 | 2 | 5 | 5 |
| Mantenibilidad y tipado | 15 % | RNF-08 | 5 | 4 | 5 | 3 |
| **Total** | | | **4.70** | **3.90** | **4.45** | **3.65** |

**Decisión:** **React + Vite + TypeScript. Confirma `PLAN.md`.** Su debilidad en SEO se mitiga sirviendo la página pública (landing) como HTML estático prerenderizado. Next.js queda segundo porque necesita un servidor Node adicional (más costo y operación) y la capa gratuita de su hosting habitual no admite uso comercial (⚠️ S-03).

### 3.3 Motor de base de datos

| Criterio | Peso | Justificación | PostgreSQL 16 | MySQL 8 | MongoDB | SQLite |
|---|---|---|---|---|---|---|
| ACID y concurrencia (bloqueo de cupo) | 30 % | RNF-02 | 5 | 5 | 3 | 3 |
| Integridad: llaves foráneas, CHECK, restricciones únicas | 20 % | Reglas de cupo y de matrícula única | 5 | 4 | 2 | 4 |
| Datos semiestructurados (JSON de webhooks) | 10 % | RNF-04 | 5 | 3 | 5 | 3 |
| Costo y hosting | 15 % | R-01 | 5 | 5 | 4 | 5 |
| Dominio del equipo | 15 % | S-01 | 4 | 4 | 3 | 4 |
| Soporte del ORM | 10 % | — | 5 | 5 | 3 | 4 |
| **Total** | | | **4.85** | **4.45** | **3.15** | **3.75** |

**Decisión:** **PostgreSQL. Confirma `PLAN.md`.** El dominio es transaccional y relacional. SQLite se descarta por su escritura concurrente limitada en picos de matrícula, y MongoDB por la integridad referencial que exigen cupos y pagos.

### 3.4 Estrategia de autenticación

| Criterio | Peso | Justificación | Sesión en servidor con cookie | JWT corto + refresh rotativo (`PLAN.md`) | Proveedor externo (Auth0, Clerk, Firebase Auth) |
|---|---|---|---|---|---|
| Seguridad (revocación, robo de token) | 25 % | RNF-05, OWASP A07 | 5 | 4 | 5 |
| Complejidad de implementación | 25 % | R-02 | 5 | 2 | 4 |
| Costo | 20 % | R-01 | 5 | 5 | 3 |
| Login con Google | 15 % | Requisito del equipo | 4 | 4 | 5 |
| Independencia del proveedor y control de datos | 15 % | Ley 29733 | 5 | 5 | 2 |
| **Total** | | | **4.85** | **3.85** | **3.90** |

**Hallazgo: también cuestiona `PLAN.md`.** El JWT con refresh rotativo y detección de reuso es correcto, pero son muchas piezas que implementar bien. Su ventaja ("no consultar la BD en cada request") no aplica a cientos de usuarios (R-04). Una **sesión en servidor con cookie httpOnly, Secure y SameSite** es igual de segura a esta escala, más simple y se revoca al instante. El login con Google funciona igual con cualquiera de las dos.

**Decisión del equipo (2026-12-14): se mantiene JWT + refresh rotativo**, como está establecido en `PLAN.md`. Justificación: es una decisión ya tomada por los responsables de `feature/auth` y es segura (refresh en cookie httpOnly, hasheado y rotado). La mayor complejidad se asume dentro de ese módulo.

### 3.5 Hosting y despliegue

| Criterio | Peso | Justificación | VPS + Docker Compose | PaaS de pago (Render, Railway) | Capas gratuitas (PaaS free + BD free) | Nube grande (AWS, GCP) |
|---|---|---|---|---|---|---|
| Costo de 12 meses ≤ S/ 700 | 30 % | R-01 | 5 | 2 | 5 | 3 |
| Disponibilidad (no "dormirse": webhooks, RNF-09) | 20 % | RNF-04, RNF-09 | 4 | 5 | 2 | 5 |
| Simplicidad operativa | 15 % | R-02 | 3 | 5 | 4 | 2 |
| Control, seguridad y respaldos | 15 % | RNF-05 | 5 | 4 | 2 | 4 |
| Paridad con el entorno de desarrollo (Docker) | 10 % | `PLAN.md` | 5 | 4 | 3 | 4 |
| Escalabilidad | 10 % | R-04 (baja necesidad) | 3 | 4 | 2 | 5 |
| **Total** | | | **4.30** | **3.75** | **3.30** | **3.70** |

- **PaaS de pago:** API y BD gestionadas suman unos US$ 14 al mes, es decir, unos S/ 630 al año. Consume casi todo el presupuesto sin contingencia.
- **Capas gratuitas:** se suspenden por inactividad, lo que demora la primera carga y pone en riesgo los webhooks. Algunas BD gratuitas caducan.
- **Nube grande:** la capa gratuita es temporal y luego se cobra por uso en US$, con riesgo de cargos inesperados.

**Decisión:** **VPS + Docker Compose**, con proxy y HTTPS automático, frontend estático en el mismo servidor y respaldo diario externo. **Completa `PLAN.md`**, que dejaba el hosting como pendiente. Riesgo aceptado: el equipo opera el servidor (actualizaciones, firewall, respaldos), mitigado con una guía y un checklist en el manual técnico.

#### 3.5.1 Proveedor del VPS

**Requisito mínimo:** 2 GB de RAM (API + PostgreSQL + Caddy), idealmente 4 GB; 40 GB de disco; IPv4 pública; Linux con Docker; facturación mensual con tarjeta.

**Contexto:** los usuarios están en **Arequipa** y usan el celular, así que la cercanía del servidor importa. Por pedido del equipo se evaluaron las opciones que estaba ponderando un integrante (InterServer y DonWeb), proveedores de la región (Lima, Santiago, São Paulo, Argentina) y las nubes grandes (AWS y Azure).

**Precios consultados en diciembre de 2026**, la mayoría en páginas de terceros que no siempre coinciden. ⚠️ Confirmar en la página oficial el día de la compra. Conversión: US$ 1 ≈ S/ 3.75 y € 1 ≈ US$ 1.17 (⚠️ supuestos).

**Latencia estimada desde Arequipa**, por rangos de distancia de red. ⚠️ No es una medición: antes de comprar hay que medirla con `ping` a las IP de prueba de cada proveedor.

##### Paso 1: filtro de restricciones

Se descartan las opciones que no cumplen una restricción dura, antes de ponderar:
- **Presupuesto (R-01):** el VPS no debe pasar de ≈ S/ 560 al año, para que con el dominio (≈ S/ 60) quede dentro de los S/ 700.
- **Producción estable:** el servidor no puede apagarse ni recuperarse sin aviso.

| Opción | Plan | Costo de 12 meses | Resultado |
|---|---|---|---|
| Azure, región Chile Central | B2s (2 vCPU, 4 GB) ≈ US$ 42/mes; B1ms (1 vCPU, 2 GB) ≈ US$ 21/mes más disco (estimado) | ≈ S/ 950 a 1,900 | ❌ Excede el presupuesto |
| AWS EC2 en la Local Zone de Lima | Solo tipos de instancia medianos y grandes, con precio superior al de la región | Varias veces el presupuesto | ❌ Excede el presupuesto |
| Créditos gratuitos de AWS o Azure (incluido Azure for Students) | Temporales; el de estudiantes no es para uso comercial | S/ 0 por un tiempo | ❌ No sirve para el servidor de un cliente |
| Arena Servers (Lima, factura en soles) | Desde S/ 59/mes | ≈ S/ 708 | ❌ Excede el presupuesto |
| LightNode o Avanetco (Lima) | 2 GB desde US$ 19–21/mes | ≈ S/ 850–950 | ❌ Excede el presupuesto |
| Hostinger KVM 2 (São Paulo) | US$ 8.99 solo prepagando 24 meses | ≈ S/ 810 por adelantado | ❌ Excede el presupuesto en el primer pago |
| Oracle Cloud Always Free (Santiago) | 2 OCPU, 12 GB | S/ 0 | ❌ Recupera instancias de poco uso y recortó su capa gratuita en 2026. Sirve solo para pruebas (staging) |

##### Paso 2: matriz ponderada de las opciones que pasan el filtro

| Opción | Plan | Recursos | Precio mensual | Costo de 12 meses | Ubicación | Latencia estimada desde Arequipa |
|---|---|---|---|---|---|---|
| V1. Hetzner | CX23 | 2 vCPU, 4 GB, 40 GB | ≈ € 5.99 | ≈ S/ 315 | Alemania o Finlandia | > 200 ms |
| V2. Contabo | Cloud VPS 10 | 4 vCPU, 8 GB, 75 GB | ≈ € 5.50 (puede haber recargo por región ⚠️) | ≈ S/ 290 o más | EE. UU. | ≈ 110–150 ms |
| V3. **InterServer** | 2 "slices" | 2 vCPU, 4 GB, 80 GB | US$ 6 (US$ 3 por slice), con garantía de precio | ≈ S/ 270 | EE. UU.: Nueva Jersey (Secaucus), Dallas o Los Ángeles | ≈ 100–130 ms |
| V4. DonWeb | Cloud Server 2 GB | 1–2 vCPU, 2 GB | ≈ US$ 8–10 a precio regular; descuentos de hasta 45 % que cambian según el país ⚠️ | ≈ S/ 360–450 | Argentina | ≈ 70–100 ms |
| V5. Vultr | Regular 2 GB | 1 vCPU, 2 GB | ≈ US$ 10–12 (la región Latinoamérica puede costar más ⚠️) | ≈ S/ 450–540 | **Santiago de Chile** | ≈ 40–70 ms |
| V6. AWS Lightsail | General 2 GB | 2 vCPU, 2 GB, 60 GB | ≈ US$ 12 (en São Paulo trae la mitad de transferencia, que igual alcanza) | ≈ S/ 540 | São Paulo | ≈ 70–110 ms |
| V7. DigitalOcean | Basic 2 GB | 1 vCPU, 2 GB, 50 GB | ≈ US$ 12 | ≈ S/ 540 | Nueva York | ≈ 100–130 ms |
| V8. VPS en Lima | Infrawire, plan de entrada | Por confirmar | ≈ € 9.10 | ≈ S/ 480 | **Lima** | ≈ 10–20 ms |

**Escalas:**
- **Costo:** ≤ S/ 300 = 5; ≤ S/ 400 = 4; ≤ S/ 500 = 3; ≤ S/ 560 = 2.
- **Latencia:** ≤ 30 ms = 5; ≤ 70 ms = 4; ≤ 110 ms = 3; ≤ 150 ms = 2; más = 1.

| Criterio | Peso | Justificación | V1 Hetzner | V2 Contabo | V3 InterServer | V4 DonWeb | V5 Vultr Santiago | V6 Lightsail São Paulo | V7 DigitalOcean | V8 VPS Lima |
|---|---|---|---|---|---|---|---|---|---|---|
| Costo de 12 meses | 30 % | R-01: S/ 700 en total | 4 | 5 | 5 | 3 | 2 | 2 | 2 | 3 |
| Latencia hacia Arequipa | 20 % | Apoderados que usan el celular en Arequipa. Escenario base; el equipo luego la consideró no prioritaria (ver sensibilidad) | 1 | 2 | 2 | 3 | 4 | 3 | 2 | 5 |
| Confiabilidad del servicio y estabilidad del precio | 20 % | RNF-09 y webhooks de pago siempre disponibles | 3 | 3 | 4 | 3 | 4 | 5 | 5 | 2 |
| Recursos (RAM y disco) | 10 % | API + PostgreSQL + Caddy en un servidor | 4 | 5 | 4 | 3 | 3 | 3 | 3 | 3 |
| Operación: snapshots, firewall, consola, documentación | 10 % | El equipo opera el servidor | 5 | 3 | 3 | 3 | 5 | 5 | 5 | 2 |
| Facturación accesible: mensual, con tarjeta, sin sorpresas | 10 % | El propietario paga con tarjeta peruana | 5 | 4 | 5 | 4 | 5 | 4 | 5 | 3 |
| **Total** | | | **3.40** | **3.70** | **3.90** | **3.10** | **3.50** | **3.40** | **3.30** | **3.10** |

**Por qué cada puntaje:**
- **InterServer:**
  - Es el más barato con 4 GB.
  - Ofrece **garantía de precio**: no sube mientras dure el servicio, justo lo que falló en 2026 con Hetzner, Vultr y DigitalOcean.
  - Opera desde 1999 y factura mes a mes.
  - En contra: solo da soporte del sistema operativo en planes chicos, los respaldos del proveedor se pagan aparte (este diseño ya los hace por su cuenta, ver diseño de datos 7.1) y sus servidores están solo en EE. UU.
- **DonWeb:**
  - A favor: es el más cercano de los conocidos (Argentina) y da soporte en español.
  - En contra: el precio cambia según el país y la promoción, y no se pudo confirmar el precio regular de un plan de 2 GB ⚠️. Si el integrante que lo evaluó consigue un precio de **≤ US$ 6 al mes por 2–4 GB a precio regular** (no de promoción), el costo subiría a 5 y el total a 3.70.
- **Vultr Santiago:** es la mejor latencia entre los proveedores grandes, pero cuesta casi el doble.
- **VPS en Lima:** tiene la latencia ideal, pero son proveedores pequeños con poca información pública (confiabilidad 2), y los conocidos se salen del presupuesto.
- **Hetzner:** pasa del 1.er puesto de la primera versión de esta matriz al 4.º, empatado con Lightsail, porque la latencia ahora pesa el doble y está en Europa.

**Sensibilidad (los tres escenarios calculados):**

| Escenario de pesos | InterServer | Contabo | Vultr Santiago | Hetzner | Lightsail | DigitalOcean | DonWeb | VPS Lima |
|---|---|---|---|---|---|---|---|---|
| Base: costo 30 %, latencia 20 % | **3.90** | 3.70 | 3.50 | 3.40 | 3.40 | 3.30 | 3.10 | 3.10 |
| Latencia priorizada: costo 20 %, latencia 30 % | 3.60 | 3.40 | **3.70** | 3.10 | 3.50 | 3.30 | 3.10 | 3.30 |
| **Costo priorizado: costo 40 %, latencia 10 %** | **4.20** | 4.00 | 3.30 | 3.70 | 3.30 | 3.30 | 3.10 | 2.90 |

Los demás criterios mantienen sus pesos (confiabilidad 20 %, recursos 10 %, operación 10 %, facturación 10 %). InterServer gana en dos de los tres escenarios. Vultr Santiago solo gana si la latencia pesa más que el costo.

**Decisión del equipo (2026-12-14):** la latencia **no es prioritaria** y Vultr Santiago es **demasiado caro**. Por eso rige el escenario de costo priorizado.

**Decisión final: InterServer (4.20 puntos).** La matriz evaluó el plan de 2 slices.

**Tamaño contratado (decisión del equipo, 2026-12-14): 3 slices**, comprados desde la cuenta de InterServer de un integrante del equipo:

| Plan | Recursos | Precio mensual | Costo de 12 meses |
|---|---|---|---|
| 3 slices | 3 vCPU, 6 GB de RAM, 120 GB SSD, 6 TB de transferencia (cada slice: 1 vCPU, 2 GB, 40 GB, 2 TB ⚠️ verificar al comprar) | US$ 9 | ≈ S/ 405 |

- **Presupuesto:** S/ 405 del VPS + S/ 60 del dominio = S/ 465. Con la contingencia de S/ 140 suma S/ 605, dentro de los S/ 700.
- **Para qué sirve el margen:** API, PostgreSQL y Caddy usan menos de 2 GB. El resto deja espacio para crecer y para un entorno de pruebas (staging) en el mismo servidor, separado por su propio `docker compose`.
- **Cambio de tamaño:** InterServer cobra por slice, así que se puede bajar a 2 slices o subir más adelante.

**Riesgo de que la cuenta sea de un integrante, y cómo mitigarlo:**
- El servidor de producción del cliente queda en una cuenta personal.
- Las credenciales de acceso (panel de InterServer y SSH) se guardan en un gestor de contraseñas compartido del equipo, con al menos dos integrantes con acceso.
- Al entregar el proyecto, el servicio se transfiere a una cuenta a nombre de la academia, o se documenta quién lo administra y paga.
- Para la Ley 29733, el titular de los datos es la academia; el equipo y el proveedor actúan como encargados del tratamiento.

**Centro de datos: Nueva Jersey (Secaucus).** InterServer ofrece Nueva Jersey, Dallas y Los Ángeles. La mayor parte del tráfico de Perú sale por cable submarino de Lima a Miami y de ahí sigue dentro de EE. UU.:

| Centro de datos | Ruta típica desde Arequipa | Latencia estimada |
|---|---|---|
| **Nueva Jersey** | Lima → Miami → costa este | ≈ 100–115 ms |
| Dallas | Lima → Miami → Texas | ≈ 100–115 ms |
| Los Ángeles | Lima → Miami → cruza EE. UU. | ≈ 120–140 ms |

Nueva Jersey y Dallas quedan prácticamente empatados. Se elige Nueva Jersey porque Secaucus sería el centro de datos propio y principal de InterServer (⚠️ a verificar). Las latencias son estimaciones; un `tracert` desde Arequipa lo confirma.

**¿Es asumible la latencia desde EE. UU. (≈ 100–130 ms estimados)?** Sí, para este sistema:
- **Tipo de uso:** la aplicación es de formularios: consultar la oferta, inscribir y pagar. No es tiempo real. Cada acción hace una o dos llamadas a la API, así que añade unos 0.1–0.3 s, poco perceptible.
- **Primera carga:** es la más afectada por el establecimiento de HTTPS, unos 0.3–0.5 s extra estimados. Después el frontend queda en el navegador, y Caddy mantiene la conexión abierta y comprime los archivos.
- **Pago:** el formulario de Yape se carga desde los servidores de Mercado Pago, no desde el VPS. Los webhooks son entre servidores y no dependen de la distancia al usuario.
- **Si alguna vez molesta:** se puede poner el frontend estático detrás de una CDN gratuita sin cambiar de proveedor.

**Datos que quedan por verificar, sin que cambien la decisión:**
1. **DonWeb:** confirmar con el integrante que lo cotizó su precio regular. Solo cambiaría el resultado si ofrece 2–4 GB por ≤ US$ 6 al mes sin promoción.

InterServer factura mes a mes (≈ S/ 34 al mes con 3 slices): si la experiencia no convence, migrar es restaurar el respaldo en otro servidor (diseño de datos, 7.1).

**Datos fuera del Perú (Ley 29733):** salvo el VPS en Lima, todas las opciones están en el extranjero. Es un **flujo transfronterizo** de datos personales: se informa en el texto del consentimiento, nombrando al proveedor y el país (⚠️ verificar los requisitos vigentes del reglamento).

### 3.6 Pasarela de pagos ⚠️ preliminar: verificar tarifarios y documentación vigentes

| Criterio | Peso | Justificación | Mercado Pago | Culqi | Niubiz | Izipay |
|---|---|---|---|---|---|---|
| Tarjetas + Yape | 25 % | RF-10, mercado local | 5 | 4 | 4 | 4 |
| Formulario embebido con tokenización (PCI SAQ-A) | 20 % | RNF-03 | 5 | 5 | 4 | 4 |
| SDK y documentación para el backend | 15 % | RF-10 | 5 | 3 | 2 | 2 |
| Entorno de pruebas (sandbox) | 15 % | Desarrollo sin dinero real | 5 | 4 | 3 | 3 |
| Costo: sin costo fijo, solo comisión | 15 % | R-01 | 4 | 4 | 3 | 3 |
| Facilidad de afiliación para la academia | 10 % | Plazo | 5 | 4 | 2 | 3 |
| **Total** | | | **4.85** | **4.05** | **3.20** | **3.30** |

**Decisión:** **Mercado Pago. Confirma `PLAN.md`**, sujeto a verificar comisiones y afiliación actuales (tarea del equipo). Gracias al adaptador de pagos (2.2), cambiar a Culqi después solo afectaría a un componente.

### 3.7 Decisiones de bajo impacto (criterio simple)

| Categoría | Selección | Justificación breve |
|---|---|---|
| Control de versiones | Git + GitHub | Ya en uso. PR con revisión (`CONTRIBUTING.md`) |
| Gestión del backlog | GitHub Projects + Issues (reemplazado por Jira, cambio C-06) | Gratuito y enlazado a PR y commits, lo que da trazabilidad historia → código (U6). Trello y Jira obligarían a usar otra herramienta |
| CI | GitHub Actions | Incluido en el plan Free, junto al repo |
| Calidad del backend | Ruff + mypy + pytest | Estándar en Python. Si se elige Django, se suma pytest-django |
| Calidad del frontend | ESLint + Prettier + Vitest | Nativos del ecosistema Vite |
| Modelado | Mermaid en el repo + draw.io | Diagramas versionados junto al código |
| Pruebas no funcionales (Fase 3) | k6 (carga), OWASP ZAP (seguridad) | Gratuitas. Las cita el libro (Fase 3, U1) |
| Entorno local | Docker Compose | Paridad con producción (3.5) |

---

## 4. Resultado consolidado frente a `PLAN.md`

| Decisión | `PLAN.md` | Resultado | Puntaje | Estado |
|---|---|---|---|---|
| Alternativa de solución | Web a medida (implícito) | Web a medida | 4.50 | ✅ Confirmada |
| Estilo arquitectónico | Monolito modular | Monolito modular | 4.40 | ✅ Confirmada |
| Organización interna | router → service → repository | Capas + adaptadores externos | 4.20 | 🔧 Refinada |
| Backend | FastAPI | FastAPI (Django 4.55, FastAPI 4.10) | 4.10 | ✅ Se mantiene por decisión del equipo (ver 3.1) |
| Frontend | React + Vite + TS | React + Vite + TS | 4.70 | ✅ Confirmada (landing prerenderizada) |
| Base de datos | PostgreSQL 16 | PostgreSQL 16 | 4.85 | ✅ Confirmada |
| Autenticación | JWT + refresh rotativo | JWT + refresh (sesión en servidor 4.85) | 3.85 | ✅ Se mantiene por decisión del equipo (ver 3.4) |
| Hosting | Pendiente | VPS + Docker Compose | 4.30 | ➕ Nueva |
| Proveedor del VPS | Pendiente | InterServer, 3 slices (3 vCPU, 6 GB), Nueva Jersey (≈ S/ 405 al año) | 4.20 (costo priorizado) | ➕ Nueva (confirmar precio al comprar) |
| Pasarela | Mercado Pago | Mercado Pago | 4.85 | ✅ Confirmada (verificar tarifas) |
| Presupuesto | No definido | S/ 410–560 de S/ 700 | — | ➕ Nuevo |

## 5. Decisiones pendientes del equipo

1. ~~Backend y autenticación~~: cerradas el 2026-12-14. Se mantiene lo establecido en `PLAN.md`.
2. **Validar los pesos en equipo** (libro, U11, guía 3) y verificar los precios de VPS, dominio y pasarelas (S-02, S-03).
3. **Confirmar R-01:** quién aporta los S/ 700 y para qué periodo.

## 6. Checklists de autoevaluación

| Unidad | Criterio | Cumple |
|---|---|---|
| U11 (Tabla 25) | Al menos dos alternativas reales y viables | Sí, 4 |
| U11 | Criterios derivados de RNF y restricciones reales | Sí, cada peso con su justificación |
| U11 | Matriz con pesos justificados y puntajes | Sí |
| U11 | Alternativa elegida coherente con la matriz | Sí (D) |
| U12 (Tabla 27) | Viabilidad técnica evaluada | Sí |
| U12 | Costos y beneficios cuantificados con supuestos | Sí |
| U12 | VAN y TIR con tasa declarada | Sí, por módulo |
| U12 | Conclusión de viabilidad | Sí |
| Cap. 2 U1 (Tabla 35) | Estilo justificado por RNF | Sí |
| Cap. 2 U1 | Diagrama de arquitectura, despliegue, seguridad y API | Parcial: falta despliegue, ficha de seguridad y OpenAPI (siguiente iteración) |
| Cap. 2 U2 (Tabla 37) | Decisiones tecnológicas identificadas | Sí |
| Cap. 2 U2 | Criterios derivados de RNF y arquitectura | Sí |
| Cap. 2 U2 | Matriz para las decisiones de alto impacto | Sí, 6 matrices |
| Cap. 2 U2 | Justificación explícita por tecnología | Sí. 2 decisiones abiertas al equipo |
