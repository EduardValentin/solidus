import { useId, useState } from 'react'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'

type Found = NonNullable<CompanyStatus['gaps']>
type Props = { company: CompanyStatus; onStarted: (run: Run) => void }

const MOST_IN_THE_OPEN = 5

/** The company's gaps as a count of entries; it opens them all, from which they are closed. */
export function Gaps({ company, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  const groups = company.gaps ? gapGroups(company.gaps) : []
  const entries = groups.reduce((total, group) => total + group.entries.length, 0)
  if (entries === 0) return null
  const count = `${entries} data gap${entries === 1 ? '' : 's'}`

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
          {groups.map((group) => (
            <GapGroup key={group.sentence} {...group} />
          ))}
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

function GapGroup({ sentence, entries }: ReturnType<typeof gapGroups>[number]) {
  const headingId = useId()
  const list = (
    <ul aria-labelledby={headingId} className="m-0 list-none p-0 text-muted">
      {entries.map((entry) => (
        <li key={entry} className="my-8">
          {entry}
        </li>
      ))}
    </ul>
  )

  return (
    <section className="mb-14 text-size-note">
      <h3 id={headingId} className="m-0 text-size-note">
        {sentence}
      </h3>
      {entries.length > MOST_IN_THE_OPEN ? (
        <details>
          <summary className="py-12 font-label">Show all {entries.length}</summary>
          {list}
        </details>
      ) : (
        list
      )}
    </section>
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

/**
 * The entries under each of the service's sentences. It gives a sentence for each kind that has any, in this
 * order, and names a line item's problems in its `problem`.
 */
function gapGroups({ line_items, breakdowns, sentences = [] }: Found) {
  const withProblem = (problem: string) =>
    line_items
      .filter((gap) => gap.problem.includes(problem))
      .map((gap) => {
        const years = yearRanges(gap.fiscal_years)
        return `${gap.label}: ${gap.problem}${years && ` (${years})`}`
      })
  const kinds = breakdowns.map((name) => (name === 'channels' ? 'sales channel' : name.replace(/s$/, '')))

  return [
    withProblem('no source found'),
    withProblem('differs from the filed statement'),
    kinds.map((kind) => `No revenue breakdown by ${kind}`),
  ]
    .filter((entries) => entries.length > 0)
    .map((entries, place) => ({ sentence: sentences[place]!, entries }))
}
