import { ArrowLeft } from 'lucide-react'

import { RunActions } from '../../features/runs/RunActions.tsx'
import { RunBody } from '../../features/runs/RunBody.tsx'
import { runTitle } from '../../features/runs/runTitle.ts'
import { useRunView } from '../../features/runs/useRunView.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Page } from '../../ui/Page.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'

/** One run on the whole content area. */
export function RunPage({ runId }: { runId: number }) {
  const { run, error, refetch, events, outcomeRef, onStopGone } = useRunView(runId)

  return (
    <Page
      title={run ? runTitle(run) : `Run ${runId}`}
      back={
        <>
          <ButtonLink to="/runs" variant="plain" icon={ArrowLeft}>
            Runs
          </ButtonLink>
          <ButtonLink to="/usage" variant="plain">
            Usage
          </ButtonLink>
        </>
      }
      actions={run && <RunActions run={run} onStopGone={onStopGone} />}
    >
      {error && <ReadFailure error={error} onRetry={refetch} retained={run !== undefined} />}
      {run ? (
        <RunBody run={run} events={events} outcomeRef={outcomeRef} />
      ) : (
        !error && <Skeleton label="Loading the run" />
      )}
    </Page>
  )
}
