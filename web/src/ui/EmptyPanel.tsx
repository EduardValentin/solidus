import type { ReactNode } from 'react'

import { State } from './State.tsx'

/**
 * Holds a page's actions: framed and centred under a title while there is nothing to show, else a plain row. The
 * children keep their place in the tree, so what they follow is not lost when the first content arrives.
 */
export function EmptyPanel({ empty, title, children }: { empty: boolean; title: string; children: ReactNode }) {
  return (
    <div
      className={
        empty
          ? 'flex min-w-0 flex-col items-center rounded-panel border border-rule bg-surface px-4 pb-8 [&>*]:max-w-full'
          : 'flex min-w-0 flex-wrap items-center gap-x-4 gap-y-2'
      }
    >
      {empty && (
        <div className="-mb-8">
          <State kind="empty">{title}</State>
        </div>
      )}
      {children}
    </div>
  )
}
