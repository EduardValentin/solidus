import { ArrowRight, ChartNoAxesCombined } from 'lucide-react'
import { useState } from 'react'
import { useParams } from 'react-router'

import { ApiError } from '../../api/client.ts'
import {
  useProjection,
  useProjectionTracking,
  useVerdict,
  type CaseName,
  type Projection,
} from '../../api/projections.ts'
import { CaseSummary } from '../../features/projection/CaseSummary.tsx'
import { CaseSwitch } from '../../features/projection/CaseSwitch.tsx'
import { ProposeAction } from '../../features/projection/ProposeAction.tsx'
import { ProjectionState } from '../../features/projection/ProjectionState.tsx'
import { ProjectionTable } from '../../features/projection/ProjectionTable.tsx'
import { Reasoning } from '../../features/projection/Reasoning.tsx'
import { TrackingStatus } from '../../features/projection/TrackingStatus.tsx'
import { VerdictAction } from '../../features/projection/VerdictAction.tsx'
import { VerdictSummary } from '../../features/projection/VerdictSummary.tsx'
import { Button, ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { PinnedControls } from '../../ui/PinnedControls.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { CompanyFrame } from '../company/CompanyFrame.tsx'

export function ProjectionPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <CompanyProjection key={ticker} ticker={ticker} />
}

function CompanyProjection({ ticker }: { ticker: string }) {
  const { data, error, refetch } = useProjection(ticker)
  const missing = error instanceof ApiError && error.status === 404

  return (
    <CompanyFrame
      ticker={ticker}
      current="Projection"
      controls={
        <ButtonLink to="/projections" variant="plain" trailing={ArrowRight}>
          All projections
        </ButtonLink>
      }
    >
      <ProposeAction ticker={ticker} offer={data ? 'again' : missing ? 'first' : undefined}>
        {(propose, progress) => (
          <div className="grid min-w-0 gap-4">
            {missing && (
              <State framed kind="empty" icon={ChartNoAxesCombined} action={propose}>
                No projection yet.
              </State>
            )}
            {data && (
              <div className="flex min-w-0 flex-wrap items-center gap-x-4 gap-y-2">
                <ProjectionState state={data.state} settledAt={data.settled_at} />
                {data.state !== 'settled' && (
                  <ButtonLink to={`/companies/${ticker}/questions`} variant="plain">
                    Settle it by asking
                  </ButtonLink>
                )}
                {propose}
              </div>
            )}
            {progress}
            {data ? (
              <Stored ticker={ticker} projection={data} />
            ) : error && !missing ? (
              <Failure what="The projection" error={error} retry={refetch} />
            ) : (
              !missing && <Skeleton label="Loading the projection" lines={6} />
            )}
          </div>
        )}
      </ProposeAction>
    </CompanyFrame>
  )
}

function Stored({ ticker, projection }: { ticker: string; projection: Projection }) {
  const tracking = useProjectionTracking(ticker)
  const [shown, setShown] = useState<CaseName>('base')

  return (
    <>
      <CaseSummary projection={projection} />
      <CompanyVerdict ticker={ticker} state={projection.state} />
      <Reasoning projection={projection} />
      <PinnedControls controls={<CaseSwitch value={shown} onChange={setShown} />}>
        <Panel title="Projection" inset="flush">
          <ProjectionTable projection={projection} case={shown} />
        </Panel>
        {tracking.data ? (
          <TrackingStatus projection={projection} tracking={tracking.data} case={shown} />
        ) : (
          tracking.error && <Failure what="The tracking" error={tracking.error} retry={tracking.refetch} />
        )}
      </PinnedControls>
    </>
  )
}

function CompanyVerdict({ ticker, state }: { ticker: string; state: Projection['state'] }) {
  const { data, error, refetch } = useVerdict(ticker)

  return (
    <Panel title="Verdict">
      <div className="grid min-w-0 gap-4">
        {data ? (
          <VerdictSummary verdict={data} />
        ) : error ? (
          <Failure what="The verdict" error={error} retry={refetch} />
        ) : (
          <Skeleton label="Loading the verdict" />
        )}
        <VerdictAction ticker={ticker} state={state} />
      </div>
    </Panel>
  )
}

function Failure({ what, error, retry }: { what: string; error: Error; retry: () => void }) {
  return (
    <Notice tone="concern" action={<Button onClick={() => retry()}>Try again</Button>}>
      {what} could not be read: {error.message}
    </Notice>
  )
}
