import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import {
  formatoFecha,
  formatoFechaHora,
  formatoSoles,
  hoyEnLima,
  rangoHoras,
  solesACentimos,
} from '../../lib/formato'
import { useOferta } from '../inscripciones/api'
import type { CapturaPago, EstadoInscripcion } from '../inscripciones/tipos'
import {
  TEXTO_MEDIO,
  adminApi,
  useAnular,
  useAsignarHorario,
  useCompletarInscripcionAdmin,
  usePagoManual,
} from './api'
import { mensajeError } from './errores'
import type { FranjaAdmin, InscripcionAdmin } from './tipos'

// P-14: detalle de una inscripción con las acciones de la secretaria.

const PAGABLES: EstadoInscripcion[] = ['pendiente_pago', 'vencida']
const CON_HORARIO: EstadoInscripcion[] = ['pendiente_examen', 'en_revision', 'matriculada']
const ANULABLES: EstadoInscripcion[] = [
  'pendiente_pago',
  'pendiente_examen',
  'matriculada',
  'en_revision',
]

function Resultado({ exito, error }: { exito: string | null; error: unknown }) {
  if (error)
    return (
      <p role="alert" className="error">
        {mensajeError(error)}
      </p>
    )
  return exito ? <p role="status">{exito}</p> : null
}

/**
 * URL de blob para mostrar una imagen; se libera al desmontar o al cambiar el blob. La caché
 * guarda el Blob y no la URL, para no reutilizar una URL ya liberada.
 */
function useUrlDeBlob(blob: Blob | undefined): string | undefined {
  const [url, setUrl] = useState<string>()
  useEffect(() => {
    if (!blob) return
    const nueva = URL.createObjectURL(blob)
    // La URL de blob es un recurso externo: se crea y se libera con el efecto (también
    // bajo StrictMode, que monta, desmonta y vuelve a montar).
    // oxlint-disable-next-line react/set-state-in-effect
    setUrl(nueva)
    return () => {
      URL.revokeObjectURL(nueva)
      setUrl(undefined)
    }
  }, [blob])
  return url
}

/**
 * Visor de la captura dentro del panel (VG-35): diálogo modal que se cierra con Esc o con
 * "Cerrar". Usa su propia URL de blob y la libera al cerrarse.
 */
function VisorCaptura({
  blob,
  descripcion,
  onCerrar,
}: {
  blob: Blob
  descripcion: string
  onCerrar: () => void
}) {
  const url = useUrlDeBlob(blob)
  const cerrar = useRef<HTMLButtonElement>(null)
  useEffect(() => cerrar.current?.focus(), [])
  useEffect(() => {
    function tecla(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.preventDefault()
        onCerrar()
      } else if (e.key === 'Tab') {
        // El único control del diálogo es "Cerrar": el foco no sale del visor.
        e.preventDefault()
        cerrar.current?.focus()
      }
    }
    document.addEventListener('keydown', tecla)
    return () => document.removeEventListener('keydown', tecla)
  }, [onCerrar])
  return createPortal(
    <div className="visor-fondo">
      <div role="dialog" aria-modal="true" aria-label="Captura del pago" className="visor-captura">
        {url && <img src={url} alt={descripcion} />}
        <button ref={cerrar} type="button" className="boton" onClick={onCerrar}>
          Cerrar
        </button>
      </div>
    </div>,
    document.body,
  )
}

/** Una captura del pago (cambio C-17). La imagen se pide con la sesión: no hay enlaces públicos. */
function Captura({ inscripcionId, captura }: { inscripcionId: number; captura: CapturaPago }) {
  const { data: blob, isError } = useQuery({
    queryKey: ['admin', 'captura', inscripcionId, captura.id],
    queryFn: () => adminApi.obtenerCaptura(inscripcionId, captura.id),
    staleTime: Infinity,
  })
  const url = useUrlDeBlob(blob)
  const [abierto, setAbierto] = useState(false)
  const boton = useRef<HTMLButtonElement>(null)
  const descripcion = `Captura del pago subida el ${formatoFechaHora(captura.subida_en)}`
  function cerrar() {
    setAbierto(false)
    boton.current?.focus()
  }
  return (
    <figure className="captura-admin">
      {url && blob ? (
        <>
          <button
            ref={boton}
            type="button"
            className="captura-miniatura"
            onClick={() => setAbierto(true)}
            aria-label={`Ver en grande: ${descripcion}`}
          >
            <img src={url} alt={descripcion} />
          </button>
          {abierto && <VisorCaptura blob={blob} descripcion={descripcion} onCerrar={cerrar} />}
        </>
      ) : (
        <p>{isError ? 'No se pudo cargar la captura.' : 'Cargando captura…'}</p>
      )}
      <figcaption>
        Subida el {formatoFechaHora(captura.subida_en)}
        {captura.repetida && (
          <strong role="alert" className="error">
            {' '}
            · Esta captura ya se subió en otra inscripción
          </strong>
        )}
      </figcaption>
    </figure>
  )
}

