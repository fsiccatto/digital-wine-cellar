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
function csp(apiBase: string | undefined, conGoogle: boolean): Plugin {
  const api = apiBase ? new URL(apiBase).origin : ''
  // Lo que pide Google Identity Services para el boton, segun su documentacion.
  const gsi = (ruta: string) => (conGoogle ? ` https://accounts.google.com/gsi/${ruta}` : '')
  const politica = [
    "default-src 'self'",
    `script-src 'self'${gsi('client')}`,
    // React escribe atributos style (el tiron, el tinte de la botella).
    `style-src 'self' 'unsafe-inline'${gsi('style')}`,
    // Las fotos llegan firmadas desde GCS; blob: es la vista previa local, y
    // data: lo pide GIS para el gradiente de su logo.
    `img-src 'self' https://storage.googleapis.com blob:${conGoogle ? ' data:' : ''}`,
    `connect-src 'self' ${api}${gsi('')}`.trim(),
    `frame-src${gsi('') || " 'none'"}`,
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

const env = (mode: string) => loadEnv(mode, process.cwd())

export default defineConfig(({ mode }) => ({
  base,
  plugins: [react(), tailwindcss(), csp(env(mode).VITE_API_BASE, !!env(mode).VITE_GOOGLE_CLIENT_ID)],
  server: {
    port: 5173,
    // El backend corre en Docker en 8080; el proxy evita CORS en desarrollo.
    proxy: {
      '/api': 'http://localhost:8080',
      '/health': 'http://localhost:8080',
    },
  },
}))
