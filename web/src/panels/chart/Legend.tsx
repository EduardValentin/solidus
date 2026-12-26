import { useId, useRef } from 'react'

import { Button } from '../../ui/Button.tsx'
import type { LegendEntry } from './drawn.ts'
import { Hatches, hatched } from './Hatches.tsx'
import { dashOf } from './marks.ts'

type Props = { entries: LegendEntry[]; onToggle: (seriesKey: string) => void; onShowAll: () => void }

const ENTRY = 'px-4 text-left text-size-note'

/** Names each series beside its mark, with its unit, and turns it off and on. */
export function Legend({ entries, onToggle, onShowAll }: Props) {
  const list = useRef<HTMLUListElement>(null)
  const on = entries.filter((each) => each.on)

  function showAll() {
    onShowAll()
    list.current!.querySelector('button')!.focus()
  }

  return (
    <ul ref={list} className="m-0 flex list-none flex-wrap items-center gap-x-12 p-0">
      {entries.map((each) => (
        <li key={each.key}>
          <Button
            variant="plain"
            aria-pressed={each.on}
            aria-disabled={(each.on && on.length === 1) || undefined}
            className={`${ENTRY} ${each.on ? 'text-legend' : 'text-muted line-through'}`}
            onClick={() => onToggle(each.seriesKey)}
          >
            <Swatch entry={each} />
            <span>{withUnit(each)}</span>
          </Button>
        </li>
      ))}
      {on.length < entries.length && (
        <li>
          <Button variant="plain" className={`${ENTRY} text-accent`} onClick={showAll}>
            Show all
          </Button>
        </li>
      )}
    </ul>
  )
}

const withUnit = ({ label, scale }: LegendEntry) => (scale.unit ? `${label} (${scale.unit})` : label)

/** The mark of a series, emptied to its outline while the series is off. */
export function Swatch({ entry }: { entry: LegendEntry }) {
  const id = useId()
  const { shape, mark, on } = entry
  const emptied = { fill: 'none', stroke: 'currentColor' }
  if (shape === 'line') {
    return (
      <svg aria-hidden="true" viewBox="0 0 18 10" className="w-18 shrink-0">
        {on ? (
          <path d="M0 5h18" stroke={mark.latest} strokeWidth={3} strokeDasharray={dashOf(mark)} />
        ) : (
          <rect x={0.5} y={3} width={17} height={4} {...emptied} />
        )}
      </svg>
    )
  }
  return (
    <svg aria-hidden="true" viewBox="0 0 10 10" className="w-10 shrink-0">
      <Hatches id={id} drawn={[entry]} />
      {shape === 'bar' ? (
        <rect x={0.5} y={0.5} width={9} height={9} rx={2} {...(on ? { fill: hatched(id, entry, true) } : emptied)} />
      ) : (
        <path d="M5 .7L9.3 5 5 9.3.7 5Z" {...(on ? { fill: mark.latest } : emptied)} />
      )}
    </svg>
  )
}
