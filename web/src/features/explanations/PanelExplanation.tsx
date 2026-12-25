import { useState, type ReactNode } from 'react'

import type { Panel, PanelData, PanelSeries } from '../../api/panels.ts'
import { Button } from '../../ui/Button.tsx'
import { FigureExplanationContent } from './FigureExplanationContent.tsx'
import { descriptionOf, shownPeriodType } from './shownPeriodType.ts'
import { PART_HEADING } from './styles.ts'
import { TermExplanation } from './TermExplanation.tsx'

type Props = { ticker: string; panel: Panel; data: PanelData | undefined }

/** What a panel's type shows, and its series, each opening the explanation of its figure or its formula. */
export function PanelExplanation({ ticker, panel, data }: Props) {
  const series = panel.broken === null && data ? data.series : []
  return (
    <>
      <TermExplanation entryKind="panel_type" entryKey={panel.type} />
      {data && series.length > 0 && (
        <section>
          <h4 className={PART_HEADING}>What it shows</h4>
          <Choices>
            {series.map((each) => (
              <Choice key={each.key} label={each.role ? `${each.label} (${each.role})` : each.label}>
                <SeriesExplanation ticker={ticker} panel={panel} data={data} series={each} />
              </Choice>
            ))}
          </Choices>
        </section>
      )}
    </>
  )
}

function SeriesExplanation({ ticker, panel, data, series }: Props & { data: PanelData; series: PanelSeries }) {
  const described = descriptionOf(panel, series)
  const periodType = described?.period_type ?? shownPeriodType(data)
  if (series.figure) return <FigureExplanationContent ticker={ticker} figure={series.figure} periodType={periodType} />
  if (!described?.formula) return <p className="text-muted">There is no explanation of this yet.</p>
  return (
    <>
      <p>{described.formula}</p>
      <Choices>
        {Object.entries(described.inputs).map(([name, figure]) => (
          <Choice key={name} label={name}>
            <FigureExplanationContent ticker={ticker} figure={figure} periodType={periodType} />
          </Choice>
        ))}
      </Choices>
    </>
  )
}

function Choices({ children }: { children: ReactNode }) {
  return <ul className="mt-8 grid list-none gap-8 p-0">{children}</ul>
}

function Choice({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="min-w-0">
      <Button aria-expanded={open} onClick={() => setOpen(!open)}>
        {label}
      </Button>
      {open && <div className="mt-8 mb-14">{children}</div>}
    </li>
  )
}
