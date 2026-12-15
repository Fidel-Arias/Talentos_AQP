import { rangoHoras } from '../../lib/formato'
import { useCambiarFranja, useFranjasAdmin } from './api'
import { mensajeError } from './errores'

// Activar o desactivar franjas en la oferta. Una franja usada no se edita: se desactiva.

export default function FranjasAdmin() {
  const { data: franjas, isPending, isError, error } = useFranjasAdmin()
  const cambiar = useCambiarFranja()

  return (
    <>
      {isPending && <p role="status">Cargando…</p>}
      {(isError || cambiar.error) && (
        <p role="alert" className="error">
          {mensajeError(error ?? cambiar.error)}
        </p>
      )}
      {franjas && (
        <table className="tabla-admin">
          <thead>
            <tr>
              <th>Sede</th>
              <th>Franja</th>
              <th>Categoría</th>
              <th>Horarios</th>
              <th>En la oferta</th>
            </tr>
          </thead>
          <tbody>
            {franjas.map((f) => (
              <tr key={f.id}>
                <td>{f.sede}</td>
                <td>{rangoHoras(f.hora_inicio, f.hora_fin)}</td>
                <td>{f.categoria}</td>
                <td>{f.horarios.map((h) => h.dias.codigo).join(', ') || '—'}</td>
                <td>
                  <label className="casilla">
                    <input
                      type="checkbox"
                      checked={f.activa}
                      disabled={cambiar.isPending}
                      onChange={(e) => cambiar.mutate({ id: f.id, activa: e.target.checked })}
                    />
                    {f.activa ? 'Activa' : 'Inactiva'}
                  </label>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  )
}
