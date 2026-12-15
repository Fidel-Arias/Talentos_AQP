import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi, type Usuario } from '../../api/client'
import { SesionContext, type ContextoSesion } from '../auth/sesion'
import { inscripcionesApi } from './api'
import InscripcionPage from './InscripcionPage'
import MisInscripcionesPage from './MisInscripcionesPage'
import { apiSimulada, reiniciarSimulacion } from './mocks/api'

const apoderada: Usuario = {
  id: 1,
  nombres: 'Rosa',
  apellidos: 'Quispe',
  correo: 'rosa@ejemplo.com',
  telefono: '987654321',
  rol: 'apoderado',
}

const sesion: ContextoSesion = {
  usuario: apoderada,
  cargando: false,
  iniciarSesion: async () => apoderada,
  registrar: async () => apoderada,
  cerrarSesion: async () => {},
}

function renderizar(elemento: React.ReactNode, ruta = '/matricula?franja=1') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <SesionContext value={sesion}>
        <MemoryRouter initialEntries={[ruta]}>{elemento}</MemoryRouter>
      </SesionContext>
    </QueryClientProvider>,
  )
}

const escribir = (etiqueta: string, valor: string) =>
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } })

async function completarPasoAlumno(dni = '71234512') {
  await screen.findByRole('heading', { name: 'Datos del alumno' })
  escribir('Nombres', 'Ana Lucía')
  escribir('Apellidos', 'Pérez Quispe')
  escribir('DNI', dni)
  escribir('Fecha de nacimiento', '2013-05-10') // 13 años al 01/03/2027
  fireEvent.click(screen.getByLabelText('Mujer'))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
}

async function completarHastaReservar(dni?: string) {
  await completarPasoAlumno(dni)
  await screen.findByRole('heading', { name: 'Horario y plan' })
  // La franja 1 llega preseleccionada desde la oferta (?franja=1).
  expect(await screen.findByLabelText(/08:00–09:30/)).toBeChecked()
  fireEvent.click(screen.getByLabelText(/Mensual/))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
  await screen.findByRole('heading', { name: 'Consentimiento de datos personales' })
  expect(screen.getByText(/rosa@ejemplo.com/)).toBeInTheDocument() // datos de la cuenta
  fireEvent.change(screen.getByLabelText('Soy su'), { target: { value: 'madre' } })
  fireEvent.click(screen.getByLabelText(/Declaro ser su representante legal/))
  fireEvent.click(screen.getByRole('button', { name: 'Reservar cupo' }))
}

describe('InscripcionPage', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
    reiniciarSimulacion()
  })

  it('valida que el DNI tenga 8 dígitos y solo acepta números', async () => {
    renderizar(<InscripcionPage />)
    await screen.findByRole('heading', { name: 'Datos del alumno' })

    escribir('DNI', '12a34')
    expect(screen.getByLabelText('DNI')).toHaveValue('1234')
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))

    expect(screen.getByText('El DNI tiene 8 dígitos.')).toBeInTheDocument()
    expect(screen.getByLabelText('DNI')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('heading', { name: 'Datos del alumno' })).toBeInTheDocument()
  })

  it('muestra la categoría según la edad y rechaza edades fuera de rango', async () => {
    renderizar(<InscripcionPage />)
    await screen.findByRole('heading', { name: 'Datos del alumno' })
    escribir('Fecha de nacimiento', '2013-05-10')
    fireEvent.click(screen.getByLabelText('Mujer'))
    expect(screen.getByRole('status')).toHaveTextContent('Señoritas 13–17')

    escribir('Fecha de nacimiento', '2024-01-01')
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    expect(screen.getByText(/de 5 a 17 años/)).toBeInTheDocument()
  })

  it('completa los pasos y muestra el resumen con el monto del servidor y la reserva', async () => {
    const asignar = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign: asignar })
    renderizar(<InscripcionPage />)

    await completarHastaReservar()

    await screen.findByRole('heading', { name: 'Resumen y pago' })
    expect(screen.getByText('S/ 200.00', { selector: 'dd' })).toBeInTheDocument()
    expect(screen.getByText(/Cupo reservado: quedan/)).toHaveTextContent(/(29:5\d|30:00)/)
    expect(screen.getByText(/DNI 7•••••12/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Pagar S/ 200.00' }))
    await vi.waitFor(() => expect(asignar).toHaveBeenCalledWith('/pago/exito?external_reference=1'))
  })

  it('ante CUPO_AGOTADO vuelve al paso de horario con un mensaje claro', async () => {
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(409, { codigo: 'CUPO_AGOTADO', mensaje: 'La franja ya no tiene cupos.' }),
    )
    renderizar(<InscripcionPage />)

    await completarHastaReservar()

    expect(await screen.findByRole('heading', { name: 'Horario y plan' })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Esta franja se llenó hace un momento')
    expect(screen.getByLabelText(/08:00–09:30/)).not.toBeChecked()
  })

  it('ante CATEGORIA_INCOMPATIBLE vuelve al paso de horario', async () => {
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(422, { codigo: 'CATEGORIA_INCOMPATIBLE', mensaje: 'x' }),
    )
    renderizar(<InscripcionPage />)
    await completarHastaReservar()
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Esta franja no corresponde a la edad del alumno',
    )
    expect(screen.getByRole('heading', { name: 'Horario y plan' })).toBeInTheDocument()
  })

  it('ante MATRICULA_DUPLICADA ofrece ir a Mis inscripciones', async () => {
    // La API simulada responde MATRICULA_DUPLICADA si el DNI ya tiene una inscripción activa.
    await apiSimulada.crearInscripcion({
      alumno: {
        nombres: 'Ana',
        apellidos: 'Pérez',
        dni: '71234512',
        fecha_nacimiento: '2013-05-10',
        sexo: 'F',
      },
      franja_id: 4,
      plan: 'mensual',
      consentimiento: { parentesco: 'madre', declara_representacion: true, version: '2027-01' },
    })
    renderizar(<InscripcionPage />)

    await completarHastaReservar('71234512')

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('Este alumno ya tiene una inscripción activa')
    expect(screen.getByRole('link', { name: 'Ver mis inscripciones' })).toHaveAttribute(
      'href',
      '/mis-inscripciones',
    )
    expect(
      screen.getByRole('heading', { name: 'Consentimiento de datos personales' }),
    ).toBeVisible()
  })
})

describe('MisInscripcionesPage', () => {
  afterEach(() => reiniciarSimulacion())

  it('lista las inscripciones con su estado y la reserva pendiente', async () => {
    await apiSimulada.crearInscripcion({
      alumno: {
        nombres: 'Luis',
        apellidos: 'Pérez',
        dni: '71234599',
        fecha_nacimiento: '2019-01-01',
        sexo: 'M',
      },
      franja_id: 5,
      plan: 'mensual',
      consentimiento: { parentesco: 'padre', declara_representacion: true, version: '2027-01' },
    })
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    expect(await screen.findByRole('heading', { name: 'Luis Pérez' })).toBeInTheDocument()
    expect(screen.getByText(/Falta pagar · reserva hasta/)).toBeInTheDocument()
    expect(screen.getByText(/Cupo reservado: quedan/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Pagar S/ 200.00' })).toBeInTheDocument()
  })

  it('indica cuando aún no hay inscripciones', async () => {
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')
    expect(await screen.findByText(/Todavía no has inscrito/)).toBeInTheDocument()
  })
})
