import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import { projectionKey, trackingKey } from '../../api/projections.ts'
import { isActive, useActiveRuns, useRun, type Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { RunProgress } from '../runs/RunProgress.tsx'
import { StartRunDialog } from '../runs/StartRunDialog.tsx'
import { useRunEnded } from '../runs/useRunEnded.ts'

const KIND = 'propose_projection'
const LABELS = { first: 'Propose a projection', again: 'Propose again' }

type Props = {
  ticker: string
  /** Which button is offered; neither while it is unknown whether a projection is stored. */
  offer: keyof typeof LABELS | undefined
}

/**
 * Starts a proposing run and follows the company's working one. It stays mounted while the projection is read
 * again, so that a finished run stays in sight.
 */
export function ProposeAction({ ticker, offer }: Props) {
  const client = useQueryClient()
  const { data: active } = useActiveRuns(ticker)
  const [followed, setFollowed] = useState<number>()
  const { data: run } = useRun(followed)
  const [asking, setAsking] = useState(false)
  const startedRunRef = useRef<number>(undefined)
  const progress = useRef<HTMLDivElement>(null)

  const working = active?.find((each) => each.kind === KIND)
  if (working && working.id !== followed) setFollowed(working.id)
  const offered = active !== undefined && !working && !(run && isActive(run))

  useRunEnded(followed, ticker, () => {
    client.invalidateQueries({ queryKey: projectionKey(ticker) })
    client.invalidateQueries({ queryKey: trackingKey(ticker) })
  })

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

  return (
    <>
      {offer && offered && (
        <Button className="mb-14" onClick={() => setAsking(true)}>
          {LABELS[offer]}
        </Button>
      )}
      {asking && (
        <StartRunDialog
          title="Propose a projection"
          sentence={`An agent proposes a bull, a base and a bear case for ${ticker} from its research.`}
          kind={KIND}
          company={ticker}
          request={{}}
          onStarted={follow}
          onClose={() => setAsking(false)}
        />
      )}
      {followed !== undefined && (
        <div ref={progress}>
          <RunProgress runId={followed} />
        </div>
      )}
    </>
  )
}
