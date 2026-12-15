import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach } from 'vitest'

// Sin `globals: true`, Testing Library no limpia el DOM solo entre tests.
afterEach(() => cleanup())

// Los findBy*/waitFor esperan 1 s por defecto. Con la máquina cargada (CI, todo el suite en
// paralelo) la sola carga de la API simulada llegó a tardar 1,4 s en jsdom y fallaba, rara
// vez, un test que de otro modo pasa. Más tiempo no vuelve lento a ningún test que pasa: solo
// aplaza el fallo de uno que de verdad falla. Debe quedar por debajo del testTimeout (5 s).
configure({ asyncUtilTimeout: 4000 })
