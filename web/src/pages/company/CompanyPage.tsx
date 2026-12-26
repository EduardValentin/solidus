import { Activity, useEffect, useEffectEvent, useMemo, useRef, useState } from 'react'
import { useNavigate, useLocation, useParams } from 'react-router'

import { useLayout, type PanelLine } from '../../api/panels.ts'
import { QuarterUpdateChecklist } from '../../features/quarter-update/QuarterUpdateChecklist.tsx'
import { QuarterUpdateOffer } from '../../features/quarter-update/QuarterUpdateOffer.tsx'
import { judgmentLookup } from '../../features/research/judgmentLookup.ts'
import { useTitledResearch } from '../../features/research/useTitledResearch.ts'
import { ResearchAnnouncer } from '../../features/research/ResearchAnnouncer.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { AllDataVisit } from './allDataVisit.ts'
import { CompanyFrame } from './CompanyFrame.tsx'
import { keepInView } from './keepInView.ts'
import { tabsOf } from './pageTabs.ts'
import { PeriodSwitch } from './PeriodSwitch.tsx'
import { TabContent } from './TabContent.tsx'
import { basisWords, followsSwitch, periodWords } from './tabPeriods.ts'
import { useFoundFigure } from './useFoundFigure.ts'
import { useOpenTab } from './useOpenTab.ts'
import { useRunViews } from './useRunViews.tsx'
import { usePeriodType } from './usePeriodType.ts'

export function CompanyPage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Company key={ticker} ticker={ticker} />
}

function Company({ ticker }: { ticker: string }) {
  const layout = useLayout(ticker)
  const research = useTitledResearch(ticker)
  const [periodType, choosePeriodType] = usePeriodType()
  useScrollToPanel(layout.data !== undefined)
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

  const toggle = () => setUpdating(!updating)
  const location = useLocation()
  const navigate = useNavigate()
  const fromSearch = useEffectEvent((line: PanelLine) => {
    navigate({ search: location.search, hash: location.hash }, { replace: true, state: null })
    found.choose(line)
  })
  useEffect(() => {
    if (location.state?.figure && layout.data) fromSearch(location.state.figure)
  }, [location.state, layout.data])
  const date = shown && layout.data && periodWords(shown.key, shown.panels, periodType, layout.data.latest_periods)
  const controls =
    shown &&
    (followsSwitch(shown.panels) ? (
      <div className="flex items-center gap-2">
        {date && (
          <span className="text-caption text-secondary">
            <span className="max-wide:sr-only">{date}</span>
            <span aria-hidden className="wide:hidden">
              {date.split(' · ')[0]}
            </span>
          </span>
        )}
        <PeriodSwitch periodType={periodType} onChange={choosePeriodType} />
      </div>
    ) : (
      <span className="text-caption text-secondary">{basisWords(shown.panels)}</span>
    ))

  return (
    <CompanyFrame
      ticker={ticker}
      current={shown?.label ?? 'Overview'}
      controls={controls}
      onFind={found.choose}
      onStarted={follow}
      update={toggle}
    >
      {(company) => (
        <div className="grid min-w-0 gap-4">
          {company?.loaded_at && (
            <QuarterUpdateOffer ref={updateButton} ticker={ticker} open={updating} onToggle={toggle} />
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
              <div ref={barStart} className="absolute" />
              <AllDataVisit value={found.allData}>
                {tabs.map((tab) => (
                  <div key={tab.key} hidden={tab.key !== open}>
                    {opened.includes(tab.key) && (
                      <Activity mode={tab.key === open ? 'visible' : 'hidden'}>
                        <TabContent
                          ticker={ticker}
                          company={company}
                          tab={tab}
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
            <Skeleton label="Loading panels" />
          )}
        </div>
      )}
    </CompanyFrame>
  )
}

function Failure({ what, error, retry }: { what: string; error: Error; retry: () => void }) {
  return (
    <Notice role="alert" tone="concern">
      <p className="mb-2">
        {what} could not be read: {error.message}
      </p>
      <Button onClick={() => retry()}>Try again</Button>
    </Notice>
  )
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
