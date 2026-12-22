import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 },
  server: {
    port: 5173,
    // Les fichiers modifiés sous Windows ne préviennent pas le conteneur : Vite les relit
    watch: { usePolling: true, interval: 500 },
    proxy: {
      '/ws': { target: process.env.AI_URL ?? 'ws://ai-service:8000', ws: true },
      '/api': {
        target: process.env.API_URL ?? 'http://backend:8080',
        configure: (proxy) => proxy.on('proxyReq', (req) => req.removeHeader('origin')),
      },
    },
  },
  test: { environment: 'jsdom', setupFiles: './src/test/setup.ts', restoreMocks: true },
})
