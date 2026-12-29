# Fase 2 — Unidad 4. Diseño de Interfaces
## Módulo de Inscripción y Matrícula (MVP)

> **Estado:** borrador v0.3 (2026-12-14), listo para revisión del equipo y validación con el propietario. La v0.2 agrega el alcance de la **Entrega 1** (sección 2.1). La v0.3 agrega la auditoría del diseño visual implementado en VG-31 (sección 11).
> **Base:**
> - Requerimientos RF-01 a RF-21 y casos de uso CU-01 a CU-11 ([Perfil](01-perfil-proyecto.md)).
> - API y estados ([Diseño de la solución](02-diseno-solucion.md)).
> - Tablas y validaciones ([Diseño de datos](03-diseno-datos.md)).
> - Rutas ya creadas en `develop` (esqueleto VG-23 y acceso VG-25).
> - Alcance de la Entrega 1 acordado por el equipo en Jira (épica VG-4).
>
> **Fidelidad:** los bocetos de la sección 4 son de baja fidelidad (en texto), como pide el libro. El estilo visual definitivo (colores, tipografía y escudo del club) se aplicó después, sobre la estructura validada, y se audita en la sección 11.

---

## 1. Principios de diseño del módulo

| Principio | Por qué | Requerimiento |
|---|---|---|
| **Primero el celular** | Los apoderados pagan con Yape desde el celular. Se diseña para 360 px de ancho y luego se amplía | RNF-06, RNF-07 |
| **Pocos pasos y un objetivo por pantalla** | Inscribir y pagar en 10 minutos o menos, sin ayuda | RNF-06 |
| **El sistema decide lo que puede decidir** | La edad define la categoría: el apoderado no la elige, solo ve las franjas que le corresponden. El monto lo calcula el servidor | RF-03, RF-06, decisión 7.7 |
| **Estado siempre visible** | Cuánto falta para que venza la reserva, si el pago se confirmó y qué sigue | Heurística 1 de Nielsen |
| **Español claro y sin jerga** | Se dice "Falta pagar" en vez de `pendiente_pago` y "Día del examen" en vez de `fecha_inicio` | Heurística 2 |
| **Panel del propietario para escritorio, usable en celular** | El propietario revisa desde el celular o la PC. Las tablas pasan a tarjetas en pantallas angostas | RNF-07 |
| **Accesibilidad básica (WCAG 2.1 AA)** | Contraste suficiente; botones de al menos 44 × 44 px; cada campo con etiqueta visible; los estados se indican con texto además del color | ISO/IEC 25010 (usabilidad) |

**Formatos:**
- Montos: `S/ 210.00`.
- Fechas: `lun 1 mar 2027` o `01/03/2027`.
- Horas: `08:00` en hora de Lima.
- DNI: 8 dígitos con teclado numérico.
- Celular: 9 dígitos.

---

## 2. Inventario de pantallas

Cada pantalla sale de un requerimiento o caso de uso. Ninguna pantalla existe sin uno.

**Tabla 4-1. Inventario de pantallas**

| ID | Pantalla | Rol | Ruta | RF | CU |
|---|---|---|---|---|---|
| **P-01** | Oferta (inicio), con "¿Qué horario le toca?" | Público | `/` | RF-01, RF-02, RF-03 | CU-01 |
| **P-02** | Verificación de carnet (al escanear el QR) | Público | `/carnet/:codigo` | RF-13 | CU-06 |
| **P-03** | Ingresar y crear cuenta | Público | `/login`, `/registro` | Acceso (`PLAN.md` §3) | — |
| **P-04** | Mi cuenta: mis alumnos e inscripciones | Apoderado | `/mi-cuenta` | RF-04 (renovar), RF-12 | — |
| **P-05** | Asistente de inscripción (3 pasos) | Apoderado | `/matricula` | RF-03 a RF-09 | CU-02 |
| **P-06** | Pago con Yape | Apoderado | `/matricula/:id/pago` | RF-09, RF-10, RF-11 (instrucciones) | CU-03 |
| **P-07** | Resultado del pago | Apoderado | `/pago/:resultado` | RF-10, RF-12 | CU-04 |
| **P-08** | Carnet digital | Apoderado | `/mi-cuenta/inscripciones/:id/carnet` | RF-13 | CU-06 |
| **P-09** | Panel del entrenador: pendientes de examen y mis horarios | Entrenador | `/entrenador` | RF-18, RF-21 | CU-11 |
| **P-10** | Registrar examen (ventana sobre P-09) | Entrenador | — | RF-21 | CU-11 |
| **P-11** | Sugerir cambio (ventana sobre P-09) | Entrenador | — | RF-19 | CU-09 |
| **P-12** | Panel del propietario: resumen, bandejas y ocupación | Admin | `/admin` | RF-17, RF-19, RF-20, RF-21 | CU-10 |
| **P-13** | Inscripciones: lista, filtros y exportación | Admin | `/admin/inscripciones` | RF-16 | CU-08 |
| **P-14** | Detalle de inscripción: Yape directo, asignar horario y anular | Admin | `/admin/inscripciones/:id` | RF-11, RF-17, RF-21 | CU-05 |
| **P-15** | Catálogo y precios (pestañas) | Admin | `/admin/catalogo` | RF-14, RF-15 | CU-07 |
| **P-16** | Devoluciones pendientes | Admin | `/admin/devoluciones` | RF-17 | — |

Las rutas `/`, `/login`, `/registro`, `/matricula`, `/pago/:resultado` y `/admin` ya existen en `develop`; las demás se agregan.

**Fuera del MVP** (sin requerimiento todavía): recuperar contraseña por correo, editar el perfil del apoderado y asistencia diaria con el QR.

### 2.1 Alcance de la Entrega 1 (Jira, épica VG-4)

El equipo dividió el MVP en entregas. La **Entrega 1** es lo mínimo para que una familia se matricule y pague en línea; lo demás queda en el backlog (épica VG-14). Este documento conserva el diseño completo y esta tabla indica qué se construye ahora y con qué ajuste.

**Tabla 4-2. Pantallas en la Entrega 1**

