import { useContext, useId, type ReactNode } from 'react'

import { useRetryMessage, type Message } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { Workspace } from '../company/workspace.ts'
import { AnalysisText } from '../research/AnalysisText.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { Status } from '../../ui/Status.tsx'
import { splitFollowUp } from './passage.ts'
import { BusyNote } from './BusyNote.tsx'

type Props = {
  ticker: string
  message: Message
  /** 0 for the original question, whose text stands in the group's summary. */
  position: number
  busy: boolean
  action?: ReactNode
  onSent: (messageId: number) => void
}

const SENT_AGAIN = ['failed', 'cancelled', 'budget_reached']

export function Exchange({ ticker, message, position, busy, onSent, action }: Props) {
  const { question, quote } = splitFollowUp(message.text)
  const retry = useRetryMessage(ticker)
  const busyId = useId()
  const { state, started_runs } = message.reply
  const retryable = SENT_AGAIN.includes(state)

  return (
    <div className="grid min-w-0 gap-3 not-first:pt-5 has-[+form]:pb-4">
      {position > 0 && quote && (
        <blockquote className="border-l-2 border-accent pl-3 text-control whitespace-pre-wrap text-secondary wrap-anywhere">
          {quote}
        </blockquote>
      )}
      {position > 0 && (
        <h3 id={`message-${message.id}`} tabIndex={-1} className="follow-up-question text-body text-ink">
          {question}
        </h3>
      )}
      <Outcome reply={message.reply} />
      {started_runs.map((run) => (
        <p key={run.run_id} className="text-caption">
          Started run {run.run_id}: {run.kind}, {run.status_label}
        </p>
      ))}
      {(action || retryable) && (
        <div className="flex flex-wrap items-center justify-end gap-2">
          {action}
          {retryable && (
            <>
              {busy && <BusyNote unseen id={busyId} />}
              <Button
                aria-describedby={busy ? busyId : undefined}
                pending={retry.isPending}
                unavailable={busy}
                onClick={() =>
                  retry.mutateAsync(message.id).then(
                    (sent) => onSent(sent.message.id),
                    () => {},
                  )
                }
              >
                Send again
              </Button>
            </>
          )}
        </div>
      )}
      <Refusal error={retry.error} />
    </div>
  )
}

function Outcome({ reply }: { reply: Message['reply'] }) {
  const desk = useContext(Workspace)
  const { state, text, error } = reply

  if (state === 'done') return <Answer text={text} selectable />
  if (state === 'budget_reached')
    return (
      <>
        <Answer text="The run reached its spending limit." />
        <Answer text={text} selectable />
      </>
    )
  if (state === 'failed') return <Answer text={error ?? 'The run ended before it returned an answer.'} />
  if (state === 'cancelled') return <Answer text="You stopped the run." />
  return <div><Status status="working" onOpen={desk ? () => desk.viewRun(reply.run_id) : undefined} /></div>
}

function Answer({ text, selectable }: { text: string | null; selectable?: boolean }) {
  return text ? <div data-answer={selectable}><AnalysisText text={text} /></div> : null
}
