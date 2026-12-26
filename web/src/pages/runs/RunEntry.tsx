import { useState, type MouseEvent } from 'react'

import type { Run } from '../../api/runs.ts'
import { RunBadge } from '../../features/runs/RunBadge.tsx'
import { RunDetails } from '../../features/runs/RunProgress.tsx'
import { runTitle } from '../../features/runs/runTitle.ts'
import { boxStyle } from '../../ui/boxStyle.ts'
import { runTime } from '../../ui/format.ts'

/** One run of the list. Open when it works or is named, and then as the owner leaves it. */
export function RunEntry({ run, named }: { run: Run; named: boolean }) {
  const wanted = named || run.status === 'running'
  const [state, setState] = useState({ wanted, open: wanted })
  // A run that starts working opens; one that ends stays as it is.
  if (state.wanted !== wanted) setState({ wanted, open: state.open || wanted })

  const toggle = (click: MouseEvent) => {
    click.preventDefault()
    setState({ wanted, open: !state.open })
  }

  return (
    <details open={state.open} className={`${boxStyle} py-0 wrap-anywhere`}>
      <summary className="py-12 font-heading" onClick={toggle}>
        <span className="mr-8">
          <RunBadge run={run} />
        </span>
        {runTitle(run)}{' '}
        <time dateTime={run.created_at} className="text-size-note font-body text-muted">
          {runTime(run.created_at)}
        </time>
      </summary>
      {state.open && (
        <div className="mt-8 pb-12">
          <RunDetails runId={run.id} />
        </div>
      )}
    </details>
  )
}
