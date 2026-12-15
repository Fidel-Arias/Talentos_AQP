/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" para usar la API de inscripciones simulada en desarrollo (mientras no exista VG-8). */
  readonly VITE_USAR_MOCKS?: string
  /** "true" para que la API simulada ofrezca pago en línea (Mercado Pago); por defecto solo Yape. */
  readonly VITE_MOCK_PAGO_EN_LINEA?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
