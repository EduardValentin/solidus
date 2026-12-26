import type { Panel } from '../../api/panels.ts'
import type { JudgmentItem, ResearchItem } from '../../api/research.ts'
import { targetOf } from './anchors.ts'

export type JudgmentLookup = {
  /** The markers of each panel's frame, by panel id. */
  frame: Record<number, JudgmentItem[]>
  /** The markers of each panel's rows, by panel id and then by `<source>:<name>`. */
  rows: Record<number, Record<string, JudgmentItem>>
  /** The targets that have a judgment, shown or withheld. */
  written: Set<string>
}

const isShown = (item: ResearchItem): item is JudgmentItem => item.kind === 'judgment' && item.state === 'passed'

const hasSeriesOf = (panel: Panel, row: string) =>
  panel.broken === null &&
  panel.series.some((series) => series.figure !== null && `${series.figure.source}:${series.figure.name}` === row)

/** Where a passed judgment stands on a panel: its frame, one of its rows, or nowhere. */
function place(judgment: JudgmentItem, panel: Panel): { frame: true } | { row: string } | undefined {
  const target = targetOf(judgment.item)
  const builtTable = panel.broken === null && panel.type === 'built_table'
  if (target.startsWith('panel:')) return target === `panel:${panel.id}` ? { frame: true } : undefined
  if (target.startsWith('statement:')) {
    return builtTable && panel.table === judgment.shown_with ? { frame: true } : undefined
  }
  const row = target.replace(/^line:/, '')
  // A built table's rows are known only when its data arrives, so it is handed every line and draws its own.
  if (builtTable) return { row }
  if (!hasSeriesOf(panel, row)) return undefined
  return panel.type === 'table' ? { row } : { frame: true }
}

export function judgmentLookup(items: ResearchItem[], panels: Panel[]): JudgmentLookup {
  const written = items.filter((item) => item.kind === 'judgment' && item.state !== 'missing')
  const lookup: JudgmentLookup = { frame: {}, rows: {}, written: new Set(written.map((item) => targetOf(item.item))) }
  for (const judgment of items.filter(isShown)) {
    for (const panel of panels) {
      const at = place(judgment, panel)
      if (!at) continue
      if ('row' in at) (lookup.rows[panel.id] ??= {})[at.row] = judgment
      else (lookup.frame[panel.id] ??= []).push(judgment)
    }
  }
  return lookup
}
