import { useContext } from 'react'

import { useArrangeLayout, usePanelData, type Panel, type PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { PanelFrame } from '../../panels/frame/PanelFrame.tsx'
import { useLevel } from '../../panels/frame/useLevel.ts'
import { AllDataVisit } from './allDataVisit.ts'
import { gridPlace } from './gridPlace.ts'
import { panelJudgments } from './panelJudgments.tsx'

type Props = {
  ticker: string
  panel: Panel
  columns: number
  hero: boolean
  periodType: PeriodType
  /** Whether other panels of the tab show quarters now, so that one that stays annual says so. */
  amongQuarters: boolean
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

/** One panel of the page: reads its data, holds its level and saves a change of it for this company. */
export function PanelSlot(props: Props) {
  const { ticker, panel, columns, hero, periodType, amongQuarters, judgments, onRunStarted } = props
  const { data, error, refetch } = usePanelData(ticker, panel, periodType)
  const arrange = useArrangeLayout(ticker)
  const { level, choose, error: saveError } = useLevel(panel.level, (next) =>
    arrange.mutateAsync({ panels: [{ panel_id: panel.id, level: next }] }),
  )
  const visit = useContext(AllDataVisit)
  const shown = visit.panels.has(panel.id) ? 'all_data' : level
  const compact = panel.tab === 'overview' && panel.type === 'figure' && shown === 'glance'

  return (
    <div {...gridPlace(panel.sizes[shown], columns, compact)}>
      <PanelFrame
        ticker={ticker}
        panel={panel}
        level={shown}
        data={data}
        error={error}
        onRetry={() => refetch()}
        onLevel={(next) => {
          visit.end(panel.id)
          choose(next)
        }}
        saveError={saveError}
        hero={hero}
        compact={compact}
        {...panelJudgments({ ticker, panel, data, judgments, onRunStarted, compact })}
        mark={amongQuarters && panel.basis === 'annual' ? 'Annual' : null}
      />
    </div>
  )
}
