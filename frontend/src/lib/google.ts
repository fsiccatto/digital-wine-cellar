/**
 * Google Identity Services: el boton "Acceder con Google".
 *
 * En Chrome usa FedCM, que media el login en el navegador sin que Google vea en
 * que sitio entras; en el resto cae a un popup. Devuelve un ID token (JWT) que
 * el backend verifica y canjea por una sesion propia.
 */

/** Vacio en local: sin client id la app pide la clave, como antes. */
export const GOOGLE_CLIENT_ID: string = import.meta.env.VITE_GOOGLE_CLIENT_ID ?? ''

const SCRIPT = 'https://accounts.google.com/gsi/client'

interface GoogleId {
  initialize(config: {
    client_id: string
    callback: (respuesta: { credential: string }) => void
    use_fedcm_for_button?: boolean
    itp_support?: boolean
    context?: 'signin'
  }): void
  renderButton(contenedor: HTMLElement, opciones: Record<string, string | number>): void
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } }
  }
}

let cargando: Promise<GoogleId> | null = null

/** Baja el script una sola vez, y solo cuando hace falta la pantalla de entrada. */
export function cargarGoogle(): Promise<GoogleId> {
  cargando ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT
    script.async = true
    script.onload = () =>
      window.google ? resolve(window.google.accounts.id) : reject(new Error('Sin GIS'))
    script.onerror = () => {
      // Que el proximo intento vuelva a probar, en vez de heredar el fallo.
      cargando = null
      reject(new Error('No se pudo cargar el acceso con Google.'))
    }
    document.head.append(script)
  })
  return cargando
}
