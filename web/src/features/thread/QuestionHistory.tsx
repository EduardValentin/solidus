import { useState } from 'react'
import { useHref, useLocation } from 'react-router'

import { useThread } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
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
  const typed = filter.trim()
  const paused = useDebounced(typed, TYPING_PAUSE_MS)
  // An emptied filter counts at once; only typing waits for a pause.
  const history = useThread(ticker, typed && paused)
  const pages = history.data?.pages ?? []
  const groups = [...new Map(pages.flatMap((page) => page.groups).map((group) => [group.question_id, group])).values()]
  const searched = pages[0]?.search ?? ''
  const disclosures = useDisclosures(searched)
  // Kept here, so that a draft outlasts a filter that hides its group.
  const [drafts, setDrafts] = useState<Record<number, string>>({})

  useAddressedGroup(
    groups.map((group) => group.question_id),
    history,
    disclosures.open,
  )

  const busy = useWorkingReply(ticker) !== null
  const arriveAt = useArrival(groups.flatMap((group) => group.messages.map((message) => message.id)))
  const { pathname, search } = useLocation()
  // The <base> tag would send a bare "#ask" to the home page, so the link keeps the current address.
  const askAddress = useHref({ pathname, search, hash: '#ask' })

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
    <>
      <AskQuestion ticker={ticker} onSent={(questionId) => showSent(questionId, questionId)} />
      <HistoryFilter value={filter} onChange={setFilter} />
      {history.isError && (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The questions could not be read: {history.error.message}</p>
          <Button onClick={() => history.refetch()}>Try again</Button>
        </Notice>
      )}
      {history.isPending && (
        <Notice>
          <Spinner label="Loading questions" />
        </Notice>
      )}
      {history.data && groups.length === 0 && (
        <Notice>{searched ? 'No matching questions' : 'No question yet.'}</Notice>
      )}
      {groups.map((group) => (
        <QuestionGroup
          key={group.question_id}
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
      ))}
      {history.hasNextPage && (
        <Button
          className="mb-14"
          disabled={history.isFetchingNextPage}
          onClick={() => history.fetchNextPage()}
        >
          Show older questions ({pages[pages.length - 1].more})
        </Button>
      )}
      <p>
        <a
          href={askAddress}
          onClick={(event) => {
            event.preventDefault()
            document.querySelector<HTMLElement>('#ask textarea')?.focus()
          }}
          className={linkStyle}
        >
          Ask a new question ↑
        </a>
      </p>
    </>
  )
}
