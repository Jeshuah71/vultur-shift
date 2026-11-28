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
    // Without this, vi.mock()'d functions keep accumulating call counts
    // across test cases in the same file (Vitest does not reset them
    // automatically), which silently corrupts any assertion on call count.
    clearMocks: true,
    // This project's documented constraint is an 8GB M1 (AGENTS.md: "avoid
    // ... excessive parallel execution"). Running every test file's jsdom
    // environment + React Flow instances in parallel workers caused
    // resource-contention flakiness (user-event's internal timers missing
    // the default 5s test timeout under load) — reproducible only running
    // the full suite, never in isolation. Sequential files trade some
    // wall-clock time for determinism, which matters more at this size.
    fileParallelism: false,
    // The default 5s has occasionally been too tight for userEvent-driven
    // tests under this machine's load when the full suite runs together
    // (isolated test files never approach this); double it for headroom.
    testTimeout: 10000,
  },
})
