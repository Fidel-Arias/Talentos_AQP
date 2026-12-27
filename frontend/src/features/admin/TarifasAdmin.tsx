import { useState, type FormEvent } from 'react'
import { formatoFecha, formatoSoles, hoyEnLima, solesACentimos } from '../../lib/formato'
import { useFijarTarifa, useTarifas } from './api'
import { mensajeError } from './errores'
import type { Concepto } from './tipos'

// P-15 (parcial): precios con vigencia. Un precio nuevo cierra el anterior el día previo;
// las inscripciones ya hechas guardan el precio con el que se reservaron.

const CONCEPTOS: Record<Concepto, string> = {
  matricula: 'Matrícula',
  mensual: 'Mensualidad',
  semestral: 'Semestral',
  anual: 'Anual',
  uniforme: 'Uniforme',
}

export default function TarifasAdmin() {
  const { data: tarifas, isPending, isError, error } = useTarifas()
  const fijar = useFijarTarifa()
  const [concepto, setConcepto] = useState<Concepto>('mensual')
  const [monto, setMonto] = useState('')
  const [desde, setDesde] = useState(hoyEnLima())
  const [aviso, setAviso] = useState<string | null>(null)
  const [agregando, setAgregando] = useState(false)
  const hoy = hoyEnLima()

  function enviar(e: FormEvent) {
    e.preventDefault()
    const centimos = solesACentimos(monto)
    if (centimos === null || centimos <= 0) {
      setAviso('Escribe el monto en soles, por ejemplo 170.00.')
      return
    }
    setAviso(null)
    fijar.mutate(
      { concepto, monto_centimos: centimos, vigente_desde: desde },
      { onSuccess: () => setMonto('') },
    )
  }

  return (
    <>
      <div className="acciones-precios">
        <button
          type="button"
          className="boton"
          aria-expanded={agregando}
          onClick={() => setAgregando((abierto) => !abierto)}
        >
          {agregando ? 'Cerrar nuevo precio' : 'Agregar precio'}
        </button>
      </div>
      {isPending && <p role="status">Cargando…</p>}
      {isError && (
        <p role="alert" className="error">
          {mensajeError(error)}
        </p>
      )}
      {agregando && (
        <div className="nuevo-precio">
          <form className="formulario-admin" onSubmit={enviar} aria-label="Nuevo precio">
            <h3>Nuevo precio</h3>
            <label>
              Concepto
              <select value={concepto} onChange={(e) => setConcepto(e.target.value as Concepto)}>
                {(Object.keys(CONCEPTOS) as Concepto[]).map((c) => (
                  <option key={c} value={c}>
                    {CONCEPTOS[c]}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Monto (S/)
              <input inputMode="decimal" value={monto} onChange={(e) => setMonto(e.target.value)} />
            </label>
            <label>
              Vigente desde
              <input
                type="date"
                min={hoy}
                value={desde}
                onChange={(e) => setDesde(e.target.value)}
              />
            </label>
            <button type="submit" className="boton" disabled={fijar.isPending}>
              Guardar
            </button>
            {aviso && (
              <p role="alert" className="error">
                {aviso}
              </p>
            )}
            {fijar.error && (
              <p role="alert" className="error">
                {mensajeError(fijar.error)}
              </p>
            )}
            {fijar.isSuccess && <p role="status">Precio guardado.</p>}
          </form>
        </div>
      )}
      {tarifas && (
        <table className="tabla-admin">
          <thead>
            <tr>
              <th>Concepto</th>
              <th>Monto</th>
              <th>Vigente desde</th>
              <th>Hasta</th>
            </tr>
          </thead>
          <tbody>
            {tarifas.map((t) => {
              const vigente = t.vigente_desde <= hoy && (!t.vigente_hasta || t.vigente_hasta >= hoy)
              return (
                <tr key={t.id}>
                  <td>
                    {CONCEPTOS[t.concepto]}{' '}
                    {vigente && <span className="chip chip-ok">Vigente</span>}
                  </td>
                  <td>{formatoSoles(t.monto_centimos)}</td>
                  <td>{formatoFecha(t.vigente_desde)}</td>
                  <td>{t.vigente_hasta ? formatoFecha(t.vigente_hasta) : '—'}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </>
  )
}
