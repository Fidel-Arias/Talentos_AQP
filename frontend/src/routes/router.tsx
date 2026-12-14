import { createBrowserRouter } from 'react-router'
import Layout from '../components/Layout'
import AdminPage from '../features/admin/AdminPage'
import LoginPage from '../features/auth/LoginPage'
import RegistroPage from '../features/auth/RegistroPage'
import RutaProtegida from '../features/auth/RutaProtegida'
import { SesionProvider } from '../features/auth/SesionProvider'
import InscripcionPage from '../features/inscripciones/InscripcionPage'
import MisInscripcionesPage from '../features/inscripciones/MisInscripcionesPage'
import OfertaPage from '../features/inscripciones/OfertaPage'
import ResultadoPagoPage from '../features/inscripciones/ResultadoPagoPage'
import NoEncontradoPage from './NoEncontradoPage'

export const rutas = [
  {
    path: '/',
    element: (
      <SesionProvider>
        <Layout />
      </SesionProvider>
    ),
    children: [
      { index: true, element: <OfertaPage /> },
      { path: 'login', element: <LoginPage /> },
      { path: 'registro', element: <RegistroPage /> },
      {
        path: 'matricula',
        element: (
          <RutaProtegida>
            <InscripcionPage />
          </RutaProtegida>
        ),
      },
      {
        path: 'mis-inscripciones',
        element: (
          <RutaProtegida>
            <MisInscripcionesPage />
          </RutaProtegida>
        ),
      },
      { path: 'pago/:resultado', element: <ResultadoPagoPage /> },
      {
        path: 'admin',
        element: (
          <RutaProtegida roles={['admin']}>
            <AdminPage />
          </RutaProtegida>
        ),
      },
      { path: '*', element: <NoEncontradoPage /> },
    ],
  },
]

export const router = createBrowserRouter(rutas)