| Pantalla | Entrega 1 | Ajuste respecto al diseño completo | Historia |
|---|---|---|---|
| P-01 Oferta | Sí | Indica que no hay devoluciones | VG-6 |
| P-02 Verificación de carnet | No | Sin carnet QR en la Entrega 1 | VG-19 |
| P-03 Ingresar y crear cuenta | Sí | Solo correo y contraseña; el botón de Google queda para después | VG-25 (Google: VG-29) |
| P-04 Mi cuenta | Sí | "Mis inscripciones" con estado y enlace al comprobante. "Ver carnet" pasa a **"Descargar comprobante"** | VG-7 |
| P-05 Asistente de inscripción | Sí | Sin cambios | VG-7 |
| P-06 Pago | Sí, **simplificada** | No hay formulario dentro del sitio: muestra el resumen y el botón **"Pagar con Mercado Pago"**, que redirige a **Checkout Pro** (Yape o tarjeta). Se mantiene la sección "Yapear directo o transferir" | VG-9 (Bricks: VG-15) |
| P-07 Resultado del pago | Sí | Tres páginas de retorno de Checkout Pro: éxito, pendiente y error. "Ver carnet" pasa a "Descargar comprobante". "Te enviamos un correo" se quita | VG-7, VG-9 |
| P-08 Carnet digital | **Reemplazada** | **Comprobante de matrícula en PDF** (`GET /inscripciones/{id}/comprobante`) con los datos del carnet; los días dicen "según nivel, se asigna en la primera clase" | VG-10 (carnet QR: VG-19) |
| P-09 a P-11 Entrenador | No | El examen se toma en la cancha como hoy; el admin registra el horario en P-14 | VG-26, VG-16 |
| P-12 Panel del propietario | Parcial | Sin bandejas de revisiones, devoluciones ni correos; queda la ocupación y el acceso a Inscripciones | VG-11 |
| P-13 Inscripciones | Sí | Sin cambios | VG-11 |
| P-14 Detalle de inscripción | Sí, **ampliada** | El pago manual acepta **Yape directo o transferencia** (campo Medio). "Asignar horario" se habilita en `pendiente_examen`, porque no hay vista del entrenador | VG-11 |
| P-15 Catálogo y precios | Parcial | Solo **editar precios** y **activar o desactivar franjas**; el resto del catálogo se carga por migración de datos (VG-5) | VG-11 |
| P-16 Devoluciones | No | El cliente no acepta devoluciones; el caso del pago sin cupo está por definir con él | VG-28, VG-12 |

---

## 3. Mapa de navegación

```mermaid
flowchart TB
  subgraph Público
    P01["P-01 Oferta<br/>¿Qué horario le toca?"]
    P02["P-02 Verificación de carnet"]
    P03["P-03 Ingresar / Crear cuenta"]
  end
  subgraph Apoderado
    P04["P-04 Mi cuenta"]
    P05["P-05 Inscripción<br/>1 Alumno · 2 Horario y plan · 3 Confirmar"]
    P06["P-06 Pago con Yape"]
    P07["P-07 Resultado del pago"]
    P08["P-08 Carnet"]
  end
  subgraph Entrenador
    P09["P-09 Pendientes de examen · Mis horarios"]
    P10["P-10 Registrar examen"]
    P11["P-11 Sugerir cambio"]
  end
  subgraph Propietario
    P12["P-12 Panel: bandejas y ocupación"]
    P13["P-13 Inscripciones"]
    P14["P-14 Detalle de inscripción"]
    P15["P-15 Catálogo y precios"]
    P16["P-16 Devoluciones"]
  end

  P01 -->|Inscribir| P03
  P01 -->|Inscribir, con sesión| P05
  P03 -->|apoderado| P04
  P03 -->|entrenador| P09
  P03 -->|admin| P12
  P04 -->|Inscribir nuevo alumno| P05
  P04 -->|Renovar alumno| P05
  P04 -->|Pagar pendiente| P06
  P04 -->|Ver carnet| P08
  P05 -->|Inscripción creada| P06
  P06 -->|Mercado Pago responde| P07
  P07 -->|Aprobado| P08
  P07 -->|Rechazado: reintentar| P06
  P07 -->|Ir a mi cuenta| P04
  P08 -.->|QR escaneado| P02
  P09 --> P10
  P09 --> P11
  P12 --> P13 --> P14
  P12 -->|En revisión| P14
  P12 -->|Por devolver| P16
  P12 --> P15
```

**Navegación persistente** (barra superior; en el celular, menú desplegable):
- **Visitante:** Oferta · Ingresar.
- **Apoderado:** Oferta · Mi cuenta · Salir.
- **Entrenador:** Mis pendientes · Mis horarios · Salir.
- **Propietario:** Panel · Inscripciones · Catálogo · Devoluciones · Salir.

---

## 4. Bocetos de baja fidelidad

Convenciones: `[ Botón ]`, `[____]` campo de texto, `( )` opción única, `[x]` casilla, `▾` lista desplegable, `▸` enlace.

### P-01 Oferta (celular, 360 px)

```
┌──────────────────────────────────┐
│ TALENTOS AQP          [Ingresar] │
├──────────────────────────────────┤
│ Inscripciones 2027 abiertas      │
│ Matrícula S/ 35 · Mes S/ 175     │
│                                  │
│ ┌ ¿Qué horario le toca? ───────┐ │
│ │ Fecha de nacimiento          │ │
│ │ [ dd / mm / aaaa ]           │ │
│ │ Sexo  ( ) Mujer  ( ) Hombre  │ │
│ │ [ Ver horarios ]             │ │
│ └──────────────────────────────┘ │
│                                  │
│ Sede  [ Don Bosco ▾ ]            │
│                                  │
│ ┌ Señoritas 13–17 · 08:00–09:30 ┐│
│ │ ● 12 cupos libres             ││
│ │ Días según nivel tras examen: ││
│ │ Básico/Intermedio: M-J-S      ││
│ │ Avanzado: L-M-V               ││
│ │ [ Inscribir ]                 ││
│ └───────────────────────────────┘│
│ ┌ Niños 6–9 · 09:30–11:00 ──────┐│
│ │ ○ Sin cupos                   ││
│ └───────────────────────────────┘│
│ ...                              │
│ Precios: mensual · semestral ·   │
│ anual (tabla)                    │
└──────────────────────────────────┘
```

### P-05 Asistente de inscripción

**Paso 1 de 3: Alumno**

```
┌──────────────────────────────────┐
│ ← Inscripción         Paso 1 de 3│
│ ■■■□□□□□□                        │
├──────────────────────────────────┤
│ ¿A quién inscribes?              │
│ ( ) Ana Pérez (renovar, nivel    │
│     Intermedio)                  │
│ ( ) Un alumno nuevo              │
│                                  │
│ Nombres         [______________] │
│ Apellidos       [______________] │
│ DNI             [________]  (8)  │
│ Fecha de nac.   [dd/mm/aaaa]     │
│ Sexo   ( ) Mujer   ( ) Hombre    │
│                                  │
│ ⓘ Le corresponde: Señoritas      │
│   13–17 (edad al 01/03/2027: 14) │
│                                  │
│              [ Continuar ]       │
└──────────────────────────────────┘
```

