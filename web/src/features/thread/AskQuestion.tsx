import { X } from 'lucide-react'
import { useId, useRef, type FormEvent } from 'react'

import { useCompanies } from '../../api/companies.ts'
import { useSendMessage, type QuestionScope } from '../../api/thread.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Composer } from '../../ui/Composer.tsx'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { useDrafts } from './Drafts.tsx'
import { BusyNote } from './BusyNote.tsx'
import { aboutText, SETTLEMENT_QUESTION } from './passage.ts'
import { ReplyAnnouncer } from './ReplyAnnouncer.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

export function AskQuestion({ ticker, scope = 'company', onSent }: { ticker: string; scope?: QuestionScope; onSent: (questionId: number) => void }) {
  const drafts = useDrafts(scope)
  const [draft, setDraft] = drafts.question
  const [subject, setSubject] = drafts.subject
  const form = useRef<HTMLFormElement>(null)
  const name = useCompanies().data?.find((company) => company.ticker === ticker)?.name ?? ticker
  const send = useSendMessage(ticker, scope === 'projection' ? scope : undefined)
  const working = useWorkingReply(ticker, scope)
  const busyId = useId()
  const disabled = working !== null || send.isPending

  const text = aboutText(draft, subject)
  const tooLong = !!subject && Array.from(text).length > 4000

  function submit(event: FormEvent) {
    event.preventDefault()
    if (disabled || tooLong || !draft.trim()) return
    send.mutateAsync({ text }).then(
      (sent) => {
        setDraft((now) => (now === draft ? '' : now))
        setSubject((now) => (now === subject ? undefined : now))
        onSent(sent.question_id)
      },
      () => {},
    )
  }

  return (
    <form ref={form} onSubmit={submit} className="grid min-w-0 gap-2">
      {subject && (
        <div className="flex min-w-0 items-start gap-2 rounded-control bg-tint p-2 pl-3 text-control">
          <Disclosure title={subject.title} className="min-w-0 flex-1">
            <p className="max-h-40 overflow-auto whitespace-pre-wrap wrap-anywhere">{subject.context}</p>
          </Disclosure>
          <IconButton
            label={scope === 'company' ? 'Remove passage' : 'Remove figures'}
            icon={X}
            onClick={() => {
              setSubject(undefined)
              if (draft === SETTLEMENT_QUESTION) setDraft('')
              form.current?.querySelector('textarea')?.focus()
            }}
          />
        </div>
      )}
      {tooLong && <p role="alert" className="text-control text-loss">{scope === 'company' ? 'Passage' : 'Figures'} and question exceed 4,000 characters.</p>}
      <Composer
        label={scope === 'projection' ? `Ask about the ${ticker} projection` : `Ask a new question about ${name}`}
        placeholder={scope === 'projection' ? `Ask about the ${ticker} projection…` : `Ask about ${ticker}…`}
        value={draft}
        onChange={setDraft}
        action="Send"
        pending={send.isPending}
        busyId={working ? busyId : undefined}
      />
      {working && <BusyNote unseen={!draft.trim()} id={busyId} />}
      <Refusal error={send.error} />
      <ReplyAnnouncer runId={working?.run_id ?? null} />
    </form>
  )
}
