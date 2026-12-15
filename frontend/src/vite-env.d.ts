/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" para usar la API de inscripciones simulada en desarrollo (mientras no exista VG-8). */
  readonly VITE_USAR_MOCKS?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
