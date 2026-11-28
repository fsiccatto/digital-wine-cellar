import { defineConfig, loadEnv, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// En GitHub Pages el sitio cuelga de /<repo>/, no de la raiz: sin esto los
// assets se piden a rutas absolutas que no existen y la pagina queda en blanco.
// BASE_PATH lo pasa el workflow; en local queda en "/".
const base = process.env.BASE_PATH ?? '/'

/**
 * Content-Security-Policy por <meta>, porque Pages no deja poner cabeceras.
 *
 * La clave vive en localStorage: si algo inyectara un script, se la llevaria.
 * Con esto solo corre el JS propio y solo se puede hablar con la API.
 * Solo en el build: el servidor de desarrollo de Vite inyecta scripts propios.
 */
function csp(apiBase: string | undefined): Plugin {
  const api = apiBase ? new URL(apiBase).origin : ''
  const politica = [
    "default-src 'self'",
    "script-src 'self'",
    // React escribe atributos style (el tiron, el tinte de la botella).
    "style-src 'self' 'unsafe-inline'",
    // Las fotos llegan firmadas desde GCS; blob: es la vista previa local.
    "img-src 'self' https://storage.googleapis.com blob:",
    `connect-src 'self' ${api}`.trim(),
    "font-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join('; ')

  return {
    name: 'csp',
    apply: 'build',
    transformIndexHtml: () => [
      {
        tag: 'meta',
        attrs: { 'http-equiv': 'Content-Security-Policy', content: politica },
        injectTo: 'head-prepend',
      },
    ],
  }
}

export default defineConfig(({ mode }) => ({
  base,
  plugins: [react(), tailwindcss(), csp(loadEnv(mode, process.cwd()).VITE_API_BASE)],
  server: {
    port: 5173,
    // El backend corre en Docker en 8080; el proxy evita CORS en desarrollo.
    proxy: {
      '/api': 'http://localhost:8080',
      '/health': 'http://localhost:8080',
    },
  },
}))
