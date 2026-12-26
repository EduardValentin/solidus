import { useState } from 'react'

import { Field } from '../../ui/Field.tsx'
import { dollars } from '../../ui/format.ts'
import { FormDialog } from '../../ui/FormDialog.tsx'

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
  const value = typed ?? initial ?? ''

  const confirm = () => {
    if (limit === undefined) return
    const amount = Number(value)
    const passes = amount > 0 && amount <= limit
    setRefused(!passes)
    if (passes) onConfirm(amount)
  }

  return (
    <FormDialog
      title={title}
      action={action}
      pending={pending || (limit === undefined && !refusal)}
      unavailable={limit === undefined}
      error={refusal}
      onSubmit={confirm}
      onClose={onClose}
    >
      <p className="text-control">{sentence}</p>
      <Field
        label={label}
        type="number"
        inputMode="decimal"
        step="any"
        value={value}
        error={refused && limit !== undefined ? `Give an amount above $0.00 and at most ${dollars(limit)}.` : undefined}
        onChange={(change) => setTyped(change.target.value)}
      />
    </FormDialog>
  )
}
