import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client.ts'
import {
  useProjection,
  useProjectionTracking,
  useVerdict,
  type CaseName,
  type Projection,
} from '../../api/projections.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { CaseSummary } from '../../features/projection/CaseSummary.tsx'
import { CaseSwitch } from '../../features/projection/CaseSwitch.tsx'
import { ProposeAction } from '../../features/projection/ProposeAction.tsx'
import { ProjectionState } from '../../features/projection/ProjectionState.tsx'
import { ProjectionTable } from '../../features/projection/ProjectionTable.tsx'
import { Reasoning } from '../../features/projection/Reasoning.tsx'
import { TrackingStatus } from '../../features/projection/TrackingStatus.tsx'
import { VerdictAction } from '../../features/projection/VerdictAction.tsx'
import { VerdictSummary } from '../../features/projection/VerdictSummary.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { linkButtonStyle } from '../../ui/linkButtonStyle.ts'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'

export function ProjectionPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <CompanyProjection key={ticker} ticker={ticker} />
}

function CompanyProjection({ ticker }: { ticker: string }) {
  const { data, error, refetch } = useProjection(ticker)
  const missing = error instanceof ApiError && error.status === 404

  return (
    <div className="mx-auto max-w-reading">
      <PageHeading
        title={`${ticker} projection`}
        action={
          <Link to="/projections" className={linkButtonStyle}>
            All projections
          </Link>
        }
      />
      <ProposeAction ticker={ticker} offer={data ? 'again' : missing ? 'first' : undefined} />
      {data ? (
        <Stored ticker={ticker} projection={data} />
      ) : missing ? (
        <Notice>No projection yet.</Notice>
      ) : error ? (
        <Failure what="The projection" error={error} retry={refetch} />
      ) : (
        <Notice>
          <Spinner label="Loading the projection" />
        </Notice>
      )}
    </div>
  )
}

function Stored({ ticker, projection }: { ticker: string; projection: Projection }) {
  const tracking = useProjectionTracking(ticker)
  const [shown, setShown] = useState<CaseName>('base')

  return (
    <>
      <div className="mb-14">
        <ProjectionState state={projection.state} settledAt={projection.settled_at} />
        <Link to={`/companies/${ticker}/questions`} className={linkStyle}>
          Settle it by asking
        </Link>
      </div>
      <CaseSummary projection={projection} />
      <CompanyVerdict ticker={ticker} state={projection.state} />
      <Reasoning projection={projection} />
      <section className={boxStyle}>
        <h2 className="mt-0">Projection</h2>
        <CaseSwitch value={shown} onChange={setShown} />
        <ProjectionTable projection={projection} case={shown} />
      </section>
      {tracking.data ? (
        <TrackingStatus projection={projection} tracking={tracking.data} case={shown} />
      ) : (
        tracking.error && <Failure what="The tracking" error={tracking.error} retry={tracking.refetch} />
      )}
    </>
  )
}

function CompanyVerdict({ ticker, state }: { ticker: string; state: Projection['state'] }) {
  const { data, error, refetch } = useVerdict(ticker)

  return (
    <section className={boxStyle}>
      <h2 className="mt-0">Verdict</h2>
      {data ? (
        <VerdictSummary verdict={data} />
      ) : error ? (
        <Failure what="The verdict" error={error} retry={refetch} />
      ) : (
        <Notice>
          <Spinner label="Loading the verdict" />
        </Notice>
      )}
      <div className="mt-14 -mb-14">
        <VerdictAction ticker={ticker} state={state} />
      </div>
    </section>
  )
}

function Failure({ what, error, retry }: { what: string; error: Error; retry: () => void }) {
  return (
    <Notice role="alert" tone="concern">
      <p className="mb-8">
        {what} could not be read: {error.message}
      </p>
      <Button onClick={() => retry()}>Try again</Button>
    </Notice>
  )
}
