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
  const told = useRef(false)
  const titleId = useId()
  const heading = useRef<HTMLHeadingElement>(null)

  // Closed when the effect ends as well: a modal dialog in a hidden part of the page would block the rest of it.
  useEffect(() => {
    const element = dialog.current!
    const title = heading.current!
    if (!open) return
    element.showModal()
    // The browser scrolls to the first control; in a long dialog that hides the title, so the title takes the focus.
    if (element.scrollTop > 0) {
      title.tabIndex = -1
      title.focus({ preventScroll: true })
      element.scrollTop = 0
    }
    return () => {
      title.removeAttribute('tabindex')
      if (element.open) element.close()
    }
  }, [open])

  // The browser sends the close event later, so the owner of `open` is told at once: it may open the dialog again.
  function close() {
    told.current = true
    dialog.current?.close()
    onClose()
  }

  function closed(byDialog: HTMLDialogElement) {
    if (!told.current && !byDialog.open) onClose()
    told.current = false
  }

  const size = wide ? 'w-[min(var(--size-content),98%)] p-12' : 'w-[min(var(--size-popover),94%)] p-22'

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      // React passes on the cancel and close events of a dialog opened inside this one.
      onCancel={(event) => {
        if (event.target !== event.currentTarget) return
        event.preventDefault()
        close()
      }}
      onClose={(event) => event.target === event.currentTarget && closed(event.currentTarget)}
      className={`m-auto rounded-panel border border-border bg-panel text-text backdrop:bg-scrim ${size}`}
    >
      <div className="mb-14 flex items-center justify-between gap-12">
        <h2 ref={heading} id={titleId} className="m-0">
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
