import type { ReactNode } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'
import type { Rol } from '../../api/client'
import { useSesion } from './sesion'

interface Props {
  /** Si se indica, solo estos roles pueden entrar. */
  roles?: Rol[]
  children?: ReactNode
}

export default function RutaProtegida({ roles, children }: Props) {
  const { usuario, cargando } = useSesion()
  const ubicacion = useLocation()

  if (cargando) return <p role="status">Cargando…</p>

  if (!usuario) {
    return <Navigate to="/login" replace state={{ desde: ubicacion.pathname + ubicacion.search }} />
  }

  if (roles && !roles.includes(usuario.rol)) {
    return (
      <section>
        <h1>Acceso denegado</h1>
        <p>Tu cuenta no tiene permiso para ver esta página.</p>
      </section>
    )
  }

  return children ?? <Outlet />
}
