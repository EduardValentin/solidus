import { useArrangeLayout, usePanelData, type Panel, type PeriodType } from '../../api/panels.ts'
import { PanelFrame } from '../../panels/frame/PanelFrame.tsx'
import { useLevel } from '../../panels/frame/useLevel.ts'
import { gridPlace } from './gridPlace.ts'

type Props = {
  ticker: string
  panel: Panel
  columns: number
  hero: boolean
  periodType: PeriodType
  /** Whether other panels of the tab show quarters now, so that one that stays annual says so. */
  amongQuarters: boolean
}

/** One panel of the page: reads its data, holds its level and saves a change of it for this company. */
export function PanelSlot({ ticker, panel, columns, hero, periodType, amongQuarters }: Props) {
  const { data, error, refetch } = usePanelData(ticker, panel, periodType)
  const arrange = useArrangeLayout(ticker)
  const { level, choose, error: saveError } = useLevel(panel.level, (next) =>
    arrange.mutateAsync({ panels: [{ panel_id: panel.id, level: next }] }),
  )
  const compact = panel.tab === 'overview' && panel.type === 'figure' && level === 'glance'

  return (
    <div {...gridPlace(panel.sizes[level], columns, compact)}>
      <PanelFrame
        ticker={ticker}
        panel={panel}
        level={level}
        data={data}
        error={error}
        onRetry={() => refetch()}
        onLevel={choose}
        saveError={saveError}
        hero={hero}
        compact={compact}
        mark={amongQuarters && panel.basis === 'annual' ? 'Annual' : null}
      />
    </div>
  )
}
