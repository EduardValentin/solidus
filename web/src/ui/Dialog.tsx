import { useEffect, useId, useRef, type ReactNode } from 'react'

import { Button } from './Button.tsx'

type Props = {
  open: boolean
  title: string
  onClose: () => void
  /** Puts the close button beside the title, with these words, in place of "Close" below. */
  closeBesideTitle?: string
  /** As wide as the page, for what needs the room. */
  wide?: boolean
  children: ReactNode
}

export function Dialog({ open, title, onClose, closeBesideTitle, wide = false, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  // Closed when the effect ends as well: a modal dialog in a hidden part of the page would block the rest of it.
  useEffect(() => {
    const element = dialog.current!
    if (!open) return
    element.showModal()
    return () => {
      if (element.open) element.close()
    }
  }, [open])

  const close = () => dialog.current?.close()
  const size = wide ? 'w-[min(var(--size-content),98%)] p-12' : 'w-[min(var(--size-popover),94%)] p-22'

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      // React passes on the close event of a dialog opened inside this one.
      onClose={({ target, currentTarget }) => target === currentTarget && !currentTarget.open && onClose()}
      className={`m-auto rounded-panel border border-border bg-panel text-text backdrop:bg-scrim ${size}`}
    >
      <div className="mb-14 flex items-center justify-between gap-12">
        <h2 id={titleId} className="m-0">
          {title}
        </h2>
        {closeBesideTitle && <Button onClick={close}>{closeBesideTitle}</Button>}
      </div>
      {children}
      {!closeBesideTitle && (
        <Button className="mt-14" onClick={close}>
          Close
        </Button>
      )}
    </dialog>
  )
}
