import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// base './' so the static build works from any path (GitHub Pages, Vercel, Netlify)
export default defineConfig({
  base: './',
  plugins: [react()],
})
