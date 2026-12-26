import { useId } from 'react'
import { Link } from 'react-router'

import { useRetryMessage, type Message } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { BusyNote } from './BusyNote.tsx'
import { ReplyBadge } from './ReplyBadge.tsx'

type Props = {
  ticker: string
  message: Message
  /** 0 for the original question, whose text stands in the group's summary. */
  position: number
  busy: boolean
  onSent: (messageId: number) => void
}

const SENT_AGAIN = ['failed', 'cancelled', 'budget_reached']

export function Exchange({ ticker, message, position, busy, onSent }: Props) {
  const retry = useRetryMessage(ticker)
  const busyId = useId()
  const { state, started_runs } = message.reply

  return (
    <div className="border-t border-border pt-16 pb-8 first-of-type:border-t-0 first-of-type:pt-0">
      <div className="flex flex-wrap items-center justify-between gap-9">
        <span className="text-size-note text-muted">
          {position === 0 ? 'Original question' : `Follow-up ${position}`} · {day(message.sent_at)}
        </span>
        <ReplyBadge state={state} />
      </div>
      {position > 0 && (
        <h3 id={`message-${message.id}`} tabIndex={-1} className="mt-12">
          {message.text}
        </h3>
      )}
      <Outcome reply={message.reply} />
      <Link to={`/runs?run=${message.reply.run_id}`} className={`${linkStyle} text-size-note`}>
        View run
      </Link>
      {started_runs.map((run) => (
        <p key={run.run_id} className="my-8 text-size-note text-muted">
          Started run {run.run_id}: {run.kind}, {run.status_label}
        </p>
      ))}
      {SENT_AGAIN.includes(state) && (
        <div className="flex flex-wrap items-center justify-end gap-9">
          {busy && <BusyNote id={busyId} />}
          <Button
            aria-describedby={busy ? busyId : undefined}
            disabled={busy || retry.isPending}
            onClick={() =>
              retry.mutateAsync(message.id).then(
                (sent) => onSent(sent.message.id),
                () => {},
              )
            }
          >
            Send again
          </Button>
        </div>
      )}
      {retry.isError && (
        <Notice role="alert" tone="concern">
          {retry.error.message}
        </Notice>
      )}
    </div>
  )
}

function Outcome({ reply }: { reply: Message['reply'] }) {
  const { state, text, error } = reply

  if (state === 'done') return <Answer text={text} />
  if (state === 'budget_reached')
    return (
      <>
        <Answer text="The run reached its spending limit." />
        <Answer text={text} />
      </>
    )
  if (state === 'failed') return <Answer text={error ?? 'The run ended before it returned an answer.'} />
  if (state === 'cancelled') return <Answer text="You stopped the run." />
  return <Answer text="The reply is being written." />
}

function Answer({ text }: { text: string | null }) {
  return text ? <p className="my-8 max-w-[65ch] whitespace-pre-line text-size-heading leading-reading">{text}</p> : null
}
