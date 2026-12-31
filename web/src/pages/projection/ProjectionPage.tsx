import { ArrowRight, ChartNoAxesCombined } from 'lucide-react'
import { useContext, useEffect, useRef, useState } from 'react'
import { useHref, useLocation, useParams } from 'react-router'

import { ApiError } from '../../api/client.ts'
import {
  useProjection,
  useProjectionTracking,
  useVerdict,
  type CaseName,
  type Projection,
} from '../../api/projections.ts'
import { CaseSummary } from '../../features/projection/CaseSummary.tsx'
import { askSubject } from '../../features/projection/askSubject.ts'
import { CaseSwitch } from '../../features/projection/CaseSwitch.tsx'
import { ProposeAction } from '../../features/projection/ProposeAction.tsx'
import { ProjectionState } from '../../features/projection/ProjectionState.tsx'
import { ProjectionTable } from '../../features/projection/ProjectionTable.tsx'
import { Reasoning } from '../../features/projection/Reasoning.tsx'
import { TrackingStatus } from '../../features/projection/TrackingStatus.tsx'
import { VerdictAction } from '../../features/projection/VerdictAction.tsx'
import { VerdictSummary } from '../../features/projection/VerdictSummary.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { PinnedControls } from '../../ui/PinnedControls.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton, State } from '../../ui/State.tsx'
import { Workspace } from '../../features/company/workspace.ts'
import { CompanyFrame } from '../../features/company/CompanyFrame.tsx'

export function ProjectionPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <CompanyProjection key={ticker} ticker={ticker} />
}

function CompanyProjection({ ticker }: { ticker: string }) {
  const { data, error, refetch } = useProjection(ticker)
  const workspace = useContext(Workspace)
  const missing = error instanceof ApiError && error.status === 404

  return (
    <CompanyFrame ticker={ticker} current="Projection">
      <ProposeAction ticker={ticker} offer={data ? 'again' : missing ? 'first' : undefined}>
        {(propose, progress) => (
          <div className="grid min-w-0 gap-4">
            {missing && (
              <State framed kind="empty" icon={ChartNoAxesCombined} action={propose}>
                No projection yet.
              </State>
            )}
            <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-2">
              {data && <>
                <ProjectionState state={data.state} settledAt={data.settled_at} />
                {data.state !== 'settled' && (
                  <ButtonLink
                    to={`/companies/${ticker}/questions?scope=projection`}
                    variant="accent"
                    onClick={(event) => {
                      if (!workspace || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
                      event.preventDefault()
                      workspace.ask('projection')
                    }}
                  >
                    Discuss
                  </ButtonLink>
                )}
                {propose}
              </>}
              <ButtonLink className="ml-auto max-medium:hidden" to="/projections" variant="plain" trailing={ArrowRight}>
                All projections
              </ButtonLink>
            </div>
            {progress}
            {data ? (
              <Stored ticker={ticker} projection={data} />
            ) : error && !missing ? (
              <ReadFailure what="The projection" error={error} onRetry={refetch} />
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
  const workspace = useContext(Workspace)
  const [shown, setShown] = useState<CaseName>('base')

  const summary = useRef<HTMLDivElement>(null)
  const [compact, setCompact] = useState(() => !window.IntersectionObserver)
  useEffect(() => {
    const headers = summary.current?.querySelector('thead')
    if (!headers || !window.IntersectionObserver) return
    const offset = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0
    const observer = new IntersectionObserver(([entry]) => {
      setCompact(entry.boundingClientRect.top < (entry.rootBounds?.top ?? 0))
    }, { threshold: 1, rootMargin: `-${offset}px 0px 0px` })
    observer.observe(headers)
    return () => observer.disconnect()
  }, [])

  const { pathname, search } = useLocation()
  const here = useHref({ pathname, search })
  const hasReasoning = projection.lens || projection.rationale || projection.nodes.some((node) => node.basis)
  const tracked = tracking.data?.cases.some((item) => item.case === shown)

  return (
    <>
      <div ref={summary}>
        <CaseSummary projection={projection} shown={shown} onChange={setShown} />
      </div>
      <PinnedControls controls={
        <div className="flex w-full flex-wrap items-center justify-between gap-x-2 gap-y-1 border-y border-rule py-1">
          <nav aria-label="Projection sections" className="flex w-full flex-wrap justify-between gap-x-3 text-control font-medium text-secondary medium:w-auto medium:justify-start medium:gap-x-5">
            <a className="hit inline-flex items-center hover:text-accent hover:underline" href={here + '#model'}>Figures</a>
            {tracked && <a className="hit inline-flex items-center hover:text-accent hover:underline" href={here + '#tracking'}>Tracking</a>}
            <a className="hit inline-flex items-center hover:text-accent hover:underline" href={here + '#verdict'}>Verdict</a>
            {hasReasoning && <a className="hit inline-flex items-center hover:text-accent hover:underline" href={here + '#reasoning'}>Reasoning</a>}
          </nav>
          {compact && (
            <div className="w-full medium:w-auto">
              <CaseSwitch value={shown} onChange={setShown} />
            </div>
          )}
        </div>
      }>
        <section id="model" tabIndex={-1} className="min-w-0 scroll-mt-32 medium:scroll-mt-16">
          <h2 className="sr-only">Figures</h2>
          <ProjectionTable
            projection={projection}
            case={shown}
            onAsk={workspace ? (node, fiscalYear, from) => workspace.ask('projection', {
              subject: askSubject(projection, shown, node, fiscalYear, tracking.data),
              from,
            }) : undefined}
          />
        </section>
        {tracking.data ? (
          <TrackingStatus projection={projection} tracking={tracking.data} case={shown} />
        ) : (
          tracking.error && <ReadFailure what="The tracking" error={tracking.error} onRetry={tracking.refetch} />
        )}
      </PinnedControls>
      <CompanyVerdict ticker={ticker} state={projection.state} />
      <Reasoning projection={projection} />
    </>
  )
}

function CompanyVerdict({ ticker, state }: { ticker: string; state: Projection['state'] }) {
  const { data, error, refetch } = useVerdict(ticker)

  return (
    <Panel id="verdict" tabIndex={-1} title="Verdict">
      <div className="grid min-w-0 gap-4">
        {data ? (
          <VerdictSummary verdict={data} />
        ) : error ? (
          <ReadFailure what="The verdict" error={error} onRetry={refetch} />
        ) : (
          <Skeleton label="Loading the verdict" />
        )}
        <VerdictAction ticker={ticker} state={state} />
      </div>
    </Panel>
  )
}
