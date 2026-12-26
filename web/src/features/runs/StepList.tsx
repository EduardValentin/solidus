import type { Run, RunEvent } from '../../api/runs.ts'
import { counted } from '../../ui/format.ts'
import { StepBadge } from './RunBadge.tsx'
import { StepEvents } from './StepEvents.tsx'
import { stepName } from './stepName.ts'

type Steps = Run['steps']

/** A run with more done steps than this folds them away. */
const MOST_DONE_IN_THE_OPEN = 5

const PLACE: Record<Steps[number]['status'], number> = { failed: 0, running: 1, waiting: 2, done: 3 }

/** A run's steps, what failed first, each with its state, its reason or findings and its events. */
export function StepList({ steps, events }: { steps: Steps; events: RunEvent[] }) {
  const ordered = steps.toSorted((first, second) => PLACE[first.status] - PLACE[second.status])
  const done = ordered.filter((step) => step.status === 'done')
  const folds = done.length > MOST_DONE_IN_THE_OPEN
  const open = folds ? ordered.filter((step) => step.status !== 'done') : ordered

  return (
    <>
      {open.length > 0 && <Rows label="Steps" steps={open} events={events} />}
      {folds && (
        <details className="border-t border-border">
          <summary className="flex min-h-target cursor-pointer items-center font-label">
            {counted(done.length, 'step', 'steps')} done
          </summary>
          <Rows label="Done steps" steps={done} events={events} />
        </details>
      )}
    </>
  )
}

function Rows({ label, steps, events }: { label: string; steps: Steps; events: RunEvent[] }) {
  return (
    <ol aria-label={label}>
      {steps.map((step) => {
        const name = stepName(step)
        return (
          <li key={step.key} className="border-t border-border py-14">
            <div className="flex flex-wrap items-center justify-between gap-10">
              <span>{name}</span>
              <StepBadge step={step} />
            </div>
            {step.error !== null && <p className="my-8 text-size-note whitespace-pre-line text-muted">{step.error}</p>}
            {step.findings.length > 0 && (
              <ul aria-label={`Findings of ${name}`} className="my-8 list-disc pl-20 text-size-note">
                {step.findings.map((finding, place) => (
                  <li key={place} className="whitespace-pre-line">
                    {finding}
                  </li>
                ))}
              </ul>
            )}
            <StepEvents step={step} events={events} />
          </li>
        )
      })}
    </ol>
  )
}