**Paso 2 de 3: Horario y plan**

```
┌──────────────────────────────────┐
│ ← Inscripción         Paso 2 de 3│
├──────────────────────────────────┤
│ Sede                             │
│ ( ) Don Bosco   ( ) Cayma        │
│                                  │
│ Franja (Señoritas 13–17)         │
│ ( ) 08:00–09:30 · 12 cupos       │
│                                  │
│ Nivel (va antes de la sede)      │
│ ( ) Básico      · M-J-S          │
│ ( ) Intermedio  · M-J-S          │
│ ( ) Avanzado    · L-M-V          │
│ ⓘ El examen del primer día puede │
│   corregirlo.                    │
│                                  │
│ Plan                             │
│ ( ) Mensual    S/ 175.00         │
│ ( ) Semestral  S/ ___.__         │
│ ( ) Anual      S/ ___.__         │
│                                  │
│ [ Atrás ]        [ Continuar ]   │
└──────────────────────────────────┘
```

**Paso 3 de 3: Confirmar**

```
┌──────────────────────────────────┐
│ ← Inscripción         Paso 3 de 3│
├──────────────────────────────────┤
│ Resumen                          │
│ Ana Pérez · DNI 7•••••12         │
│ Don Bosco · 08:00–09:30          │
│ Primer día: lun 1 mar 2027       │
│  (examen de rendimiento)         │
│                                  │
│ Matrícula anual     S/  35.00    │
│ Plan mensual        S/ 175.00    │
│ ─────────────────────────────    │
│ Total a pagar       S/ 210.00    │
│                                  │
│ Soy su  [ madre ▾ ]              │
│ [ ] Declaro ser su representante │
│     legal y acepto el            │
│     ▸ tratamiento de datos       │
│                                  │
│ ⓘ Al continuar, separamos su     │
│   cupo por 48 horas.             │
│                                  │
│ [ Atrás ]  [ Reservar y pagar ]  │
└──────────────────────────────────┘
```

### P-06 Pago con Yape

> **Cambio C-17 (15-dic-2026):** sin pago en línea. P-06 vigente es la tarjeta de Yape con QR (más abajo); el tercer paso es "Sube aquí la captura del pago", y P-13 y P-14 muestran la captura. Ver [`cambios/C-17-pago-solo-yape.md`](cambios/C-17-pago-solo-yape.md) §6.4.

```
┌──────────────────────────────────┐
│ Pagar inscripción                │
│ Cupo reservado: quedan 27:41 ⏱   │
├──────────────────────────────────┤
│ Total: S/ 210.00                 │
│ Ana Pérez · Don Bosco 08:00      │
│                                  │
│ ┌ Formulario de Mercado Pago ──┐ │
│ │ (Yape)                       │ │
│ │ Celular      [_________]     │ │
│ │ Código de aprobación         │ │
│ │ [______] (6 dígitos, desde   │ │
│ │ tu app Yape)                 │ │
│ │ [ Pagar S/ 210.00 ]          │ │
│ └──────────────────────────────┘ │
│ ▸ Pagar con tarjeta              │
│                                  │
│ ▸ ¿Prefieres yapear directo al   │
│   número de la academia?         │
│   (despliega: número, monto,     │
│   código INS-0123 para el        │
│   mensaje y aviso: la academia   │
│   lo confirma manualmente; si    │
│   vence la reserva y ya no hay   │
│   cupo, se devuelve el dinero)   │
└──────────────────────────────────┘
```

### P-07 Resultado del pago

```
Aprobado                              En proceso                         Rechazado
┌──────────────────────────┐ ┌──────────────────────────┐ ┌──────────────────────────┐
│ ✔ ¡Matrícula pagada!     │ │ ⏳ Confirmando tu pago…  │ │ ✖ El pago no se realizó  │
│ Ana Pérez                │ │ Puede tardar unos        │ │ Motivo: código vencido   │
│ Don Bosco · 08:00–09:30  │ │ segundos. No cierres     │ │ Tu cupo sigue reservado: │
│ Preséntate el            │ │ esta página.             │ │ quedan 21:05             │
│ lun 1 mar 2027, 08:00    │ │ (se actualiza sola)      │ │ [ Intentar de nuevo ]    │
│ para tu examen.          │ │                          │ │ ▸ Yapear directo         │
│ Te enviamos un correo.   │ │                          │ │                          │
│ [ Ver carnet ]           │ │                          │ │                          │
│ ▸ Ir a mi cuenta         │ │                          │ │                          │
└──────────────────────────┘ └──────────────────────────┘ └──────────────────────────┘
```

### P-04 Mi cuenta (apoderado)

```
┌──────────────────────────────────┐
│ Mi cuenta                 [Salir]│
├──────────────────────────────────┤
│ Mis inscripciones 2027           │
│ ┌ Ana Pérez ───────────────────┐ │
│ │ [Pagado · Examen lun 1 mar]  │ │
│ │ Don Bosco · 08:00–09:30      │ │
│ │ [ Ver carnet ]               │ │
│ └──────────────────────────────┘ │
│ ┌ Luis Pérez ──────────────────┐ │
│ │ [Falta pagar · vence 10:45]  │ │
│ │ [ Pagar S/ 210.00 ]          │ │
│ └──────────────────────────────┘ │
│                                  │
│ Mis alumnos                      │
│ Sofía Pérez · 2026: Avanzado     │
│ [ Renovar para 2027 ]            │
│                                  │
│ [ + Inscribir otro alumno ]      │
└──────────────────────────────────┘
```

### P-08 Carnet digital (y P-02 al escanear)

```
┌──────────────────────────────────┐        P-02 (quien escanea)
│ TALENTOS AQP · Carnet 2027       │        ┌──────────────────────────┐
│ Ana Pérez                        │        │ ✔ Carnet válido          │
│ Señoritas 13–17                  │        │ Ana P.                   │
│ Don Bosco · 08:00–09:30          │        │ Vigente hasta 20/12/2027 │
│ Nivel: Intermedio · M-J-S        │        │ Don Bosco · 08:00        │
│  (o "Por evaluar" antes)         │        └──────────────────────────┘
│ Plan: Mensual · Matrícula pagada │        (Si está anulado o vencido:
│ Vigente hasta 20/12/2027         │         "✖ Carnet no válido",
│      ┌────────┐                  │         sin más datos.)
│      │ ▓▓ QR  │                  │
│      └────────┘                  │
│ [ Descargar / Imprimir ]         │
└──────────────────────────────────┘
```

