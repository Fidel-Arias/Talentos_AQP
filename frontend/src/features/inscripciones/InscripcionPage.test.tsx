import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ErrorApi, type Usuario } from '../../api/client'
import { SesionContext, type ContextoSesion } from '../auth/sesion'
import { inscripcionesApi } from './api'
import { ENLACE_GRUPO_WHATSAPP } from './GrupoWhatsapp'
import InscripcionPage from './InscripcionPage'
import MisInscripcionesPage from './MisInscripcionesPage'
import { apiSimulada, reiniciarSimulacion } from './mocks/api'
import { ofertaSimulada } from './mocks/oferta'
import type { DatosPagoManual, EstadoInscripcion, Inscripcion, Sitio } from './tipos'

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

async function completarPasoAlumno(dni = '71234512', nacimiento = '2013-05-10') {
  await screen.findByRole('heading', { name: 'Datos del alumno' })
  escribir('Nombres', 'Ana Lucía')
  escribir('Apellidos', 'Pérez Quispe')
  escribir('DNI', dni)
  escribir('Fecha de nacimiento', nacimiento) // por defecto, 13 años al 01/03/2027
  fireEvent.click(screen.getByLabelText('Mujer'))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
}

async function completarHastaReservar(dni?: string, compraUniforme = false) {
  await completarPasoAlumno(dni)
  await screen.findByRole('heading', { name: 'Horario y plan' })
  // La franja 1 llega preseleccionada desde la oferta (?franja=1).
  expect(await screen.findByLabelText(/08:00–09:30/)).toBeChecked()
  fireEvent.click(screen.getByLabelText(/Básico/))
  fireEvent.click(screen.getByLabelText(/Mensual/))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
  await screen.findByRole('heading', { name: 'Consentimiento de datos personales' })
  expect(screen.getByText(/rosa@ejemplo.com/)).toBeInTheDocument() // datos de la cuenta
  fireEvent.change(screen.getByLabelText('Soy su'), { target: { value: 'madre' } })
  fireEvent.click(screen.getByLabelText(/Declaro ser su representante legal/))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
  await screen.findByRole('heading', { name: '¿El alumno ya tiene el uniforme?' })
  fireEvent.click(
    screen.getByLabelText(compraUniforme ? /No, quiero comprarlo/ : /Sí, ya lo tiene/),
  )
  if (compraUniforme) fireEvent.click(screen.getByLabelText('14'))
  expect(screen.getByText('Si no pagas hoy, no se reserva tu cupo')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Reservar cupo' }))
}

const SIN_LINEA: DatosPagoManual = {
  titular: 'Academia de ejemplo',
  yape: '900000000',
  banco: null,
  cuenta: null,
  cci: null,
  pago_en_linea: false,
}

const VENCIDA: Inscripcion = {
  id: 9,
  codigo: 'INS-0009',
  periodo: '2027',
  alumno: { nombres: 'Luis', apellidos: 'Pérez', dni_enmascarado: '7•••••99' },
  sede: 'Don Bosco',
  categoria: 'Niños 6–9',
  hora_inicio: '08:00',
  hora_fin: '09:30',
  plan: 'mensual',
  estado: 'vencida',
  nivel: null,
  dias: null,
  monto_matricula_centimos: 3500,
  monto_plan_centimos: 17500,
  monto_uniforme_centimos: 0,
  talla_uniforme: null,
  monto_total_centimos: 21000,
  fecha_inicio: '2027-03-01',
  reserva_expira_en: '2027-02-01T10:00:00Z',
  motivo_anulacion: null,
  capturas: [],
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
    expect(screen.getByText(/desde los 6 años/)).toBeInTheDocument()
  })

  it('con 5 años aún no hay categoría: la más chica es de 6', async () => {
    renderizar(<InscripcionPage />)
    await screen.findByRole('heading', { name: 'Datos del alumno' })
    escribir('Fecha de nacimiento', '2022-01-01') // 5 años al 01/03/2027
    fireEvent.click(screen.getByLabelText('Hombre'))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    expect(screen.getByText(/desde los 6 años/)).toBeInTheDocument()
    // Con 6 años, sí.
    escribir('Fecha de nacimiento', '2021-03-01')
    expect(screen.getByRole('status')).toHaveTextContent('Niños 6–9')
  })

  it('la edad mínima sale de la categoría más chica de la oferta', async () => {
    const oferta = ofertaSimulada()
    oferta.categorias = oferta.categorias.map((c) =>
      c.nombre === 'Niños 6–9' || c.nombre === 'Niños 6–11' ? { ...c, edad_min: 5 } : c,
    )
    vi.spyOn(inscripcionesApi, 'obtenerOferta').mockResolvedValue(oferta)
    renderizar(<InscripcionPage />)
    await completarPasoAlumno('71234512', '2022-01-01') // 5 años al 01/03/2027
    expect(await screen.findByRole('heading', { name: 'Horario y plan' })).toBeInTheDocument()
  })

  it('con 18 años o más se inscribe él mismo (noche)', async () => {
    renderizar(<InscripcionPage />)
    await screen.findByRole('heading', { name: 'Datos del alumno' })
    escribir('Nombres', 'José')
    escribir('Apellidos', 'Quispe')
    escribir('DNI', '71234512')
    escribir('Fecha de nacimiento', '2000-01-01')
    fireEvent.click(screen.getByLabelText('Hombre'))
    expect(screen.getByRole('status')).toHaveTextContent('Varones y damas mayores')
    expect(screen.getByRole('status')).toHaveTextContent(
      'Varones (todas las edades) y damas desde 18 años',
    )

    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    expect(await screen.findByRole('heading', { name: 'Horario y plan' })).toBeInTheDocument()
  })

  it('completa los pasos y muestra el resumen con el monto del servidor y la reserva', async () => {
    const asignar = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign: asignar })
    renderizar(<InscripcionPage />)

    await completarHastaReservar()

    await screen.findByRole('heading', { name: 'Resumen y pago' })
    expect(screen.getByText('S/ 210.00', { selector: 'dd' })).toBeInTheDocument()
    expect(screen.getByText('Si no pagas, no se reserva tu cupo')).toBeInTheDocument()
    expect(screen.getByText(/^hoy .*, 11:59 p\. m\.$/)).toBeInTheDocument()
    expect(screen.getByText(/DNI 7•••••12/)).toBeInTheDocument()

    fireEvent.click(await screen.findByRole('button', { name: 'Pagar S/ 210.00' }))
    await vi.waitFor(() => expect(asignar).toHaveBeenCalledWith('/pago/exito?external_reference=1'))
  })

  it('sin uniforme suma su precio y lo detalla en el resumen', async () => {
    const crear = vi.spyOn(inscripcionesApi, 'crearInscripcion')
    renderizar(<InscripcionPage />)
    await completarHastaReservar('71234512', true)

    await screen.findByRole('heading', { name: 'Resumen y pago' })
    expect(crear).toHaveBeenCalledWith(expect.objectContaining({ talla_uniforme: '14' }))
    expect(screen.getByText('Compra de uniforme (talla 14)').nextElementSibling).toHaveTextContent(
      'S/ 90.00',
    )
    expect(screen.getByText('S/ 300.00', { selector: 'dd' })).toBeInTheDocument()
  })

  it('pregunta por el uniforme sin marcar nada y muestra el total al elegir', async () => {
    const crear = vi.spyOn(inscripcionesApi, 'crearInscripcion')
    renderizar(<InscripcionPage />)
    await completarPasoAlumno()
    await screen.findByRole('heading', { name: 'Horario y plan' })
    fireEvent.click(await screen.findByLabelText(/Mensual/))
    fireEvent.click(screen.getByLabelText(/Básico/))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    await screen.findByRole('heading', { name: 'Consentimiento de datos personales' })
    fireEvent.change(screen.getByLabelText('Soy su'), { target: { value: 'madre' } })
    fireEvent.click(screen.getByLabelText(/Declaro ser su representante legal/))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    await screen.findByRole('heading', { name: '¿El alumno ya tiene el uniforme?' })

    // Sin elegir no se reserva.
    fireEvent.click(screen.getByRole('button', { name: 'Reservar cupo' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Elige una opción')
    expect(crear).not.toHaveBeenCalled()

    const total = () => screen.getByText('Total a pagar').nextElementSibling
    fireEvent.click(screen.getByLabelText(/No, quiero comprarlo/))
    expect(total()).toHaveTextContent('S/ 300.00')
    // Con uniforme hace falta la talla.
    expect(screen.getByText(/una talla más grande/)).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Talla del uniforme' })).toHaveTextContent(
      '121416SMLXL',
    )
    fireEvent.click(screen.getByRole('button', { name: 'Reservar cupo' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Elige una talla')
    expect(crear).not.toHaveBeenCalled()
    fireEvent.click(screen.getByLabelText(/Sí, ya lo tiene/))
    expect(total()).toHaveTextContent('S/ 210.00')
    expect(screen.queryByText('Talla del uniforme')).not.toBeInTheDocument()

    // Al volver atrás no se pierde el consentimiento ya aceptado.
    fireEvent.click(screen.getByRole('button', { name: 'Atrás' }))
    expect(screen.getByLabelText('Soy su')).toHaveValue('madre')
    expect(screen.getByLabelText(/Declaro ser su representante legal/)).toBeChecked()
  })

  it('al subir la captura deja de pedir el pago y guarda el cupo mientras se revisa', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    const { container } = renderizar(<InscripcionPage />)
    await completarHastaReservar()
    await screen.findByText('Si no pagas, no se reserva tu cupo')
    await screen.findByText('Elegir captura')

    const foto = new File(['x'], 'yape.png', { type: 'image/png' })
    fireEvent.change(container.querySelector('input[type=file]')!, { target: { files: [foto] } })
    fireEvent.click(await screen.findByRole('button', { name: 'Enviar captura' }))

    expect(await screen.findByText('Recibimos tu captura')).toBeInTheDocument()
    expect(screen.queryByText('Si no pagas, no se reserva tu cupo')).not.toBeInTheDocument()
  })

  it('sin pago en línea el resumen no ofrece Pagar y muestra los datos manuales abiertos', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    renderizar(<InscripcionPage />)

    await completarHastaReservar()

    await screen.findByRole('heading', { name: 'Resumen y pago' })
    expect(await screen.findByText('900 000 000')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
    expect(screen.queryByText(/Mercado Pago/)).not.toBeInTheDocument()
  })

  it('pide el nivel y muestra los cupos de sus días', async () => {
    const crear = vi.spyOn(inscripcionesApi, 'crearInscripcion')
    renderizar(<InscripcionPage />)
    await completarPasoAlumno()
    await screen.findByRole('heading', { name: 'Horario y plan' })
    fireEvent.click(await screen.findByLabelText(/Mensual/))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Elige el nivel del alumno.')
    // Sin nivel, los cupos de un grupo de días (6), no el total de la franja (12).
    expect(screen.getByLabelText(/08:00–09:30/)).toHaveAccessibleName(/hasta 6 cupos/)

    fireEvent.click(screen.getByLabelText(/Avanzado/))
    expect(screen.getByText(/Entrena lunes, miércoles y viernes/)).toBeInTheDocument()
    // Franja 1 de la simulación: 12 cupos, 6 por grupo de días.
    expect(screen.getByLabelText(/08:00–09:30/)).toHaveAccessibleName(/6 cupos/)
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
    await screen.findByRole('heading', { name: 'Consentimiento de datos personales' })
    expect(crear).not.toHaveBeenCalled()
  })

  it('ante CUPO_AGOTADO vuelve al paso de horario con un mensaje claro', async () => {
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(409, { codigo: 'CUPO_AGOTADO', mensaje: 'La franja ya no tiene cupos.' }),
    )
    renderizar(<InscripcionPage />)

    await completarHastaReservar()

    expect(await screen.findByRole('heading', { name: 'Horario y plan' })).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('Esta franja se llenó para ese nivel')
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
      nivel_id: 1,
      plan: 'mensual',
      talla_uniforme: null,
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
    expect(screen.getByRole('heading', { name: '¿El alumno ya tiene el uniforme?' })).toBeVisible()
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
      nivel_id: 1,
      plan: 'mensual',
      talla_uniforme: null,
      consentimiento: { parentesco: 'padre', declara_representacion: true, version: '2027-01' },
    })
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    expect(await screen.findByRole('heading', { name: 'Luis Pérez' })).toBeInTheDocument()
    expect(screen.getByText(/Falta pagar · reserva hasta/)).toBeInTheDocument()
    expect(screen.getByText('Si no pagas, no se reserva tu cupo')).toBeInTheDocument()
    expect(await screen.findByRole('button', { name: 'Pagar S/ 210.00' })).toBeInTheDocument()
  })

  it('indica cuando aún no hay inscripciones', async () => {
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')
    expect(await screen.findByText(/Todavía no has inscrito/)).toBeInTheDocument()
  })

  it('vencida con pago manual configurado avisa que no se inscriba ni pague otra vez', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([VENCIDA])
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    const aviso = await screen.findByText(/Si ya pagaste/)
    expect(aviso).toHaveTextContent(/no te inscribas ni pagues otra vez/i)
    expect(aviso).toHaveTextContent(/comunícate con la academia/i)
    expect(aviso).toHaveTextContent('INS-0009')
    const enlace = screen.getByRole('link', { name: 'Volver a inscribir' })
    expect(aviso.compareDocumentPosition(enlace) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('vencida sin pago manual configurado no cambia', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue({
      ...SIN_LINEA,
      yape: null,
      titular: null,
    })
    const pedir = vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([VENCIDA])
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    expect(await screen.findByRole('link', { name: 'Volver a inscribir' })).toBeInTheDocument()
    await vi.waitFor(() => expect(pedir).toHaveBeenCalled())
    expect(screen.queryByText(/Si ya pagaste/)).not.toBeInTheDocument()
  })

  it('pendiente sin pago en línea no ofrece Pagar y muestra los datos manuales', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([
      {
        ...VENCIDA,
        estado: 'pendiente_pago',
        reserva_expira_en: new Date(Date.now() + 6e5).toISOString(),
      },
    ])
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    expect(await screen.findByText('900 000 000')).toBeVisible()
    expect(screen.queryByRole('button', { name: /Pagar/ })).not.toBeInTheDocument()
  })
})

