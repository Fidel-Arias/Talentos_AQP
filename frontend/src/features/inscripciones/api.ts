// Acceso a /api/v1/inscripciones (contrato: docs/inscripciones/02-diseno-solucion.md §5).
//
// Por defecto llama al backend (VG-8). Con VITE_USAR_MOCKS=true usa una API simulada en
// el navegador con el mismo contrato (mocks/), para trabajar sin backend. Solo funciona en
// desarrollo: el build de producción siempre llama al backend real y no incluye los mocks.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiArchivo, apiGet, apiPost, apiSubir } from '../../api/client'
import { apiSimulada } from './mocks/api'
import type {
  DatosPagoManual,
  Inscripcion,
  NuevaInscripcion,
  Oferta,
  PreferenciaPago,
  Sexo,
  Sitio,
  Sugerencias,
} from './tipos'

export interface InscripcionesApi {
  obtenerOferta(): Promise<Oferta>
  obtenerSugerencias(fechaNacimiento: string, sexo: Sexo): Promise<Sugerencias>
  crearInscripcion(datos: NuevaInscripcion): Promise<Inscripcion>
  listarInscripciones(): Promise<Inscripcion[]>
  /**
   * Crea la preferencia de Checkout Pro (POST /inscripciones/{id}/pagos) y devuelve la URL a la
   * que se redirige (VG-9). Errores: 410 RESERVA_VENCIDA, 409 ESTADO_NO_PERMITE,
   * 503 PAGO_NO_DISPONIBLE, 502 ERROR_PASARELA.
   */
  iniciarPago(id: number): Promise<PreferenciaPago>
  /**
   * Consulta a Mercado Pago los pagos de la inscripción y los aplica (POST
   * /inscripciones/{id}/pagos/verificar): respaldo si el webhook no llegó. Devuelve la
   * inscripción actualizada. Errores: 429 DEMASIADOS_INTENTOS, 503 PAGO_NO_DISPONIBLE,
   * 502 ERROR_PASARELA.
   */
  verificarPago(id: number): Promise<Inscripcion>
  /** Comprobante de matrícula en PDF (VG-10). Solo el dueño de la inscripción o un admin. */
  descargarComprobante(id: number): Promise<Blob>
  /**
   * Sube la captura del Yape o de la transferencia (POST /inscripciones/{id}/capturas, cambio
   * C-17). Devuelve la inscripción con sus capturas. Errores: 422 CAPTURA_INVALIDA,
   * 409 LIMITE_CAPTURAS o ESTADO_NO_PERMITE.
   */
  subirCaptura(id: number, archivo: Blob): Promise<Inscripcion>
  /** Yape y cuenta de la academia para el pago manual (RF-11). */
  obtenerDatosPagoManual(): Promise<DatosPagoManual>
  /** WhatsApp de la academia y formas de pago disponibles. Público: no pide sesión. */
  obtenerSitio(): Promise<Sitio>
}

/** Implementación que llama al backend. Exportada para los tests. */
export const apiReal: InscripcionesApi = {
  obtenerOferta: () => apiGet<Oferta>('/inscripciones/oferta'),
  obtenerSugerencias: (fechaNacimiento, sexo) =>
    apiGet<Sugerencias>(
      `/inscripciones/oferta/sugerencias?${new URLSearchParams({ fecha_nacimiento: fechaNacimiento, sexo })}`,
    ),
  crearInscripcion: (datos) => apiPost<Inscripcion>('/inscripciones', datos),
  listarInscripciones: () => apiGet<Inscripcion[]>('/inscripciones'),
  iniciarPago: (id) => apiPost<PreferenciaPago>(`/inscripciones/${id}/pagos`, {}),
  verificarPago: (id) => apiPost<Inscripcion>(`/inscripciones/${id}/pagos/verificar`, {}),
  descargarComprobante: (id) => apiArchivo(`/inscripciones/${id}/comprobante`),
  subirCaptura: (id, archivo) => apiSubir<Inscripcion>(`/inscripciones/${id}/capturas`, archivo),
  obtenerDatosPagoManual: () => apiGet<DatosPagoManual>('/inscripciones/pago-manual'),
  obtenerSitio: () => apiGet<Sitio>('/inscripciones/sitio'),
}

