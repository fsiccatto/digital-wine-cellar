import { useModal } from '../lib/useModal'

/**
 * El chrome del bottom sheet, compartido por todas las hojas: un `<dialog>`
 * modal anclado abajo, con el ancho maximo de la app.
 *
 * Esc, el foco atrapado y el fondo inerte los pone el navegador. Tocar el velo
 * cierra.
 */
export function Sheet({
  onClose,
  children,
}: {
  onClose: () => void
  children: React.ReactNode
}) {
  const ref = useModal(onClose)

  return (
    <dialog
      ref={ref}
      className="hoja-cata mx-auto outline-none mt-auto mb-0 max-h-[85dvh] w-full max-w-[430px] overflow-y-auto rounded-t-2xl border-0 border-t border-borde bg-madera-600 px-5 pt-6 pb-[calc(30px+env(safe-area-inset-bottom))] text-crema-200 shadow-[0_-8px_30px_rgba(70,52,30,0.18)] backdrop:bg-crema/25 backdrop:backdrop-blur-[2px]"
    >
      {children}
    </dialog>
  )
}
