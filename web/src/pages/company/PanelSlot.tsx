import type { ReactNode } from 'react'
import { useLocation } from 'react-router'

import { usePanelData, type Level, type Panel } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { PanelRow } from '../../features/company/CompanyLayout.tsx'
import { ValuationRatios, ValuationSummary, Waterfall } from './OverviewCharts.tsx'
import { PanelFrame } from '../../panels/frame/PanelFrame.tsx'
import { hasBridge } from './gridPlace.ts'
import { PeriodSwitch } from './PeriodSwitch.tsx'
import { usePeriodType } from './usePeriodType.ts'
import { usePanelJudgments } from './panelJudgments.tsx'

type Props = {
  ticker: string
  panel: Panel
  heading?: ReactNode
  subjectTitle?: boolean
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
  level: Level
}

export function PanelSlot(props: Props) {
  const { ticker, panel, heading, judgments, onRunStarted, level } = props
  const [periodType, changePeriod] = usePeriodType(panel.id)
  const { data, error, refetch } = usePanelData(ticker, panel, periodType)
  const { search } = useLocation()

  const { dialog, ...details } = usePanelJudgments({ ticker, panel, data, judgments, onRunStarted })
  const frame = (
    <PanelFrame
      ticker={ticker}
      panel={panel}
      level={level}
      data={data}
      error={error}
      onRetry={() => refetch()}
      arrange={{ pathname: '/companies/' + ticker + '/arrange', search, hash: 'panel-' + panel.id }}
      {...details}
      mark={panel.basis === 'annual' && panel.tab !== 'statements' ? 'Annual' : null}
      heading={heading}
      subjectTitle={props.subjectTitle}
      controls={panel.basis === 'switches' && (
        <PeriodSwitch title={panel.title} periodType={periodType} onChange={changePeriod} />
      )}
    />
  )
  const overview = level === 'trend' && panel.tab === 'overview' ? data : undefined
  const estimate = overview?.valuations?.at(-1)
  const conversion = overview?.conversion
  const capital = estimate?.capital
  const bridge = conversion?.length ? (
    <Waterfall title="Revenue to net income" caption={overview!.periods.at(-1)!.label} steps={conversion} />
  ) : estimate && capital?.length ? (
    <Waterfall title="Capital structure" caption={`FY${estimate.year} · Estimated using the ${estimate.close_date} close`} steps={capital} />
  ) : null
  return (
    <>
      {level === 'trend' && panel.tab === 'overview' && hasBridge(panel) ? (
        <PanelRow kind={bridge ? 'pair' : 'single'}>
          {frame}
          {bridge}
        </PanelRow>
      ) : frame}
      {estimate && overview && (
        <PanelRow kind="pair">
          <ValuationSummary estimate={estimate} />
          {overview.valuations?.some((row) => row.pe !== null || row.ps !== null) && <ValuationRatios source={overview} />}
        </PanelRow>
      )}
      {dialog}
    </>
  )
}
