import { useId, useState, type FormEvent } from 'react'

import { useCompanies } from '../../api/companies.ts'
import { useSendMessage } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { BusyNote } from './BusyNote.tsx'
import { ReplyAnnouncer } from './ReplyAnnouncer.tsx'
import { useWorkingReply } from './useWorkingReply.ts'

export function AskQuestion({ ticker, onSent }: { ticker: string; onSent: (questionId: number) => void }) {
  const [draft, setDraft] = useState('')
  const name = useCompanies().data?.find((company) => company.ticker === ticker)?.name ?? ticker
  const send = useSendMessage(ticker)
  const working = useWorkingReply(ticker)
  const busyId = useId()
  const disabled = working !== null || send.isPending

  function submit(event: FormEvent) {
    event.preventDefault()
    if (disabled) return
    send.mutateAsync({ text: draft }).then(
      (sent) => {
        setDraft((now) => (now === draft ? '' : now))
        onSent(sent.question_id)
      },
      () => {},
    )
  }

  return (
    <form id="ask" onSubmit={submit} className="grid min-w-0 gap-2">
      <Field
        type="textarea"
        label={`Ask a new question about ${name}`}
        rows={2}
        required
        placeholder="Ask a factual question"
        value={draft}
        onChange={(event) => setDraft(event.target.value)}
      />
      {send.isError && <Notice tone="concern">{send.error.message}</Notice>}
      <div className="flex flex-wrap items-center justify-end gap-3">
        {working && <BusyNote id={busyId} />}
        <Button type="submit" variant="primary" disabled={disabled} aria-describedby={working ? busyId : undefined}>
          Send
        </Button>
      </div>
      <ReplyAnnouncer runId={working?.run_id ?? null} />
    </form>
  )
}
