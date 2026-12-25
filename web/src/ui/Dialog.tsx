import { useEffect, useId, useRef, type ReactNode } from 'react'

import { Button } from './Button.tsx'

type Props = { open: boolean; title: string; onClose: () => void; children: ReactNode }

export function Dialog({ open, title, onClose, children }: Props) {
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

  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      onClose={({ currentTarget }) => currentTarget.open || onClose()}
      className="m-auto w-[min(var(--size-popover),94%)] rounded-panel border border-border bg-panel p-22 text-text backdrop:bg-scrim"
    >
      <h2 id={titleId} className="mb-14">
        {title}
      </h2>
      {children}
      <Button className="mt-14" onClick={() => dialog.current?.close()}>
        Close
      </Button>
    </dialog>
  )
}
