import type { Ref } from 'react'

import { isActive, type Run } from '../../api/runs.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Facts } from '../../ui/Facts.tsx'
import { dollars, runTime } from '../../ui/format.ts'
import { Meter } from '../../ui/Meter.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { RunBadge } from './RunBadge.tsx'

function ending(run: Run) {
  if (run.status === 'failed') return ['concern', `The run failed: ${run.error}`] as const
  if (run.status === 'cancelled') return ['info', 'Cancelled: the run was stopped.'] as const
  if (run.status === 'budget_reached') {
    return ['watch', `Budget reached: the run stopped at its budget of ${dollars(run.budget_usd)}.`] as const
  }
  return undefined
}

const moment = (when: string) => <time dateTime={when}>{runTime(when)}</time>

function dates(run: Run) {
  const known: [string, string | null][] = [
    ['Created', run.created_at],
    ['Started', run.started_at],
    ['Ended', run.finished_at],
  ]
  return known.flatMap(([what, when]) => (when ? [[what, moment(when)] satisfies [string, unknown]] : []))
}

/** The first lines of a result, and the rest of it on request. */
function Result({ text }: { text: string }) {
  const lines = text.split('\n')
  const rest = lines.slice(2).join('\n').trim()

  return (
    <div className="grid gap-2">
      <p className="whitespace-pre-line">{lines.slice(0, 2).join('\n')}</p>
      {rest && (
        <Disclosure title="Full result">
          <p className="whitespace-pre-line">{rest}</p>
        </Disclosure>
      )}
    </div>
  )
}

/** Where a run stands: its state, its dates, why it ended, what it says it did and what it has used. */
export function RunOutcome({ run, as, ref }: { run: Run; as?: 'h2' | 'h3'; ref?: Ref<HTMLElement> }) {
  const reason = ending(run)
  // A run that broke off may not have reported its last price.
  const least = run.status === 'failed' ? 'At least ' : ''

  return (
    <Panel
      ref={ref}
      as={as}
      tabIndex={-1}
      title={isActive(run) ? 'Progress' : 'Outcome'}
      actions={<RunBadge run={run} />}
    >
      <div className="grid gap-4 text-body wrap-anywhere">
        {reason && <Notice tone={reason[0]}>{reason[1]}</Notice>}
        {run.result !== null && !isActive(run) && <Result text={run.result} />}
        <Meter
          label="Estimate"
          words={`${least}${dollars(run.estimated_usd)} of ${dollars(run.budget_usd)}`}
          value={run.estimated_usd}
          max={run.budget_usd}
        />
        <Facts facts={dates(run)} />
        <p className="text-caption text-quiet">{run.estimate_note}</p>
      </div>
    </Panel>
  )
}
