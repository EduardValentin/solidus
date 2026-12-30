import { X } from 'lucide-react'
import { useId, type FormEvent } from 'react'

import { useSendMessage } from '../../api/thread.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Composer } from '../../ui/Composer.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { BusyNote } from './BusyNote.tsx'
import { followUpText } from './passage.ts'

type Props = {
  ticker: string
  questionId: number
  /** The element that holds the question's text, which completes the field's name. */
  questionTextId: string
  quote?: string
  onRemoveQuote?: () => void
  draft: string
  onDraft: (draft: string) => void
  busy: boolean
  onSent: (messageId: number, sent: string) => void
}

export function FollowUpForm({ ticker, questionId, questionTextId, quote, onRemoveQuote, draft, onDraft, busy, onSent }: Props) {
  const send = useSendMessage(ticker)
  const busyId = useId()

  const text = followUpText(draft, quote)
  const tooLong = !!quote && Array.from(text).length > 4000

  function submit(event: FormEvent) {
    event.preventDefault()
    if (tooLong || busy || send.isPending || !draft.trim()) return
    send.mutateAsync({ text, followUpTo: questionId }).then(
      (sent) => onSent(sent.message.id, draft),
      () => {},
    )
  }

  return (
    <form onSubmit={submit} className={quote ? 'grid min-w-0 gap-2' : 'grid min-w-0 gap-2 border-t border-rule pt-3'}>
      {quote && (
        <div className="flex min-w-0 items-center gap-2 rounded-control bg-tint p-2 pl-3">
          <blockquote className="line-clamp-2 min-w-0 flex-1 border-l-2 border-accent pl-2 text-control text-ink wrap-anywhere">
            {quote}
          </blockquote>
          <IconButton label="Remove quote" icon={X} onClick={(event) => {
            onRemoveQuote?.()
            event.currentTarget.closest('form')?.querySelector('textarea')?.focus()
          }} />
        </div>
      )}
      {tooLong && <p id={busyId} role="alert" className="text-control text-loss">Shorten the selection or question to fit 4,000 characters together.</p>}
      <Composer
        label="Ask a follow-up to this question"
        contextId={questionTextId}
        placeholder="Ask a follow-up…"
        value={draft}
        onChange={onDraft}
        action="Send follow-up"
        pending={send.isPending}
        busyId={busy || tooLong ? busyId : undefined}
      />
      {busy && !tooLong && <BusyNote unseen id={busyId} />}
      <Refusal error={send.error} />
    </form>
  )
}
