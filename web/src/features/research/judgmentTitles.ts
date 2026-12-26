import type { Layout, Panel } from '../../api/panels.ts'
import type { ResearchItem } from '../../api/research.ts'
import { targetOf } from './anchors.ts'
import { sentence } from '../../ui/format.ts'

type Named = Panel | Layout['hidden'][number]

/** `metric:gross_margin_pct` reads "Gross margin", `breakdown:segments/North America` reads "North America". */
function wordsOf(row: string) {
  const name = row.slice(row.indexOf(':') + 1)
  const words = name.slice(name.lastIndexOf('/') + 1).replace(/_pct$/, '').replaceAll('_', ' ')
  return sentence(words)
}

function titleOf(target: string, panels: Named[]) {
  if (target.startsWith('panel:')) {
    const id = target.slice('panel:'.length)
    return panels.find((panel) => String(panel.id) === id)?.title ?? `Panel ${id}`
  }
  const row = target.replace(/^line:/, '')
  const series = panels
    .flatMap((panel) => ('series' in panel && panel.broken === null ? panel.series : []))
    .find(({ figure }) => figure && `${figure.source}:${figure.name}` === row)
  return series?.label ?? wordsOf(row)
}

/** The service titles a judgment the owner asked for by its bare target, so it takes the name of what it judges. */
export const withJudgmentTitles = (items: ResearchItem[], panels: Named[]): ResearchItem[] =>
  items.map((item) => {
    const target = targetOf(item.item)
    if (item.kind !== 'judgment' || target.startsWith('statement:')) return item
    return { ...item, title: titleOf(target, panels) }
  })
