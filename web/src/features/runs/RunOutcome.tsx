import type { Ref } from 'react'

import { isActive, type Run } from '../../api/runs.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { dollars, runTime, sentence } from '../../ui/format.ts'
import { Facts } from '../../ui/Facts.tsx'
import { Meter } from '../../ui/Meter.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Text } from '../../ui/Text.tsx'
import { RunBadge } from './RunBadge.tsx'

const moment = (when: string) => <time dateTime={when}>{runTime(when)}</time>

function dates(run: Run) {
  const known: [string, string | null][] = [
    ['Created', run.created_at],
    ['Started', run.started_at],
    ['Ended', run.finished_at],
  ]
  return known.flatMap(([what, when]) => (when ? [[what, moment(when)] satisfies [string, unknown]] : []))
}

/** The first lines of a result, and the rest of it on request when it says anything not already shown. */
function Result({ text, shown }: { text: string; shown: (string | null)[] }) {
  const lines = text.split('\n')
  const known = new Set([...lines.slice(0, 2), ...shown])
  const more = lines.slice(2).some((line) => line.trim() !== '' && !known.has(line))

  return (
    <div className="grid gap-2">
      <p className="whitespace-pre-line">{lines.slice(0, 2).join('\n')}</p>
      {more && (
        <Disclosure title="Full result">
          <p className="whitespace-pre-line">{lines.slice(2).join('\n').trim()}</p>
        </Disclosure>
      )}
    </div>
  )
}

/** Where a run stands: its state, its dates, the error that ended it, what it says it did and what it has used. */
export function RunOutcome({ run, as, ref }: { run: Run; as?: 'h2' | 'h3'; ref?: Ref<HTMLElement> }) {
  const said = run.steps.flatMap((step) => step.findings)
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
      <div className="grid gap-3 text-body wrap-anywhere">
        {run.error && <Notice tone={run.status === 'failed' ? 'loss' : 'warn'}>{run.error}</Notice>}
        {run.result !== null && run.result !== run.error && !isActive(run) && (
          <Result text={run.result} shown={[run.error, ...said]} />
        )}
        <Meter
          label="Estimated budget used"
          words={`${least}${dollars(run.estimated_usd)} of ${dollars(run.budget_usd)}`}
          value={run.estimated_usd}
          max={run.budget_usd}
        />
        <Facts inline facts={dates(run)} />
        <Text kind="quiet" as="p">
          {sentence(run.estimate_note)}
        </Text>
      </div>
    </Panel>
  )
}
