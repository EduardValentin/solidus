import { cx } from 'class-variance-authority'

import { clockTime } from './format.ts'

export type TimelineEntry = {
  key: string | number
  at: string
  action: string
  /** What the action was done to. */
  target?: string
  detail?: string
  failed?: boolean
}

/** What happened and when, on one rule, the targets in a column of their own after the actions. */
export function Timeline({ entries }: { entries: TimelineEntry[] }) {
  return (
    <ul className="ml-2 grid gap-2 border-l border-rule pl-3">
      {entries.map((entry) => (
        <li key={entry.key} className="flex items-baseline gap-3">
          <time dateTime={entry.at} className="w-16 shrink-0 text-caption text-quiet tabular-nums">
            {clockTime(entry.at, true)}
          </time>
          <div className="min-w-0 flex-1 wrap-anywhere">
            <p className="flex flex-wrap gap-x-4">
              <span
                className={cx(
                  'min-w-0 whitespace-pre-line',
                  entry.target && 'w-40',
                  entry.failed ? 'font-medium text-loss' : 'text-secondary',
                )}
              >
                {entry.action}
              </span>
              {entry.target && <span className="min-w-0 font-medium text-ink">{entry.target}</span>}
            </p>
            {entry.detail && <p className="whitespace-pre-line text-secondary">{entry.detail}</p>}
          </div>
        </li>
      ))}
    </ul>
  )
}
