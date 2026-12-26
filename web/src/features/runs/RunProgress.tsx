import { useId, useRef } from 'react'

import { SectionHeading } from '../../ui/Panel.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { RunActions } from './RunActions.tsx'
import { RunBody } from './RunBody.tsx'
import { runTitle } from './runTitle.ts'
import { useRunView } from './useRunView.ts'

/** One run shown within another page, under a heading of its own. */
export function RunProgress({ runId }: { runId: number }) {
  const { run, error, events, outcomeRef, onStopGone } = useRunView(runId)
  const titleId = useId()
  const heading = useRef<HTMLHeadingElement>(null)

  return (
    <section aria-labelledby={titleId} className="mb-6 grid min-w-0 gap-3 wrap-anywhere">
      <SectionHeading
        id={titleId}
        headingRef={heading}
        title={run ? runTitle(run) : `Run ${runId}`}
        actions={run && <RunActions run={run} onStopGone={onStopGone} />}
      />
      {run ? (
        <RunBody run={run} events={events} outcomeRef={outcomeRef} headings="h3" />
      ) : error ? (
        <Notice tone="concern">{error.message}</Notice>
      ) : (
        <Skeleton label="Loading the run" />
      )}
    </section>
  )
}
