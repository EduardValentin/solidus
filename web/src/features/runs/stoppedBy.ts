import type { Run } from '../../api/runs.ts'

/** A step stopped by the budget or a cancellation is stored as failed; its outcome says which it was. */
export function stoppedBy({ status, outcome }: Run['steps'][number]) {
  return status === 'failed' && (outcome === 'budget_reached' || outcome === 'cancelled') ? outcome : undefined
}
