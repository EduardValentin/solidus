import { Plus } from 'lucide-react'
import { useId, useRef, useState, type ReactNode } from 'react'

import { isActive, useActiveRuns, useRun } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { RunProgress } from './RunProgress.tsx'
import { useRunAsk } from './useRunAsk.tsx'
import { useRunEnded } from './useRunEnded.ts'

type Props = {
  ticker: string
  kind: string
  /** The button's words; without them no run is offered. */
  label: string | undefined
  /** Why the run cannot start yet, shown beside the disabled button. */
  blocked?: string
  title: string
  sentence: string
  onEnded: () => void
  /** The one thing to do on the page, when nothing is there yet. */
  primary?: boolean
  /** Places the button and what follows it; by default one under the other. */
  children?: (button: ReactNode, progress: ReactNode) => ReactNode
}

/**
 * Starts a run of one kind and follows the company's working one. A run that was followed stays in sight after
 * its end, for as long as this stays mounted.
 */
export function CompanyRunAction({ ticker, kind, label, blocked, title, sentence, onEnded, primary, children }: Props) {
  const { data: active } = useActiveRuns(ticker)
  const [followed, setFollowed] = useState<number>()
  const { data: run } = useRun(followed)
  const startedRunRef = useRef<number>(undefined)
  const reasonId = useId()

  const working = active?.find((each) => each.kind === kind)
  if (working && working.id !== followed) setFollowed(working.id)
  const offered = active !== undefined && !working && !(run && isActive(run))

  useRunEnded(followed, ticker, onEnded)

  // The button of the run just started is gone, so the focus goes to the run's heading.
  const { ask, dialog } = useRunAsk((started) => {
    startedRunRef.current = started.id
    setFollowed(started.id)
  })

  const button = label && offered && (
    <div className="flex min-w-0 flex-wrap items-center gap-3">
      {/* Disabled for assistive technology only, so the keyboard reaches it and its reason is read. */}
      <Button
        variant={primary ? 'primary' : 'secondary'}
        icon={primary ? Plus : undefined}
        aria-disabled={blocked !== undefined}
        aria-describedby={blocked === undefined ? undefined : reasonId}
        onClick={() => blocked === undefined && ask({ title, sentence, kind, company: ticker, request: {} })}
      >
        {label}
      </Button>
      {blocked !== undefined && (
        <p id={reasonId} className="text-caption text-secondary">
          {blocked}
        </p>
      )}
    </div>
  )
  const progressed = (
    <>
      {dialog}
      {followed !== undefined && (
        <div className="w-full min-w-0">
          <RunProgress runId={followed} focusRequestRef={startedRunRef} />
        </div>
      )}
    </>
  )

  return children ? (
    children(button, progressed)
  ) : (
    <>
      {button}
      {progressed}
    </>
  )
}
