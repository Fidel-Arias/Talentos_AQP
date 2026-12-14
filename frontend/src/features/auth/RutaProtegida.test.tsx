import { render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import type { Rol, Usuario } from '../../api/client'
import RutaProtegida from './RutaProtegida'
import { SesionContext, type ContextoSesion } from './sesion'

function usuarioCon(rol: Rol): Usuario {
  return { id: 1, nombres: 'Ana', apellidos: 'Pérez', correo: 'ana@x.pe', telefono: null, rol }
}

function renderizar(sesion: Partial<ContextoSesion>, ruta = '/admin') {
  const valor: ContextoSesion = {
    usuario: null,
    cargando: false,
    iniciarSesion: async () => usuarioCon('apoderado'),
    registrar: async () => usuarioCon('apoderado'),
    cerrarSesion: async () => {},
    ...sesion,
  }
  const router = createMemoryRouter(
    [
      { path: '/login', element: <p>Página de login</p> },
      {
        path: '/admin',
        element: (
          <RutaProtegida roles={['admin']}>
            <p>Panel secreto</p>
          </RutaProtegida>
        ),
      },
      {
        path: '/matricula',
        element: (
          <RutaProtegida>
            <p>Formulario de matrícula</p>
          </RutaProtegida>
        ),
      },
    ],
    { initialEntries: [ruta] },
  )
  render(
    <SesionContext value={valor}>
      <RouterProvider router={router} />
    </SesionContext>,
  )
  return router
}

describe('RutaProtegida', () => {
  it('espera mientras se recupera la sesión', () => {
    renderizar({ cargando: true })
    expect(screen.getByRole('status')).toHaveTextContent('Cargando')
    expect(screen.queryByText('Panel secreto')).not.toBeInTheDocument()
  })

  it('redirige al login sin sesión y recuerda la ruta de origen', async () => {
    const router = renderizar({ usuario: null }, '/matricula?x=1')
    expect(await screen.findByText('Página de login')).toBeInTheDocument()
    expect(router.state.location.state).toEqual({ desde: '/matricula?x=1' })
  })

  it('deniega el acceso si el rol no está permitido', () => {
    renderizar({ usuario: usuarioCon('apoderado') })
    expect(screen.getByRole('heading', { name: 'Acceso denegado' })).toBeInTheDocument()
    expect(screen.queryByText('Panel secreto')).not.toBeInTheDocument()
  })

  it('muestra el contenido al rol permitido', () => {
    renderizar({ usuario: usuarioCon('admin') })
    expect(screen.getByText('Panel secreto')).toBeInTheDocument()
  })

  it('sin roles, deja pasar a cualquier usuario con sesión', () => {
    renderizar({ usuario: usuarioCon('apoderado') }, '/matricula')
    expect(screen.getByText('Formulario de matrícula')).toBeInTheDocument()
  })
})