describe('Grupo de WhatsApp en Mis inscripciones', () => {
  afterEach(() => vi.restoreAllMocks())

  const CAPTURA = { id: 1, subida_en: '2026-12-15T23:40:00Z', repetida: false }
  const abrir = async (...estados: EstadoInscripcion[]) => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue(
      estados.map((estado, i) => ({ ...VENCIDA, id: i + 1, estado, capturas: [CAPTURA] })),
    )
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')
    await screen.findAllByRole('heading', { name: 'Luis Pérez' })
  }

  it.each<EstadoInscripcion>(['pendiente_pago', 'vencida', 'anulada'])(
    'en %s no se muestra, aunque ya se haya subido la captura',
    async (estado) => {
      await abrir(estado)
      expect(screen.queryByRole('heading', { name: 'Únete al grupo de WhatsApp' })).toBeNull()
      expect(screen.queryByRole('link', { name: 'Unirme al grupo' })).toBeNull()
    },
  )

  it.each<EstadoInscripcion>(['pendiente_examen', 'matriculada', 'en_revision'])(
    'en %s, con el pago confirmado, muestra el QR y el enlace',
    async (estado) => {
      await abrir(estado)
      expect(
        screen.getByRole('heading', { name: 'Únete al grupo de WhatsApp' }),
      ).toBeInTheDocument()
      expect(
        screen.getByRole('img', { name: /Código QR para unirse al grupo de WhatsApp/ }),
      ).toBeInTheDocument()
      const enlace = screen.getByRole('link', { name: 'Unirme al grupo' })
      expect(enlace).toHaveAttribute('href', ENLACE_GRUPO_WHATSAPP)
      expect(enlace).toHaveAttribute('target', '_blank')
      expect(enlace).toHaveAttribute('rel', 'noopener noreferrer')
    },
  )

  it('con varios alumnos basta un pago confirmado y se muestra una sola vez', async () => {
    await abrir('pendiente_pago', 'pendiente_examen', 'matriculada')
    expect(screen.getAllByRole('link', { name: 'Unirme al grupo' })).toHaveLength(1)
  })
})

