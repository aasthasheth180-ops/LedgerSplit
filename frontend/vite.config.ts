import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { configDefaults } from 'vitest/config'
import { fileURLToPath } from 'node:url'

export default defineConfig(({ mode }) => ({
  plugins: [react(), tailwindcss()],
  envDir: mode === 'ui-preview' || mode === 'ui-check' ? false : undefined,
  resolve: mode === 'ui-preview' ? {
    alias: [
      { find: /^(\.\.\/)+context\/AuthContext$/, replacement: fileURLToPath(new URL('./preview/mockAuth.ts', import.meta.url)) },
      { find: /^(?:\.\/useApi|(?:\.\.\/)+hooks\/useApi)$/, replacement: fileURLToPath(new URL('./preview/mockApi.ts', import.meta.url)) },
    ],
  } : undefined,
  test: {
    exclude: [...configDefaults.exclude, 'e2e/**'],
  },
}))
