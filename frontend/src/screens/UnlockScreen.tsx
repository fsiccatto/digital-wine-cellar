import { useEffect, useRef, useState } from 'react'
import { listWines, loginWithGoogle, setToken } from '../lib/api'
import { cargarGoogle, GOOGLE_CLIENT_ID } from '../lib/google'
import type { WineRecord } from '../lib/types'
import { SpinnerIcon, VineSprigIcon } from '../components/icons'

interface Props {
  onUnlocked: (wines: WineRecord[]) => void
}

const mensaje = (cause: unknown, otro: string) => (cause instanceof Error ? cause.message : otro)

/**
 * Puerta de entrada. Con login de Google configurado, el boton de Google va
 * primero y la clave compartida queda a un toque, mientras siga existiendo.
 */
export function UnlockScreen({ onUnlocked }: Props) {
  const [conClave, setConClave] = useState(GOOGLE_CLIENT_ID === '')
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
            {conClave ? 'Poné la clave para entrar a tu cava.' : 'Entrá con tu cuenta de Google.'}
          </p>
        </div>

        {conClave ? (
          <FormularioClave onUnlocked={onUnlocked} onError={setError} />
        ) : (
          <BotonGoogle onUnlocked={onUnlocked} onError={setError} />
        )}

        {error && (
          <p role="alert" className="text-center text-[0.71875rem] leading-relaxed text-borra-600">
            {error}
          </p>
        )}

        {GOOGLE_CLIENT_ID !== '' && (
          <button
            type="button"
            onClick={() => {
              setError(null)
              setConClave(!conClave)
            }}
            className="text-[0.75rem] font-semibold text-tenue-500 underline underline-offset-4"
          >
            {conClave ? 'Entrar con Google' : 'Entrar con la clave'}
          </button>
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

function FormularioClave({ onUnlocked, onError }: Entrada) {
  const [value, setValue] = useState('')
  const [checking, setChecking] = useState(false)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!value.trim() || checking) return

    setChecking(true)
    onError(null)
    setToken(value)

    try {
      // Un pedido cualquiera alcanza: si la clave no sirve, responde 401.
      onUnlocked(await listWines())
    } catch (cause) {
      onError(mensaje(cause, 'No se pudo verificar la clave.'))
      setChecking(false)
    }
  }

  return (
    <form onSubmit={submit} className="flex w-full flex-col gap-6">
      <input
        type="password"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        placeholder="Clave"
        aria-label="Clave"
        autoFocus
        autoComplete="current-password"
        className="h-[46px] w-full rounded-[9px] border border-borde bg-madera-700 px-[14px] text-center text-base tracking-wide placeholder:tracking-normal placeholder:text-tenue-600 focus:border-oro/50 focus:outline-none"
      />

      <button
        type="submit"
        disabled={!value.trim() || checking}
        className="flex h-[46px] w-full items-center justify-center gap-[10px] rounded-xl bg-borra-600 text-[0.875rem] font-bold text-madera-700 shadow-[0_5px_16px_rgba(124,35,56,0.26)] transition-transform duration-150 active:scale-[0.985] disabled:bg-borde disabled:text-tenue-600 disabled:shadow-none"
      >
        {checking ? (
          <>
            <SpinnerIcon className="animate-spin" />
            <span>Entrando…</span>
          </>
        ) : (
          <span>Entrar</span>
        )}
      </button>
    </form>
  )
}
