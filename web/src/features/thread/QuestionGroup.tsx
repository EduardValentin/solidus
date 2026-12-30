import { Reply } from 'lucide-react'

import { Button } from '../../ui/Button.tsx'
import type { QuestionGroup as Group } from '../../api/thread.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { day } from '../../ui/format.ts'
import { Status } from '../../ui/Status.tsx'
import { TitleWithState } from '../../ui/TitleWithState.tsx'
import { Exchange } from './Exchange.tsx'
import { FollowUpForm } from './FollowUpForm.tsx'
import { Text } from '../../ui/Text.tsx'

type Props = {
  ticker: string
  group: Group
  open: boolean
  onOpenChange: (open: boolean) => void
  draft: string
  onDraft: (draft: string) => void
  busy: boolean
  onReply?: () => void
  /** `sent` is the follow-up's text, and is left out for a message sent again. */
  onSent: (messageId: number, sent?: string) => void
}

export const followUps = (count: number) => (count === 1 ? '1 follow-up' : `${count} follow-ups`)

export function QuestionGroup({ ticker, group, open, onOpenChange, draft, onDraft, busy, onSent, onReply }: Props) {
  const id = `question-${group.question_id}`

  return (
    <Disclosure
      id={id}
      open={open}
      onToggle={(event) => {
        if (event.currentTarget.open !== open) onOpenChange(event.currentTarget.open)
      }}
      className="scroll-mt-16"
      title={
        <TitleWithState
          state={<Status status={group.state} />}
          title={
            <span className="block">
              <Text kind="note" className="block">
                {day(group.last_activity)}
                {group.follow_ups > 0 && ` · ${followUps(group.follow_ups)}`}
              </Text>
              <b id={`${id}-text`} className="text-body font-semibold">
                {group.question}
              </b>
            </span>
          }
        />
      }
    >
      {group.messages.map((message, position) => (
        <Exchange
          key={message.id}
          ticker={ticker}
          message={message}
          position={position}
          busy={busy}
          onSent={onSent}
          action={onReply && group.can_follow_up && position === group.messages.length - 1 && (
            <Button icon={Reply} onClick={onReply}>Follow up</Button>
          )}
        />
      ))}
      {group.can_follow_up && !onReply && (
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
    </Disclosure>
  )
}
