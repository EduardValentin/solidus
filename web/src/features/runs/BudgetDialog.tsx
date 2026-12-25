import { useId, useState, type SyntheticEvent } from 'react'

import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { dollars } from '../../ui/format.ts'
import { Refusal } from './Refusal.tsx'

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
  const problemId = useId()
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
    <Dialog open title={title} onClose={onClose}>
      <p className="mb-14">{sentence}</p>
      <form noValidate onSubmit={confirm}>
        <label className="flex flex-wrap items-center gap-9">
          {label}
          <input
            type="number"
            inputMode="decimal"
            step="any"
            className="w-number"
            value={value}
            aria-invalid={refused}
            aria-describedby={refused ? problemId : undefined}
            onChange={(change) => setTyped(change.target.value)}
          />
        </label>
        {refused && limit !== undefined && (
          <p id={problemId} className="my-8 text-size-note text-concern">
            Give an amount above $0.00 and at most {dollars(limit)}.
          </p>
        )}
        <Refusal error={refusal} />
        <Button
          type="submit"
          aria-disabled={waiting}
          className="mt-14 aria-disabled:cursor-default aria-disabled:text-muted"
        >
          {action}
        </Button>
      </form>
    </Dialog>
  )
}