function PagoManualForm({ inscripcion }: { inscripcion: InscripcionAdmin }) {
  const pagar = usePagoManual()
  const [medio, setMedio] = useState<'efectivo' | 'yape_directo' | 'plin'>('yape_directo')
  const [numero, setNumero] = useState('')
  const [fecha, setFecha] = useState(hoyEnLima())
  const [monto, setMonto] = useState((inscripcion.monto_total_centimos / 100).toFixed(2))
  const [aviso, setAviso] = useState<string | null>(null)

  function enviar(e: FormEvent) {
    e.preventDefault()
    const centimos = solesACentimos(monto)
    if (medio !== 'efectivo') {
      if (!/^[A-Za-z0-9]{6,20}$/.test(numero.trim())) {
        setAviso('El código de operación debe tener entre 6 y 20 letras o dígitos.')
        return
      }
    }
    if (centimos === null || centimos <= 0) {
      setAviso('Escribe el monto en soles, por ejemplo 200.00.')
      return
    }
    setAviso(null)
    pagar.mutate({
      id: inscripcion.id,
      datos: {
        medio,
        numero_operacion: medio === 'efectivo' ? undefined : numero.trim(),
        fecha_operacion: fecha,
        monto_centimos: centimos,
      },
    })
  }

  return (
    <form className="formulario-admin" onSubmit={enviar} aria-label="Registrar pago manual">
      <h3>Registrar pago manual</h3>
      <label>
        Medio
        <select
          value={medio}
          onChange={(e) => setMedio(e.target.value as 'efectivo' | 'yape_directo' | 'plin')}
        >
          <option value="efectivo">Efectivo</option>
          <option value="yape_directo">Yape</option>
          <option value="plin">Plin</option>
        </select>
      </label>
      {medio !== 'efectivo' && (
        <label>
          Código de operación
          <input
            inputMode="text"
            minLength={6}
            maxLength={20}
            value={numero}
            onChange={(e) => setNumero(e.target.value.replace(/[^A-Za-z0-9]/g, ''))}
          />
        </label>
      )}
      <label>
        Fecha de operación
        <input
          type="date"
          max={hoyEnLima()}
          value={fecha}
          onChange={(e) => setFecha(e.target.value)}
        />
      </label>
      <label>
        Monto recibido (S/)
        <input inputMode="decimal" value={monto} onChange={(e) => setMonto(e.target.value)} />
      </label>
      <p className="nota">
        Total de la inscripción: {formatoSoles(inscripcion.monto_total_centimos)}
      </p>
      <button type="submit" className="boton" disabled={pagar.isPending}>
        {pagar.isPending ? 'Registrando…' : 'Confirmar pago'}
      </button>
      {aviso && (
        <p role="alert" className="error">
          {aviso}
        </p>
      )}
      <Resultado exito={null} error={pagar.error} />
    </form>
  )
}

