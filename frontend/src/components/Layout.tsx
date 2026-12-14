import { Link, Outlet } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { apiGet } from '../api/client'

function EstadoApi() {
  const { isSuccess, isError } = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<{ estado: string }>('/health'),
  })
  const texto = isSuccess ? 'API conectada' : isError ? 'API sin conexión' : 'Conectando…'
  return <small className="estado-api">{texto}</small>
}

export default function Layout() {
  return (
    <>
      <header className="cabecera">
        <Link to="/" className="marca">
          Talentos AQP
        </Link>
        <nav>
          <Link to="/matricula">Matricular</Link>
        </nav>
      </header>
      <main className="contenido">
        <Outlet />
      </main>
      <footer className="pie">
        <EstadoApi />
      </footer>
    </>
  )
}
