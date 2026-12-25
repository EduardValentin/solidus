import { useId, type FormEvent } from 'react'

import { useSendMessage } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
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
  const labelId = useId()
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
    <form onSubmit={submit} className="border-t border-border py-16">
      <label className="flex flex-col gap-9">
        <span id={labelId}>Ask a follow-up to this question</span>
        <textarea
          aria-labelledby={`${labelId} ${questionTextId}`}
          rows={2}
          required
          value={draft}
          onChange={(event) => onDraft(event.target.value)}
          className="w-full"
        />
      </label>
      {send.isError && (
        <Notice role="alert" tone="concern">
          {send.error.message}
        </Notice>
      )}
      <div className="mt-14 flex flex-wrap items-center justify-end gap-9">
        {busy && <BusyNote id={busyId} />}
        <Button type="submit" disabled={busy || send.isPending} aria-describedby={busy ? busyId : undefined}>
          Send follow-up
        </Button>
      </div>
    </form>
  )
}
