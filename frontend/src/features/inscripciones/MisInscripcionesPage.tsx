import { Link } from 'react-router'
import { formatoSoles, rangoHoras } from '../../lib/formato'
import { useDatosPagoManual, useMisInscripciones } from './api'
import BotonComprobante from './BotonComprobante'
import BotonVerificarPago from './BotonVerificarPago'
import ContadorReserva from './ContadorReserva'
import EnlaceWhatsapp from './EnlaceWhatsapp'
import { pagoConfirmado, tieneComprobante, textoEstado } from './estados'
import GrupoWhatsapp from './GrupoWhatsapp'
import OpcionesDePago from './OpcionesDePago'
import type { EstadoInscripcion, Inscripcion } from './tipos'

// VG-7 · P-04 (parte): mis inscripciones y su estado (RF-12).
// Requiere sesión: el router lo envuelve con RutaProtegida (VG-25).

const TONO: Record<EstadoInscripcion, string> = {
  pendiente_pago: 'pendiente',
  pendiente_examen: 'ok',
  matriculada: 'ok',
  en_revision: 'pendiente',
  vencida: 'apagado',
  anulada: 'apagado',
}

/** Con pago manual, una reserva vencida puede ser de una familia que ya pagó y espera el registro. */
function AvisoYaPague({ codigo }: { codigo: string }) {
  const { data } = useDatosPagoManual()
  if (!data || !(data.yape || data.cuenta || data.cci)) return null
  return (
    <>
      <p className="nota">
        Si ya pagaste, no te inscribas ni pagues otra vez: comunícate con la academia con tu código{' '}
        {codigo}.
      </p>
      <EnlaceWhatsapp
        mensaje={`Hola, mi reserva de la inscripción ${codigo} figura vencida y ya hice el pago. ¿Pueden revisarlo?`}
      />
    </>
  )
}

function TarjetaInscripcion({ inscripcion }: { inscripcion: Inscripcion }) {
  const { data: pagoManual } = useDatosPagoManual()
  const pendiente = inscripcion.estado === 'pendiente_pago'
  // Solo con pago en línea confirmado por el servidor: mientras carga o si falla, no se ofrece.
  const hayPagoEnLinea = pagoManual?.pago_en_linea === true
  const porVerificar = (pendiente || inscripcion.estado === 'vencida') && hayPagoEnLinea
  return (
    <li className="tarjeta-inscripcion">
      <h2>
        {inscripcion.alumno.nombres} {inscripcion.alumno.apellidos}
      </h2>
      <p className={`chip chip-${TONO[inscripcion.estado]}`}>{textoEstado(inscripcion)}</p>
      <p>
        {inscripcion.sede} · {inscripcion.categoria} ·{' '}
        {rangoHoras(inscripcion.hora_inicio, inscripcion.hora_fin)}
      </p>
      <p className="nota">
        {inscripcion.codigo} · Total {formatoSoles(inscripcion.monto_total_centimos)}
      </p>
      {pendiente && (
        <>
          <ContadorReserva expiraEn={inscripcion.reserva_expira_en} />
          <OpcionesDePago inscripcion={inscripcion} />
        </>
      )}
      {porVerificar && <BotonVerificarPago inscripcion={inscripcion} />}
      {inscripcion.estado === 'vencida' && (
        <>
          <AvisoYaPague codigo={inscripcion.codigo} />
          <Link to="/matricula" className="boton boton-secundario">
            Volver a inscribir
          </Link>
        </>
      )}
      {tieneComprobante(inscripcion) && <BotonComprobante inscripcion={inscripcion} />}
    </li>
  )
}

export default function MisInscripcionesPage() {
  const { data, isPending, isError, refetch } = useMisInscripciones()

  return (
    <section>
      <h1>Mis inscripciones</h1>
      {isPending && <p role="status">Cargando…</p>}
      {isError && (
        <div role="alert" className="alerta-error">
          <p>No pudimos cargar tus inscripciones. Revisa tu internet e inténtalo de nuevo.</p>
          <button type="button" className="boton" onClick={() => void refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {data && data.length === 0 && <p>Todavía no has inscrito a ningún alumno.</p>}
      {data && data.length > 0 && (
        <ul className="lista-inscripciones">
          {data.map((inscripcion) => (
            <TarjetaInscripcion key={inscripcion.id} inscripcion={inscripcion} />
          ))}
        </ul>
      )}
      {data?.some(pagoConfirmado) && <GrupoWhatsapp />}
      <p>
        <Link to="/matricula" className="boton">
          Inscribir a un alumno
        </Link>
      </p>
    </section>
  )
}
