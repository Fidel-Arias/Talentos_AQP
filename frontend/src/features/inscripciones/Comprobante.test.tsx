import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { apiArchivo, ErrorApi, fijarSesion, type Usuario } from '../../api/client'
import { SesionContext, type ContextoSesion } from '../auth/sesion'
import { inscripcionesApi } from './api'
import MisInscripcionesPage from './MisInscripcionesPage'
import { apiSimulada } from './mocks/api'
import ResultadoPagoPage from './ResultadoPagoPage'
import type { EstadoInscripcion, Inscripcion } from './tipos'

// VG-10: "Descargar comprobante" en Mis inscripciones y al volver de Mercado Pago.

const apoderada: Usuario = {
  id: 1,
  nombres: 'Rosa',
  apellidos: 'Quispe',
  correo: 'rosa@ejemplo.com',
  telefono: null,
  rol: 'apoderado',
}

const sesion: ContextoSesion = {
  usuario: apoderada,
  cargando: false,
  iniciarSesion: async () => apoderada,
  registrar: async () => apoderada,
  cerrarSesion: async () => {},
}

function inscripcion(id: number, estado: EstadoInscripcion): Inscripcion {
  return {
    id,
    codigo: `INS-${String(id).padStart(4, '0')}`,
    periodo: '2027',
    alumno: { nombres: 'Ana', apellidos: 'Pérez', dni_enmascarado: '7•••••12' },
    sede: 'Don Bosco',
    categoria: 'Señoritas 13–17',
    hora_inicio: '08:00',
    hora_fin: '09:30',
    plan: 'mensual',
    estado,
    nivel: null,
    dias: null,
    monto_matricula_centimos: 3000,
    monto_plan_centimos: 17000,
    monto_uniforme_centimos: 0,
    talla_uniforme: null,
    monto_total_centimos: 20000,
    fecha_inicio: '2027-03-01',
    reserva_expira_en: new Date(Date.now() + 30 * 60_000).toISOString(),
    motivo_anulacion: null,
    capturas: [],
  }
}

function renderizar(ruta: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <SesionContext value={sesion}>
        <MemoryRouter initialEntries={[ruta]}>
          <Routes>
            <Route path="/mis-inscripciones" element={<MisInscripcionesPage />} />
            <Route path="/pago/:resultado" element={<ResultadoPagoPage />} />
          </Routes>
        </MemoryRouter>
      </SesionContext>
    </QueryClientProvider>,
  )
}

let clicEnEnlace: ReturnType<typeof vi.spyOn>

beforeEach(() => {
  vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
    inscripcion(2, 'pendiente_examen'),
    inscripcion(1, 'vencida'),
  ])
  URL.createObjectURL = vi.fn(() => 'blob:comprobante')
  URL.revokeObjectURL = vi.fn()
  clicEnEnlace = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  fijarSesion(null)
})

describe('Mis inscripciones', () => {
  it('descarga el comprobante como archivo PDF', async () => {
    const pdf = new Blob(['%PDF-1.4'], { type: 'application/pdf' })
    const descargar = vi.spyOn(inscripcionesApi, 'descargarComprobante').mockResolvedValue(pdf)
    renderizar('/mis-inscripciones')

    // Solo la inscripción pagada lo ofrece; la reserva vencida no.
    const botones = await screen.findAllByRole('button', { name: 'Descargar comprobante' })
    expect(botones).toHaveLength(1)
    fireEvent.click(botones[0])

    await vi.waitFor(() => expect(clicEnEnlace).toHaveBeenCalled())
    expect(descargar).toHaveBeenCalledWith(2)
    expect(URL.createObjectURL).toHaveBeenCalledWith(pdf)
    const enlace = clicEnEnlace.mock.contexts[0] as HTMLAnchorElement
    expect(enlace.download).toBe('comprobante-INS-0002.pdf')
  })

  it('muestra el error si no se puede descargar', async () => {
    vi.spyOn(inscripcionesApi, 'descargarComprobante').mockRejectedValue(
      new ErrorApi(403, { codigo: 'NO_AUTORIZADO', mensaje: 'No puedes ver esta inscripción.' }),
    )
    renderizar('/mis-inscripciones')

    fireEvent.click(await screen.findByRole('button', { name: 'Descargar comprobante' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('No puedes ver esta inscripción.')
    expect(clicEnEnlace).not.toHaveBeenCalled()
  })
})

describe('Resultado del pago', () => {
  it('ofrece el comprobante al volver de Mercado Pago', async () => {
    renderizar('/pago/exito?external_reference=INS-0002')
    expect(await screen.findByRole('button', { name: 'Descargar comprobante' })).toBeEnabled()
    expect(screen.getByText('Código de inscripción: INS-0002')).toBeInTheDocument()
  })

  it('no lo ofrece si el pago falló y la inscripción sigue sin pagar', async () => {
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      inscripcion(2, 'pendiente_pago'),
    ])
    renderizar('/pago/error?external_reference=INS-0002')
    expect(await screen.findByText('Código de inscripción: INS-0002')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Descargar comprobante' })).toBeNull()
  })
})

describe('Petición del archivo', () => {
  it('envía el token de sesión y devuelve el PDF', async () => {
    const fetch = vi.fn(async () => new Response('%PDF-1.4', { status: 200 }))
    vi.stubGlobal('fetch', fetch)
    fijarSesion({
      access_token: 'token-de-prueba',
      token_type: 'bearer',
      expires_in: 900,
      usuario: apoderada,
    })

    const archivo = await apiArchivo('/inscripciones/7/comprobante')

    expect(await archivo.text()).toBe('%PDF-1.4')
    const [url, opciones] = fetch.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/v1/inscripciones/7/comprobante')
    expect(new Headers(opciones.headers).get('Authorization')).toBe('Bearer token-de-prueba')
  })

  it('con datos simulados pide el comprobante de ejemplo del backend', async () => {
    const fetch = vi.fn(async () => new Response('%PDF-1.4', { status: 200 }))
    vi.stubGlobal('fetch', fetch)

    await apiSimulada.descargarComprobante(7)

    expect((fetch.mock.calls[0] as unknown as [string])[0]).toBe(
      '/api/v1/inscripciones/comprobante/ejemplo',
    )
  })
})
