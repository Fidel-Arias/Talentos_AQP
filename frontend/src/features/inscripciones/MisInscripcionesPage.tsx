import { Link } from 'react-router'
import { formatoSoles, rangoHoras } from '../../lib/formato'
import { useMisInscripciones } from './api'
import BotonComprobante from './BotonComprobante'
import PagoManual from './PagoManual'
import ContadorReserva from './ContadorReserva'
import { tieneComprobante, textoEstado } from './estados'
import { BotonPagar } from './InscripcionPage'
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

function TarjetaInscripcion({ inscripcion }: { inscripcion: Inscripcion }) {
  const pendiente = inscripcion.estado === 'pendiente_pago'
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
          <BotonPagar inscripcion={inscripcion} />
          <PagoManual inscripcion={inscripcion} />
        </>
      )}
      {inscripcion.estado === 'vencida' && (
        <Link to="/matricula" className="boton boton-secundario">
          Volver a inscribir
        </Link>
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
      <p>
        <Link to="/matricula" className="boton">
          Inscribir a un alumno
        </Link>
      </p>
    </section>
  )
}