### P-09 y P-10 Entrenador (celular, en la cancha)

```
┌──────────────────────────────────┐   P-10 Registrar examen (ventana)
│ [Pendientes 6] [Mis horarios]    │   ┌──────────────────────────────┐
├──────────────────────────────────┤   │ Ana Pérez · 14 años          │
│ Don Bosco · 08:00 · Señoritas    │   │ ¿Qué nivel tiene?            │
│ ┌──────────────────────────────┐ │   │ [  Básico      ] → M-J-S     │
│ │ Ana Pérez · 14 a  [Evaluar]  │ │   │ [  Intermedio  ] → M-J-S     │
│ │ Rosa Díaz · 15 a  [Evaluar]  │ │   │ [  Avanzado    ] → L-M-V     │
│ └──────────────────────────────┘ │   │ Observación (opcional,       │
│ Cayma · 08:00 · Señoritas        │   │ solo deportiva)              │
│ ┌──────────────────────────────┐ │   │ [__________________________] │
│ │ ...                          │ │   │ [ Cancelar ] [ Guardar ]     │
│ └──────────────────────────────┘ │   └──────────────────────────────┘
└──────────────────────────────────┘   Resultado: "Asignada a M-J-S
                                        08:00 Don Bosco" o "Sin cupo
"Mis horarios": lista de alumnos        en M-J-S: queda en revisión del
por horario, con [Sugerir cambio]       propietario".
→ P-11.
```

### P-12 Panel del propietario (escritorio)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ TALENTOS AQP · Panel   Panel | Inscripciones | Catálogo | Devoluciones   │
├──────────────────────────────────────────────────────────────────────────┤
│ Periodo 2027 · Inscripciones ABIERTAS                                    │
│                                                                          │
│ ┌ Requiere tu atención ──────────────────────────────────────────────┐   │
│ │ ● 2 en revisión (sin cupo tras examen)           [ Resolver ]      │   │
│ │ ● 1 pago por devolver                            [ Ver ]           │   │
│ │ ● 3 cambios sugeridos por entrenadores           [ Revisar ]       │   │
│ │ ● 1 correo no enviado                            [ Reintentar ]    │   │
│ └────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│ Ocupación          Matriculados  Pend. examen  Reservas   Cupo           │
│ Don Bosco 08:00          41            6           2       60  ███████░  │
│ Don Bosco 09:30          55            3           0       60  █████████ │
│ Cayma 08:00              18            1           1       60  ███░░░░░  │
│ ...                                                                      │
│ Hoy: 7 inscripciones · 5 pagos aprobados · S/ 1,050.00                   │
└──────────────────────────────────────────────────────────────────────────┘
```

### P-13 y P-14 Inscripciones (escritorio)

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Inscripciones 2027          [ Exportar Excel ] [ Exportar PDF ] [ ] DNI │
│ Sede ▾  Franja ▾  Horario ▾  Categoría ▾  Estado ▾   Buscar [________]   │
├──────────────────────────────────────────────────────────────────────────┤
│ Alumno        Sede/Franja        Nivel       Estado               Pago   │
│ Ana Pérez     Don Bosco 08:00    Intermedio  Matriculado          Yape   │
│ Luis Pérez    Don Bosco 09:30    —           Falta pagar (10:45)  —      │
│ Rosa Díaz     Cayma 08:00        Avanzado    En revisión          Yape   │
└──────────────────────────────────────────────────────────────────────────┘

P-14 Detalle (Luis Pérez)
┌──────────────────────────────────────────────────────────────────────────┐
│ Luis Pérez · DNI 7xxxxxxx · Apoderada: María Pérez · 987 654 321         │
│ Estado: Falta pagar · Total S/ 210.00 · Reserva vence 10:45              │
│                                                                          │
│ [ Registrar Yape directo ]  [ Asignar horario ]*  [ Anular ]             │
│   *solo si está en revisión                                              │
│                                                                          │
│ Registrar Yape directo                                                   │
│ N.º de operación [__________]  Fecha [dd/mm/aaaa]  Monto S/ [210.00]     │
│ [ Confirmar pago ]                                                       │
│                                                                          │
│ Historial: 10:15 creada (María) · 10:20 pago rechazado (código vencido)  │
└──────────────────────────────────────────────────────────────────────────┘
```

### P-15 Catálogo y precios (escritorio, pestañas)

```
[ Periodo ] [ Sedes y canchas ] [ Categorías ] [ Niveles ] [ Franjas y horarios ] [ Precios ]

Franjas y horarios — Don Bosco
┌──────────────────────────────────────────────────────────────────────────┐
│ Franja           Categoría         Horario  Canchas        Cupo  Entren.│
│ 08:00–09:30      Señoritas 13–17   L-M-V    C1, C2           30  Prof. A │
│                                    M-J-S    C1, C2           30  Prof. B │
│ [ + Nueva franja ]  (una franja con inscripciones no se edita: se        │
│                      desactiva y se crea otra)                           │
└──────────────────────────────────────────────────────────────────────────┘
Precios: Concepto ▾  Monto S/ [____]  Vigente desde [dd/mm/aaaa]  [ Guardar ]
```

---

## 5. Especificación de elementos de interfaz (Tabla 42)

Las validaciones del frontend son una **ayuda** al usuario. El backend repite todas (Pydantic y restricciones de la BD), porque el cliente no es confiable (OWASP A04).

### P-01 Oferta, "¿Qué horario le toca?"

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Fecha de nacimiento | Fecha (selector nativo) | Obligatoria; edad entre 5 y 17 años a la fecha de corte del periodo | Calcula la categoría |
| Sexo | Opción única (Mujer, Hombre) | Obligatorio solo si la edad es 13–17 | En 13–17 solo hay señoritas: si es hombre, muestra "No hay categoría disponible para esta edad" |
| Botón Ver horarios | Botón | Habilitado con datos válidos | `GET /oferta/sugerencias` y resalta las franjas compatibles |
| Selector Sede | Lista desplegable | — | Filtra las tarjetas |
| Tarjeta de franja | Tarjeta | Muestra cupos libres actuales; "Sin cupos" desactiva Inscribir | Inscribir → P-05 (o P-03 si no hay sesión, volviendo luego a P-05) |

