import { ArrowDown } from 'lucide-react'
import { useMemo, useRef, useState } from 'react'
import { flushSync } from 'react-dom'

import type { Run, RunEvent } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Select } from '../../ui/Field.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { Text } from '../../ui/Text.tsx'
import { StepItem } from './StepItem.tsx'
import { timelines } from './timelineEntries.ts'

type Status = Run['steps'][number]['status']

/** A run with more steps than this can show those of one state. */
const MOST_WITHOUT_A_FILTER = 10

const FILTERS: [Status | '', string][] = [
  ['', 'All steps'],
  ['failed', 'Failed'],
  ['running', 'Working'],
  ['waiting', 'Waiting'],
  ['done', 'Done'],
]

type Props = { steps: Run['steps']; events: RunEvent[]; as?: 'h2' | 'h3' }

/** A run's steps in the service's order, with a way to the one that failed or works now. */
export function StepList({ steps, events, as }: Props) {
  const [status, setStatus] = useState<Status | ''>('')
  const list = useRef<HTMLOListElement>(null)
  const entries = useMemo(() => timelines(events), [events])
  const failed = steps.find((step) => step.status === 'failed')
  const target = failed ?? steps.find((step) => step.status === 'running')
  const long = steps.length > MOST_WITHOUT_A_FILTER
  const shown = status === '' ? steps : steps.filter((step) => step.status === status)

  if (steps.length === 0) return null

  const jump = (key: string) => {
    flushSync(() => setStatus(''))
    const item = list.current!.querySelector(`[data-step="${CSS.escape(key)}"]`)!
    item.scrollIntoView({ block: 'start' })
    item.querySelector('summary')?.focus({ preventScroll: true })
  }

  const actions = (
    <>
      {long && target && (
        <Button variant="plain" icon={ArrowDown} onClick={() => jump(target.key)}>
          {failed ? 'Failed step' : 'Current step'}
        </Button>
      )}
      {long && (
        <Select label="Show" hideLabel value={status} onChange={(change) => setStatus(change.target.value as Status | '')}>
          {FILTERS.map(([value, words]) => (
            <option key={value} value={value}>
              {words}
            </option>
          ))}
        </Select>
      )}
    </>
  )

  return (
    <Panel title="Steps" as={as} actions={actions} inset="flush">
      {shown.length === 0 && (
        <div className="inset-panel pb-4">
          <Text kind="support" as="p">
            No such step.
          </Text>
        </div>
      )}
      <ol ref={list} aria-label="Steps" className="divide-y divide-rule border-t border-rule empty:hidden">
        {shown.map((step) => (
          <StepItem key={step.key} step={step} entries={entries.get(step.key) ?? []} />
        ))}
      </ol>
    </Panel>
  )
}
