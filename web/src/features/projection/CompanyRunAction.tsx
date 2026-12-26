import { Plus } from 'lucide-react'
import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import { isActive, useActiveRuns, useRun, type Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { RunProgress } from '../runs/RunProgress.tsx'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
import { useRunEnded } from '../runs/useRunEnded.ts'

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
  const [asking, setAsking] = useState(false)
  const startedRunRef = useRef<number>(undefined)
  const progress = useRef<HTMLDivElement>(null)
  const reasonId = useId()

  const working = active?.find((each) => each.kind === kind)
  if (working && working.id !== followed) setFollowed(working.id)
  const offered = active !== undefined && !working && !(run && isActive(run))

  useRunEnded(followed, ticker, onEnded)

  // The button of the run just started is gone, so the focus goes to the run's heading.
  useEffect(() => {
    if (startedRunRef.current === undefined || startedRunRef.current !== followed) return
    startedRunRef.current = undefined
    progress.current?.querySelector('h2')?.focus()
  })

  const follow = (started: Run) => {
    setAsking(false)
    startedRunRef.current = started.id
    setFollowed(started.id)
  }

  const button = label && offered && (
    <div className="flex min-w-0 flex-wrap items-center gap-3">
      {/* Disabled for assistive technology only, so the keyboard reaches it and its reason is read. */}
      <Button
        variant={primary ? 'primary' : 'secondary'}
        icon={primary ? Plus : undefined}
        aria-disabled={blocked !== undefined}
        aria-describedby={blocked === undefined ? undefined : reasonId}
        onClick={() => blocked === undefined && setAsking(true)}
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
      {asking && (
        <StartRunDialog
          title={title}
          sentence={sentence}
          kind={kind}
          company={ticker}
          request={{}}
          onStarted={follow}
          onClose={() => setAsking(false)}
        />
      )}
      {followed !== undefined && (
        <div ref={progress} className="w-full min-w-0">
          <RunProgress runId={followed} />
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
