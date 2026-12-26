import type { ReactNode } from 'react'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { Refusal } from './Refusal.tsx'

type Props = {
  open?: boolean
  title: string
  action: string
  destructive?: boolean
  pending?: boolean
  unavailable?: boolean | string
  error?: Error | null
  onConfirm: () => void
  onClose: () => void
  children: ReactNode
}

export function ConfirmDialog({
  open = true,
  title,
  action,
  destructive,
  pending,
  unavailable,
  error,
  onConfirm,
  onClose,
  children,
}: Props) {
  return (
    <Dialog
      open={open}
      title={title}
      pending={pending}
      onClose={onClose}
      footer={
        <>
          <Button unavailable={pending} onClick={onClose}>
            Cancel
          </Button>
          <Button
            pending={pending}
            unavailable={unavailable}
            variant={destructive ? 'destructive' : 'primary'}
            onClick={onConfirm}
          >
            {action}
          </Button>
        </>
      }
    >
      <div className="grid gap-3">
        {children}
        <Refusal error={error ?? null} />
      </div>
    </Dialog>
  )
}
