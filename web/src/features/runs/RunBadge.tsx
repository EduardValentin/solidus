import type { Run } from '../../api/runs.ts'
import { Badge, type Tone } from '../../ui/Badge.tsx'

type Cue = { tone: Tone; symbol: string }

const WAITING: Cue = { tone: 'info', symbol: '◷' }
const WORKING: Cue = { tone: 'info', symbol: '▶' }
const DONE: Cue = { tone: 'fine', symbol: '✓' }
const FAILED: Cue = { tone: 'concern', symbol: '×' }
const CANCELLED: Cue = { tone: 'watch', symbol: '■' }
const BUDGET_REACHED: Cue = { tone: 'watch', symbol: '⊣' }

const RUN_CUES: Record<Run['status'], Cue> = {
  queued: WAITING,
  running: WORKING,
  completed: DONE,
  failed: FAILED,
  cancelled: CANCELLED,
  budget_reached: BUDGET_REACHED,
}

type Step = Run['steps'][number]

const STEP_CUES: Record<Step['status'], Cue> = { waiting: WAITING, running: WORKING, done: DONE, failed: FAILED }

const capitalised = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)

export function RunBadge({ run }: { run: Run }) {
  return <Badge {...RUN_CUES[run.status]}>{capitalised(run.status_label)}</Badge>
}

/** A step stopped by the budget or a cancellation is stored as failed; its outcome says which it was. */
export function StepBadge({ step }: { step: Step }) {
  if (step.status === 'failed' && step.outcome === 'budget_reached') {
    return <Badge {...BUDGET_REACHED}>Budget reached</Badge>
  }
  if (step.status === 'failed' && step.outcome === 'cancelled') return <Badge {...CANCELLED}>Cancelled</Badge>
  return <Badge {...STEP_CUES[step.status]}>{capitalised(step.status)}</Badge>
}
