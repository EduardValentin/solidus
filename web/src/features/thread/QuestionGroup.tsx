import type { KeyboardEvent } from 'react'

import type { QuestionGroup as Group } from '../../api/thread.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { day } from '../../ui/format.ts'
import { Exchange } from './Exchange.tsx'
import { FollowUpForm } from './FollowUpForm.tsx'
import { ReplyBadge } from './ReplyBadge.tsx'

type Props = {
  ticker: string
  group: Group
  open: boolean
  onOpenChange: (open: boolean) => void
  draft: string
  onDraft: (draft: string) => void
  busy: boolean
  /** `sent` is the follow-up's text, and is left out for a message sent again. */
  onSent: (messageId: number, sent?: string) => void
}

export const followUps = (count: number) => (count === 1 ? '1 follow-up' : `${count} follow-ups`)

export function QuestionGroup({ ticker, group, open, onOpenChange, draft, onDraft, busy, onSent }: Props) {
  const id = `question-${group.question_id}`

  // Reads the element: `open` lags behind it until the browser's toggle event, which closing it sends too.
  function closeOnEscape(event: KeyboardEvent<HTMLDetailsElement>) {
    if (event.key !== 'Escape' || !event.currentTarget.open) return
    event.currentTarget.open = false
    event.currentTarget.querySelector('summary')?.focus()
  }

  return (
    // eslint-disable-next-line jsx-a11y-x/no-noninteractive-element-interactions
    <details
      id={id}
      open={open}
      onToggle={(event) => {
        if (event.currentTarget.open !== open) onOpenChange(event.currentTarget.open)
      }}
      onKeyDown={closeOnEscape}
      className={`${boxStyle} group scroll-mt-16 py-0 target:border-accent max-tablet:py-0`}
    >
      <summary className="flex flex-wrap items-center justify-between gap-8 rounded-control py-8 font-heading after:text-size-brand after:text-accent after:content-['+'] hover:bg-hover hover:text-focus group-open:mb-8 group-open:after:content-['−']">
        <span className="min-w-0 grow basis-row-label">
          <span className="block text-size-note font-body text-muted">
            {day(group.last_activity)}
            {group.follow_ups > 0 && ` · ${followUps(group.follow_ups)}`}
          </span>
          <b id={`${id}-text`} className="font-heading">
            {group.question}
          </b>
        </span>
        <ReplyBadge state={group.state} />
      </summary>
      {group.messages.map((message, position) => (
        <Exchange key={message.id} ticker={ticker} message={message} position={position} busy={busy} onSent={onSent} />
      ))}
      {group.can_follow_up && (
        <FollowUpForm
          ticker={ticker}
          questionId={group.question_id}
          questionTextId={`${id}-text`}
          draft={draft}
          onDraft={onDraft}
          busy={busy}
          onSent={onSent}
        />
      )}
    </details>
  )
}