### P-03 Ingresar y crear cuenta

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Botón Continuar con Google | Botón | — | Flujo OAuth (PKCE) |
| Correo | Email | Obligatorio, formato válido, se guarda en minúsculas | — |
| Contraseña | Contraseña con botón mostrar u ocultar | Al registrarse: mínimo 8 caracteres (⚠️ el equipo define la política) | — |
| Nombres y apellidos | Texto | Obligatorios, máx. 100 caracteres | Solo al registrarse |
| Celular | Teléfono (teclado numérico) | Opcional; 9 dígitos que empiezan con 9 | Contacto de la academia |
| Botón Ingresar o Crear cuenta | Botón | Habilitado con datos válidos | `POST /auth/login` o `/auth/registro`; redirige según el rol. Si se llegó desde Inscribir, vuelve a P-05 |

### P-05 Asistente de inscripción

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| ¿A quién inscribes? | Opción única (alumnos del apoderado + "Un alumno nuevo") | Obligatorio. Un alumno con inscripción activa en el periodo aparece desactivado ("Ya inscrito") | Alumno existente: renovación, con nombre, DNI y nivel solo de lectura |
| Nombres / Apellidos | Texto | Obligatorios, máx. 100, solo letras, espacios, tildes, ñ, apóstrofo y guion | — |
| DNI | Texto numérico | Obligatorio, exactamente 8 dígitos | El backend puede responder `ALUMNO_YA_REGISTRADO` (409) |
| Fecha de nacimiento | Fecha | Obligatoria; edad 5–17 a la fecha de corte | Calcula y muestra la categoría (ⓘ) |
| Sexo | Opción única | Obligatorio | Con la edad, define la categoría |
| Sede | Opción única | Obligatoria; solo sedes con franjas de esa categoría | Filtra las franjas |
| Franja | Opción única | Obligatoria; solo franjas compatibles **con cupo**; muestra cupos | — |
| Plan | Opción única (mensual, semestral, anual) | Obligatorio; muestra los precios vigentes | Recalcula el total |
| Total a pagar | Texto (solo lectura) | Calculado: matrícula + plan, con los precios del servidor | — |
| Parentesco | Lista (madre, padre, tutor) | Obligatorio | Se guarda en el consentimiento |
| Casilla de consentimiento | Casilla + enlace al texto | Obligatoria | Muestra el texto completo (versión vigente) |
| Botón Reservar y pagar | Botón | Habilitado solo con todo válido y la casilla marcada; se desactiva al pulsar (evita el doble envío) | `POST /inscripciones` → P-06. Errores en la sección 6 |

### P-06 Pago con Yape

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Contador de reserva | Texto que se actualiza cada segundo | Al llegar a 0: "Tu reserva venció" y botón "Volver a reservar" | — |
| Formulario de Mercado Pago (Yape) | Componente embebido (Payment Brick) | Celular de 9 dígitos y código de aprobación de 6 dígitos, validados por Mercado Pago | Tokeniza en el navegador; el código nunca pasa por nuestro servidor |
| Botón Pagar S/ X | Botón del formulario | Se desactiva al pulsar | `POST /inscripciones/{id}/pagos` con el token → P-07 |
| Pagar con tarjeta | Enlace | — | Muestra la pestaña de tarjeta del mismo formulario |
| Yapear directo | Sección desplegable | — | Muestra el número de la academia, el monto exacto y el código de la inscripción para el mensaje; advierte que la confirmación es manual |

**P-06 vigente: solo Yape con código QR (C-17, 15-dic)**

| Elemento | Detalle |
|---|---|
| Bloque morado Yape | Logo, código QR sobre blanco, nombre del titular y número con botón para copiar |
| Datos del pago | Monto exacto y código de la inscripción con botón para copiar |
| Pasos | Escanear el QR o yapear al número · escribir el código en el mensaje · **subir la captura aquí mismo** (hasta 3, JPG/PNG/WebP de 5 MB; se guardan como WebP). Muestra "Captura enviada el …" |
| En celular | Nadie puede escanear su propia pantalla: se ofrece guardar el QR para subirlo en Yape, o copiar el número |
| Alerta | La separación de cupos está sujeta a modificaciones si no se paga en el plazo de 48 horas |
| WhatsApp flotante | Para dudas, ya no para enviar la captura. Fijo en todas las páginas, salvo el panel. En computadora abre WhatsApp Web; en celular, la aplicación. Usa `CONTACTO_WHATSAPP` |
| Confirmación | La academia ve la captura en el panel y registra el pago (P-14). La inscripción no cambia sola |

**P-06 con Checkout Pro (apagado desde C-17):**

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Resumen y contador de reserva | Texto | Igual que arriba | — |
| Botón Pagar con Mercado Pago | Botón | Se desactiva al pulsar | `POST /inscripciones/{id}/pagos` crea la preferencia y el navegador va al `init_point` de Mercado Pago. Mercado Pago devuelve a `/pago/exito`, `/pago/pendiente` o `/pago/error` |
| Yapear directo o transferir | Sección desplegable | — | Número de Yape, cuenta bancaria (titular y CCI), monto exacto y código de la inscripción; la academia confirma manualmente |

### P-10 Registrar examen

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Nivel | Tres botones grandes (Básico, Intermedio, Avanzado), cada uno con sus días | Obligatorio | — |
| Observación | Texto de varias líneas | Opcional, máx. 300; aviso: "Solo información deportiva. No registres lesiones ni datos de salud" | — |
| Botón Guardar | Botón | Habilitado con nivel elegido; pide confirmar ("Ana Pérez → Intermedio, M-J-S. ¿Confirmar?") | `POST /entrenador/examenes` y muestra el horario asignado o "queda en revisión" |

### P-11 Sugerir cambio

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Nuevo nivel | Lista | Opcional | — |
| Otra franja | Lista (franjas activas) | Opcional; al menos uno de los dos campos | — |
| Motivo | Texto de varias líneas | Obligatorio, 10–300 caracteres, solo deportivo | — |
| Botón Enviar | Botón | Desactivado si ya hay una sugerencia pendiente para el alumno | `POST /entrenador/cambios-sugeridos` |

