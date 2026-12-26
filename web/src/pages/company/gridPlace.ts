import type { Panel } from '../../api/panels.ts'
import { hasPlot } from '../../panels/registry.ts'

type Row = { kind: 'stats' | 'pair' | 'feature' | 'single'; panels: Panel[] }

export function panelRows(panels: Panel[], allData: ReadonlySet<number>): Row[] {
  const rows: Row[] = []
  const trend = (p: Panel) => p.level === 'trend' && !allData.has(p.id)
  const chart = (p: Panel) => trend(p) && hasPlot(p.type)
  for (const panel of panels) {
    const last = rows.at(-1)
    if (panel.level === 'glance' && !allData.has(panel.id)) {
      if (last?.kind === 'stats' && last.panels.length < 4) last.panels.push(panel)
      else rows.push({ kind: 'stats', panels: [panel] })
    } else if (
      last?.kind === 'single' &&
      chart(last.panels[0]) &&
      trend(panel) &&
      (hasPlot(panel.type) || (panel.tab === 'overview' && panel.table === 'quarter_results'))
    ) {
      last.kind = panel.table === 'quarter_results' ? 'feature' : 'pair'
      last.panels.push(panel)
    } else rows.push({ kind: 'single', panels: [panel] })
  }
  return rows
}
