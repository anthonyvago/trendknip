/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend for development and interface tests. Unused in the desktop app. */
  readonly VITE_BACKEND_URL?: string
}
