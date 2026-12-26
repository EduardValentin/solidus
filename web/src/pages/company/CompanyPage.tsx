import { Activity, useEffect, useMemo, useRef, type RefObject } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { ApiError } from '../../api/client.ts'
import { useLayout } from '../../api/panels.ts'
import { useResearch } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { judgmentLookup } from '../../features/research/judgmentLookup.ts'
import { RunProgress } from '../../features/runs/RunProgress.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { AllDataVisit } from './allDataVisit.ts'
import { FindFigure } from './FindFigure.tsx'
import { Gaps } from './Gaps.tsx'
import { keepInView } from './keepInView.ts'
import { tabsOf } from './pageTabs.ts'
import { PeriodSwitch } from './PeriodSwitch.tsx'
import { RefreshAction } from './RefreshAction.tsx'
import { StatusBanner } from './StatusBanner.tsx'
import { TabBar } from './TabBar.tsx'
import { TabContent } from './TabContent.tsx'
import { panelId, tabId } from './tabIds.ts'
import { basisWords, followsSwitch } from './tabPeriods.ts'
import { useFoundFigure } from './useFoundFigure.ts'
import { useOpenTab } from './useOpenTab.ts'
import { useShownRuns } from './useShownRuns.ts'
import { usePeriodType } from './usePeriodType.ts'

const HEADER_LINK =
  'inline-flex items-center justify-center rounded-control px-6 text-size-control font-label text-accent hover:bg-hover hover:text-focus max-tablet:text-size-note'

export function CompanyPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Company key={ticker} ticker={ticker} />
}

function Company({ ticker }: { ticker: string }) {
  const company = useCompany(ticker)
  const layout = useLayout(ticker)
  const research = useResearch(ticker)
  const [periodType, choosePeriodType] = usePeriodType()
  useScrollToPanel(layout.data !== undefined)
  const { arrangeLink, search, hash } = useArrangeLink()
  const tabs = useMemo(() => (layout.data ? tabsOf(layout.data) : []), [layout.data])
  const judgments = useMemo(
    () => judgmentLookup(research.data?.items ?? [], layout.data?.panels ?? []),
    [research.data, layout.data],
  )
  const { open, opened, choose, barStart } = useOpenTab(tabs)
  const shown = tabs.find((tab) => tab.key === open)
  const found = useFoundFigure(layout.data?.panels, periodType, choose)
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
      <PageHeading
        title={company.data?.name ?? ticker}
        beside={
          <>
            {company.data && <span className="text-size-note text-muted">{ticker}</span>}
            {company.data && <Gaps company={company.data} onStarted={follow} />}
            {company.data && <RefreshAction ticker={ticker} jobs={company.data.jobs} />}
          </>
        }
        action={
          <div className="flex flex-wrap items-center gap-x-9">
            <Link to={`/companies/${ticker}/projection`} className={HEADER_LINK}>
              Projection
            </Link>
            <Link ref={arrangeLink} to={{ pathname: `/companies/${ticker}/arrange`, search, hash }} className={HEADER_LINK}>
              Arrange
            </Link>
            {shown && followsSwitch(shown.panels) ? (
              <PeriodSwitch periodType={periodType} onChange={choosePeriodType} />
            ) : (
              shown && <span className="text-size-note text-muted">{basisWords(shown.panels)}</span>
            )}
          </div>
        }
      />
      {company.data ? (
        <StatusBanner company={company.data} />
      ) : (
        company.error && <Failure what="The status" error={company.error} retry={company.refetch} />
      )}
      {runIds.map((runId) => (
        <ShownRun key={runId} runId={runId} startedRunRef={startedRunRef} />
      ))}
      {layout.data ? (
        <>
          <div ref={barStart} />
          <TabBar tabs={tabs} open={open} onChoose={choose}>
            <FindFigure ticker={ticker} tabs={tabs} onChoose={found.choose} />
          </TabBar>
          <AllDataVisit value={found.allData}>
            {tabs.map((tab) => (
              <div
                key={tab.key}
                role="tabpanel"
                id={panelId(tab.key)}
                aria-labelledby={tabId(tab.key)}
                hidden={tab.key !== open}
              >
                {opened.includes(tab.key) && (
                  <Activity mode={tab.key === open ? 'visible' : 'hidden'}>
                    <TabContent
                      ticker={ticker}
                      tab={tab}
                      layout={layout.data}
                      periodType={periodType}
                      judgments={judgments}
                      onRunStarted={follow}
                    />
                  </Activity>
                )}
              </div>
            ))}
          </AllDataVisit>
        </>
      ) : layout.error ? (
        <Failure what="The panels" error={layout.error} retry={layout.refetch} />
      ) : (
        <Notice>
          <Spinner label="Loading panels" />
        </Notice>
      )}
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
  const { search, hash, state } = useLocation()
  const arrangeLink = useRef<HTMLAnchorElement>(null)
  const returned = state?.focus === 'arrange'

  // Runs after the heading has taken the focus, so it keeps it.
  useEffect(() => {
    if (returned) arrangeLink.current?.focus()
  }, [returned])

  return { arrangeLink, search, hash }
}

/** Brings the panel the address names, as `#panel-7`, into view. */
function useScrollToPanel(ready: boolean) {
  const { hash } = useLocation()

  useEffect(() => {
    if (!ready || !hash.startsWith('#panel-')) return
    return keepInView(
      () => document.getElementById(hash.slice(1)),
      (panel) => panel.scrollIntoView(),
    )
  }, [ready, hash])
}
