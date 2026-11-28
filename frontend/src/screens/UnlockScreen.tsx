import { useEffect, useRef, useState } from 'react'
import { listWines, loginWithGoogle } from '../lib/api'
import { cargarGoogle, GOOGLE_CLIENT_ID } from '../lib/google'
import type { WineRecord } from '../lib/types'
import { SpinnerIcon, VineSprigIcon } from '../components/icons'

interface Props {
  onUnlocked: (wines: WineRecord[]) => void
}

const mensaje = (cause: unknown, otro: string) => (cause instanceof Error ? cause.message : otro)

/** Puerta de entrada: el boton de Google, y nada mas. */
export function UnlockScreen({ onUnlocked }: Props) {
  const [error, setError] = useState<string | null>(null)

  return (
    <div className="vetas relative flex min-h-dvh flex-col items-center justify-center px-8">
      <div className="relative flex w-full max-w-[320px] flex-col items-center gap-6">
        <div className="flex flex-col items-center gap-2">
          <VineSprigIcon size={44} />
          <h1 className="font-serif text-[1.75rem] leading-none font-semibold text-crema">
            La Bodega
          </h1>
          <p className="text-center text-[0.78125rem] leading-relaxed text-tenue-500">
            Entrá con tu cuenta de Google.
          </p>
        </div>

        {GOOGLE_CLIENT_ID ? (
          <BotonGoogle onUnlocked={onUnlocked} onError={setError} />
        ) : (
          // Solo pasa en un build sin VITE_GOOGLE_CLIENT_ID contra una API con login.
          <p className="text-center text-[0.75rem] text-tenue-500">
            Falta configurar VITE_GOOGLE_CLIENT_ID.
          </p>
        )}

        {error && (
          <p role="alert" className="text-center text-[0.71875rem] leading-relaxed text-borra-600">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}

interface Entrada {
  onUnlocked: (wines: WineRecord[]) => void
  onError: (mensaje: string | null) => void
}

function BotonGoogle({ onUnlocked, onError }: Entrada) {
  const contenedor = useRef<HTMLDivElement>(null)
  const [entrando, setEntrando] = useState(false)

  // GIS guarda el callback de la primera inicializacion: se lo pasa por ref
  // para que siempre vea las props de este render.
  const alEntrar = useRef(async (_credential: string) => {})
  const avisar = useRef(onError)
  useEffect(() => {
    avisar.current = onError
    alEntrar.current = async (credential) => {
      setEntrando(true)
      onError(null)
      try {
        await loginWithGoogle(credential)
        onUnlocked(await listWines())
      } catch (cause) {
        onError(mensaje(cause, 'No se pudo entrar con Google.'))
        setEntrando(false)
      }
    }
  })

  useEffect(() => {
    let vivo = true
    cargarGoogle()
      .then((google) => {
        if (!vivo || !contenedor.current) return
        google.initialize({
          client_id: GOOGLE_CLIENT_ID,
          callback: ({ credential }) => void alEntrar.current(credential),
          use_fedcm_for_button: true,
          itp_support: true,
          context: 'signin',
        })
        google.renderButton(contenedor.current, {
          type: 'standard',
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: 'signin_with',
          locale: 'es-419',
          width: 300,
        })
      })
      .catch((cause) => vivo && avisar.current(mensaje(cause, 'No se pudo cargar Google.')))
    return () => {
      vivo = false
    }
    // Una sola vez: renderButton dibuja un iframe que no hace falta rehacer.
  }, [])

  return (
    <div className="flex min-h-[2.75rem] w-full items-center justify-center">
      {entrando ? (
        <span className="flex items-center gap-2 text-[0.875rem] text-tenue-500">
          <SpinnerIcon className="animate-spin" />
          Entrando…
        </span>
      ) : null}
      {/* Oculto y no desmontado: GIS dibuja adentro y no sabe volver a hacerlo. */}
      <div ref={contenedor} hidden={entrando} />
    </div>
  )
}