function CompletarDatosForm({ inscripcion }: { inscripcion: InscripcionAdmin }) {
  const completar = useCompletarInscripcionAdmin()
  const [nombres, setNombres] = useState(inscripcion.alumno.nombres ?? '')
  const [apellidos, setApellidos] = useState(inscripcion.alumno.apellidos ?? '')
  const [dni, setDni] = useState('')
  const [fechaNacimiento, setFechaNacimiento] = useState('')
  const [sexo, setSexo] = useState<'F' | 'M' | ''>('')
  const [correo, setCorreo] = useState(
    inscripcion.apoderado.correo.includes('registro-incompleto-')
      ? ''
      : inscripcion.apoderado.correo,
  )
  const [telefono, setTelefono] = useState(inscripcion.apoderado.telefono ?? '')

  return (
    <form
      className="formulario-admin"
      onSubmit={(evento) => {
        evento.preventDefault()
        completar.mutate({
          id: inscripcion.id,
          datos: {
            alumno: {
              nombres,
              apellidos,
              dni: dni || undefined,
              fecha_nacimiento: fechaNacimiento || undefined,
              sexo: sexo || undefined,
            },
            apoderado:
              correo || telefono
                ? {
                    nombres,
                    apellidos,
                    correo: correo || undefined,
                    telefono: telefono || undefined,
                  }
                : undefined,
          },
        })
      }}
      aria-label="Completar datos del registro"
    >
      <h3>Completar datos</h3>
      <label>
        Nombres
        <input value={nombres} onChange={(evento) => setNombres(evento.target.value)} />
      </label>
      <label>
        Apellidos
        <input value={apellidos} onChange={(evento) => setApellidos(evento.target.value)} />
      </label>
      <label>
        DNI
        <input
          inputMode="numeric"
          maxLength={8}
          value={dni}
          onChange={(evento) => setDni(evento.target.value.replace(/\D/g, ''))}
        />
      </label>
      <label>
        Fecha de nacimiento
        <input
          type="date"
          value={fechaNacimiento}
          onChange={(evento) => setFechaNacimiento(evento.target.value)}
        />
      </label>
      <label>
        Sexo
        <select value={sexo} onChange={(evento) => setSexo(evento.target.value as 'F' | 'M' | '')}>
          <option value="">Selecciona</option>
          <option value="F">Mujer</option>
          <option value="M">Hombre</option>
        </select>
      </label>
      <label>
        Correo del apoderado
        <input type="email" value={correo} onChange={(evento) => setCorreo(evento.target.value)} />
      </label>
      <label>
        Celular
        <input value={telefono} onChange={(evento) => setTelefono(evento.target.value)} />
      </label>
      <button type="submit" className="boton" disabled={completar.isPending}>
        Guardar datos
      </button>
      <Resultado exito={completar.isSuccess ? 'Datos guardados.' : null} error={completar.error} />
    </form>
  )
}

function AsignarHorarioForm({
  inscripcion,
  franjas,
}: {
  inscripcion: InscripcionAdmin
  franjas: FranjaAdmin[]
}) {
  const asignar = useAsignarHorario()
  const { data: oferta } = useOferta()
  const [sedeId, setSedeId] = useState(0)
  const [nivelId, setNivelId] = useState(0)
  const [seleccion, setSeleccion] = useState(0)
  const actual = franjas.find((f) => f.id === inscripcion.franja_id)
  const disponibles = franjas.filter(
    (f) => f.activa && f.categoria_id === actual?.categoria_id && f.horarios.some((h) => h.activo),
  )
  const sedes = new Map(disponibles.map((f) => [f.sede_id, f.sede]))
  const sede = sedeId || actual?.sede_id || 0
  const niveles = oferta?.niveles ?? []
  const nivel =
    niveles.find((n) => n.id === nivelId) ?? niveles.find((n) => n.nombre === inscripcion.nivel)
  const horarios = disponibles
    .filter((f) => f.sede_id === sede)
    .flatMap((f) =>
      f.horarios
        .filter((h) => h.activo && h.dias.codigo === nivel?.dias.codigo)
        .map((h) => ({ ...h, franja: f })),
    )
  const elegido =
    horarios.find((h) => h.id === seleccion) ??
    horarios.find((h) => h.franja.id === actual?.id) ??
    (horarios.length === 1 ? horarios[0] : undefined)

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (nivel && elegido)
      asignar.mutate({ id: inscripcion.id, horarioId: elegido.id, nivelId: nivel.id })
  }

  return (
    <form
      className="formulario-admin"
      onSubmit={enviar}
      aria-label="Asignar horario"
      onChange={() => asignar.reset()}
    >
      <h3>Cambiar sede, nivel y horario</h3>
      <label>
        Sede
        <select
          disabled={asignar.isPending}
          value={sedes.has(sede) ? sede : ''}
          onChange={(e) => {
            setSedeId(Number(e.target.value))
            setSeleccion(0)
          }}
        >
          <option value="" disabled>
            Elige una sede
          </option>
          {Array.from(sedes, ([id, nombre]) => (
            <option key={id} value={id}>
              {nombre}
            </option>
          ))}
        </select>
      </label>
      <label>
        Nivel
        <select
          disabled={asignar.isPending}
          value={nivel?.id ?? ''}
          onChange={(e) => {
            setNivelId(Number(e.target.value))
            setSeleccion(0)
          }}
        >
          <option value="" disabled>
            Elige un nivel
          </option>
          {niveles.map((n) => (
            <option key={n.id} value={n.id}>
              {n.nombre}
            </option>
          ))}
        </select>
      </label>
      <label>
        Horario
        <select
          disabled={asignar.isPending || !horarios.length}
          value={elegido?.id ?? ''}
          onChange={(e) => setSeleccion(Number(e.target.value))}
        >
          <option value="" disabled>
            Elige un horario
          </option>
          {horarios.map((h) => (
            <option key={h.id} value={h.id}>
              {h.dias.nombre} · {h.franja.hora_inicio} – {h.franja.hora_fin}
            </option>
          ))}
        </select>
      </label>
      {nivel && sedes.has(sede) && !horarios.length && (
        <p role="status">No hay horarios activos para este nivel en la sede elegida.</p>
      )}
      <button type="submit" className="boton" disabled={asignar.isPending || !elegido || !nivel}>
        {asignar.isPending ? 'Guardando…' : 'Guardar cambios'}
      </button>
      <Resultado
        exito={asignar.isSuccess ? 'Matrícula actualizada.' : null}
        error={asignar.error}
      />
    </form>
  )
}

