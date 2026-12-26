import { Activity, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { useCompany } from '../../api/companies.ts'
import { ApiError } from '../../api/client.ts'
import { useLayout } from '../../api/panels.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { QuarterUpdateChecklist } from '../../features/quarter-update/QuarterUpdateChecklist.tsx'
import { QuarterUpdateOffer } from '../../features/quarter-update/QuarterUpdateOffer.tsx'
import { judgmentLookup } from '../../features/research/judgmentLookup.ts'
import { useTitledResearch } from '../../features/research/useTitledResearch.ts'
import { ResearchAnnouncer } from '../../features/research/ResearchAnnouncer.tsx'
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
import { useRunViews } from './useRunViews.tsx'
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
  const research = useTitledResearch(ticker)
  const [periodType, choosePeriodType] = usePeriodType()
  useScrollToPanel(layout.data !== undefined)
  const { arrangeLink, search, hash } = useArrangeLink()
  const tabs = useMemo(() => (layout.data ? tabsOf(layout.data) : []), [layout.data])
  const judgments = useMemo(
    () => judgmentLookup(research.items ?? [], layout.data?.panels ?? []),
    [research.items, layout.data],
  )
  const { open, opened, choose, barStart } = useOpenTab(tabs)
  const shown = tabs.find((tab) => tab.key === open)
  const found = useFoundFigure(layout.data?.panels, periodType, choose)
  const { views, follow } = useRunViews(ticker)
  const [updating, setUpdating] = useState(false)
  const updateButton = useRef<HTMLButtonElement>(null)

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
            {company.data && (
              <div className="flex flex-wrap items-center gap-x-12 gap-y-8">
                <RefreshAction ticker={ticker} jobs={company.data.jobs} />
                {company.data.loaded_at && (
                  <QuarterUpdateOffer
                    ref={updateButton}
                    ticker={ticker}
                    open={updating}
                    onToggle={() => setUpdating(!updating)}
                  />
                )}
              </div>
            )}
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
      {updating && (
        <QuarterUpdateChecklist
          ticker={ticker}
          onStarted={(run) => {
            setUpdating(false)
            follow(run)
          }}
          onClose={() => {
            setUpdating(false)
            updateButton.current?.focus()
          }}
        />
      )}
      {views}
      <ResearchAnnouncer items={research.items} />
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
                      company={company.data}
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
