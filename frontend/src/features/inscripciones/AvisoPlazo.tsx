import { useEffect, useState } from 'react'
import { finDeHoyEnLima, formatoLimite, relojDeCuenta } from '../../lib/formato'
import type { Inscripcion } from './tipos'

// C-19: se paga el mismo día en que se reserva. Sin pago no hay cupo, y la familia tiene que
// verlo antes de reservar, al pagar y en Mis inscripciones, siempre con las mismas palabras.

function restante(expiraEn: string) {
  return Math.max(0, Math.floor((Date.parse(expiraEn) - Date.now()) / 1000))
}

/** Antes de reservar: qué pasa si no paga hoy. */
export function AvisoAntesDeReservar() {
  return (
    <div className="plazo">
      <p className="plazo-titulo">Si no pagas hoy, no se reserva tu cupo</p>
      <p>
        Al reservar tienes hasta <strong>{formatoLimite(finDeHoyEnLima())}</strong> para pagar y
        subir la captura. Después, el cupo pasa a otra familia.
      </p>
    </div>
  )
}

/** Inscripción sin pago registrado: cuánto queda para pagar, o hasta cuándo se guarda el cupo
 * mientras la academia revisa la captura. El reloj se actualiza cada segundo. */
export default function AvisoPlazo({ inscripcion }: { inscripcion: Inscripcion }) {
  const expiraEn = inscripcion.reserva_expira_en
  const [segundos, setSegundos] = useState(() => restante(expiraEn))

  useEffect(() => {
    const id = setInterval(() => setSegundos(restante(expiraEn)), 1000)
    return () => clearInterval(id)
  }, [expiraEn])

  if (segundos <= 0) {
    return (
      <p className="plazo" role="status">
        Tu reserva venció. Puedes volver a inscribirte si aún hay cupo.
      </p>
    )
  }
  if (inscripcion.capturas.length > 0) {
    return (
      <div className="plazo plazo-en-revision" role="status">
        <p className="plazo-titulo">Recibimos tu captura</p>
        <p>
          Hasta <strong>{formatoLimite(expiraEn)}</strong> guardamos tu cupo mientras la academia
          revisa el pago.
        </p>
      </div>
    )
  }
  const { texto, iso } = relojDeCuenta(segundos)
  return (
    <div className="plazo">
      <p className="plazo-titulo">Si no pagas, no se reserva tu cupo</p>
      <p>
        Tienes hasta <strong>{formatoLimite(expiraEn)}</strong> para pagar y subir la captura.
        Después, el cupo pasa a otra familia.
      </p>
      <p className="plazo-reloj">
        Te quedan{' '}
        <strong>
          <time dateTime={iso}>{texto}</time>
        </strong>
      </p>
    </div>
  )
}
