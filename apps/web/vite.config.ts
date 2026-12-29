import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // En développement, Vite relaie /api/* vers FastAPI (uv run fastapi dev ...).
    // En production, le reverse proxy fera la même chose : même domaine, pas de CORS.
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
