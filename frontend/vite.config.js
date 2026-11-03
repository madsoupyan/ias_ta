import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// Local development proxy: `npm run dev` serves the SPA on :5173 and forwards
// /api requests to the running stack. Point VITE_DEV_API_TARGET at the
// backend directly (e.g. http://localhost:8000) if its port is mapped.
export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_DEV_API_TARGET || 'http://localhost:8080',
        changeOrigin: false,
      },
    },
  },
})
