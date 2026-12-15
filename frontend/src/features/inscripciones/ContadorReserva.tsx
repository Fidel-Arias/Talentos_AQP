import { useEffect, useState } from 'react'
import { relojDeCuenta } from '../../lib/formato'

function restante(expiraEn: string) {
  return Math.max(0, Math.floor((Date.parse(expiraEn) - Date.now()) / 1000))
}

/** "Cupo reservado: quedan 27:41" (con 1 hora o más, "23:59:59"). Se actualiza cada segundo (P-06, heurística 1). */
export default function ContadorReserva({ expiraEn }: { expiraEn: string }) {
  const [segundos, setSegundos] = useState(() => restante(expiraEn))

  useEffect(() => {
    const id = setInterval(() => setSegundos(restante(expiraEn)), 1000)
    return () => clearInterval(id)
  }, [expiraEn])

  if (segundos <= 0) {
    return (
      <p className="contador contador-vencido" role="status">
        Tu reserva venció. Puedes volver a inscribirte si aún hay cupo.
      </p>
    )
  }
  const { texto, iso } = relojDeCuenta(segundos)
  return (
    <p className="contador">
      Cupo reservado: quedan{' '}
      <strong>
        <time dateTime={iso}>{texto}</time>
      </strong>
    </p>
  )
}
