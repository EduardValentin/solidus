import { useRef, useState } from 'react'

import { Button } from '../../../ui/Button.tsx'
import { Dialog } from '../../../ui/Dialog.tsx'

type Props = { title: string; sentences: string[]; action: string; onClose: (confirmed: boolean) => void }

/** Mounted while it is open; it closes itself first, so the focus returns to what opened it. */
export function ConfirmDialog({ title, sentences, action, onClose }: Props) {
  const [open, setOpen] = useState(true)
  const confirmed = useRef(false)

  function confirm() {
    confirmed.current = true
    setOpen(false)
  }

  return (
    <Dialog open={open} title={title} onClose={() => onClose(confirmed.current)}>
      {sentences.map((sentence) => (
        <p key={sentence} className="mb-14">
          {sentence}
        </p>
      ))}
      <Button className="mr-9" onClick={confirm}>
        {action}
      </Button>
    </Dialog>
  )
}
