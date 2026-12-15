// Uso (sin Docker, contra una base propia, no la de producción):
//   1. createdb talentos_carga; DATABASE_URL=...talentos_carga alembic upgrade head
//   2. python -m app.modules.inscripciones.cargar_periodo --inicio 2027-03-01 --corte 2027-03-01
//   3. Ocupar 15 de los 30 cupos de Don Bosco 13–17 M-J-S (tests/ayudas.py: llenar(...)).
//   4. uvicorn app.main:app --port 8010 (un proceso, como en producción) y crear el admin
//      admin@carga-talentos.pe / Carga12345 con rol admin.
//   5. k6 run -e CAPTURA=/ruta/a/una/captura.jpg tests/carga/estabilidad.js
// Prueba de estabilidad de Talentos AQP (k6) sobre una API local de un solo proceso,
// como en producción. Los escenarios siguen los casos de uso de 01-perfil-proyecto.md:
//   consulta      CU-01 Consultar oferta y cupos (público)         → RNF-01: p95 < 2 s, 50 usuarios
//   setup         Acceso: registro e inicio de sesión (PLAN.md §3)
//   flujo         CU-02 Registrar inscripción → CU-05 pagar por Yape y subir la captura (C-17)
//   admin         CU-08 Consultar inscritos (filtro con captura) → CU-05 ver captura y registrar pago
//   concurrencia  CU-02 con 100 inscripciones a la vez por 15 cupos → RNF-02: cero sobrecupos
// CU-03 y CU-04 (Mercado Pago) no se prueban: están apagados por el cambio C-17.
import http from 'k6/http'
import { check, sleep } from 'k6'
import { Counter, Trend } from 'k6/metrics'
import exec from 'k6/execution'

const API = __ENV.API || 'http://127.0.0.1:8010/api/v1'
const URL = `${API}/inscripciones`
const CAPTURA = open(__ENV.CAPTURA, 'b')
const N_CONCURRENCIA = 100
const N_FLUJO = 50
const CLAVE = 'Carga12345'
const JSON_H = { 'Content-Type': 'application/json' }

const reservas = new Counter('rnf02_reservas_201')
const agotados = new Counter('rnf02_cupo_agotado_409')
const otrosConcurrencia = new Counter('rnf02_otras_respuestas')
const pagosRegistrados = new Counter('cu05_pagos_registrados')
const tiempoSubida = new Trend('cu05_subida_captura_ms', true)

export const options = {
  setupTimeout: '300s',
  scenarios: {
    concurrencia: {
      executor: 'per-vu-iterations', exec: 'concurrencia',
      vus: N_CONCURRENCIA, iterations: 1, startTime: '0s', maxDuration: '60s',
    },
    consulta: {
      executor: 'constant-vus', exec: 'consulta', vus: 50, duration: '3m', startTime: '20s',
    },
    flujo: {
      executor: 'per-vu-iterations', exec: 'flujo',
      vus: 10, iterations: N_FLUJO / 10, startTime: '25s', maxDuration: '3m',
    },
    admin: {
      executor: 'constant-vus', exec: 'admin', vus: 2, duration: '2m50s', startTime: '30s',
    },
  },
  thresholds: {
    // RNF-01: páginas de consulta e inscripción < 2 s (p95) con 50 usuarios concurrentes.
    'http_req_duration{caso:consulta}': ['p(95)<2000'],
    'http_req_duration{caso:inscripcion}': ['p(95)<2000'],
    'http_req_failed{caso:consulta}': ['rate<0.01'],
    // RNF-02: exactamente 15 reservas, el resto rechazadas con CUPO_AGOTADO, ninguna otra.
    rnf02_reservas_201: ['count==15'],
    rnf02_cupo_agotado_409: ['count==85'],
    rnf02_otras_respuestas: ['count==0'],
    checks: ['rate>0.99'],
  },
}

const cabecera = (token) => ({ headers: { ...JSON_H, Authorization: `Bearer ${token}` } })

function registrarYEntrar(correos) {
  const tokens = []
  for (let i = 0; i < correos.length; i += 10) {
    const lote = correos.slice(i, i + 10)
    http.batch(lote.map((correo) => ['POST', `${API}/auth/registro`, JSON.stringify({
      correo, contrasena: CLAVE, nombres: 'Madre', apellidos: 'De Prueba', telefono: '987654321',
    }), { headers: JSON_H, tags: { caso: 'registro' } }]))
    const entradas = http.batch(lote.map((correo) => ['POST', `${API}/auth/login`,
      JSON.stringify({ correo, contrasena: CLAVE }), { headers: JSON_H, tags: { caso: 'login' } }]))
    entradas.forEach((r) => {
      check(r, { 'Acceso: login 200': (x) => x.status === 200 })
      tokens.push(r.json('access_token'))
    })
  }
  return tokens
}

export function setup() {
  const sello = Date.now()
  const correos = (prefijo, n) =>
    Array.from({ length: n }, (_, i) => `${prefijo}${i}.${sello}@carga-talentos.pe`)
  const admin = http.post(`${API}/auth/login`,
    JSON.stringify({ correo: 'admin@carga-talentos.pe', contrasena: CLAVE }), { headers: JSON_H })
  return {
    concurrencia: registrarYEntrar(correos('rnf02-', N_CONCURRENCIA)),
    flujo: registrarYEntrar(correos('flujo-', N_FLUJO)),
    admin: admin.json('access_token'),
    dni: 70000000 + (sello % 900000) * 10,
  }
}

function cuerpo(dni, franja, nivel) {
  return JSON.stringify({
    alumno: { nombres: 'Ana Lucía', apellidos: 'Pérez Quispe', dni: String(dni),
      fecha_nacimiento: '2013-05-10', sexo: 'F' },
    franja_id: franja, nivel_id: nivel, plan: 'mensual',
    consentimiento: { parentesco: 'madre', declara_representacion: true, version: '2027-01' },
  })
}

