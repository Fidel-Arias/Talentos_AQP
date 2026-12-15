import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  formatoFecha,
  formatoFechaHora,
  formatoSoles,
  hoyEnLima,
  rangoHoras,
  solesACentimos,
} from '../../lib/formato'
import { useOferta } from '../inscripciones/api'
import { textoEstado } from '../inscripciones/estados'
import type { CapturaPago, EstadoInscripcion } from '../inscripciones/tipos'
import { TEXTO_MEDIO, adminApi, useAnular, useAsignarHorario, usePagoManual } from './api'
import { mensajeError } from './errores'
import type { FranjaAdmin, InscripcionAdmin, MedioManual } from './tipos'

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

/** Una captura del pago (cambio C-17). La imagen se pide con la sesión: no hay enlaces públicos. */
function Captura({ inscripcionId, captura }: { inscripcionId: number; captura: CapturaPago }) {
  const { data: url, isError } = useQuery({
    queryKey: ['admin', 'captura', inscripcionId, captura.id],
    queryFn: async () =>
      URL.createObjectURL(await adminApi.obtenerCaptura(inscripcionId, captura.id)),
    staleTime: Infinity,
  })
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url)
    },
    [url],
  )
  return (
    <figure className="captura-admin">
      {url ? (
        <a href={url} target="_blank" rel="noreferrer" title="Ver en grande">
          <img
            src={url}
            alt={`Captura del pago subida el ${formatoFechaHora(captura.subida_en)}`}
          />
        </a>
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
  const [medio, setMedio] = useState<MedioManual>('yape_directo')
  const [numero, setNumero] = useState('')
  const [fecha, setFecha] = useState(hoyEnLima())
  const [monto, setMonto] = useState((inscripcion.monto_total_centimos / 100).toFixed(2))
  const [aviso, setAviso] = useState<string | null>(null)

  function enviar(e: FormEvent) {
    e.preventDefault()
    const centimos = solesACentimos(monto)
    if (!/^\d{6,20}$/.test(numero.trim())) {
      setAviso('El número de operación debe tener entre 6 y 20 dígitos.')
      return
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
        numero_operacion: numero.trim(),
        fecha_operacion: fecha,
        monto_centimos: centimos,
      },
    })
  }

  return (
    <form className="formulario-admin" onSubmit={enviar} aria-label="Registrar pago manual">
      <h3>Registrar pago manual</h3>
      <fieldset>
        <legend>Medio</legend>
        {(['yape_directo', 'transferencia'] as const).map((valor) => (
          <label key={valor} className="casilla">
            <input
              type="radio"
              name="medio"
              checked={medio === valor}
              onChange={() => setMedio(valor)}
            />
            {TEXTO_MEDIO[valor]}
          </label>
        ))}
      </fieldset>
      <label>
        N.º de operación
        <input inputMode="numeric" value={numero} onChange={(e) => setNumero(e.target.value)} />
      </label>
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

function AsignarHorarioForm({
  inscripcion,
  franja,
}: {
  inscripcion: InscripcionAdmin
  franja: FranjaAdmin | undefined
}) {
  const asignar = useAsignarHorario()
  const { data: oferta } = useOferta()
  const horarios = franja?.horarios.filter((h) => h.activo) ?? []
  const [horarioId, setHorarioId] = useState(inscripcion.horario_id ?? horarios[0]?.id ?? 0)
  const dias = horarios.find((h) => h.id === horarioId)?.dias
  const niveles = oferta?.niveles.filter((n) => n.dias.codigo === dias?.codigo) ?? []
  const [nivelId, setNivelId] = useState(0)
  // Por defecto, el nivel que eligió el apoderado al matricular (el examen puede cambiarlo).
  const nivelInicial = niveles.find((n) => n.nombre === inscripcion.nivel)?.id
  const nivelElegido = niveles.some((n) => n.id === nivelId)
    ? nivelId
    : (nivelInicial ?? niveles[0]?.id ?? 0)

  function enviar(e: FormEvent) {
    e.preventDefault()
    asignar.mutate({ id: inscripcion.id, horarioId, nivelId: nivelElegido })
  }

  return (
    <form className="formulario-admin" onSubmit={enviar} aria-label="Asignar horario">
      <h3>Asignar horario</h3>
      <label>
        Horario
        <select value={horarioId} onChange={(e) => setHorarioId(Number(e.target.value))}>
          {horarios.map((h) => (
            <option key={h.id} value={h.id}>
              {h.dias.nombre}
            </option>
          ))}
        </select>
      </label>
      <label>
        Nivel
        <select value={nivelElegido} onChange={(e) => setNivelId(Number(e.target.value))}>
          {niveles.map((n) => (
            <option key={n.id} value={n.id}>
              {n.nombre}
            </option>
          ))}
        </select>
      </label>
      <button
        type="submit"
        className="boton"
        disabled={asignar.isPending || !horarioId || !nivelElegido}
      >
        Asignar
      </button>
      <Resultado exito={asignar.isSuccess ? 'Horario asignado.' : null} error={asignar.error} />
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

export default function DetalleInscripcion({
  inscripcion: i,
  franja,
}: {
  inscripcion: InscripcionAdmin
  franja: FranjaAdmin | undefined
}) {
  // El detalle aparece debajo de la tabla: se lleva a la vista para que se note que se abrió.
  const seccion = useRef<HTMLElement>(null)
  useEffect(() => {
    const suave = !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    seccion.current?.scrollIntoView?.({ behavior: suave ? 'smooth' : 'auto', block: 'start' })
  }, [])
  return (
    <section ref={seccion} className="detalle-admin" aria-label={`Detalle de ${i.codigo}`}>
      <h2>
        {i.alumno.nombres} {i.alumno.apellidos} · {i.codigo}
      </h2>
      <p>
        DNI {i.alumno.dni_enmascarado} · Apoderado: {i.apoderado.nombres} {i.apoderado.apellidos} ·{' '}
        {i.apoderado.telefono ?? 'sin teléfono'} · {i.apoderado.correo}
      </p>
      <p>
        <strong>{textoEstado(i)}</strong> · {i.sede} · {rangoHoras(i.hora_inicio, i.hora_fin)} ·{' '}
        {i.categoria} · Total {formatoSoles(i.monto_total_centimos)} · Inicio{' '}
        {formatoFecha(i.fecha_inicio)}
      </p>
      {i.pago && (
        <p>
          Pago: {TEXTO_MEDIO[i.pago.medio]} · {i.pago.estado}
          {i.pago.numero_operacion && ` · Op. ${i.pago.numero_operacion}`}
          {i.pago.fecha_operacion && ` del ${formatoFecha(i.pago.fecha_operacion)}`}
        </p>
      )}
      {i.pagos_por_devolver.map((p, n) => (
        <div key={p.mp_payment_id ?? n} role="alert" className="alerta-error">
          <p>
            <strong>Pago por revisar</strong>
          </p>
          <p>
            {p.monto_confirmado_centimos !== null && formatoSoles(p.monto_confirmado_centimos)} ·{' '}
            {TEXTO_MEDIO[p.medio]}
            {p.mp_payment_id && ` · N.º de pago en Mercado Pago: ${p.mp_payment_id}`}
          </p>
          {p.motivo_devolucion && <p>Motivo: {p.motivo_devolucion}</p>}
        </div>
      ))}
      {i.capturas.length > 0 && (
        <div className="capturas-admin">
          <h3>Captura del pago</h3>
          <p className="nota">
            Coteja el movimiento en la app de Yape o en el banco antes de registrar el pago.
          </p>
          {i.capturas.map((c) => (
            <Captura key={c.id} inscripcionId={i.id} captura={c} />
          ))}
        </div>
      )}
      {i.motivo_anulacion && <p>Motivo de anulación: {i.motivo_anulacion}</p>}
      <div className="acciones-admin">
        {PAGABLES.includes(i.estado) && <PagoManualForm inscripcion={i} />}
        {CON_HORARIO.includes(i.estado) && <AsignarHorarioForm inscripcion={i} franja={franja} />}
        {ANULABLES.includes(i.estado) && <AnularForm inscripcion={i} />}
      </div>
    </section>
  )
}
