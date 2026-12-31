import { ArrowUp, X } from 'lucide-react'
import { Book } from '../reading/Notebook.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { useContext, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { useLocation } from 'react-router'

import { useThread, type QuestionScope } from '../../api/thread.ts'
import { Button, ButtonLink, IconButton } from '../../ui/Button.tsx'
import { RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { ShowMore } from '../../ui/ShowMore.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { AskQuestion } from './AskQuestion.tsx'
import { useDrafts } from './Drafts.tsx'
import { FollowUpForm } from './FollowUpForm.tsx'
import { HistoryFilter } from './HistoryFilter.tsx'
import { QuestionGroup } from './QuestionGroup.tsx'
import { splitAbout } from './passage.ts'
import { QuoteAnswer, SelectionAction } from './SelectionAction.tsx'
import { useAddressedGroup } from './useAddressedGroup.ts'
import { useArrival } from './useArrival.ts'
import { useDisclosures } from './useDisclosures.ts'
import { useWorkingReply } from './useWorkingReply.ts'

const TYPING_PAUSE_MS = 300

export function QuestionHistory({ ticker, docked, scope = 'company' }: { ticker: string; docked?: boolean; scope?: QuestionScope }) {
  const { quotes: [quotes, setQuotes], reply: [reply, setReply], followUps: [drafts, setDrafts] } = useDrafts(scope)
  const composer = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (reply) composer.current?.querySelector('textarea')?.focus()
  }, [reply])
  const [filter, setFilter] = useState('')
  const list = useRef<HTMLUListElement>(null)
  const typed = filter.trim()
  const paused = useDebounced(typed, TYPING_PAUSE_MS)
  // An emptied filter counts at once; only typing waits for a pause.
  const history = useThread(ticker, typed && paused, scope)
  const pages = history.data?.pages ?? []
  const book = useContext(Book)
  const [archived, setArchived] = useState(false)
  const allGroups = [...new Map(pages.flatMap((page) => page.groups).map((group) => [group.question_id, group])).values()]
  const { hash } = useLocation()
  const isArchived = (id: number) => !!book?.copies.get('archive:' + id)?.text
  const groups = allGroups.filter(({ question_id: id }) => archived || !isArchived(id) || hash === '#question-' + id)
  const searched = pages[0]?.search ?? ''
  const disclosures = useDisclosures(searched, docked && !searched ? groups[0]?.question_id : undefined)
  // Before the first question there is no history to head or filter.
  const hasHistory = allGroups.length > 0 || typed !== '' || searched !== ''

  useAddressedGroup(
    groups.map((group) => group.question_id),
    history,
    disclosures.open,
  )

  const busy = useWorkingReply(ticker, scope) !== null
  const arriveAt = useArrival(groups.flatMap((group) => group.messages.map((message) => message.id)))
  const { search } = useLocation()

  /** A sent message brings its group to the top, open and in view of an unfiltered history. */
  function showSent(questionId: number, messageId: number) {
    setReply((target) => target?.id === questionId ? undefined : target)
    setFilter('')
    disclosures.open(questionId)
    arriveAt(questionId, messageId)
  }

  const draftOf = (id: number) => drafts[id] ?? ''
  const setDraft = (id: number, draft: string) => setDrafts((all) => ({ ...all, [id]: draft }))
  // Anything typed since the send stays.
  const clearSent = (id: number, sent: string) =>
    setDrafts((all) => (all[id] === sent ? { ...all, [id]: '' } : all))

  const removeQuote = (id: number) => setQuotes((all) => all[id] === quotes[id] ? { ...all, [id]: undefined } : all)
  function quoteAnswer({ questionId, text }: { questionId: number; text: string }) {
    const group = groups.find((item) => item.question_id === questionId)
    if (!group?.can_follow_up) return
    flushSync(() => {
      setQuotes((all) => ({ ...all, [questionId]: text }))
      if (docked) setReply({ id: questionId, question: group.question })
    })
    const target = docked ? composer.current : list.current?.querySelector(`[data-question="${questionId}"]`)
    target?.querySelector('textarea')?.focus()
  }
  const selection = <SelectionAction list={list} docked={docked} onAsk={quoteAnswer} />

  const ask = <AskQuestion ticker={ticker} scope={scope} onSent={(id) => showSent(id, id)} />
  const historyView = (
    <div className={docked ? 'min-h-0 overflow-y-auto overscroll-contain px-4 py-2 medium:px-5' : 'grid min-w-0 gap-6'}>
      {!docked && <div id="ask">{ask}</div>}
      <div className={docked ? 'grid min-w-0 gap-1' : 'grid min-w-0 gap-3'}>
        {hasHistory && <HistoryFilter compact={docked} value={filter} onChange={setFilter} />}
        {book && (archived || [...book.copies.values()].some((copy) => copy.key.startsWith('archive:') && copy.text)) && (
          <Button variant="plain" onClick={() => setArchived(!archived)}>{archived ? 'Hide archived' : 'Show archived'}</Button>
        )}
        <Refusal error={book?.save.error ?? null} />
        {history.error && (
          <ReadFailure
            what="The questions"
            error={history.error}
            onRetry={() => (history.isFetchNextPageError ? history.fetchNextPage() : history.refetch())}
            retained={history.data !== undefined}
          />
        )}
        {history.isPending && <Skeleton label="Loading questions" lines={4} />}
        {history.data && groups.length === 0 && (
          <State kind={searched ? 'unmatched' : 'empty'}>{searched ? 'No matching questions' : 'No question yet.'}</State>
        )}
        {groups.length > 0 && (
          <RecordList frame={docked ? 'plain' : 'panel'} ref={list} aria-label="Questions" tabIndex={-1}>
            <QuoteAnswer value={quoteAnswer}>
              {groups.map((group) => (
                <li key={group.question_id} data-question={group.can_follow_up ? group.question_id : undefined}>
                  {book && isArchived(group.question_id) && <Button variant="plain" pending={book.save.isPending}
                    onClick={() => book.save.mutate({ revision: book.edits.length, change: { action: 'Unarchive',
                      copies: [{ ...book.copies.get('archive:' + group.question_id)!, text: '' }] } })}>Unarchive</Button>}
                  <QuestionGroup
                    scope={scope}
                    ticker={ticker}
                    group={group}
                    open={disclosures.isOpen(group.question_id)}
                    onOpenChange={(open) => disclosures.setOpen(group.question_id, open)}
                    quote={quotes[group.question_id]}
                    onRemoveQuote={() => removeQuote(group.question_id)}
                    draft={draftOf(group.question_id)}
                    onDraft={(draft) => setDraft(group.question_id, draft)}
                    busy={busy}
                    onReply={docked ? () => setReply({ id: group.question_id, question: group.question }) : undefined}
                    onSent={(messageId, sent) => {
                      if (sent !== undefined) {
                        clearSent(group.question_id, sent)
                        removeQuote(group.question_id)
                      }
                      showSent(group.question_id, messageId)
                    }}
                  />
                </li>
              ))}
            </QuoteAnswer>
          </RecordList>
        )}
      </div>
      {allGroups.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          {!docked && <ButtonLink
            variant="plain"
            icon={ArrowUp}
            to={{ search, hash: '#ask' }}
            onClick={(event) => {
              event.preventDefault()
              document.querySelector<HTMLElement>('#ask textarea')?.focus()
            }}
          >
            Ask a new question
          </ButtonLink>}
          <ShowMore
            more={!!history.hasNextPage}
            pending={history.isFetchingNextPage}
            target={list}
            onMore={() => history.fetchNextPage()}
          >
            {`Show older questions (${pages[pages.length - 1].more})`}
          </ShowMore>
        </div>
      )}
    </div>
  )

  if (!docked) return <>{historyView}{selection}</>
  return (
    <div className="flex min-h-0 min-w-0 flex-1 flex-col justify-between">
      {historyView}
      {selection}
      <div id="ask" ref={composer} className="max-h-1/2 shrink-0 overflow-y-auto border-t border-rule p-3 medium:p-4">
        {reply ? (
          <>
            <div className={quotes[reply.id] ? 'hidden' : 'flex items-center justify-between gap-2 text-control text-secondary'}>
              <span id="reply-context" className="truncate">{splitAbout(reply.question).question}</span>
              <IconButton label="Cancel follow-up" icon={X} onClick={() => {
                setReply(undefined)
                requestAnimationFrame(() => composer.current?.querySelector('textarea')?.focus())
              }} />
            </div>
            <FollowUpForm
              key={reply.id}
              ticker={ticker}
              questionId={reply.id}
              questionTextId="reply-context"
              quote={quotes[reply.id]}
              onRemoveQuote={() => removeQuote(reply.id)}
              draft={draftOf(reply.id)}
              onDraft={(draft) => setDraft(reply.id, draft)}
              busy={busy}
              onSent={(messageId, sent) => {
                clearSent(reply.id, sent)
                removeQuote(reply.id)
                showSent(reply.id, messageId)
              }}
            />
          </>
        ) : ask}
      </div>
    </div>
  )
}
