import { readFileSync } from 'node:fs'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'
import { headlineHtml } from './src/headlineHtml.ts'

// Bakes the headline answer into index.html, so it shows even before the JavaScript arrives.
const headlineShell = (): Plugin => ({
  name: 'headline-shell',
  transformIndexHtml(html) {
    const h = JSON.parse(readFileSync(new URL('./src/headline.json', import.meta.url), 'utf8'))
    const shell = `<div class="app">${headlineHtml(h)}<div class="ls-progress"><div class="ls-label"><span>Loading the interactive charts…</span></div><div class="ls-track"></div></div></div>`
    return html.replace('<div id="root"></div>', () => `<div id="root">${shell}</div>`)
  },
})

// base './' so the static build works from any path (GitHub Pages, Vercel, Netlify)
export default defineConfig({
  base: './',
  plugins: [react(), headlineShell()],
})