// RNF-02: todos a la vez por los 15 cupos que quedan en Don Bosco 13–17, M-J-S (Básico).
export function concurrencia(datos) {
  const i = exec.scenario.iterationInTest // 0..99, único en el escenario
  const r = http.post(URL, cuerpo(datos.dni + i, 1, 1),
    { ...cabecera(datos.concurrencia[i]), tags: { caso: 'concurrencia' } })
  if (r.status === 201) reservas.add(1)
  else if (r.status === 409 && r.json('codigo') === 'CUPO_AGOTADO') agotados.add(1)
  else { otrosConcurrencia.add(1); console.error(`RNF-02 inesperado ${r.status} ${r.body}`) }
}

// CU-01: la familia mira la oferta y las sugerencias sin iniciar sesión.
export function consulta() {
  const t = { tags: { caso: 'consulta' } }
  const r = http.batch([
    ['GET', `${URL}/oferta`, null, t],
    ['GET', `${URL}/sitio`, null, t],
    ['GET', `${URL}/oferta/sugerencias?fecha_nacimiento=2013-05-10&sexo=F`, null, t],
  ])
  check(r[0], { 'CU-01 oferta 200': (x) => x.status === 200 && x.json('franjas') !== null })
  check(r[2], { 'CU-01 sugerencias 200': (x) => x.status === 200 })
  sleep(1 + Math.random() * 2)
}

// CU-02 → CU-05: inscribirse en Cayma 13–17, ver cómo pagar, subir la captura y revisarla.
export function flujo(datos) {
  const n = exec.scenario.iterationInTest // 0..49, único en el escenario
  const token = datos.flujo[n]
  const h = cabecera(token)
  const nivel = n % 2 === 0 ? 1 : 3 // Básico → M-J-S, Avanzado → L-M-V (30 cupos cada uno)

  const oferta = http.get(`${URL}/oferta`, { tags: { caso: 'inscripcion' } })
  check(oferta, { 'CU-02 oferta': (x) => x.status === 200 })
  sleep(1)
  const creada = http.post(URL, cuerpo(datos.dni + 1000 + n, 4, nivel),
    { ...h, tags: { caso: 'inscripcion' } })
  if (!check(creada, { 'CU-02 inscripción 201': (x) => x.status === 201 })) {
    console.error(`CU-02 ${creada.status} ${creada.body}`)
    return
  }
  const id = creada.json('id')
  check(creada, { 'CU-02 queda pendiente_pago': (x) => x.json('estado') === 'pendiente_pago' })

  const pago = http.get(`${URL}/pago-manual`, { ...h, tags: { caso: 'inscripcion' } })
  check(pago, { 'CU-05 datos de Yape': (x) => x.status === 200 && x.json('yape') !== null })
  sleep(2) // yapea en su celular

  const subida = http.post(`${URL}/${id}/capturas`, CAPTURA, {
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'image/jpeg' },
    tags: { caso: 'captura' },
  })
  tiempoSubida.add(subida.timings.duration)
  check(subida, {
    'CU-05 captura 201': (x) => x.status === 201,
    'CU-05 la inscripción trae la captura': (x) => x.status === 201 && x.json('capturas').length === 1,
  })
  if (subida.status !== 201) { console.error(`CU-05 ${subida.status} ${subida.body}`); return }

  const capturaId = subida.json('capturas')[0].id
  const imagen = http.get(`${URL}/${id}/capturas/${capturaId}`, { ...h, tags: { caso: 'captura' } })
  check(imagen, {
    'CU-05 la captura se guardó en WebP': (x) =>
      x.status === 200 && x.headers['Content-Type'] === 'image/webp',
    'CU-05 la captura pesa menos que la original': (x) =>
      Number(x.headers['Content-Length']) < CAPTURA.byteLength,
  })
  const mias = http.get(URL, { ...h, tags: { caso: 'inscripcion' } })
  check(mias, { 'CU-02 mis inscripciones': (x) => x.status === 200 && x.json().length === 1 })
  sleep(1)
}

// CU-08 → CU-05: la secretaria filtra las capturas sin registrar, mira la imagen y registra el pago.
export function admin(datos) {
  const h = cabecera(datos.admin)
  const lista = http.get(`${URL}/admin/inscripciones?con_captura=true`, { ...h, tags: { caso: 'admin' } })
  check(lista, { 'CU-08 lista con captura': (x) => x.status === 200 })
  const items = lista.status === 200 ? lista.json('items') : []
  if (items.length === 0) { sleep(3); return }
  const ins = items[0]
  const imagen = http.get(`${URL}/admin/inscripciones/${ins.id}/capturas/${ins.capturas[0].id}`,
    { ...h, tags: { caso: 'admin' } })
  check(imagen, { 'CU-05 admin ve la captura': (x) => x.status === 200 })
  sleep(2) // coteja en la app de Yape
  const pago = http.post(`${URL}/admin/inscripciones/${ins.id}/pago-manual`, JSON.stringify({
    medio: 'yape_directo',
    numero_operacion: String(10000000 + ins.id),
    fecha_operacion: new Date(Date.now() - 5 * 3600 * 1000).toISOString().slice(0, 10), // Lima
    monto_centimos: ins.monto_total_centimos,
  }), { ...h, tags: { caso: 'admin' } })
  // 409 si el otro admin ya lo registró en el mismo instante: también es correcto.
  check(pago, { 'CU-05 pago registrado (o ya registrado)': (x) => x.status === 200 || x.status === 409 })
  if (pago.status === 200) pagosRegistrados.add(1)
  sleep(1)
}
