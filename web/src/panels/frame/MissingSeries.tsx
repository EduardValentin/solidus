import { Disclosure } from '../../ui/Disclosure.tsx'
import type { PanelSeries } from '../../api/panels.ts'

export function MissingSeries({ series, notes = [] }: { series: PanelSeries[]; notes?: string[] }) {
  const missing = series.filter((each) => each.missing !== null)
  if (!missing.length && !notes.length) return null

  return (
    <div className="inset-panel">
      <Disclosure title="Availability">
        <ul className="grid gap-1 text-caption">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
          {missing.map((each) => (
            <li key={each.key}>
              <span className="font-medium">{each.label}</span>: <span>{each.missing}</span>
            </li>
          ))}
        </ul>
      </Disclosure>
    </div>
  )
}
