import { useEffect, useId, useRef, type RefObject } from 'react'

import { SectionHeading } from '../../ui/Panel.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { RunActions } from './RunActions.tsx'
import { RunBody } from './RunBody.tsx'
import { runTitle } from './runTitle.ts'
import { useRunView } from './useRunView.ts'

type Props = {
  runId: number
  /** Names the run whose heading is to take the focus; the run that takes it clears the request. */
  focusRequestRef?: RefObject<number | undefined>
}

/** One run shown within another page, under a heading of its own. */
export function RunProgress({ runId, focusRequestRef }: Props) {
  const { run, error, refetch, events, outcomeRef, onStopGone } = useRunView(runId)
  const titleId = useId()
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    if (focusRequestRef?.current !== runId) return
    focusRequestRef.current = undefined
    heading.current?.focus()
  })

  return (
    <section aria-labelledby={titleId} className="mb-6 grid min-w-0 gap-3 wrap-anywhere">
      <SectionHeading
        id={titleId}
        headingRef={heading}
        title={run ? runTitle(run) : `Run ${runId}`}
        actions={run && <RunActions run={run} onStopGone={onStopGone} />}
      />
      {error && <ReadFailure error={error} onRetry={refetch} retained={run !== undefined} />}
      {run ? (
        <RunBody run={run} events={events} outcomeRef={outcomeRef} headings="h3" />
      ) : (
        !error && <Skeleton label="Loading the run" />
      )}
    </section>
  )
}
