import { Equation } from './Equation.tsx'
import { useState, type ReactNode } from 'react'

import { useExplanations } from '../api/explanations.ts'
import type { Panel, PanelData, PanelSeries } from '../api/panels.ts'
import { Disclosure } from '../ui/Disclosure.tsx'
import { FigureExplanationContent } from './FigureExplanationContent.tsx'
import { descriptionOf, shownPeriodType } from './shownPeriodType.ts'
import { TermExplanation } from './TermExplanation.tsx'

type Props = { ticker: string; panel: Panel; data: PanelData | undefined }

export function PanelExplanation({ ticker, panel, data }: Props) {
  if (panel.broken !== null || !data?.series.length)
    return <TermExplanation entryKind="panel_type" entryKey={panel.type} />
  const breakdowns = [
    ...new Set(
      data.series.flatMap(({ figure }) => (figure?.source === 'breakdown' ? [figure.name.split('/')[0]] : [])),
    ),
  ]
  return (
    <div className="divide-y divide-rule">
      {breakdowns.map((name) => (
        <Meaning key={name} kind="breakdown" entryKey={name} />
      ))}
      {data.series.map((series, index) => (
        <Shown key={series.key} ticker={ticker} panel={panel} data={data} series={series} initial={index === 0} />
      ))}
    </div>
  )
}

function Shown({
  ticker,
  panel,
  data,
  series,
  initial,
}: Props & { data: PanelData; series: PanelSeries; initial: boolean }) {
  const { figure, missing } = series
  const label = series.role ? series.label + ' (' + series.role + ')' : series.label
  const described = descriptionOf(panel, series)
  const periodType = described?.period_type ?? shownPeriodType(data)
  return (
    <Concept label={label} initial={initial}>
      {missing !== null ? (
        <>
          {figure && ['line_item', 'metric'].includes(figure.source) && (
            <Meaning kind={figure.source} entryKey={figure.name} />
          )}
          <p className="mt-1 text-secondary">{missing}</p>
        </>
      ) : figure ? (
        <FigureExplanationContent ticker={ticker} figure={figure} periodType={periodType} named={label} />
      ) : described?.formula ? (
        <>
          <Equation text={described.formula} />
          {Object.entries(described.inputs).map(([name, input]) => (
            <Concept key={name} label={name}>
              <FigureExplanationContent ticker={ticker} figure={input} periodType={periodType} />
            </Concept>
          ))}
        </>
      ) : (
        <p>There is no explanation of this yet.</p>
      )}
    </Concept>
  )
}

function Meaning({ kind, entryKey }: { kind: string; entryKey: string }) {
  const { data } = useExplanations(kind, true)
  const entry = data?.entries.find((each) => each.key === entryKey)
  return entry ? <p className="my-2">{entry.what}</p> : null
}

function Concept({ label, initial = false, children }: { label: string; initial?: boolean; children: ReactNode }) {
  const [open, setOpen] = useState(initial)
  return (
    <Disclosure title={label} open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <div className="text-body text-ink">{open && children}</div>
    </Disclosure>
  )
}
