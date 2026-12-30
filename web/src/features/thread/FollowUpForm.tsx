import { useId, type FormEvent } from 'react'

import { useSendMessage } from '../../api/thread.ts'
import { Composer } from '../../ui/Composer.tsx'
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
  const busyId = useId()

  function submit(event: FormEvent) {
    event.preventDefault()
    if (busy || send.isPending || !draft.trim()) return
    send.mutateAsync({ text: draft, followUpTo: questionId }).then(
      (sent) => onSent(sent.message.id, draft),
      () => {},
    )
  }

  return (
    <form onSubmit={submit} className="grid min-w-0 gap-2 border-t border-rule pt-3">
      <Composer
        label="Ask a follow-up to this question"
        contextId={questionTextId}
        placeholder="Ask a follow-up…"
        value={draft}
        onChange={onDraft}
        action="Send follow-up"
        pending={send.isPending}
        busyId={busy ? busyId : undefined}
      />
      {busy && <BusyNote unseen id={busyId} />}
      <Refusal error={send.error} />
    </form>
  )
}
