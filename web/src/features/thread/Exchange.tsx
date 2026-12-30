import { useContext, useId, type ReactNode } from 'react'

import { useRetryMessage, type Message } from '../../api/thread.ts'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { day } from '../../ui/format.ts'
import { Workspace } from '../company/workspace.ts'
import { AnalysisText } from '../research/AnalysisText.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { Status } from '../../ui/Status.tsx'
import { Text } from '../../ui/Text.tsx'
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
  const desk = useContext(Workspace)
  const retry = useRetryMessage(ticker)
  const busyId = useId()
  const { state, started_runs, run_id } = message.reply

  return (
    <div className="grid min-w-0 gap-2 border-rule pb-4 not-first:border-t not-first:pt-3">
      <div className={position === 0 && state === 'done' ? 'sr-only' : 'flex flex-wrap items-center justify-between gap-2'}>
        <Text kind="quiet">
          {position === 0 ? 'Original question' : `Follow-up ${position}`} · {day(message.sent_at)}
        </Text>
        <Status status={state} />
      </div>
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
      <div className="flex flex-wrap items-center justify-between gap-2">
        <ButtonLink
          to={`/runs?run=${run_id}`}
          variant="plain"
          className="-ml-3"
          onClick={(event) => {
            if (!desk || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
            event.preventDefault()
            desk.viewRun(run_id)
          }}
        >
          View run
        </ButtonLink>
        {action}
        {SENT_AGAIN.includes(state) && (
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
      <Refusal error={retry.error} />
    </div>
  )
}

function Outcome({ reply }: { reply: Message['reply'] }) {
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
  return <Answer text="The reply is being written." />
}

function Answer({ text, selectable }: { text: string | null; selectable?: boolean }) {
  return text ? <div data-answer={selectable}><AnalysisText text={text} /></div> : null
}