export const usaMocks = import.meta.env.DEV && import.meta.env.VITE_USAR_MOCKS === 'true'

/** Implementación activa. Los tests pueden espiar sus métodos con vi.spyOn. */
export const inscripcionesApi: InscripcionesApi = usaMocks ? apiSimulada : apiReal

// --- Hooks de TanStack Query --------------------------------------------------------

export const claves = {
  oferta: ['oferta'] as const,
  sugerencias: (fechaNacimiento: string, sexo: Sexo) =>
    ['sugerencias', fechaNacimiento, sexo] as const,
  inscripciones: ['inscripciones'] as const,
  pagoManual: ['pago-manual'] as const,
  sitio: ['sitio'] as const,
}

export function useDatosPagoManual() {
  return useQuery({
    queryKey: claves.pagoManual,
    queryFn: () => inscripcionesApi.obtenerDatosPagoManual(),
    staleTime: Infinity, // cambia solo al reiniciar el servidor
  })
}

/** Contacto y formas de pago del sitio. Cambian solo al reiniciar el servidor. */
export function useSitio() {
  return useQuery({
    queryKey: claves.sitio,
    queryFn: () => inscripcionesApi.obtenerSitio(),
    staleTime: Infinity,
  })
}

export function useOferta() {
  return useQuery({ queryKey: claves.oferta, queryFn: () => inscripcionesApi.obtenerOferta() })
}

export function useSugerencias(fechaNacimiento: string, sexo: Sexo | '') {
  return useQuery({
    queryKey: claves.sugerencias(fechaNacimiento, sexo as Sexo),
    queryFn: () => inscripcionesApi.obtenerSugerencias(fechaNacimiento, sexo as Sexo),
    enabled: Boolean(fechaNacimiento && sexo),
    staleTime: 0, // los cupos cambian: siempre datos frescos
  })
}

export function useCrearInscripcion() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (datos: NuevaInscripcion) => inscripcionesApi.crearInscripcion(datos),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: claves.inscripciones })
      void queryClient.invalidateQueries({ queryKey: claves.oferta })
    },
  })
}

/**
 * `refetchInterval` decide, con los datos actuales, cada cuántos ms volver a consultar
 * (`false` = no). Lo usa la página de retorno del pago para esperar la confirmación.
 */
export function useMisInscripciones(
  refetchInterval?: (datos: Inscripcion[] | undefined) => number | false,
) {
  return useQuery({
    queryKey: claves.inscripciones,
    queryFn: () => inscripcionesApi.listarInscripciones(),
    refetchInterval: refetchInterval ? (consulta) => refetchInterval(consulta.state.data) : false,
  })
}

export function useIniciarPago() {
  return useMutation({
    mutationFn: (id: number) => inscripcionesApi.iniciarPago(id),
    // Checkout Pro de Mercado Pago (VG-9): se sale de la aplicación para pagar.
    onSuccess: ({ init_point }) => window.location.assign(init_point),
  })
}

/** "Ya pagué": verifica el pago en Mercado Pago y deja la lista con la inscripción al día. */
export function useVerificarPago() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => inscripcionesApi.verificarPago(id),
    onSuccess: (actualizada) => {
      queryClient.setQueryData<Inscripcion[]>(claves.inscripciones, (lista) =>
        lista?.map((i) => (i.id === actualizada.id ? actualizada : i)),
      )
    },
  })
}

/** Sube la captura del pago y deja la lista de inscripciones al día (cambio C-17). */
export function useSubirCaptura() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, archivo }: { id: number; archivo: Blob }) =>
      inscripcionesApi.subirCaptura(id, archivo),
    onSuccess: (actualizada) => {
      queryClient.setQueryData<Inscripcion[]>(claves.inscripciones, (lista) =>
        lista?.map((i) => (i.id === actualizada.id ? actualizada : i)),
      )
    },
  })
}
