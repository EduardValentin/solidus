import type { Run } from '../../api/runs.ts'
import { Status, type StatusName } from '../../ui/Status.tsx'

type Step = Run['steps'][number]

const RUN_STATUSES: Record<Run['status'], StatusName> = {
  queued: 'waiting',
  running: 'working',
  completed: 'done',
  failed: 'failed',
  cancelled: 'cancelled',
  budget_reached: 'budget_reached',
}

const capitalised = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)

export function RunBadge({ run }: { run: Pick<Run, 'status' | 'status_label'> }) {
  return <Status status={RUN_STATUSES[run.status]} label={capitalised(run.status_label)} />
}

/** A step stopped by the budget or a cancellation is stored as failed; its outcome says which it was. */
export function StepBadge({ step }: { step: Step }) {
  const stopped = step.status === 'failed' && (step.outcome === 'budget_reached' || step.outcome === 'cancelled')
  const status = stopped ? (step.outcome as 'budget_reached' | 'cancelled') : step.status
  return <Status status={status} iconOnly={status === 'done'} />
}