describe('Contacto por WhatsApp en la inscripción', () => {
  afterEach(() => {
    vi.restoreAllMocks()
    reiniciarSimulacion()
  })

  const SITIO: Sitio = { whatsapp: '51900000000', pago_en_linea: false, pago_manual: true }
  const textoDe = (enlace: HTMLElement) =>
    new URL(enlace.getAttribute('href')!).searchParams.get('text')

  it('la reserva vencida de quien ya pagó ofrece escribir con el código', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerDatosPagoManual').mockResolvedValue(SIN_LINEA)
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    vi.spyOn(inscripcionesApi, 'listarInscripciones').mockResolvedValue([VENCIDA])
    renderizar(<MisInscripcionesPage />, '/mis-inscripciones')

    const aviso = await screen.findByText(/Si ya pagaste/)
    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(textoDe(enlace)).toContain('INS-0009')
    expect(textoDe(enlace)).not.toMatch(/Luis|Pérez/)
    expect(aviso.compareDocumentPosition(enlace) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('ALUMNO_YA_REGISTRADO ofrece escribir sin incluir el DNI', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(409, { codigo: 'ALUMNO_YA_REGISTRADO', mensaje: 'x' }),
    )
    renderizar(<InscripcionPage />)
    await completarHastaReservar('71234512')

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('Comunícate con la academia')
    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(alerta).toContainElement(enlace)
    expect(enlace.getAttribute('href')).not.toContain('71234512')
    expect(textoDe(enlace)).toMatch(/^Hola/)
  })

  it('CONSENTIMIENTO_NO_CORRESPONDE ofrece escribir a la academia', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(422, { codigo: 'CONSENTIMIENTO_NO_CORRESPONDE', mensaje: 'x' }),
    )
    renderizar(<InscripcionPage />)
    await completarHastaReservar('71234512')

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('no corresponde a la edad')
    const enlace = await screen.findByRole('link', { name: 'Escribir por WhatsApp' })
    expect(alerta).toContainElement(enlace)
    expect(enlace.getAttribute('href')).not.toContain('71234512')
  })

  it('otros errores no ofrecen el contacto', async () => {
    vi.spyOn(inscripcionesApi, 'obtenerSitio').mockResolvedValue(SITIO)
    vi.spyOn(inscripcionesApi, 'crearInscripcion').mockRejectedValue(
      new ErrorApi(409, { codigo: 'CUPO_AGOTADO', mensaje: 'x' }),
    )
    renderizar(<InscripcionPage />)
    await completarHastaReservar()

    await screen.findByRole('alert')
    await new Promise((r) => setTimeout(r, 20))
    expect(screen.queryByRole('link', { name: 'Escribir por WhatsApp' })).toBeNull()
  })
})
