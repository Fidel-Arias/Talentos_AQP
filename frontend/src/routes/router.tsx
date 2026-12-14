import { createBrowserRouter } from 'react-router'
import Layout from '../components/Layout'
import AdminPage from '../features/admin/AdminPage'
import InscripcionPage from '../features/inscripciones/InscripcionPage'
import OfertaPage from '../features/inscripciones/OfertaPage'
import ResultadoPagoPage from '../features/inscripciones/ResultadoPagoPage'
import NoEncontradoPage from './NoEncontradoPage'

export const rutas = [
  {
    path: '/',
    element: <Layout />,
    children: [
      { index: true, element: <OfertaPage /> },
      { path: 'matricula', element: <InscripcionPage /> },
      { path: 'pago/:resultado', element: <ResultadoPagoPage /> },
      { path: 'admin', element: <AdminPage /> },
      { path: '*', element: <NoEncontradoPage /> },
    ],
  },
]

export const router = createBrowserRouter(rutas)
