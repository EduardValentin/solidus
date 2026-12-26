import { useCallback, useEffect, useId, useRef, useState } from 'react'

import { isActive, useRun, useRunEvents, type Run } from '../../api/runs.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { RunDates } from './RunDates.tsx'
import { RunActions } from './RunActions.tsx'
import { RunBadge } from './RunBadge.tsx'
import { RunOutcome } from './RunOutcome.tsx'
import { runTitle } from './runTitle.ts'
import { StepList } from './StepList.tsx'
import { stepName } from './stepName.ts'
import { UsageSummary } from './UsageSummary.tsx'
import { useRunEnded } from './useRunEnded.ts'

/** One run of any kind: its heading and state, and everything about it. */
export function RunProgress({ runId }: { runId: number }) {
  const { data: run } = useRun(runId)
  const titleId = useId()

  return (
    <section
      aria-labelledby={titleId}
      className="mb-16 min-w-0 rounded-panel border border-border bg-panel px-20 py-12 wrap-anywhere max-tablet:px-14"
    >
      <div className="flex flex-wrap items-center justify-between gap-10">
        <h2 id={titleId} tabIndex={-1} className="m-0 focus:outline-none">
          {run ? runTitle(run) : `Run ${runId}`}
        </h2>
        {run && <RunBadge run={run} />}
      </div>
      <RunDetails key={runId} runId={runId} />
    </section>
  )
}

/** A run without its heading, for a place that already names it. Mounting it reads the run's events. */
export function RunDetails({ runId }: { runId: number }) {
  const { data: run, error } = useRun(runId)
  const { events } = useRunEvents(runId)
  useRunEnded(runId, run?.company ?? '')
  const outcome = useRef<HTMLDivElement>(null)
  const stopGone = useRef(false)
  const onStopGone = useCallback(() => {
    stopGone.current = true
  }, [])

  // The Stop button left with the focus on it: the run's ending takes it over.
  useEffect(() => {
    if (!stopGone.current || !outcome.current) return
    stopGone.current = false
    outcome.current.focus()
  })

  if (!run) {
    return error ? (
      <Notice role="alert" tone="concern">
        {error.message}
      </Notice>
    ) : (
      <Notice>
        <Spinner label="Loading the run" />
      </Notice>
    )
  }

  return (
    <div className="min-w-0 wrap-anywhere">
      <RunDates run={run} />
      <RunOutcome ref={outcome} run={run} actions={<RunActions run={run} onStopGone={onStopGone} />} />
      <UsageSummary run={run} />
      <StepList steps={run.steps} events={events} />
      <Announcement run={run} />
    </div>
  )
}

function stepState({ status, outcome }: Run['steps'][number]) {
  const stopped = status === 'failed' && (outcome === 'budget_reached' || outcome === 'cancelled')
  return stopped ? outcome.replaceAll('_', ' ') : status
}

/** The step states and the end of the run that are new since the last read. */
function news(before: Run, now: Run) {
  const held = new Map(before.steps.map((step) => [step.key, stepState(step)]))
  const said = now.steps
    .filter((step) => step.status !== 'waiting' && held.get(step.key) !== stepState(step))
    .map((step) => `${stepName(step)}: ${stepState(step)}`)
  if (isActive(before) && !isActive(now)) said.push(`Run ${now.status_label}`)
  return said.join('. ')
}

/** Says what changes while the run is shown, and nothing of what it was when first shown. */
function Announcement({ run }: { run: Run }) {
  const [heard, setHeard] = useState({ run, words: '' })
  if (heard.run !== run) setHeard({ run, words: news(heard.run, run) || heard.words })

  return (
    <p role="status" className="sr-only">
      {heard.words}
    </p>
  )
}
