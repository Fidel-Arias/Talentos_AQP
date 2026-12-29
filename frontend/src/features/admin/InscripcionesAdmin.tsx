import { useState, type Dispatch, type SetStateAction } from 'react'
import { guardarArchivo } from '../../lib/archivos'
import { formatoSoles, hoyEnLima, rangoHoras } from '../../lib/formato'
import { textoEstado } from '../inscripciones/estados'
import type { EstadoInscripcion } from '../inscripciones/tipos'
import { adminApi, ESTADOS, TEXTO_MEDIO, useFranjasAdmin, useInscripcionesAdmin } from './api'
import DetalleInscripcion from './DetalleInscripcion'
import NuevaInscripcionAdmin from './NuevaInscripcionAdmin'
import { mensajeError } from './errores'
import type { FiltrosInscripciones, InscripcionAdmin } from './tipos'

// P-13: lista filtrable y exportable de las inscripciones del periodo vigente (RF-16).

function Pago({ inscripcion }: { inscripcion: InscripcionAdmin }) {
  const { pago } = inscripcion
  if (!pago) return <>—</>
  return (
    <>
      {TEXTO_MEDIO[pago.medio]}
      {pago.estado !== 'aprobado' && ` (${pago.estado})`}
    </>
  )
}

/** Los filtros los guarda el panel: el aviso de capturas de la cabecera también los cambia. */
export default function InscripcionesAdmin({
  filtros,
  setFiltros,
}: {
  filtros: FiltrosInscripciones
  setFiltros: Dispatch<SetStateAction<FiltrosInscripciones>>
}) {
  const [seleccionada, setSeleccionada] = useState<number | null>(null)
  const [incluirDni, setIncluirDni] = useState(false)
  const [exportando, setExportando] = useState<'excel' | 'pdf' | null>(null)
  const [errorExportar, setErrorExportar] = useState<string | null>(null)
  const [registrando, setRegistrando] = useState(false)
  const { data, isPending, isError, error, refetch } = useInscripcionesAdmin(filtros)
  const { data: franjas = [] } = useFranjasAdmin()

  const sedes = [...new Map(franjas.map((f) => [f.sede_id, f.sede])).entries()]
  const franjasDeSede = franjas.filter((f) => !filtros.sede_id || f.sede_id === filtros.sede_id)
  const paginas = data ? Math.max(1, Math.ceil(data.total / data.por_pagina)) : 1
  const detalle = data?.items.find((i) => i.id === seleccionada)

  function filtrar(cambios: Partial<FiltrosInscripciones>) {
    setFiltros((actuales) => ({ ...actuales, ...cambios, pagina: 1 }))
  }

  async function exportarExcel() {
    setExportando('excel')
    setErrorExportar(null)
    try {
      const excel = await adminApi.exportarExcel(filtros, incluirDni)
      guardarArchivo(excel, `inscripciones-${hoyEnLima()}.xlsx`)
    } catch (e) {
      setErrorExportar(mensajeError(e))
    } finally {
      setExportando(null)
    }
  }

  async function exportarPdf() {
    setExportando('pdf')
    setErrorExportar(null)
    try {
      const pdf = await adminApi.exportarPdf(filtros, incluirDni)
      guardarArchivo(pdf, `inscripciones-${hoyEnLima()}.pdf`)
    } catch (e) {
      setErrorExportar(mensajeError(e))
    } finally {
      setExportando(null)
    }
  }

  return (
    <>
      <div className="acciones-admin toggle-registro">
        <button
          type="button"
          className="boton"
          aria-expanded={registrando}
          onClick={() => setRegistrando((abierto) => !abierto)}
        >
          {registrando ? 'Cerrar registro' : 'Registrar inscripción'}
        </button>
      </div>
      {registrando && (
        <NuevaInscripcionAdmin
          onCreada={() => {
            setRegistrando(false)
            setFiltros({ pagina: 1 })
            void refetch()
          }}
        />
      )}
      <div className="filtros">
        <label>
          Sede
          <select
            value={filtros.sede_id ?? ''}
            onChange={(e) =>
              filtrar({ sede_id: Number(e.target.value) || undefined, franja_id: undefined })
            }
          >
            <option value="">Todas</option>
            {sedes.map(([id, nombre]) => (
              <option key={id} value={id}>
                {nombre}
              </option>
            ))}
          </select>
        </label>
        <label>
          Franja
          <select
            value={filtros.franja_id ?? ''}
            onChange={(e) => filtrar({ franja_id: Number(e.target.value) || undefined })}
          >
            <option value="">Todas</option>
            {franjasDeSede.map((f) => (
              <option key={f.id} value={f.id}>
                {f.sede} · {rangoHoras(f.hora_inicio, f.hora_fin)} · {f.categoria}
              </option>
            ))}
          </select>
        </label>
        <label>
          Estado
          <select
            value={filtros.estado ?? ''}
            onChange={(e) =>
              filtrar({ estado: (e.target.value || undefined) as EstadoInscripcion | undefined })
            }
          >
            <option value="">Todos</option>
            {ESTADOS.map((estado) => (
              <option key={estado.valor} value={estado.valor}>
                {estado.texto}
              </option>
            ))}
          </select>
        </label>
        <label className="casilla">
          <input
            type="checkbox"
            checked={Boolean(filtros.con_captura)}
            onChange={(e) => filtrar({ con_captura: e.target.checked || undefined })}
          />
          Con captura sin registrar
        </label>
        <div className="exportar">
          <label className="casilla">
            <input
              type="checkbox"
              checked={incluirDni}
              onChange={(e) => setIncluirDni(e.target.checked)}
            />
            Con DNI
          </label>
          <button
            type="button"
            className="boton boton-secundario"
            onClick={() => void exportarExcel()}
            disabled={exportando !== null}
          >
            {exportando === 'excel' ? 'Exportando…' : 'Exportar Excel'}
          </button>
          <button
            type="button"
            className="boton boton-secundario"
            onClick={() => void exportarPdf()}
            disabled={exportando !== null}
          >
            {exportando === 'pdf' ? 'Generando…' : 'Exportar PDF'}
          </button>
        </div>
      </div>
      {errorExportar && (
        <p role="alert" className="error">
          {errorExportar}
        </p>
      )}

      {isPending && <p role="status">Cargando…</p>}
      {isError && (
        <div role="alert" className="alerta-error">
          <p>{mensajeError(error)}</p>
          <button type="button" className="boton" onClick={() => void refetch()}>
            Reintentar
          </button>
        </div>
      )}
      {data && data.items.length === 0 && <p>No hay inscripciones con esos filtros.</p>}
      {data && data.items.length > 0 && (
        <>
          <div className="tabla-admin-contenedor">
            <table className="tabla-admin">
              <thead>
                <tr>
                  <th>Código</th>
                  <th>Alumno</th>
                  <th>Apoderado</th>
                  <th>Sede y franja</th>
                  <th>Nivel</th>
                  <th>Estado</th>
                  <th>Pago</th>
                  <th>Total</th>
                  <th>
                    <span className="solo-lector">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((i) => (
                  <tr key={i.id} aria-selected={i.id === seleccionada}>
                    <td>{i.codigo}</td>
                    <td>
                      {i.alumno.nombres} {i.alumno.apellidos}
                    </td>
                    <td>
                      {i.apoderado.nombres} {i.apoderado.apellidos}
                      {i.apoderado.telefono && <small> · {i.apoderado.telefono}</small>}
                    </td>
                    <td>
                      {i.sede} · {rangoHoras(i.hora_inicio, i.hora_fin)}
                    </td>
                    <td>{i.nivel ?? '—'}</td>
                    <td>
                      {textoEstado(i)}
                      {i.capturas.length > 0 && !i.pago && (
                        <>
                          <br />
                          <strong className="chip chip-pendiente">📎 Captura</strong>
                        </>
                      )}
                      {i.pagos_por_devolver.length > 0 && (
                        <>
                          <br />
                          <strong className="chip chip-pendiente">Pago por revisar</strong>
                        </>
                      )}
                    </td>
                    <td>
                      <Pago inscripcion={i} />
                    </td>
                    <td>{formatoSoles(i.monto_total_centimos)}</td>
                    <td>
                      <button
                        type="button"
                        className="enlace"
                        onClick={() => setSeleccionada(i.id === seleccionada ? null : i.id)}
                        aria-label={`Ver ${i.codigo}`}
                      >
                        {i.id === seleccionada ? 'Cerrar' : 'Ver'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="paginacion">
            <button
              type="button"
              className="boton boton-secundario"
              disabled={(filtros.pagina ?? 1) <= 1}
              onClick={() => setFiltros((f) => ({ ...f, pagina: (f.pagina ?? 1) - 1 }))}
            >
              Anterior
            </button>
            <span>
              Página {data.pagina} de {paginas} · {data.total} inscripciones
            </span>
            <button
              type="button"
              className="boton boton-secundario"
              disabled={data.pagina >= paginas}
              onClick={() => setFiltros((f) => ({ ...f, pagina: (f.pagina ?? 1) + 1 }))}
            >
              Siguiente
            </button>
          </div>
        </>
      )}
      {detalle && (
        <DetalleInscripcion
          key={detalle.id}
          inscripcion={detalle}
          franja={franjas.find((f) => f.id === detalle.franja_id)}
        />
      )}
    </>
  )
}
