import type { PanelData } from '../../api/panels.ts'

/**
 * Says which values a chart leaves out and why, in the service's words: "not reported" or "—".
 * An assumption has values for its own years only, so its other years are no gap.
 */
export function NotDrawn({ shown }: { shown: Pick<PanelData, 'periods' | 'series'> }) {
  const notes = shown.series.filter((each) => each.role !== 'assumed').flatMap((each) => {
    const left = each.points.flatMap((point, index) =>
      point.value === null ? [{ text: point.text, period: shown.periods[index].label }] : [],
    )
    return [...new Set(left.map((point) => point.text))].map((text) => {
      const periods = left.filter((point) => point.text === text).map((point) => point.period)
      const all = periods.length === shown.periods.length
      return `${each.label}: ${text}${all ? '' : ` in ${periods.join(', ')}`}`
    })
  })
  if (notes.length === 0) return null

  return (
    <ul className="my-12 list-none p-0 text-size-note text-muted">
      {notes.map((note) => (
        <li key={note} className="mt-4">
          {note}
        </li>
      ))}
    </ul>
  )
}
