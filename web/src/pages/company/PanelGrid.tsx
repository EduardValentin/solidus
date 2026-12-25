import type { Panel } from '../../api/panels.ts'
import { isChart } from '../../panels/registry.ts'
import { PanelSlot } from './PanelSlot.tsx'

type Props = { ticker: string; panels: Panel[]; columns: number }

/** The panels in the layout's order, wrapping into rows; the first chart is set apart. */
export function PanelGrid({ ticker, panels, columns }: Props) {
  const hero = panels.find((panel) => isChart(panel.type))?.id

  return (
    <div className="flex flex-wrap gap-16 max-tablet:gap-12">
      {panels.map((panel) => (
        <PanelSlot key={panel.id} ticker={ticker} panel={panel} columns={columns} hero={panel.id === hero} />
      ))}
    </div>
  )
}
