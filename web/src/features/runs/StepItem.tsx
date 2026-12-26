import { useState } from 'react'

import type { Run } from '../../api/runs.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { clockTime } from '../../ui/format.ts'
import type { TimelineEntry } from '../../ui/Timeline.tsx'
import { StepBadge } from './RunBadge.tsx'
import { StepEvents } from './StepEvents.tsx'
import { stepName } from './stepName.ts'

type Props = { step: Run['steps'][number]; entries: TimelineEntry[] }

/** One step: its state, its name and, when opened, what it did. Open while it works or after it failed. */
export function StepItem({ step, entries }: Props) {
  const name = stepName(step)
  const [chosen, setChosen] = useState<boolean>()
  const open = chosen ?? (step.status === 'running' || step.status === 'failed')
  const detailed = step.error !== null || step.findings.length > 0 || entries.length > 0 || step.status === 'running'

  const title = (
    <span className="flex min-w-0 items-center gap-3">
      <span className="min-w-20 shrink-0">
        <StepBadge step={step} />
      </span>
      <span className="min-w-0 wrap-anywhere">
        <span className="block">{name}</span>
        {step.agent && <span className="block text-caption font-normal text-quiet">{step.agent}</span>}
      </span>
    </span>
  )

  return (
    <li data-step={step.key} className="inset-panel py-1">
      <Disclosure
        title={title}
        meta={step.started_at && <time dateTime={step.started_at}>{clockTime(step.started_at)}</time>}
        open={open}
        onToggle={(event) => {
          if (event.currentTarget.open !== open) setChosen(event.currentTarget.open)
        }}
      >
        {detailed && (
          <div className="grid gap-3 wrap-anywhere">
            {step.error !== null && <p className="whitespace-pre-line text-loss">{step.error}</p>}
            {(entries.length > 0 || step.status === 'running') && open && <StepEvents name={name} entries={entries} />}
            {step.findings.length > 0 && (
              <ul aria-label={`Findings of ${name}`} className="list-disc pl-5">
                {step.findings.map((finding, place) => (
                  <li key={place} className="whitespace-pre-line">
                    {finding}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Disclosure>
    </li>
  )
}
