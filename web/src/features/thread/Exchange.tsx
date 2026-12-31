import { useContext, useId, type ReactNode } from 'react'

import type { Copy } from '../../api/notebook.ts'
import { Reading } from '../reading/Reading.tsx'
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
  conversation?: Copy[]
  message: Message
  /** 0 for the original question, whose text stands in the group's summary. */
  position: number
  busy: boolean
  action?: ReactNode
  onSent: (messageId: number) => void
}

const SENT_AGAIN = ['failed', 'cancelled', 'budget_reached']

export function Exchange({ ticker, conversation, message, position, busy, onSent, action }: Props) {
  const { question, quote } = splitFollowUp(message.text)
  const retry = useRetryMessage(ticker)
  const busyId = useId()
  const { state, started_runs } = message.reply
  const retryable = SENT_AGAIN.includes(state)

  const base = conversation?.find((copy) => copy.key.endsWith(':' + message.id))
  return (
    <div className="grid min-w-0 gap-3 not-first:pt-5">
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
      <Outcome reply={message.reply} edited={base &&
        <div data-answer><Reading ticker={ticker} base={base} conversation={conversation} /></div>} />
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

function Outcome({ reply, edited }: { reply: Message['reply']; edited?: ReactNode }) {
  const desk = useContext(Workspace)
  const { state, text, error } = reply

  if (state === 'done') return edited ?? <Answer text={text} selectable />
  if (state === 'budget_reached')
    return (
      <>
        <Answer text="Spending limit reached." />
        {edited ?? <Answer text={text} selectable />}
      </>
    )
  if (state === 'failed') return <Answer text={error ?? 'Run ended without a reply.'} />
  if (state === 'cancelled') return <Answer text="You stopped the run." />
  return <div><Status status={state} onOpen={desk ? () => desk.viewRun(reply.run_id) : undefined} /></div>
}

function Answer({ text, selectable }: { text: string | null; selectable?: boolean }) {
  return text ? <div data-answer={selectable}><AnalysisText text={text} /></div> : null
}
