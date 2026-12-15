import { useState } from 'react'
import { useCapturasPendientes } from './api'
import CategoriasAdmin from './CategoriasAdmin'
import FranjasAdmin from './FranjasAdmin'
import InscripcionesAdmin from './InscripcionesAdmin'
import PeriodoAdmin from './PeriodoAdmin'
import TarifasAdmin from './TarifasAdmin'
import type { FiltrosInscripciones } from './tipos'

// VG-11 · P-13, P-14 y P-15 (parcial): panel mínimo para el propietario y las secretarias.
// Pensado para PC. La ruta /admin exige el rol admin (RutaProtegida).

const PESTANAS = {
  inscripciones: 'Inscripciones',
  precios: 'Precios',
  franjas: 'Franjas',
  edades: 'Edades',
  periodo: 'Periodo',
} as const
type Pestana = keyof typeof PESTANAS

/** "N capturas por revisar": al hacer clic, muestra solo esas inscripciones (VG-35). */
function AvisoCapturas({ onVer }: { onVer: () => void }) {
  const { data } = useCapturasPendientes()
  if (!data || data.total === 0) return null
  return (
    <button type="button" className="aviso-capturas" onClick={onVer}>
      📎 {data.total} {data.total === 1 ? 'captura por revisar' : 'capturas por revisar'}
    </button>
  )
}

export default function AdminPage() {
  const [pestana, setPestana] = useState<Pestana>('inscripciones')
  const [filtros, setFiltros] = useState<FiltrosInscripciones>({ pagina: 1 })

  function verCapturas() {
    setFiltros({ pagina: 1, con_captura: true })
    setPestana('inscripciones')
  }

  return (
    <section className="admin">
      <div className="cabecera-admin">
        <h1>Panel administrativo</h1>
        <AvisoCapturas onVer={verCapturas} />
      </div>
      <div role="tablist" aria-label="Secciones del panel" className="pestanas">
        {(Object.keys(PESTANAS) as Pestana[]).map((clave) => (
          <button
            key={clave}
            type="button"
            role="tab"
            aria-selected={pestana === clave}
            onClick={() => setPestana(clave)}
          >
            {PESTANAS[clave]}
          </button>
        ))}
      </div>
      <div key={pestana} role="tabpanel" aria-label={PESTANAS[pestana]} className="panel-cambio">
        {pestana === 'inscripciones' && (
          <InscripcionesAdmin filtros={filtros} setFiltros={setFiltros} />
        )}
        {pestana === 'precios' && <TarifasAdmin />}
        {pestana === 'franjas' && <FranjasAdmin />}
        {pestana === 'edades' && <CategoriasAdmin />}
        {pestana === 'periodo' && <PeriodoAdmin />}
      </div>
    </section>
  )
}
