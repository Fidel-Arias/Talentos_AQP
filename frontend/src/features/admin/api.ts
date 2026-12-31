// Acceso a /api/v1/inscripciones/admin (VG-11). Solo para el rol admin.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiArchivo, apiGet, apiPatch, apiPost } from '../../api/client'
import type { Categoria, EstadoInscripcion } from '../inscripciones/tipos'
import type {
  CambioFranja,
  CambioPeriodo,
  Cancha,
  CapturasPendientes,
  CompletarInscripcionAdmin,
  CategoriaEntrada,
  FiltrosInscripciones,
  FranjaAdmin,
  InscripcionAdmin,
  InscripcionAdminEntrada,
  MedioPago,
  MotivoRetiro,
  NuevaFranja,
  NuevaTarifa,
  PagoManual,
  PaginaInscripciones,
  Periodo,
  Tarifa,
} from './tipos'

const BASE = '/inscripciones/admin'

function consulta(filtros: FiltrosInscripciones & { incluir_dni?: boolean }): string {
  const params = new URLSearchParams()
  for (const [clave, valor] of Object.entries(filtros)) {
    if (valor !== undefined && valor !== '') params.set(clave, String(valor))
  }
  const texto = params.toString()
  return texto ? `?${texto}` : ''
}

/** Los tests pueden espiar sus métodos con vi.spyOn. */
export const adminApi = {
  crearInscripcion: (datos: InscripcionAdminEntrada) =>
    apiPost<InscripcionAdmin>(`${BASE}/inscripciones`, datos),
  completarInscripcion: (id: number, datos: CompletarInscripcionAdmin) =>
    apiPatch<InscripcionAdmin>(`${BASE}/inscripciones/${id}/datos`, datos),
  listarInscripciones: (filtros: FiltrosInscripciones) =>
    apiGet<PaginaInscripciones>(`${BASE}/inscripciones${consulta(filtros)}`),
  exportarExcel: (filtros: FiltrosInscripciones, incluirDni: boolean) =>
    apiArchivo(
      `${BASE}/inscripciones.xlsx${consulta({ ...filtros, pagina: undefined, incluir_dni: incluirDni || undefined })}`,
    ),
  exportarPdf: (filtros: FiltrosInscripciones, incluirDni: boolean) =>
    apiArchivo(
      `${BASE}/inscripciones.pdf${consulta({ ...filtros, pagina: undefined, incluir_dni: incluirDni || undefined })}`,
    ),
  /** La captura del pago que subió el apoderado (cambio C-17), con la sesión del admin. */
  obtenerCaptura: (inscripcionId: number, capturaId: number) =>
    apiArchivo(`${BASE}/inscripciones/${inscripcionId}/capturas/${capturaId}`),
  /** Inscripciones con captura y sin pago registrado: el aviso de la cabecera (VG-35). */
  capturasPendientes: () => apiGet<CapturasPendientes>(`${BASE}/inscripciones/capturas-pendientes`),
  registrarPagoManual: (id: number, datos: PagoManual) =>
    apiPost<InscripcionAdmin>(`${BASE}/inscripciones/${id}/pago-manual`, datos),
  anular: (id: number, motivo: string) =>
    apiPost<InscripcionAdmin>(`${BASE}/inscripciones/${id}/anulacion`, { motivo }),
  archivar: (id: number, motivo: MotivoRetiro) =>
    apiPost<InscripcionAdmin>(`${BASE}/inscripciones/${id}/archivar`, { motivo }),
  asignarHorario: (id: number, horarioId: number, nivelId: number) =>
    apiPost<InscripcionAdmin>(`${BASE}/inscripciones/${id}/horario`, {
      horario_id: horarioId,
      nivel_id: nivelId,
    }),
  listarTarifas: () => apiGet<Tarifa[]>(`${BASE}/tarifas`),
  fijarTarifa: (datos: NuevaTarifa) => apiPatch<Tarifa[]>(`${BASE}/tarifas`, datos),
  listarFranjas: () => apiGet<FranjaAdmin[]>(`${BASE}/franjas`),
  cambiarFranja: (id: number, cambios: CambioFranja) =>
    apiPatch<FranjaAdmin>(`${BASE}/franjas/${id}`, cambios),
  crearFranja: (datos: NuevaFranja) => apiPost<FranjaAdmin>(`${BASE}/franjas`, datos),
  cambiarCanchas: (horarioId: number, canchas: number[]) =>
    apiPatch<FranjaAdmin>(`${BASE}/horarios/${horarioId}`, { canchas }),
  listarCanchas: () => apiGet<Cancha[]>(`${BASE}/canchas`),
  listarCategorias: () => apiGet<Categoria[]>(`${BASE}/categorias`),
  cambiarCategoria: (id: number, datos: CategoriaEntrada) =>
    apiPatch<Categoria>(`${BASE}/categorias/${id}`, datos),
  crearCategoria: (datos: CategoriaEntrada) => apiPost<Categoria>(`${BASE}/categorias`, datos),
  obtenerPeriodo: () => apiGet<Periodo>(`${BASE}/periodo`),
  cambiarPeriodo: (datos: CambioPeriodo) => apiPatch<Periodo>(`${BASE}/periodo`, datos),
}

const claves = {
  inscripciones: ['admin', 'inscripciones'] as const,
  tarifas: ['admin', 'tarifas'] as const,
  franjas: ['admin', 'franjas'] as const,
  canchas: ['admin', 'canchas'] as const,
  categorias: ['admin', 'categorias'] as const,
  periodo: ['admin', 'periodo'] as const,
}

export function usePeriodo() {
  return useQuery({ queryKey: claves.periodo, queryFn: () => adminApi.obtenerPeriodo() })
}

