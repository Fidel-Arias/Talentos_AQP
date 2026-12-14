import { createContext, useContext } from 'react'
import type { Usuario } from '../../api/client'

export interface DatosRegistro {
  nombres: string
  apellidos: string
  correo: string
  telefono: string
  contrasena: string
}

export interface ContextoSesion {
  usuario: Usuario | null
  /** true mientras se intenta recuperar la sesión con la cookie de refresh. */
  cargando: boolean
  iniciarSesion: (correo: string, contrasena: string) => Promise<Usuario>
  registrar: (datos: DatosRegistro) => Promise<Usuario>
  cerrarSesion: () => Promise<void>
}

export const SesionContext = createContext<ContextoSesion | null>(null)

export function useSesion(): ContextoSesion {
  const contexto = useContext(SesionContext)
  if (!contexto) throw new Error('useSesion debe usarse dentro de <SesionProvider>')
  return contexto
}
