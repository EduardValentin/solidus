import type { PanelSeries } from '../../api/panels.ts'

export function MissingSeries({ series }: { series: PanelSeries[] }) {
  const missing = series.filter((each) => each.missing !== null)
  if (missing.length === 0) return null

  return (
    <ul className="my-12 list-none p-0 text-size-note text-muted">
      {missing.map((each) => (
        <li key={each.key} className="mt-4">
          <span aria-hidden="true">∅ </span>
          <span className="font-label">{each.label}</span>: <span>{each.missing}</span>
        </li>
      ))}
    </ul>
  )
}
