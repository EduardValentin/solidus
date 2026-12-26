import type { Panel, PeriodType } from '../../api/panels.ts'
import { isChart } from '../../panels/registry.ts'
import { PanelSlot } from './PanelSlot.tsx'
import { followsSwitch } from './tabPeriods.ts'

type Props = { ticker: string; panels: Panel[]; columns: number; periodType: PeriodType }

/** The panels of a tab in the order given, wrapping into rows; the first chart of Overview is set apart. */
export function PanelGrid({ ticker, panels, columns, periodType }: Props) {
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
        />
      ))}
    </div>
  )
}
