import { useState, type Ref } from 'react'

import { isActive, type Run, type RunEvent } from '../../api/runs.ts'
import { RecordList } from '../../ui/ListRow.tsx'
import { RunFindings } from './RunFindings.tsx'
import { RunOutcome } from './RunOutcome.tsx'
import { StepList } from './StepList.tsx'
import { stepName } from './stepName.ts'
import { TokenUsage } from './TokenUsage.tsx'

type Props = {
  run: Run
  events: RunEvent[]
  outcomeRef?: Ref<HTMLElement>
  /** The level of the headings below the run's title. */
  headings?: 'h2' | 'h3'
}

/**
 * Everything about a run below its title: the outcome, then the steps, with the findings and tokens beside them
 * where there is room.
 */
export function RunBody({ run, events, outcomeRef, headings = 'h2' }: Props) {
  return (
    <div className="@container min-w-0">
      <div className="grid grid-cols-1 items-start gap-4 @4xl:grid-cols-3">
        <div className="min-w-0 @4xl:col-span-2">
          <RunOutcome ref={outcomeRef} run={run} as={headings} />
        </div>
        <div className="min-w-0 empty:hidden @4xl:col-start-3 @4xl:row-span-2 @4xl:row-start-1">
          <RecordList className="empty:hidden">
            <RunFindings steps={run.steps} />
            <TokenUsage usage={run.usage} />
          </RecordList>
        </div>
        <div className="min-w-0 empty:hidden @4xl:col-span-2">
          <StepList steps={run.steps} events={events} as={headings} />
        </div>
      </div>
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