export function useCambiarPeriodo() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos: CambioPeriodo) => adminApi.cambiarPeriodo(datos),
    onSuccess: (periodo) => {
      queryClient.setQueryData(claves.periodo, periodo)
      // La landing y el asistente leen las fechas de la oferta; las inscripciones cambian de día.
      void queryClient.invalidateQueries({ queryKey: ['oferta'] })
      void queryClient.invalidateQueries({ queryKey: claves.inscripciones })
    },
  })
}

export function useInscripcionesAdmin(filtros: FiltrosInscripciones) {
  return useQuery({
    queryKey: [...claves.inscripciones, filtros],
    queryFn: () => adminApi.listarInscripciones(filtros),
  })
}

export function useCrearInscripcionAdmin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos: InscripcionAdminEntrada) => adminApi.crearInscripcion(datos),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: claves.inscripciones })
      void queryClient.invalidateQueries({ queryKey: ['oferta'] })
    },
  })
}

export function useCompletarInscripcionAdmin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, datos }: { id: number; datos: CompletarInscripcionAdmin }) =>
      adminApi.completarInscripcion(id, datos),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: claves.inscripciones })
    },
  })
}

/** Bajo la clave de inscripciones: se vuelve a pedir al registrar un pago o anular. */
export function useCapturasPendientes() {
  return useQuery({
    queryKey: [...claves.inscripciones, 'capturas-pendientes'],
    queryFn: () => adminApi.capturasPendientes(),
  })
}

export function useFranjasAdmin() {
  return useQuery({ queryKey: claves.franjas, queryFn: () => adminApi.listarFranjas() })
}

export function useTarifas() {
  return useQuery({ queryKey: claves.tarifas, queryFn: () => adminApi.listarTarifas() })
}

/** Acciones sobre una inscripción: al terminar, la lista se vuelve a pedir. */
function useAccionInscripcion<V>(accion: (variables: V) => Promise<InscripcionAdmin>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: accion,
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: claves.inscripciones }),
        queryClient.invalidateQueries({ queryKey: claves.franjas }),
        queryClient.invalidateQueries({ queryKey: ['oferta'] }),
      ]),
  })
}

export const usePagoManual = () =>
  useAccionInscripcion((v: { id: number; datos: PagoManual }) =>
    adminApi.registrarPagoManual(v.id, v.datos),
  )

export const useAnular = () =>
  useAccionInscripcion((v: { id: number; motivo: string }) => adminApi.anular(v.id, v.motivo))

export const useArchivar = () =>
  useAccionInscripcion((v: { id: number; motivo: MotivoRetiro }) =>
    adminApi.archivar(v.id, v.motivo),
  )

export const useAsignarHorario = () =>
  useAccionInscripcion((v: { id: number; horarioId: number; nivelId: number }) =>
    adminApi.asignarHorario(v.id, v.horarioId, v.nivelId),
  )

export function useFijarTarifa() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos: NuevaTarifa) => adminApi.fijarTarifa(datos),
    onSuccess: (tarifas) => queryClient.setQueryData(claves.tarifas, tarifas),
  })
}

/** Tras cambiar el catálogo, se recargan las franjas del panel y la oferta pública. */
function useRecargarCatalogo() {
  const queryClient = useQueryClient()
  return () => {
    void queryClient.invalidateQueries({ queryKey: claves.franjas })
    void queryClient.invalidateQueries({ queryKey: claves.categorias })
    void queryClient.invalidateQueries({ queryKey: ['oferta'] })
  }
}

export function useCambiarFranja() {
  const recargar = useRecargarCatalogo()
  return useMutation({
    mutationFn: (v: { id: number } & CambioFranja) => {
      const { id, ...cambios } = v
      return adminApi.cambiarFranja(id, cambios)
    },
    onSuccess: recargar,
  })
}

export function useCrearFranja() {
  const recargar = useRecargarCatalogo()
  return useMutation({
    mutationFn: (datos: NuevaFranja) => adminApi.crearFranja(datos),
    onSuccess: recargar,
  })
}

export function useCambiarCanchas() {
  const recargar = useRecargarCatalogo()
  return useMutation({
    mutationFn: (v: { horarioId: number; canchas: number[] }) =>
      adminApi.cambiarCanchas(v.horarioId, v.canchas),
    onSuccess: recargar,
  })
}

export function useCanchas() {
  return useQuery({ queryKey: claves.canchas, queryFn: () => adminApi.listarCanchas() })
}

export const ESTADOS: { valor: EstadoInscripcion; texto: string }[] = [
  { valor: 'pendiente_pago', texto: 'Falta pagar' },
  { valor: 'pendiente_examen', texto: 'Pagado, falta examen' },
  { valor: 'matriculada', texto: 'Matriculado' },
  { valor: 'en_revision', texto: 'En revisión' },
  { valor: 'vencida', texto: 'Reserva vencida' },
  { valor: 'anulada', texto: 'Anulada' },
]

export const TEXTO_MEDIO: Record<MedioPago, string> = {
  efectivo: 'Efectivo',
  yape_directo: 'Yape directo',
  plin: 'Plin',
  transferencia: 'Transferencia',
  yape_pasarela: 'Yape (Mercado Pago)',
  tarjeta_pasarela: 'Tarjeta (Mercado Pago)',
}

export function useCategoriasAdmin() {
  return useQuery({ queryKey: claves.categorias, queryFn: () => adminApi.listarCategorias() })
}

export function useGuardarCategoria() {
  const recargar = useRecargarCatalogo()
  return useMutation({
    mutationFn: (v: { id: number | null; datos: CategoriaEntrada }) =>
      v.id === null ? adminApi.crearCategoria(v.datos) : adminApi.cambiarCategoria(v.id, v.datos),
    onSuccess: recargar,
  })
}
