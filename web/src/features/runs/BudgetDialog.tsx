import { useId, useState, type SyntheticEvent } from 'react'

import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Field } from '../../ui/Field.tsx'
import { dollars } from '../../ui/format.ts'
import { Refusal } from '../../ui/Refusal.tsx'

type Props = {
  title: string
  sentence: string
  label: string
  action: string
  /** The amount offered at first and the most that passes; both are unknown until the service has answered. */
  initial: number | undefined
  limit: number | undefined
  pending: boolean
  refusal: Error | null
  onConfirm: (amount: number) => void
  onClose: () => void
}

/** Asks for an amount of estimated money before an agent may use it. Mounted while it is open. */
export function BudgetDialog(props: Props) {
  const { title, sentence, label, action, initial, limit, pending, refusal, onConfirm, onClose } = props
  const [typed, setTyped] = useState<string>()
  const [refused, setRefused] = useState(false)
  const form = useId()
  const value = typed ?? initial ?? ''
  const waiting = pending || limit === undefined

  const confirm = (submit: SyntheticEvent) => {
    submit.preventDefault()
    if (waiting) return
    const amount = Number(value)
    const passes = amount > 0 && amount <= limit
    setRefused(!passes)
    if (passes) onConfirm(amount)
  }

  return (
    <Dialog
      open
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button variant="plain" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" form={form} variant="primary" aria-disabled={waiting}>
            {action}
          </Button>
        </>
      }
    >
      <form id={form} noValidate onSubmit={confirm} className="grid gap-4 text-control">
        <p>{sentence}</p>
        <Field
          label={label}
          type="number"
          inputMode="decimal"
          step="any"
          value={value}
          error={
            refused && limit !== undefined ? `Give an amount above $0.00 and at most ${dollars(limit)}.` : undefined
          }
          onChange={(change) => setTyped(change.target.value)}
        />
        <Refusal error={refusal} />
      </form>
    </Dialog>
  )
}
