import { useId, type FormEvent } from 'react'

import { useSendMessage } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { BusyNote } from './BusyNote.tsx'

type Props = {
  ticker: string
  questionId: number
  /** The element that holds the question's text, which completes the field's name. */
  questionTextId: string
  draft: string
  onDraft: (draft: string) => void
  busy: boolean
  onSent: (messageId: number, sent: string) => void
}

export function FollowUpForm({ ticker, questionId, questionTextId, draft, onDraft, busy, onSent }: Props) {
  const send = useSendMessage(ticker)
  const fieldId = useId()
  const busyId = useId()

  function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || send.isPending) return
    send.mutateAsync({ text: draft, followUpTo: questionId }).then(
      (sent) => onSent(sent.message.id, draft),
      () => {},
    )
  }

  return (
    <form onSubmit={submit} className="grid min-w-0 gap-2 border-t border-rule pt-3">
      <Field
        id={fieldId}
        type="textarea"
        label="Ask a follow-up to this question"
        aria-labelledby={`${fieldId}-label ${questionTextId}`}
        rows={2}
        required
        value={draft}
        onChange={(event) => onDraft(event.target.value)}
      />
      <Refusal error={send.error} />
      <div className="flex flex-wrap items-center justify-end gap-3">
        {busy && <BusyNote unseen id={busyId} />}
        <Button
          type="submit"
          pending={send.isPending}
          unavailable={busy}
          aria-describedby={busy ? busyId : undefined}
        >
          Send follow-up
        </Button>
      </div>
    </form>
  )
}