### P-13 y P-14 Inscripciones (propietario)

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Filtros (sede, franja, horario, categoría, estado) | Listas desplegables | — | Recarga la lista (se reflejan en la URL para compartir el filtro) |
| Buscar | Texto | Mín. 3 caracteres; nombre o DNI | — |
| Exportar Excel / PDF + casilla "Con DNI" | Dos botones + casilla | Casilla desmarcada por defecto | Ambos reportes respetan los filtros aplicados; el DNI se incluye solo si se solicita |
| Medio del pago manual (Entrega 1) | Opción única: Yape directo, transferencia | Obligatorio | Define el medio guardado (`yape_directo` o `transferencia`) |
| N.º de operación (Yape directo o transferencia) | Texto numérico | Obligatorio, 6–20 dígitos | El backend rechaza un número ya usado (`OPERACION_YAPE_DUPLICADA`) |
| Fecha de operación | Fecha | Obligatoria, no posterior a hoy | — |
| Monto recibido | Moneda | Obligatorio, > 0; precargado con el total | Si no coincide: `MONTO_NO_COINCIDE` y no se confirma |
| Botón Confirmar pago | Botón | Pide confirmación | `POST /admin/inscripciones/{id}/pago-yape-directo` |
| Asignar horario | Listas (franja y horario, con cupos) | Solo en revisión; solo horarios con cupo y del nivel del alumno | `POST /admin/inscripciones/{id}/horario` |
| Anular + motivo | Botón + texto | Motivo obligatorio, 10–300 caracteres; pide confirmación ("Se liberará el cupo") | `POST /admin/inscripciones/{id}/anulacion`; si había pago, pasa a Devoluciones |

### P-15 Catálogo y precios

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Periodo: fechas de inicio, fin y corte de edad | Fechas | Fin posterior al inicio | — |
| Minutos de reserva | Número | 10–2880 | — |
| Inscripciones abiertas | Interruptor | — | Muestra u oculta la oferta |
| Cancha: nombre y capacidad | Texto + número | Nombre único en la sede; capacidad > 0 | — |
| Categoría: edad mín./máx. y sexo | Números + lista | Mín. ≥ 3; máx. ≥ mín. | — |
| Franja: sede, categoría, inicio y fin | Listas + horas | Fin posterior al inicio; sin duplicados | Con inscripciones: no se edita (solo desactivar) |
| Horario: grupo de días, canchas, entrenador | Lista + selección múltiple + lista | Al menos una cancha, de la misma sede | Muestra el cupo resultante (suma de canchas) |
| Precio: concepto, monto y vigencia | Lista + moneda + fecha | Monto > 0; sin superponerse con otra tarifa del mismo concepto | El cambio no afecta a inscripciones ya creadas (foto del precio) |

### P-16 Devoluciones

| Elemento | Tipo | Validación | Acción asociada |
|---|---|---|---|
| Lista de pagos por devolver | Tabla | — | Muestra alumno, monto, medio y motivo |
| Operación de devolución | Texto | Obligatorio (id de reembolso de Mercado Pago o n.º de operación del Yape devuelto) | — |
| Botón Registrar devolución | Botón | Pide confirmación | `POST /admin/pagos/{id}/devolucion` |

---

## 6. Retroalimentación: estados y mensajes

**Estados de una inscripción, tal como los ve cada usuario** (chip con texto + color):

| Estado interno | Apoderado ve | Propietario ve |
|---|---|---|
| `pendiente_pago` | "Falta pagar · reserva hasta 10:45" + botón Pagar | Falta pagar (vence 10:45) |
| `pendiente_examen` | "Pagado · Examen el lun 1 mar, 08:00" | Pendiente de examen |
| `matriculada` | "Matriculado · Intermedio · M-J-S" | Matriculado |
| `vencida` | "Reserva vencida" + botón Volver a inscribir | Vencida |
| `en_revision` | "Pagado · La academia te asignará un horario" | **En revisión** (en la bandeja) |
| `anulada` | "Anulada" + motivo | Anulada |

**Errores del backend → mensaje al usuario** (formato único `{codigo, mensaje}`, decisión 7.12):

| Código | Mensaje en pantalla | Qué ofrece |
|---|---|---|
| `CUPO_AGOTADO` | "Esta franja se llenó hace un momento." | Vuelve al paso 2 con las franjas actualizadas |
| `MATRICULA_DUPLICADA` | "Este alumno ya tiene una inscripción activa en 2027." | Ir a Mi cuenta |
| `ALUMNO_YA_REGISTRADO` | "No pudimos registrar este DNI. Comunícate con la academia." | Botón para escribir a la academia |
| `CATEGORIA_INCOMPATIBLE` | "Esta franja no corresponde a la edad del alumno." | Vuelve al paso 2 |
| `RESERVA_VENCIDA` | "Tu reserva venció. Puedes volver a reservar si aún hay cupo." | Volver a reservar |
| `PAGO_RECHAZADO` | "El pago no se realizó: {motivo de Mercado Pago}." | Reintentar o yapear directo |
| `OPERACION_YAPE_DUPLICADA` | "Ese número de operación ya se usó en otro pago." | — |
| `MONTO_NO_COINCIDE` | "El monto no coincide con el total (S/ 210.00)." | — |
| `DATOS_INVALIDOS` | Mensaje junto a cada campo | Foco en el primer campo con error |
| Sin conexión | "No pudimos conectar. Revisa tu internet e inténtalo de nuevo." | Reintentar |

---

## 7. Revisión con las 10 heurísticas de Nielsen

| # | Heurística | Cómo se aplica |
|---|---|---|
| 1 | Visibilidad del estado del sistema | Contador de la reserva (P-06); "Confirmando tu pago…" mientras llega el webhook (P-07); barra de pasos (P-05); chips de estado (P-04, P-13) |
| 2 | Coincidencia con el mundo real | Lenguaje de la academia ("franja", "examen", "yapear"); montos en S/; días como L-M-V |
| 3 | Control y libertad del usuario | Botón Atrás en cada paso sin perder datos; reintentar el pago sin volver a inscribir; el entrenador confirma antes de guardar |
| 4 | Consistencia y estándares | Mismo botón principal a la derecha y abajo; mismos chips de estado en todas las vistas; formato único de error |
| 5 | Prevención de errores | Solo se muestran franjas compatibles y con cupo; DNI con teclado numérico; botones desactivados hasta tener datos válidos y tras el primer clic; confirmación al anular o asignar |
| 6 | Reconocer antes que recordar | Renovación con los datos del alumno precargados; la categoría se calcula sola; el total se muestra antes de pagar |
| 7 | Flexibilidad y eficiencia | Filtros en la URL; exportar Excel y PDF; el entrenador evalúa con un toque desde la lista |
| 8 | Diseño estético y minimalista | Un objetivo por pantalla; la información de precios y días aparece donde se decide |
| 9 | Ayudar a reconocer y corregir errores | Mensajes en español con la acción para salir del error (sección 6); foco en el campo con error |
| 10 | Ayuda y documentación | Notas ⓘ en el paso de horario (por qué no se eligen los días); enlace a WhatsApp de la academia; manual de usuario en la Fase 3 |

