import { useId, type ReactNode } from 'react'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { Refusal } from './Refusal.tsx'

type Props = {
  title: string
  action: string
  open?: boolean
  pending: boolean
  unavailable?: boolean
  error: Error | null
  onSubmit: () => void
  onClose: () => void
  children: ReactNode
  /** What takes the form's place once it has succeeded, in the same dialog, so that the focus stays inside. */
  done?: { content: ReactNode; footer: ReactNode }
}

export function FormDialog({
  title,
  action,
  open = true,
  pending,
  unavailable,
  error,
  onSubmit,
  onClose,
  children,
  done,
}: Props) {
  const form = useId()
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onClose}
      footer={
        done ? (
          done.footer
        ) : (
          <>
            <Button onClick={onClose}>Cancel</Button>
            <Button variant="primary" type="submit" form={form} pending={pending} unavailable={unavailable}>
              {action}
            </Button>
          </>
        )
      }
    >
      {done ? (
        <div className="grid gap-3">{done.content}</div>
      ) : (
        <form
          className="grid gap-3"
          id={form}
          onSubmit={(event) => {
            event.preventDefault()
            if (!pending && !unavailable) onSubmit()
          }}
        >
          {children}
          <Refusal error={error} />
        </form>
      )}
    </Dialog>
  )
}
