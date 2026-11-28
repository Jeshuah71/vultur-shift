import { useEffect, useRef, type ReactNode } from 'react'
import { X } from 'lucide-react'
import styles from './Dialog.module.css'

interface DialogProps {
  open: boolean
  title: string
  onClose: () => void
  children: ReactNode
}

/**
 * Built on the native <dialog> element rather than a hand-rolled overlay.
 * showModal() gives us, for free and correctly: a focus trap, Escape-to-close,
 * ::backdrop styling and the implicit role="dialog" + aria-modal semantics —
 * all easy to get subtly wrong when reimplemented manually.
 */
export function Dialog({ open, title, onClose, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const element = ref.current
    if (!element) return
    if (open && !element.open) element.showModal()
    if (!open && element.open) element.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      className={styles.dialog}
      aria-labelledby="dialog-title"
      // The native "cancel" event fires on Escape; keep our open state in sync.
      onCancel={onClose}
    >
      <div className={styles.header}>
        <h3 id="dialog-title">{title}</h3>
        <button type="button" className={styles.closeButton} onClick={onClose} aria-label="Close dialog">
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      {children}
    </dialog>
  )
}
