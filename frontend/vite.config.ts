import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// En desarrollo, /api se redirige al backend (FastAPI).
// API_PROXY_TARGET permite apuntar al contenedor "api" dentro de Docker Compose.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': { target: apiTarget, changeOrigin: true },
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    // Los tests usan la API de inscripciones simulada.
    env: { VITE_USAR_MOCKS: 'true' },
  },
})
