/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Tauri expects a fixed port and prints its own output around ours.
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    host: '127.0.0.1',
    // The caption fonts come from the backend.
    fs: { allow: ['..'] },
  },
  // The list of what is in the bundle is for scripts/collect_licenses.py.
  build: { target: 'es2022', sourcemap: false, license: { fileName: '.vite/licenses.json' } },
  test: { environment: 'jsdom', include: ['src/**/*.test.{ts,tsx}'], setupFiles: ['src/test-setup.ts'] },
})
