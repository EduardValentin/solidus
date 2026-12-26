import type { Panel, PeriodType } from '../../api/panels.ts'
import type { Run } from '../../api/runs.ts'
import type { JudgmentLookup } from '../../features/research/judgmentLookup.ts'
import { isChart } from '../../panels/registry.ts'
import { PanelSlot } from './PanelSlot.tsx'
import { followsSwitch } from './tabPeriods.ts'

type Props = {
  ticker: string
  panels: Panel[]
  columns: number
  periodType: PeriodType
  judgments: JudgmentLookup
  onRunStarted: (run: Run) => void
}

/** The panels of a tab in the order given, wrapping into rows; the first chart of Overview is set apart. */
export function PanelGrid({ ticker, panels, columns, periodType, judgments, onRunStarted }: Props) {
  const hero = panels.find((panel) => panel.tab === 'overview' && isChart(panel.type))?.id
  const amongQuarters = periodType === 'Q' && followsSwitch(panels)

  return (
    <div className="flex flex-wrap gap-16 max-tablet:gap-12">
      {panels.map((panel) => (
        <PanelSlot
          key={panel.id}
          ticker={ticker}
          panel={panel}
          columns={columns}
          hero={panel.id === hero}
          periodType={periodType}
          amongQuarters={amongQuarters}
          judgments={judgments}
          onRunStarted={onRunStarted}
        />
      ))}
    </div>
  )
}
