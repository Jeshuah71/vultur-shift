/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The backend origin is configurable so the proxy target can change without
// editing source files. It is a plain local HTTP origin, never a credential.
const backendOrigin = process.env.VULTUR_BACKEND_ORIGIN ?? 'http://127.0.0.1:8002'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Same-origin requests from the browser avoid CORS changes to the backend,
    // which is maintained by a different agent in this project.
    proxy: {
      '/api': {
        target: backendOrigin,
        changeOrigin: true,
      },
      '/health': {
        target: backendOrigin,
        changeOrigin: true,
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
  },
})
