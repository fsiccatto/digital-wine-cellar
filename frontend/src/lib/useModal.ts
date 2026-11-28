import { useEffect, useRef } from 'react'
import { useBackToClose } from './useBackToClose'

/**
 * Abre un `<dialog>` como modal mientras el componente vive, y avisa con
 * `cerrar` cuando el navegador lo cierra (Esc, tocar el velo, el boton).
 *
 * El foco va al dialogo y no al primer campo: en el telefono, enfocar un input
 * al abrir levanta el teclado sin que nadie lo haya pedido.
 */
export function useModal(cerrar: () => void) {
  const ref = useRef<HTMLDialogElement>(null)

  // El gesto de "atras" del telefono: ver useBackToClose.
  useBackToClose(true, cerrar)

  const alCerrar = useRef(cerrar)
  useEffect(() => {
    alCerrar.current = cerrar
  })

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return

    dialog.setAttribute('closedby', 'any')
    // StrictMode monta dos veces: un segundo showModal() sobre uno abierto falla.
    if (!dialog.open) dialog.showModal()
    // A mano y no con `autofocus`: los navegadores anteriores a ese cambio del
    // spec enfocan el primer control igual.
    dialog.tabIndex = -1
    dialog.focus()

    const alCerrarse = () => alCerrar.current()
    dialog.addEventListener('close', alCerrarse)

    // Safari no tiene `closedby`: el toque en el velo se detecta a mano. Con el
    // toque sobre el velo el target es el dialogo mismo, fuera de su rectangulo.
    const sinClosedBy = !('closedBy' in HTMLDialogElement.prototype)
    const alTocar = (event: MouseEvent) => {
      if (event.target !== dialog) return
      const r = dialog.getBoundingClientRect()
      const adentro =
        r.top <= event.clientY &&
        event.clientY <= r.bottom &&
        r.left <= event.clientX &&
        event.clientX <= r.right
      if (!adentro) dialog.close()
    }
    if (sinClosedBy) dialog.addEventListener('click', alTocar)

    return () => {
      // Sin close(): dispararia `close` y el desmontaje se leeria como un cierre.
      dialog.removeEventListener('close', alCerrarse)
      if (sinClosedBy) dialog.removeEventListener('click', alTocar)
    }
  }, [])

  return ref
}
