import { useState } from 'react'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'

type Found = NonNullable<CompanyStatus['gaps']>
type Props = { company: CompanyStatus; onStarted: (run: Run) => void }

/** How many of the company's figures have a gap; it opens the whole list, from which the gaps are closed. */
export function Gaps({ company, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  const sentences = company.gaps ? gapSentences(company.gaps) : []
  if (sentences.length === 0) return null
  const count = `${sentences.length} data gap${sentences.length === 1 ? '' : 's'}`

  return (
    <>
      <Button
        variant="plain"
        className="border border-edge bg-caution px-14 text-size-control text-watch max-tablet:px-8 max-tablet:text-size-note"
        aria-haspopup="dialog" onClick={() => setOpen(true)}>
        <span aria-hidden="true">△</span>
        {count}
      </Button>
      {open && (
        <Dialog open title={count} onClose={() => setOpen(false)}>
          <ul className="m-0 list-none p-0 text-size-note text-muted">
            {sentences.map((sentence) => (
              <li key={sentence} className="my-8">
                {sentence}
              </li>
            ))}
          </ul>
          <CloseGapsAction
            company={company}
            onStarted={(run) => {
              setOpen(false)
              onStarted(run)
            }}
          />
        </Dialog>
      )}
    </>
  )
}

/** Consecutive years as one range, such as `FY2017 – FY2019, FY2026`. */
function yearRanges(years: number[]) {
  const ranges: [number, number][] = []
  for (const year of years) {
    const last = ranges.at(-1)
    if (last?.[1] === year - 1) last[1] = year
    else ranges.push([year, year])
  }
  return ranges.map(([from, to]) => (from === to ? `FY${from}` : `FY${from} – FY${to}`)).join(', ')
}

function gapSentences({ line_items, breakdowns }: Found) {
  const lines = line_items.map(({ label, problem, fiscal_years }) => {
    const years = yearRanges(fiscal_years)
    return `${label}: ${problem}${years && ` (${years})`}`
  })
  const kinds = breakdowns.map((name) => (name === 'channels' ? 'sales channel' : name.replace(/s$/, '')))
  return [...lines, ...kinds.map((kind) => `No revenue breakdown by ${kind}`)]
}
