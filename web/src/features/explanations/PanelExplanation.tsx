import { useState, type ReactNode } from 'react'

import { useExplanations } from '../../api/explanations.ts'
import type { Panel, PanelData, PanelSeries } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { FigureExplanationContent } from './FigureExplanationContent.tsx'
import { descriptionOf, shownPeriodType } from './shownPeriodType.ts'
import { PART_HEADING } from './styles.ts'
import { TermExplanation } from './TermExplanation.tsx'

type Props = { ticker: string; panel: Panel; data: PanelData | undefined }

const KINDS_WITH_ENTRIES = ['line_item', 'metric', 'breakdown']

/** The figures a panel shows, each with what it means; a panel with no series explains its type. */
export function PanelExplanation({ ticker, panel, data }: Props) {
  if (panel.broken !== null || !data || data.series.length === 0) {
    return <TermExplanation entryKind="panel_type" entryKey={panel.type} />
  }
  const breakdowns = [...new Set(data.series.flatMap((each) => breakdownOf(each) ?? []))]
  return (
    <section>
      <h3 className={PART_HEADING}>What it shows</h3>
      {breakdowns.map((breakdown) => (
        <Meaning key={breakdown} kind="breakdown" entryKey={breakdown} />
      ))}
      <ul className="mt-8 grid list-none gap-14 p-0">
        {data.series.map((each) => (
          <Shown key={each.key} ticker={ticker} panel={panel} data={data} series={each} />
        ))}
      </ul>
    </section>
  )
}

const breakdownOf = ({ figure }: PanelSeries) => (figure?.source === 'breakdown' ? figure.name.split('/')[0] : null)

/** One series: what its figure means, and on request the whole explanation in its place. */
function Shown({ ticker, panel, data, series }: Props & { data: PanelData; series: PanelSeries }) {
  const { figure, missing } = series
  const label = series.role ? `${series.label} (${series.role})` : series.label
  const described = descriptionOf(panel, series)
  const periodType = described?.period_type ?? shownPeriodType(data)
  const meant = figure && breakdownOf(series) === null && <Meaning kind={figure.source} entryKey={figure.name} />

  return (
    <li className="min-w-0">
      <h4 className="text-size-control font-heading">{label}</h4>
      {missing !== null ? (
        <>
          {meant}
          <p className="mt-4 text-muted">{missing}</p>
        </>
      ) : figure ? (
        <Disclosure label={`More about ${label}`} closed={meant}>
          <FigureExplanationContent ticker={ticker} figure={figure} periodType={periodType} named={label} />
        </Disclosure>
      ) : described?.formula ? (
        <>
          <p>{described.formula}</p>
          <ul className="mt-8 grid list-none gap-8 p-0">
            {Object.entries(described.inputs).map(([name, input]) => (
              <li key={name} className="min-w-0">
                <Disclosure label={name}>
                  <FigureExplanationContent ticker={ticker} figure={input} periodType={periodType} />
                </Disclosure>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <p className="text-muted">There is no explanation of this yet.</p>
      )}
    </li>
  )
}

/** The stored meaning of a figure, or nothing for a source that has no list of entries. */
function Meaning({ kind, entryKey }: { kind: string; entryKey: string }) {
  const { data } = useExplanations(kind, KINDS_WITH_ENTRIES.includes(kind))
  const entry = data?.entries.find((each) => each.key === entryKey)
  return entry ? <p className="my-4">{entry.what}</p> : null
}

function Disclosure({ label, closed, children }: { label: string; closed?: ReactNode; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      {!open && closed}
      <Button className="mt-4" aria-expanded={open} onClick={() => setOpen(!open)}>
        {label}
      </Button>
      {open && <div className="mt-8">{children}</div>}
    </>
  )
}
