import { Text } from '../../ui/Text.tsx'
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { ApiError } from '../../api/client.ts'
import { useCompanies, useJob, type SearchMatch } from '../../api/companies.ts'
import { JobStatus } from '../jobs/JobStatus.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Status } from '../../ui/Status.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

export type Load = { match: SearchMatch; jobId?: number; error?: Error }

export function LoadProgress({ load, onRetry, onDone }: { load: Load; onRetry: () => void; onDone?: () => void }) {
  const { match, jobId, error } = load

  if (error) {
    const refused = error instanceof ApiError && error.status === 422
    return (
      <Failure word={refused ? 'Refused' : 'Failed'} match={match} onRetry={refused ? undefined : onRetry}>
        {[error.message, ...(error instanceof ApiError ? error.reasons : [])]}
      </Failure>
    )
  }
  if (jobId === undefined) return <Status status="loading" label="Asking for the load" />
  return <JobProgress key={jobId} jobId={jobId} match={match} onRetry={onRetry} onDone={onDone} />
}

function JobProgress({ jobId, match, onRetry, onDone }: { jobId: number; match: SearchMatch; onRetry: () => void; onDone?: () => void }) {
  const { data: job, error, refetch } = useJob(jobId)
  const client = useQueryClient()
  const [steps, setSteps] = useState<string[]>([])
  const ended = job?.status === 'done' || job?.status === 'failed'

  if (job?.progress && !steps.includes(job.progress)) setSteps([...steps, job.progress])

  useEffect(() => {
    if (ended) client.invalidateQueries({ queryKey: ['companies'] })
  }, [ended, client])

  useEffect(() => {
    if (job?.status === 'done') onDone?.()
  }, [job?.status, onDone])

  if (!job) {
    if (!error) return <Status status="loading" label="Asking for the load" />
    return <ReadFailure what="The progress" error={error} onRetry={refetch} retained />
  }
  if (job.status === 'failed')
    return (
      <Failure word="Failed" match={match} onRetry={onRetry}>
        {[job.error ?? 'the load failed']}
      </Failure>
    )
  if (job.status === 'done') return <Loaded ticker={match.ticker} />

  return (
    <Text as="div" aria-live="polite" kind="note">
      <JobStatus jobs={[job]} />
      {steps.length > 0 && (
        <ol className="mt-1" aria-label={`Progress of ${match.name}`}>
          {steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      )}
    </Text>
  )
}

function Loaded({ ticker }: { ticker: string }) {
  const warning = useCompanies().data?.find((company) => company.ticker === ticker)?.warning

  return (
    <div aria-live="polite" className="grid gap-1">
      <Status status="done" label="Loaded" />
      {warning && <p className="text-caption text-warn">{warning}</p>}
    </div>
  )
}

type FailureProps = { word: string; match: SearchMatch; onRetry?: () => void; children: string[] }

function Failure({ word, match, onRetry, children }: FailureProps) {
  return (
    <Notice
      tone="loss"
      action={
        onRetry && (
          <Button onClick={onRetry}>
            Retry <VisuallyHidden>loading {match.name}</VisuallyHidden>
          </Button>
        )
      }
    >
      <strong className="font-semibold">{word}</strong>
      {children.map((sentence) => (
        <p key={sentence}>{sentence}</p>
      ))}
    </Notice>
  )
}
