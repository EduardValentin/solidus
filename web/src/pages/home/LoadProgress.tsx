import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { useCompanies, useJob, type SearchMatch } from '../../api/companies.ts'
import { ApiError } from '../../api/client.ts'
import { Badge } from '../../ui/Badge.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { JobBadge } from '../../ui/JobBadge.tsx'

export type Load = { match: SearchMatch; jobId?: number; error?: Error }

export function LoadProgress({ load, onRetry }: { load: Load; onRetry: () => void }) {
  const { match, jobId, error } = load

  if (error) {
    const refused = error instanceof ApiError && error.status === 422
    return (
      <Failure word={refused ? 'Refused' : 'Failed'} match={match} onRetry={refused ? undefined : onRetry}>
        {[error.message, ...(error instanceof ApiError ? error.reasons : [])]}
      </Failure>
    )
  }
  if (jobId === undefined) return <Spinner label="Asking for the load" />
  return <JobProgress key={jobId} jobId={jobId} match={match} onRetry={onRetry} />
}

function JobProgress({ jobId, match, onRetry }: { jobId: number; match: SearchMatch; onRetry: () => void }) {
  const { data: job, error, refetch } = useJob(jobId)
  const client = useQueryClient()
  const [steps, setSteps] = useState<string[]>([])
  const ended = job?.status === 'done' || job?.status === 'failed'

  if (job?.progress && !steps.includes(job.progress)) setSteps([...steps, job.progress])

  useEffect(() => {
    if (ended) client.invalidateQueries({ queryKey: ['companies'] })
  }, [ended, client])

  if (!job) {
    if (!error) return <Spinner label="Asking for the load" />
    return (
      <Notice role="alert" tone="concern">
        The progress could not be read: {error.message} <Button onClick={() => refetch()}>Try again</Button>
      </Notice>
    )
  }
  if (job.status === 'failed')
    return (
      <Failure word="Failed" match={match} onRetry={onRetry}>
        {[job.error ?? 'the load failed']}
      </Failure>
    )
  return (
    <div aria-live="polite" className="text-size-note text-muted">
      {job.status === 'done' ? <Loaded ticker={match.ticker} /> : <JobBadge job={job} />}
      {job.status !== 'done' && steps.length > 0 && (
        <ol aria-label={`Progress of ${match.name}`}>
          {steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      )}
    </div>
  )
}

function Loaded({ ticker }: { ticker: string }) {
  const warning = useCompanies().data?.find((company) => company.ticker === ticker)?.warning

  return (
    <>
      <Badge tone="fine" symbol="✓">
        Loaded
      </Badge>
      {warning && <p className="mt-4 text-watch">{warning}</p>}
    </>
  )
}

type FailureProps = { word: string; match: SearchMatch; onRetry?: () => void; children: string[] }

function Failure({ word, match, onRetry, children }: FailureProps) {
  return (
    <div className="flex flex-wrap items-center gap-10">
      <div role="alert" className="text-size-note text-muted">
        <Badge tone="concern" symbol="×">
          {word}
        </Badge>
        {children.map((sentence) => (
          <p key={sentence} className="mt-4">
            {sentence}
          </p>
        ))}
      </div>
      {onRetry && (
        <Button onClick={onRetry}>
          Load <VisuallyHidden>{match.name}</VisuallyHidden> again
        </Button>
      )}
    </div>
  )
}
