import { useEffect, useRef, type RefObject } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { ApiError } from '../../api/client.ts'
import { useLayout } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { RunProgress } from '../../features/runs/RunProgress.tsx'
import { Button } from '../../ui/Button.tsx'
import { linkButtonStyle } from '../../ui/linkButtonStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { outlineStyle } from '../../ui/outlineStyle.ts'
import { Spinner } from '../../ui/Spinner.tsx'
import { PanelGrid } from './PanelGrid.tsx'
import { PeersEditor } from './PeersEditor.tsx'
import { PeriodSwitch } from './PeriodSwitch.tsx'
import { RefreshAction } from './RefreshAction.tsx'
import { StatusBanner } from './StatusBanner.tsx'
import { useShownRuns } from './useShownRuns.ts'
import { usePeriodType } from './usePeriodType.ts'

export function CompanyPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Company key={ticker} ticker={ticker} />
}

function Company({ ticker }: { ticker: string }) {
  const company = useCompany(ticker)
  const layout = useLayout(ticker)
  const [periodType, choosePeriodType] = usePeriodType()
  useScrollToPanel(layout.data !== undefined)
  const { arrangeLink, search } = useArrangeLink()
  const { runIds, nameRun } = useShownRuns(ticker)
  const startedRunRef = useRef<number>(undefined)

  const follow = (run: Run) => {
    startedRunRef.current = run.id
    nameRun(run.id)
  }

  if (!company.data && company.error instanceof ApiError && company.error.status === 404) {
    return (
      <>
        <PageHeading title={ticker} />
        <Notice role="alert" tone="concern">
          {company.error.message}
        </Notice>
        <Link to="/" className="inline-flex min-h-target items-center text-accent underline">
          Companies
        </Link>
      </>
    )
  }

  return (
    <>
      <PageHeading title={company.data?.name ?? ticker} subtitle={company.data && ticker} />
      {company.data ? (
        <StatusBanner company={company.data} onStarted={follow} />
      ) : (
        company.error && <Failure what="The status" error={company.error} retry={company.refetch} />
      )}
      <div className="mb-16 flex flex-wrap items-start justify-between gap-16">
        <PeriodSwitch periodType={periodType} onChange={choosePeriodType} />
        <div className="flex flex-wrap items-start gap-9">
          <Link to={`/companies/${ticker}/projection`} className={linkButtonStyle}>
            Projection
          </Link>
          <Link
            ref={arrangeLink}
            to={{ pathname: `/companies/${ticker}/arrange`, search }}
            className={`inline-flex items-center font-label hover:bg-hover hover:text-focus ${outlineStyle}`}
          >
            Arrange
          </Link>
          {company.data && <RefreshAction ticker={ticker} jobs={company.data.jobs} />}
        </div>
      </div>
      {runIds.map((runId) => (
        <ShownRun key={runId} runId={runId} startedRunRef={startedRunRef} />
      ))}
      {layout.data ? (
        <PanelGrid
          ticker={ticker}
          panels={layout.data.panels}
          columns={layout.data.grid.columns}
          periodType={periodType}
        />
      ) : layout.error ? (
        <Failure what="The panels" error={layout.error} retry={layout.refetch} />
      ) : (
        <Notice>
          <Spinner label="Loading panels" />
        </Notice>
      )}
      {company.data && <PeersEditor ticker={ticker} />}
    </>
  )
}

/** Takes the focus to the heading of the run just started, whose button is gone. */
function ShownRun({ runId, startedRunRef }: { runId: number; startedRunRef: RefObject<number | undefined> }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (startedRunRef.current !== runId) return
    startedRunRef.current = undefined
    box.current?.querySelector('h2')?.focus()
  })

  return (
    <div ref={box}>
      <RunProgress runId={runId} />
    </div>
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

/** The "Arrange" link. It takes the focus back when arranging ends on this page. */
function useArrangeLink() {
  const { search, state } = useLocation()
  const arrangeLink = useRef<HTMLAnchorElement>(null)
  const returned = state?.focus === 'arrange'

  // Runs after the heading has taken the focus, so it keeps it.
  useEffect(() => {
    if (returned) arrangeLink.current?.focus()
  }, [returned])

  return { arrangeLink, search }
}

const OWNER_INPUTS = ['wheel', 'touchstart', 'pointerdown', 'keydown']

/**
 * Brings the panel the address names, as `#panel-7`, into view, and keeps it there while the data of the
 * panels above it arrives and moves it, until the owner acts.
 */
function useScrollToPanel(ready: boolean) {
  const { hash } = useLocation()

  useEffect(() => {
    if (!ready || !hash.startsWith('#panel-')) return
    const show = () => document.getElementById(hash.slice(1))?.scrollIntoView()
    const growth = new ResizeObserver(show)
    const acted = new AbortController()
    const stop = () => {
      growth.disconnect()
      acted.abort()
    }
    show()
    growth.observe(document.body)
    OWNER_INPUTS.forEach((input) => window.addEventListener(input, stop, { signal: acted.signal, passive: true }))
    return stop
  }, [ready, hash])
}
