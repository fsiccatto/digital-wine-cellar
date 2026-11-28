import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Las fuentes salen del propio sitio: sin viaje a Google al arrancar, y con la
// app abierta sin senal se ven igual. Solo latin, que trae las tildes y la ñ.
import '@fontsource/cormorant-garamond/latin-500.css'
import '@fontsource/cormorant-garamond/latin-600.css'
import '@fontsource/cormorant-garamond/latin-700.css'
import '@fontsource/karla/latin-400.css'
import '@fontsource/karla/latin-500.css'
import '@fontsource/karla/latin-600.css'
import '@fontsource/karla/latin-700.css'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

// El service worker solo en produccion: en `npm run dev` pelear con su cache
// es una fuente de confusion y no aporta nada.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    // BASE_URL trae el subdirectorio de Pages; registrarlo en la raiz dejaria
    // el scope afuera y el navegador lo rechazaria.
    const base = import.meta.env.BASE_URL
    navigator.serviceWorker.register(`${base}sw.js`, { scope: base }).catch(() => {
      // Sin service worker la app anda igual: solo no se puede instalar.
    })
  })
}
