import type { Run } from '../../api/runs.ts'
import { sentence } from '../../ui/format.ts'
import { Status, type StatusName } from '../../ui/Status.tsx'
import { stoppedBy } from './stoppedBy.ts'

type Step = Run['steps'][number]

const RUN_STATUSES: Record<Run['status'], StatusName> = {
  queued: 'waiting',
  running: 'working',
  completed: 'done',
  failed: 'failed',
  cancelled: 'cancelled',
  budget_reached: 'budget_reached',
}

export function RunBadge({ run }: { run: Pick<Run, 'status' | 'status_label'> }) {
  return <Status status={RUN_STATUSES[run.status]} label={sentence(run.status_label)} />
}

export function StepBadge({ step }: { step: Step }) {
  const status = stoppedBy(step) ?? step.status
  return <Status status={status} iconOnly={status === 'done'} />
}
