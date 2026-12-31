import { useContext } from 'react'
import { Book } from '../reading/Notebook.tsx'
import { answers, current } from '../reading/revisions.ts'
import { Reply } from 'lucide-react'

import { Button } from '../../ui/Button.tsx'
import type { QuestionGroup as Group } from '../../api/thread.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { day } from '../../ui/format.ts'
import { Status } from '../../ui/Status.tsx'
import { SearchSlot } from './HistoryFilter.tsx'
import { TitleWithState } from '../../ui/TitleWithState.tsx'
import { Exchange } from './Exchange.tsx'
import { splitAbout } from './passage.ts'
import { FollowUpForm } from './FollowUpForm.tsx'
import { Text } from '../../ui/Text.tsx'

type Props = {
  scope?: 'company' | 'projection'
  ticker: string
  group: Group
  open: boolean
  onOpenChange: (open: boolean) => void
  quote?: string
  onRemoveQuote?: () => void
  draft: string
  onDraft: (draft: string) => void
  busy: boolean
  onReply?: () => void
  /** `sent` is the follow-up's text, and is left out for a message sent again. */
  onSent: (messageId: number, sent?: string) => void
}

export const followUps = (count: number) => (count === 1 ? '1 follow-up' : `${count} follow-ups`)

export function QuestionGroup({ ticker, scope = 'company', group, open, onOpenChange, quote, onRemoveQuote, draft, onDraft, busy, onSent, onReply }: Props) {
  const book = useContext(Book)
  const conversation = answers(group, scope)
  const phone = useContext(SearchSlot)
  const pending = group.messages.some(({ reply }) => reply.state === 'working' || reply.state === 'waiting')
  const status = !open && group.state !== 'done' && <Status status={group.state} />
  const date = (
    <Text kind="note" className="block">
      {day(group.last_activity)}
      {!open && group.follow_ups > 0 && ` · ${followUps(group.follow_ups)}`}
    </Text>
  )
  const id = `question-${group.question_id}`
  const { question: askedText, about } = splitAbout(group.question)
  const question = book?.copies.get('title:' + group.question_id)?.text || askedText
  const asked = about ? (
    <>
      <span className="block text-caption font-normal text-secondary">{about.title}</span>
      {question}
    </>
  ) : question

  return (
    <Disclosure
      id={id}
      open={open}
      onToggle={(event) => {
        if (event.currentTarget.open !== open) onOpenChange(event.currentTarget.open)
      }}
      className="scroll-mt-16"
      title={phone && onReply ? (
        <span className="grid gap-2">
          <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {date}
            {status}
          </span>
          <span id={`${id}-text`} className="rounded-panel bg-tint px-3 py-2 text-body text-ink">
            {asked}
          </span>
        </span>
      ) : (
        <TitleWithState
          state={status}
          title={
            <span className="block">
              {date}
              <b id={`${id}-text`} className="text-body font-semibold">
                {asked}
              </b>
            </span>
          }
        />
      )}
    >
      {question !== askedText && <p className="text-control text-secondary">{askedText}</p>}
      {group.messages.map((message, position) => {
        const base = conversation.find((answer) => answer.key.endsWith(':' + message.id))
        const folded = base && book && !current(book.copies, base).text.trim()
        const exchange = (
          <Exchange
            key={message.id}
            ticker={ticker}
            conversation={conversation}
            message={message}
            position={position}
            busy={busy}
            onSent={onSent}
          />
        )
        return folded ? <Disclosure key={message.id} title="Folded answer">{exchange}</Disclosure> : exchange
      })}
      {onReply && group.can_follow_up && !pending && (
        <div className="flex justify-end">
          <Button variant="plain" icon={Reply} onClick={onReply}>Follow up</Button>
        </div>
      )}
      {group.can_follow_up && !onReply && (
        <div className="pt-4">
          <FollowUpForm
            ticker={ticker}
            questionId={group.question_id}
            questionTextId={`${id}-text`}
            quote={quote}
            onRemoveQuote={onRemoveQuote}
            draft={draft}
            onDraft={onDraft}
            busy={busy}
            onSent={onSent}
          />
        </div>
      )}
    </Disclosure>
  )
}
