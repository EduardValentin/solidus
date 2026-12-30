import type { Panel } from '../../api/panels.ts'
import { hasPlot } from '../../panels/registry.ts'

type Row = { kind: 'stats' | 'pair' | 'single'; panels: Panel[] }

export const hasBridge = (panel: Panel) => ['revenue_and_margins', 'cash_and_long_term_debt'].includes(panel.key)

export function panelRows(panels: Panel[], allData: ReadonlySet<number>): Row[] {
  const rows: Row[] = []
  const trend = (p: Panel) => p.level === 'trend' && !allData.has(p.id)
  const pairable = (p: Panel) => trend(p) && hasPlot(p.type) && !hasBridge(p)
  for (const panel of panels) {
    const last = rows.at(-1)
    if (panel.level === 'glance' && !allData.has(panel.id)) {
      if (last?.kind === 'stats' && last.panels.length < 4) last.panels.push(panel)
      else rows.push({ kind: 'stats', panels: [panel] })
    } else if (last?.kind === 'single' && pairable(last.panels[0]) && pairable(panel)) {
      last.kind = 'pair'
      last.panels.push(panel)
    } else rows.push({ kind: 'single', panels: [panel] })
  }
  return rows
}