function AnularForm({ inscripcion }: { inscripcion: InscripcionAdmin }) {
  const anular = useAnular()
  const [motivo, setMotivo] = useState('')
  const [aviso, setAviso] = useState<string | null>(null)

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (!motivo.trim()) {
      setAviso('Escribe el motivo de la anulación.')
      return
    }
    setAviso(null)
    anular.mutate({ id: inscripcion.id, motivo: motivo.trim() })
  }

  return (
    <form className="formulario-admin peligro" onSubmit={enviar} aria-label="Anular inscripción">
      <h3>Anular</h3>
      <label>
        Motivo
        <textarea
          rows={2}
          maxLength={300}
          value={motivo}
          onChange={(e) => setMotivo(e.target.value)}
        />
      </label>
      <p className="nota">Libera el cupo. El pago, si lo hubo, no se devuelve desde aquí.</p>
      <button type="submit" className="boton boton-peligro" disabled={anular.isPending}>
        Anular inscripción
      </button>
      {aviso && (
        <p role="alert" className="error">
          {aviso}
        </p>
      )}
      <Resultado exito={null} error={anular.error} />
    </form>
  )
}

function conceptosDePago(i: InscripcionAdmin): string[] {
  const pension = {
    mensual: 'Pensión mensual',
    semestral: 'Pensión semestral',
    anual: 'Pensión anual',
  }[i.plan]
  return ['Matrícula', pension, ...(i.monto_uniforme_centimos > 0 ? ['Uniforme'] : [])]
}

const TEXTO_ESTADO_PAGO = {
  pendiente: 'Pendiente',
  aprobado: 'Confirmado',
  rechazado: 'Rechazado',
  por_devolver: 'Por revisar',
  devuelto: 'Devuelto',
} as const

