import type { Run, RunEvent } from '../../api/runs.ts'
import { StepBadge } from './RunBadge.tsx'
import { StepEvents } from './StepEvents.tsx'

/** A run's steps in the service's order, each with its state, its reason or findings and its events. */
export function StepList({ steps, events }: { steps: Run['steps']; events: RunEvent[] }) {
  return (
    <ol>
      {steps.map((step) => (
        <li key={step.key} className="border-t border-border py-14">
          <div className="flex flex-wrap items-center justify-between gap-10">
            <span>{step.label}</span>
            <StepBadge step={step} />
          </div>
          {step.error !== null && <p className="my-8 text-size-note whitespace-pre-line text-muted">{step.error}</p>}
          {step.findings.length > 0 && (
            <ul aria-label={`Findings of ${step.label}`} className="my-8 list-disc pl-20 text-size-note">
              {step.findings.map((finding, place) => (
                <li key={place} className="whitespace-pre-line">
                  {finding}
                </li>
              ))}
            </ul>
          )}
          <StepEvents step={step} events={events} />
        </li>
      ))}
    </ol>
  )
}
