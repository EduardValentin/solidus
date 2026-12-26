import { useLocation } from 'react-router'

import { usePanelData, type Level, type Panel, type PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { PanelFrame } from '../../panels/frame/PanelFrame.tsx'
import { panelJudgments } from './panelJudgments.tsx'

type Props = {
  ticker: string
  panel: Panel
  periodType: PeriodType
  /** Whether other panels of the tab show quarters now, so that one that stays annual says so. */
  amongQuarters: boolean
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
  level: Level
  saveError?: string
  onLevel: (next: Level) => void
}

export function PanelSlot(props: Props) {
  const { ticker, panel, periodType, amongQuarters, judgments, onRunStarted, level, onLevel, saveError } = props
  const { data, error, refetch } = usePanelData(ticker, panel, periodType)
  const { search } = useLocation()

  return (
    <PanelFrame
      ticker={ticker}
      panel={panel}
      level={level}
      data={data}
      error={error}
      onRetry={() => refetch()}
      onLevel={onLevel}
      saveError={saveError}
      arrange={{ pathname: '/companies/' + ticker + '/arrange', search, hash: 'panel-' + panel.id }}
      {...panelJudgments({ ticker, panel, data, judgments, onRunStarted })}
      mark={amongQuarters && panel.basis === 'annual' ? 'Annual' : null}
    />
  )
}
