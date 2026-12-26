import { useId, type ReactNode } from 'react'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { Refusal } from './Refusal.tsx'

type Props = {
  title: string
  action: string
  open?: boolean
  pending: boolean
  error: Error | null
  onSubmit: () => void
  onClose: () => void
  children: ReactNode
}

export function FormDialog({ title, action, open = true, pending, error, onSubmit, onClose, children }: Props) {
  const form = useId()
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" form={form} pending={pending}>
            {action}
          </Button>
        </>
      }
    >
      <form
        className="grid gap-3"
        id={form}
        onSubmit={(event) => {
          event.preventDefault()
          if (!pending) onSubmit()
        }}
      >
        {children}
        <Refusal error={error} />
      </form>
    </Dialog>
  )
}
