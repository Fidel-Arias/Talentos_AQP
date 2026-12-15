import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  alCambiarSesion,
  apiPost,
  fijarSesion,
  puedeHaberSesion,
  renovarSesion,
  type RespuestaToken,
  type Usuario,
} from '../../api/client'
import { SesionContext, type ContextoSesion, type DatosRegistro } from './sesion'

// Se renueva el access token un minuto antes de que venza.
const MARGEN_RENOVACION_MS = 60_000

export function SesionProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  // Sin marca de sesión no hay nada que renovar: la página se muestra de inmediato
  const [cargando, setCargando] = useState(puedeHaberSesion)

  useEffect(() => {
    let temporizador: ReturnType<typeof setTimeout> | undefined
    let activo = true

    const quitarOyente = alCambiarSesion((sesion) => {
      clearTimeout(temporizador)
      setUsuario(sesion?.usuario ?? null)
      if (sesion) {
        const espera = Math.max(sesion.expires_in * 1000 - MARGEN_RENOVACION_MS, 10_000)
        temporizador = setTimeout(() => void renovarSesion(), espera)
      }
    })

    // Al cargar la página el access token no existe (vive en memoria): se pide uno nuevo
    // con la cookie de refresh, solo si este navegador inició sesión antes. Así una visita
    // anónima no genera un 401. (Un futuro inicio con Google, que deja la cookie y redirige,
    // debe llamar a renovarSesion() en su página de retorno.)
    if (puedeHaberSesion()) {
      void renovarSesion().finally(() => {
        if (activo) setCargando(false)
      })
    }

    return () => {
      activo = false
      clearTimeout(temporizador)
      quitarOyente()
    }
  }, [])

  const iniciarSesion = useCallback(async (correo: string, contrasena: string) => {
    const sesion = await apiPost<RespuestaToken>('/auth/login', { correo, contrasena })
    fijarSesion(sesion)
    return sesion.usuario
  }, [])

  const registrar = useCallback(
    async (datos: DatosRegistro) => {
      await apiPost<Usuario>('/auth/registro', datos)
      return iniciarSesion(datos.correo, datos.contrasena)
    },
    [iniciarSesion],
  )

  const cerrarSesion = useCallback(async () => {
    try {
      await apiPost<void>('/auth/logout')
    } finally {
      fijarSesion(null)
    }
  }, [])

  const valor = useMemo<ContextoSesion>(
    () => ({ usuario, cargando, iniciarSesion, registrar, cerrarSesion }),
    [usuario, cargando, iniciarSesion, registrar, cerrarSesion],
  )

  return <SesionContext value={valor}>{children}</SesionContext>
}