export default function DetalleInscripcion({
  inscripcion: i,
  franjas,
}: {
  inscripcion: InscripcionAdmin
  franjas: FranjaAdmin[]
}) {
  // El detalle aparece debajo de la tabla: se lleva a la vista para que se note que se abrió.
  const seccion = useRef<HTMLElement>(null)
  useEffect(() => {
    const suave = !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    seccion.current?.scrollIntoView?.({ behavior: suave ? 'smooth' : 'auto', block: 'start' })
  }, [])
  const conceptos = conceptosDePago(i)
  return (
    <section ref={seccion} className="detalle-admin" aria-label={`Detalle de ${i.codigo}`}>
      <header className="detalle-admin__cabecera">
        <div>
          <p className="detalle-admin__codigo">Ficha de inscripción · {i.codigo}</p>
          <h2>
            {i.alumno.nombres} {i.alumno.apellidos}
          </h2>
        </div>
        <div className="detalle-admin__total">
          <span>Total de inscripción</span>
          <strong>{formatoSoles(i.monto_total_centimos)}</strong>
        </div>
      </header>

      <section className="detalle-admin__bloque detalle-admin__bloque--conceptos">
        <div>
          <h3>Conceptos de pago</h3>
          <p className="detalle-admin__rotulo">Pagando</p>
        </div>
        <p className="detalle-admin__resumen-conceptos">{conceptos.join(' + ')}</p>
        {i.monto_uniforme_centimos > 0 && i.talla_uniforme && (
          <p className="detalle-admin__talla">Uniforme · talla {i.talla_uniforme}</p>
        )}
      </section>

      <div className="detalle-admin__rejilla">
        <section className="detalle-admin__bloque" aria-labelledby="detalle-alumno">
          <h3 id="detalle-alumno">Estudiante</h3>
          <dl className="detalle-admin__datos">
            <div>
              <dt>DNI</dt>
              <dd>{i.alumno.dni_enmascarado}</dd>
            </div>
            <div>
              <dt>Categoría</dt>
              <dd>{i.categoria}</dd>
            </div>
            <div>
              <dt>Nivel</dt>
              <dd>{i.nivel ?? 'Por asignar'}</dd>
            </div>
          </dl>
        </section>

        <section className="detalle-admin__bloque" aria-labelledby="detalle-contacto">
          <h3 id="detalle-contacto">Contacto responsable</h3>
          <dl className="detalle-admin__datos">
            <div>
              <dt>Apoderado</dt>
              <dd>
                {i.apoderado.nombres} {i.apoderado.apellidos}
              </dd>
            </div>
            <div>
              <dt>Teléfono</dt>
              <dd>{i.apoderado.telefono ?? 'No registrado'}</dd>
            </div>
            <div>
              <dt>Correo</dt>
              <dd>{i.apoderado.correo}</dd>
            </div>
          </dl>
        </section>

        <section className="detalle-admin__bloque detalle-admin__bloque--ancho">
          <h3>Horario de entrenamiento</h3>
          <table className="detalle-admin__horario">
            <tbody>
              <tr>
                <th scope="row">Sede</th>
                <td>{i.sede}</td>
              </tr>
              <tr>
                <th scope="row">Días</th>
                <td>{i.dias ?? 'Por asignar'}</td>
              </tr>
              <tr>
                <th scope="row">Horario</th>
                <td>{rangoHoras(i.hora_inicio, i.hora_fin)}</td>
              </tr>
              <tr>
                <th scope="row">Inicio de clases</th>
                <td>{formatoFecha(i.fecha_inicio)}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section className="detalle-admin__bloque detalle-admin__bloque--ancho">
          <h3>Pago y comprobantes</h3>
          {i.pago ? (
            <dl className="detalle-admin__datos detalle-admin__datos--pago">
              <div>
                <dt>Medio</dt>
                <dd>{TEXTO_MEDIO[i.pago.medio]}</dd>
              </div>
              <div>
                <dt>Estado del pago</dt>
                <dd>{TEXTO_ESTADO_PAGO[i.pago.estado]}</dd>
              </div>
              {i.pago.numero_operacion && (
                <div>
                  <dt>Número de operación</dt>
                  <dd>{i.pago.numero_operacion}</dd>
                </div>
              )}
              {i.pago.fecha_operacion && (
                <div>
                  <dt>Fecha de pago</dt>
                  <dd>{formatoFecha(i.pago.fecha_operacion)}</dd>
                </div>
              )}
            </dl>
          ) : (
            <p className="detalle-admin__sin-pago">Aún no hay un pago registrado.</p>
          )}
          {i.pagos_por_devolver.map((p, n) => (
            <div key={p.mp_payment_id ?? n} role="alert" className="alerta-error">
              <p>
                <strong>Pago por revisar</strong>
              </p>
              <p>
                {p.monto_confirmado_centimos !== null && formatoSoles(p.monto_confirmado_centimos)}{' '}
                · {TEXTO_MEDIO[p.medio]}
                {p.mp_payment_id && ` · N.º de pago en Mercado Pago: ${p.mp_payment_id}`}
              </p>
              {p.motivo_devolucion && <p>Motivo: {p.motivo_devolucion}</p>}
            </div>
          ))}
          {i.capturas.length > 0 && (
            <div className="capturas-admin">
              <h4>Capturas recibidas</h4>
              <p className="nota">
                Coteja el movimiento en la app de Yape de la academia antes de registrar el pago.
              </p>
              {i.capturas.map((c) => (
                <Captura key={c.id} inscripcionId={i.id} captura={c} />
              ))}
            </div>
          )}
        </section>
      </div>

      {i.motivo_anulacion && (
        <p className="detalle-admin__anulacion">
          <strong>Nota de anulación:</strong> {i.motivo_anulacion}
        </p>
      )}

      <section className="detalle-admin__acciones" aria-label="Acciones de inscripción">
        <h3>Acciones</h3>
        <div className="acciones-admin">
          {(i.alumno.nombres === null ||
            i.alumno.apellidos === null ||
            i.alumno.dni_enmascarado === null ||
            i.apoderado.correo.includes('registro-incompleto-')) && (
            <CompletarDatosForm inscripcion={i} />
          )}
          {PAGABLES.includes(i.estado) && <PagoManualForm inscripcion={i} />}
          {CON_HORARIO.includes(i.estado) && (
            <AsignarHorarioForm inscripcion={i} franjas={franjas} />
          )}
          {ANULABLES.includes(i.estado) && <AnularForm inscripcion={i} />}
        </div>
      </section>
    </section>
  )
}
