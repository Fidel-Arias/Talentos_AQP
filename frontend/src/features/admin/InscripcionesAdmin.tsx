import { Fragment, useState, type Dispatch, type SetStateAction } from 'react'
import { guardarArchivo } from '../../lib/archivos'
import { formatoSoles, hoyEnLima, rangoHoras } from '../../lib/formato'
import { useOferta } from '../inscripciones/api'
import { adminApi, TEXTO_MEDIO, useArchivar, useFranjasAdmin, useInscripcionesAdmin } from './api'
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

function conceptosPago(inscripcion: InscripcionAdmin): string {
  const pension = {
    mensual: 'Pensión mensual',
    semestral: 'Pensión semestral',
    anual: 'Pensión anual',
  }[inscripcion.plan]
  return [
    'Matrícula',
    pension,
    ...(inscripcion.monto_uniforme_centimos > 0 ? ['Uniforme'] : []),
  ].join(' + ')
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
  const archivar = useArchivar()
  const { data, isPending, isError, error, refetch } = useInscripcionesAdmin(filtros)
  const { data: franjas = [] } = useFranjasAdmin()
  const { data: oferta } = useOferta()

  const sedes = [...new Map(franjas.map((f) => [f.sede_id, f.sede])).entries()]
  const franjasDeSede = franjas.filter((f) => !filtros.sede_id || f.sede_id === filtros.sede_id)
  const paginas = data ? Math.max(1, Math.ceil(data.total / data.por_pagina)) : 1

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
        <div className="filtro-sede-columna">
          <label className="filtro-sede">
            Sede
            <select
              aria-label="Sede"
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
        </div>
        <label className="filtro-nivel">
          Nivel
          <select
            aria-label="Nivel"
            value={filtros.nivel_id ?? ''}
            onChange={(e) => filtrar({ nivel_id: Number(e.target.value) || undefined })}
          >
            <option value="">Todos</option>
            {(oferta?.niveles ?? []).map((nivel) => (
              <option key={nivel.id} value={nivel.id}>
                {nivel.nombre}
              </option>
            ))}
          </select>
        </label>
        <label className="filtro-franja">
          Horario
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
        <label className="filtro-clasificacion">
          Estado de inscripción
          <select
            aria-label="Estado de inscripción"
            value={filtros.clasificacion_pago ?? ''}
            onChange={(e) =>
              filtrar({
                clasificacion_pago: (e.target.value ||
                  undefined) as FiltrosInscripciones['clasificacion_pago'],
              })
            }
          >
            <option value="">Todos</option>
            <option value="en_revision">En revisión</option>
            <option value="pagado_sin_uniforme">Pagado: matrícula y plan</option>
            <option value="pagado_con_uniforme">Pagado: matrícula, plan y uniforme</option>
            <option value="vencida">Caducado / reserva vencida</option>
          </select>
        </label>
        <label className="casilla filtro-captura">
          <input
            type="checkbox"
            checked={Boolean(filtros.con_captura)}
            onChange={(e) => filtrar({ con_captura: e.target.checked || undefined })}
          />
          Con captura sin registrar
        </label>
        <label className="casilla filtro-retiradas">
          <input
            type="checkbox"
            checked={Boolean(filtros.incluir_anuladas)}
            onChange={(e) => filtrar({ incluir_anuladas: e.target.checked || undefined })}
          />
          Mostrar retiradas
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
      {archivar.isError && (
        <p role="alert" className="error">
          {mensajeError(archivar.error)}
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
                  <th>Pagando</th>
                  <th>Pago</th>
                  <th>Total</th>
                  <th>
                    <span className="solo-lector">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((i) => (
                  <Fragment key={i.id}>
                    <tr aria-selected={i.id === seleccionada}>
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
                      <td>{conceptosPago(i)}</td>
                      <td>
                        <Pago inscripcion={i} />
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
                      <td>{formatoSoles(i.monto_total_centimos)}</td>
                      <td>
                        <div className="acciones-tabla">
                          <button
                            type="button"
                            className="enlace"
                            onClick={() => setSeleccionada(i.id === seleccionada ? null : i.id)}
                            aria-label={`Ver ${i.codigo}`}
                          >
                            {i.id === seleccionada
                              ? 'Cerrar'
                              : i.estado === 'matriculada'
                                ? 'Ver matrícula'
                                : 'Ver'}
                          </button>
                          {(i.estado === 'pendiente_pago' || i.estado === 'vencida') &&
                            !i.pago &&
                            i.pagos_por_devolver.length === 0 &&
                            i.capturas.length === 0 && (
                              <button
                                type="button"
                                className="enlace"
                                disabled={archivar.isPending}
                                onClick={() => {
                                  if (
                                    window.confirm(
                                      `¿Quitar ${i.codigo} del historial habitual? El registro se conservará como anulado.`,
                                    )
                                  ) {
                                    archivar.mutate({
                                      id: i.id,
                                      motivo:
                                        i.estado === 'vencida'
                                          ? 'reserva_vencida'
                                          : 'matricula_duplicada',
                                    })
                                  }
                                }}
                                aria-label={`Quitar ${i.codigo} del historial`}
                              >
                                Quitar
                              </button>
                            )}
                        </div>
                      </td>
                    </tr>
                    {i.id === seleccionada && (
                      <tr className="fila-detalle-admin">
                        <td colSpan={9}>
                          <DetalleInscripcion inscripcion={i} franjas={franjas} />
                        </td>
                      </tr>
                    )}
                  </Fragment>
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
    </>
  )
}