---

## 8. Validación de los bocetos

Siguiendo el ciclo del módulo (revisión del equipo → validación con el propietario):
1. **Equipo:** revisión de este documento en el PR.
2. **Propietario (sesión de 20 min, riesgo de la Tabla 31):**
   - Recorrer P-01 → P-05 → P-06 → P-07 como si fuera un apoderado.
   - Revisar P-12 como su panel.
   - Preguntas: ¿se entiende que los días dependen del examen? ¿Qué número de Yape y de WhatsApp se muestran? ¿Falta algo en el carnet?
3. **Apoderados:** la prueba de RNF-06 (5 apoderados, ≥ 80 % de éxito, ≤ 10 min) se hace con la interfaz implementada, en la Fase 3.

---

## 9. Trazabilidad requerimiento → pantalla

| RF | Pantallas | RF | Pantallas |
|---|---|---|---|
| RF-01 | P-01 | RF-12 | P-07, P-04 (y correo) |
| RF-02 | P-01, P-05 | RF-13 | P-08, P-02 |
| RF-03 | P-01, P-05 | RF-14 | P-15 |
| RF-04 | P-05, P-04 | RF-15 | P-15 |
| RF-05 | P-05 | RF-16 | P-13 |
| RF-06 | P-05 | RF-17 | P-14, P-16 |
| RF-07 | P-05, P-06 | RF-18 | P-09 |
| RF-08 | P-05 | RF-19 | P-11, P-12 |
| RF-09 | P-05, P-06 | RF-20 | P-12 |
| RF-10 | P-06, P-07 | RF-21 | P-09, P-10, P-14 |
| RF-11 | P-14 (y P-06, instrucciones) | | |

Los 21 RF tienen al menos una pantalla.

---

## 10. Checklist de autoevaluación (Tabla 43)

| Criterio | Cumple |
|---|---|
| Cada pantalla diseñada corresponde a un requerimiento o caso de uso identificado | Sí (Tabla 4-1 y sección 9) |
| Existen wireframes de las pantallas principales antes del diseño de alta fidelidad | Sí: bocetos de baja fidelidad de P-01, P-02, P-04 a P-10 y P-12 a P-15 (sección 4). P-03, P-11 y P-16 son formularios simples especificados en la sección 5 |
| Cada elemento de interfaz tiene su tipo de dato y validación especificados | Sí (sección 5) |
| Existe un mapa de navegación entre las pantallas del sistema | Sí (sección 3) |

**Pendientes que no bloquean:**
- Precios semestral y anual (P-05) y franjas de la tarde (P-01, P-15): ⚠️ P-05 y P-06.
- Número de Yape y WhatsApp de la academia para P-06 y los mensajes de error.
- ~~Estilo visual (colores y logo de la academia)~~: resuelto en VG-31 (sección 11).
- Política de contraseñas del equipo (P-03).

---

## 11. Auditoría del diseño visual implementado (VG-31)

