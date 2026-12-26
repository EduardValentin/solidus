import type { Run } from '../../api/runs.ts'
import { runTime } from '../../ui/format.ts'

/** When the run was asked for or began, and when it ended. */
export function RunDates({ run }: { run: Run }) {
  const dates = [
    run.started_at ? (['Started', run.started_at] as const) : (['Asked for', run.created_at] as const),
    ...(run.finished_at ? [['Ended', run.finished_at] as const] : []),
  ]

  return (
    <p className="my-8 flex flex-wrap gap-x-14 gap-y-4 text-size-note text-muted">
      {dates.map(([what, when]) => (
        <span key={what}>
          {what} <time dateTime={when}>{runTime(when)}</time>
        </span>
      ))}
    </p>
  )
}
