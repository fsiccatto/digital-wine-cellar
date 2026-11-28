import { useModal } from '../lib/useModal'
import { CloseIcon } from './icons'

/**
 * La etiqueta a pantalla completa.
 *
 * Va con `object-contain` y no `object-cover`: la miniatura de la ficha recorta
 * los bordes para llenar su recuadro, y esto es justamente para poder ver la
 * etiqueta entera. La foto ya esta guardada en calidad completa; lo que faltaba
 * era una forma de mirarla.
 */
export function PhotoViewer({
  src,
  alt,
  onClose,
}: {
  src: string
  alt: string
  onClose: () => void
}) {
  const ref = useModal(onClose)

  return (
    <dialog
      ref={ref}
      aria-label={alt}
      // El dialogo ocupa toda la pantalla, asi que no hay velo que tocar: el
      // toque fuera de la foto cae en el dialogo mismo.
      onClick={(event) => {
        if (event.target === event.currentTarget) event.currentTarget.close()
      }}
      className="m-0 h-full max-h-none outline-none w-full max-w-none items-center justify-center border-0 bg-transparent p-4 open:flex backdrop:bg-madera-950/95 backdrop:backdrop-blur-sm"
    >
      <button
        type="button"
        onClick={() => ref.current?.close()}
        aria-label="Cerrar"
        className="absolute top-5 right-5 flex h-10 w-10 items-center justify-center rounded-full border border-borde bg-madera-700/90 text-tenue-400"
      >
        <CloseIcon size={15} />
      </button>

      <img
        src={src}
        alt={alt}
        className="max-h-full max-w-full rounded-md object-contain shadow-[0_10px_40px_rgba(70,52,30,0.3)]"
      />
    </dialog>
  )
}