> **Fecha:** 14-dic-2026. **Qué se audita:** el estilo de alta fidelidad aplicado a las pantallas de la Entrega 1 (rama `feature/diseno-frontend`, PR #15). Se usan los criterios de esta unidad del libro: Tabla 43, errores comunes y las 10 heurísticas de Nielsen, más la accesibilidad básica de la sección 1. Además se revisan los detalles que no pueden quedar en un producto final.
> **Cómo:**
> - Capturas reales a 360 px y en PC: landing, login, registro, asistente, Mis inscripciones, resultado del pago, panel admin, página 404 y menú del celular.
> - Contraste de cada par de colores medido con la fórmula de WCAG 2.1.
> - Un recorrido automático por todas esas pantallas que revisa:
>   - errores de consola y recursos que fallan;
>   - desplazamiento lateral;
>   - título de la pestaña;
>   - imágenes sin `alt` y botones sin nombre;
>   - textos que delatan un producto sin terminar ("undefined", "null", "NaN", "API", "Por confirmar", "TODO").

### 11.1 Decisiones de estilo

| Decisión | Por qué |
|---|---|
| Colores tomados del **escudo oficial** que entregó el cliente: azul índigo `#363487`, amarillo `#fbbc0d` y celeste `#19aae3` | Identidad del club. Están en un solo archivo (`frontend/src/styles/marca.css`) |
| Amarillo **solo** para "Matricular" y el bloque de precios | Un único llamado a la acción, fácil de reconocer en todas las pantallas (heurísticas 4 y 8) |
| Títulos en Barlow Condensed y en mayúsculas, servida desde el propio sitio | Carácter deportivo sin depender de Google Fonts; un solo peso (22 kB) |
| Cabecera y portada en bloques azules de lado a lado, con la malla de una red de vóley como único adorno | Inspirado en la camiseta del club; plano, sin sombras ni degradados de color |
| Escudo vectorizado desde el PNG oficial (`escudo.svg`, 45 kB), con silueta blanca para fondos azules. WebP de 4 kB para la cabecera, favicon e ícono para iPhone | Nítido a cualquier tamaño y liviano en datos móviles |
| Sin fotos de personas | Aparecían menores. Evita pedir una autorización de imagen (Ley 29733) para la Entrega 1 |

### 11.2 Checklist del libro (Tabla 43) aplicada al diseño visual

| Criterio | Cumple | Evidencia |
|---|---|---|
| Cada pantalla corresponde a un requerimiento o caso de uso | Sí | VG-31 no agrega pantallas. Lo nuevo (datos destacados de la portada y el pie) repite datos de RF-01 (sedes y precios) y enlaces del mapa de navegación |
| Hubo wireframes antes del diseño de alta fidelidad | Sí | Sección 4 (bocetos del 14-dic). El estilo se aplicó sobre la estructura ya validada |
| Cada elemento tiene tipo de dato y validación | Sí, sin cambios | Las validaciones siguen la sección 5 |
| Existe mapa de navegación | Sí | Sección 3. El pie agrega accesos a Matricular, Mis inscripciones e Ingresar, que ya estaban en el mapa |

**Errores comunes del libro (U4):** no se saltaron los wireframes y no se diseñaron pantallas sin requerimiento.

### 11.3 Heurísticas de Nielsen sobre las pantallas implementadas

| # | Heurística | Resultado |
|---|---|---|
| 1 | Visibilidad del estado | Cumple: "Inscripciones 2027 abiertas", página actual marcada en el menú, sede elegida, barra de pasos y opción marcada |
| 2 | Coincidencia con el mundo real | Cumple: sin textos técnicos ("API conectada") ni precios "por confirmar" a la vista de las familias |
| 3 | Control y libertad | Cumple: cabecera fija con "Matricular" siempre a mano; menú del celular que se cierra con Escape o al navegar; 404 con botón para volver |
| 4 | Consistencia | Cumple: un solo color para la acción principal; secciones numeradas 01 a 03; mismo título de pestaña "Página · Talentos AQP" |
| 5 | Prevención de errores | Cumple: solo se ofrecen los planes con precio; "Sin cupos" sin botón para inscribir |
| 6 | Reconocer antes que recordar | Cumple: precios visibles en la portada y en la sección 03 |
| 7 | Flexibilidad y eficiencia | Cumple: cada rol ve su acceso directo (familias: Mis inscripciones; admin: Panel administrativo) |
| 8 | Estético y minimalista | Cumple: sin información repetida ("Sin cupos" una sola vez) y sin adornos fuera de la malla |
| 9 | Reconocer y corregir errores | Sin cambios: alertas con texto, barra roja y fondo claro |
| 10 | Ayuda y documentación | **Parcial:** falta el WhatsApp de la academia en el pie (H-06) |

### 11.4 Accesibilidad (WCAG 2.1 AA)

| Par de colores | Contraste | Mínimo | Cumple |
|---|---|---|---|
| Texto general sobre blanco | 15.6:1 | 4.5:1 | Sí |
| Texto suave sobre blanco | 5.9:1 | 4.5:1 | Sí |
| Títulos azules sobre blanco | 10.5:1 | 4.5:1 | Sí |
| Blanco sobre azul (cabecera y portada) | 10.5:1 | 4.5:1 | Sí |
| Texto de la portada sobre azul | 7.9:1 | 4.5:1 | Sí |
| Amarillo sobre azul ("TALENTOS AQP") | 6.2:1 | 3:1 (texto grande) | Sí |
| Azul oscuro sobre amarillo (botón y precios) | 8.5:1 | 4.5:1 | Sí |
| Números de sección (celeste oscurecido) sobre blanco | 5.1:1 | 4.5:1 | Sí |
| Texto y títulos amarillos del pie sobre azul oscuro | 10.8:1 y 8.5:1 | 4.5:1 | Sí |
| Estados de cupos sobre blanco | 6.3 a 6.8:1 | 4.5:1 | Sí |
| Foco: azul sobre fondos claros, amarillo sobre azules | 10.5:1 y 6.2:1 | 3:1 | Sí |

El celeste puro del escudo (2.7:1 sobre blanco) solo se usa en adornos, nunca en texto ni en el foco.

**Otros puntos verificados:**
- Botones y opciones de al menos 44 px de alto.
- Menú del celular con `aria-expanded` y nombre accesible ("Abrir menú" o "Cerrar menú").
- Escudos con `alt=""`, porque el nombre del club ya está como texto.
- Estados con texto además del color.
- Ninguna pantalla se desborda a 360 px.

### 11.5 Hallazgos

| ID | Hallazgo | Severidad | Estado |
|---|---|---|---|
| H-01 | Los números de sección en celeste no llegaban a 4.5:1 | Media | Corregido: celeste oscurecido (5.1:1) |
| H-02 | El foco celeste no llegaba a 3:1 sobre blanco ni sobre azul | Media | Corregido: azul sobre claro, amarillo sobre azul |
| H-03 | El pie mostraba "API conectada" | Alta | Corregido: se quitó del sitio (ni siquiera en desarrollo) |
| H-04 | Las tablas anchas del panel admin podían desbordar la página en celular | Media | Corregido: se desplazan de lado |
| H-05 | El escudo era una foto JPG de baja resolución con personas de fondo | Media | Corregido: escudo oficial en SVG y WebP |
| H-06 | Falta el contacto (WhatsApp) de la academia en el pie | Baja | Corregido el 15-dic: aparece en el pie, junto a los datos de pago y en los avisos. El número se configura en el servidor |
| H-07 | La portada no tiene el filtro "¿Qué horario le toca?" del boceto P-01 | Media | **Pendiente**, fuera de VG-31: la categoría se calcula en el asistente (RF-03) |
| H-08 | El título de cada paso del asistente mostraba un marco al recibir el foco por código | Baja | Corregido |
| H-09 | Precios y planes "Por confirmar" a la vista (landing y asistente) | Alta | Corregido: solo se publican los planes con precio |
| H-10 | Nombres de nivel con dos puntos sueltos ("BÁSICO:") | Baja | Corregido |
| H-11 | "Sin cupos" repetido: en texto y en un botón gris apagado | Baja | Corregido: solo el texto, con la fila alineada |
| H-12 | Todas las pestañas del navegador decían lo mismo | Baja | Corregido: título por página ("Matrícula · Talentos AQP"); la 404 dice "Página no encontrada" |
| H-13 | Página 404 con solo un título y un enlace | Baja | Corregido: mensaje claro y botón "Volver al inicio" |
| H-14 | El admin veía "Matricular" y "Mis inscripciones", que no usa | Baja | Corregido: el admin ve "Panel administrativo" |
| H-15 | En celular el menú ocupaba dos o tres filas | Media | Corregido el 15-dic. La primera corrección no bastó: a 360 px el botón del menú seguía bajando a una segunda fila. Ahora cabe en una sola desde 320 px, medido en el navegador |
| H-16 | Sin sesión, el navegador registra un 401 en la consola al intentar renovar la sesión | Baja | Corregido: el sitio solo pide renovar la sesión si ese navegador ya la inició. Guarda una marca sin datos ni tokens; la API no cambia |

### 11.6 Validación

- **Equipo:** revisión del PR #15.
- **Propietario:** mostrarle la landing y el asistente en su celular (sección 8). Si cambia los colores o el logo, se edita solo `marca.css` y los archivos del escudo.
- **Apoderados:** prueba de RNF-06 en la Fase 3.
