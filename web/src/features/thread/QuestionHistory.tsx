import { ArrowUp } from 'lucide-react'
import { useRef, useState } from 'react'
import { useLocation } from 'react-router'

import { useThread } from '../../api/thread.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { RecordList } from '../../ui/ListRow.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { ShowMore } from '../../ui/ShowMore.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { useDebounced } from '../../ui/useDebounced.ts'
import { AskQuestion } from './AskQuestion.tsx'
import { HistoryFilter } from './HistoryFilter.tsx'
import { QuestionGroup } from './QuestionGroup.tsx'
import { useAddressedGroup } from './useAddressedGroup.ts'
import { useArrival } from './useArrival.ts'
import { useDisclosures } from './useDisclosures.ts'
import { useWorkingReply } from './useWorkingReply.ts'

const TYPING_PAUSE_MS = 300

export function QuestionHistory({ ticker }: { ticker: string }) {
  const [filter, setFilter] = useState('')
  const list = useRef<HTMLUListElement>(null)
  const typed = filter.trim()
  const paused = useDebounced(typed, TYPING_PAUSE_MS)
  // An emptied filter counts at once; only typing waits for a pause.
  const history = useThread(ticker, typed && paused)
  const pages = history.data?.pages ?? []
  const groups = [...new Map(pages.flatMap((page) => page.groups).map((group) => [group.question_id, group])).values()]
  const searched = pages[0]?.search ?? ''
  const disclosures = useDisclosures(searched)
  // Before the first question there is no history to head or filter.
  const hasHistory = groups.length > 0 || typed !== '' || searched !== ''
  // Kept here, so that a draft outlasts a filter that hides its group.
  const [drafts, setDrafts] = useState<Record<number, string>>({})

  useAddressedGroup(
    groups.map((group) => group.question_id),
    history,
    disclosures.open,
  )

  const busy = useWorkingReply(ticker) !== null
  const arriveAt = useArrival(groups.flatMap((group) => group.messages.map((message) => message.id)))
  const { search } = useLocation()

  /** A sent message brings its group to the top, open and in view of an unfiltered history. */
  function showSent(questionId: number, messageId: number) {
    setFilter('')
    disclosures.open(questionId)
    arriveAt(questionId, messageId)
  }

  const draftOf = (id: number) => drafts[id] ?? ''
  const setDraft = (id: number, draft: string) => setDrafts((all) => ({ ...all, [id]: draft }))
  // Anything typed since the send stays.
  const clearSent = (id: number, sent: string) =>
    setDrafts((all) => (all[id] === sent ? { ...all, [id]: '' } : all))

  return (
    <div className="grid min-w-0 gap-6">
      <AskQuestion ticker={ticker} onSent={(questionId) => showSent(questionId, questionId)} />
      <div className="grid min-w-0 gap-3">
        {hasHistory && <HistoryFilter value={filter} onChange={setFilter} />}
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
          <RecordList ref={list} aria-label="Questions" tabIndex={-1}>
            {groups.map((group) => (
              <li key={group.question_id}>
                <QuestionGroup
                  ticker={ticker}
                  group={group}
                  open={disclosures.isOpen(group.question_id)}
                  onOpenChange={(open) => disclosures.setOpen(group.question_id, open)}
                  draft={draftOf(group.question_id)}
                  onDraft={(draft) => setDraft(group.question_id, draft)}
                  busy={busy}
                  onSent={(messageId, sent) => {
                    if (sent !== undefined) clearSent(group.question_id, sent)
                    showSent(group.question_id, messageId)
                  }}
                />
              </li>
            ))}
          </RecordList>
        )}
      </div>
      {groups.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <ButtonLink
            variant="plain"
            icon={ArrowUp}
            to={{ search, hash: '#ask' }}
            onClick={(event) => {
              event.preventDefault()
              document.querySelector<HTMLElement>('#ask textarea')?.focus()
            }}
          >
            Ask a new question
          </ButtonLink>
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
}
