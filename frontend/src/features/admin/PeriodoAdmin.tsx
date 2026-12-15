import { useState, type FormEvent } from 'react'
import { formatoFecha } from '../../lib/formato'
import { useCambiarPeriodo, usePeriodo } from './api'
import { mensajeError } from './errores'
import type { CambioPeriodo, Periodo } from './tipos'

// P-15, pestaña Periodo: fechas del periodo y apertura de inscripciones, sin SQL.
// Cambiar el inicio de clases mueve el primer día de las inscripciones activas (sale en el
// comprobante). La fecha de corte de edad solo afecta a las inscripciones nuevas.

export default function PeriodoAdmin() {
  const { data: periodo, isPending, isError, error } = usePeriodo()
  // La mutación vive aquí: el formulario se reinicia al guardar y el aviso no se pierde.
  const cambiar = useCambiarPeriodo()
  if (isPending) return <p role="status">Cargando…</p>
  if (isError)
    return (
      <p role="alert" className="error">
        {mensajeError(error)}
      </p>
    )
  // key: al guardar, el formulario se reinicia con los datos nuevos.
  return <FormularioPeriodo key={JSON.stringify(periodo)} periodo={periodo} cambiar={cambiar} />
}

function FormularioPeriodo({
  periodo,
  cambiar,
}: {
  periodo: Periodo
  cambiar: ReturnType<typeof useCambiarPeriodo>
}) {
  const [datos, setDatos] = useState<CambioPeriodo>({
    fecha_inicio_clases: periodo.fecha_inicio_clases,
    fecha_corte_edad: periodo.fecha_corte_edad,
    fecha_fin: periodo.fecha_fin,
    inscripciones_abiertas: periodo.inscripciones_abiertas,
  })
  const [aviso, setAviso] = useState<string | null>(null)

  function campo(nombre: keyof CambioPeriodo, valor: string | boolean) {
    setDatos((d) => ({ ...d, [nombre]: valor }))
  }

  function enviar(e: FormEvent) {
    e.preventDefault()
    if (!datos.fecha_inicio_clases || !datos.fecha_corte_edad || !datos.fecha_fin) {
      setAviso('Completa las tres fechas.')
      return
    }
    if (datos.fecha_fin <= datos.fecha_inicio_clases) {
      setAviso('La fecha de fin debe ser posterior al inicio de clases.')
      return
    }
    setAviso(null)
    cambiar.mutate(datos)
  }

  return (
    <>
      <p>
        Periodo <strong>{periodo.nombre}</strong>: clases del{' '}
        {formatoFecha(periodo.fecha_inicio_clases)} al {formatoFecha(periodo.fecha_fin)}.
        Inscripciones {periodo.inscripciones_abiertas ? 'abiertas' : 'cerradas'}.
      </p>
      <form className="formulario-admin" onSubmit={enviar} aria-label="Cambiar periodo">
        <h3>Cambiar periodo</h3>
        <label>
          Inicio de clases (día del examen)
          <input
            type="date"
            value={datos.fecha_inicio_clases}
            onChange={(e) => campo('fecha_inicio_clases', e.target.value)}
          />
        </label>
        <label>
          Fecha de corte de edad
          <input
            type="date"
            value={datos.fecha_corte_edad}
            onChange={(e) => campo('fecha_corte_edad', e.target.value)}
          />
        </label>
        <label>
          Fin del periodo
          <input
            type="date"
            value={datos.fecha_fin}
            onChange={(e) => campo('fecha_fin', e.target.value)}
          />
        </label>
        <label className="opcion">
          <input
            type="checkbox"
            checked={datos.inscripciones_abiertas}
            onChange={(e) => campo('inscripciones_abiertas', e.target.checked)}
          />
          Inscripciones abiertas
        </label>
        <p className="nota">
          Si cambias el inicio de clases, las inscripciones activas pasan al nuevo primer día. La
          fecha de corte decide la categoría por edad y solo afecta a las inscripciones nuevas.
        </p>
        <button type="submit" className="boton" disabled={cambiar.isPending}>
          Guardar
        </button>
        {aviso && (
          <p role="alert" className="error">
            {aviso}
          </p>
        )}
        {cambiar.error && (
          <p role="alert" className="error">
            {mensajeError(cambiar.error)}
          </p>
        )}
        {cambiar.isSuccess && <p role="status">Periodo guardado.</p>}
      </form>
    </>
  )
}
