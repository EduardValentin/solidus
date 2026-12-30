import { useId, type FormEvent } from 'react'

import { useCompanies } from '../../api/companies.ts'
import { useSendMessage, type QuestionScope } from '../../api/thread.ts'
import { Composer } from '../../ui/Composer.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { useDrafts } from './Drafts.tsx'
import { BusyNote } from './BusyNote.tsx'
import { ReplyAnnouncer } from './ReplyAnnouncer.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

export function AskQuestion({ ticker, scope = 'company', onSent }: { ticker: string; scope?: QuestionScope; onSent: (questionId: number) => void }) {
  const [draft, setDraft] = useDrafts(scope).question
  const name = useCompanies().data?.find((company) => company.ticker === ticker)?.name ?? ticker
  const send = useSendMessage(ticker, scope === 'projection' ? scope : undefined)
  const working = useWorkingReply(ticker, scope)
  const busyId = useId()
  const disabled = working !== null || send.isPending

  function submit(event: FormEvent) {
    event.preventDefault()
    if (disabled || !draft.trim()) return
    send.mutateAsync({ text: draft }).then(
      (sent) => {
        setDraft((now) => (now === draft ? '' : now))
        onSent(sent.question_id)
      },
      () => {},
    )
  }

  return (
    <form onSubmit={submit} className="grid min-w-0 gap-2">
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
