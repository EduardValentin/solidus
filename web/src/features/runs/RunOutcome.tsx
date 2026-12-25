import { isActive, type Run } from '../../api/runs.ts'
import { dollars } from '../../ui/format.ts'

function ending(run: Run) {
  if (run.status === 'failed') return `The run failed: ${run.error}`
  if (run.status === 'cancelled') return 'Cancelled: the run was stopped.'
  if (run.status === 'budget_reached') {
    return `Budget reached: the run stopped at its budget of ${dollars(run.budget_usd)}.`
  }
  return undefined
}

/** How an ended run ended: why it stopped, and what it says it did. */
export function RunOutcome({ run }: { run: Run }) {
  if (isActive(run)) return null
  const reason = ending(run)

  return (
    <div className="my-14">
      {reason && <p className={`my-8 ${run.status === 'failed' ? 'text-concern' : 'text-watch'}`}>{reason}</p>}
      {run.result !== null && <p className="my-8 whitespace-pre-line">{run.result}</p>}
    </div>
  )
}
