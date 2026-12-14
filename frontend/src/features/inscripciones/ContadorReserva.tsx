import { useEffect, useState } from 'react'

function restante(expiraEn: string) {
  return Math.max(0, Math.floor((Date.parse(expiraEn) - Date.now()) / 1000))
}

/** "Cupo reservado: quedan 27:41". Se actualiza cada segundo (P-06, heurística 1). */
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
  const mm = String(Math.floor(segundos / 60)).padStart(2, '0')
  const ss = String(segundos % 60).padStart(2, '0')
  return (
    <p className="contador">
      Cupo reservado: quedan{' '}
      <strong>
        <time dateTime={`PT${Math.floor(segundos / 60)}M${segundos % 60}S`}>
          {mm}:{ss}
        </time>
      </strong>
    </p>
  )
}
