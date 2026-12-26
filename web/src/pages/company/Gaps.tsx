import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { TriangleAlert } from 'lucide-react'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { CloseGapsAction } from './CloseGapsAction.tsx'

type Props = { open: boolean; setOpen: (open: boolean) => void; company: CompanyStatus; onStarted: (run: Run) => void }

/** The company's gaps as a count of entries; it opens them all, from which they are closed. */
export function Gaps({ open, setOpen, company, onStarted }: Props) {
  const groups = company.gaps?.groups ?? []
  const entries = groups.reduce((total, group) => total + group.entries.length, 0)
  if (entries === 0) return null
  const count = `${entries} data gap${entries === 1 ? '' : 's'}`

  return (
    <>
      <Button
        variant="plain"
        icon={TriangleAlert}
        aria-label={count}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        {entries} {entries === 1 ? 'gap' : 'gaps'}
      </Button>
      {open && (
        <Dialog open title={count} onClose={() => setOpen(false)}>
          <div className="divide-y divide-rule">
            {groups.map(({ sentence, entries }, index) => (
              <Disclosure key={sentence} title={sentence} open={index === 0}>
                <ul aria-label={sentence} className="grid gap-2">
                  {entries.map(({ label, fiscal_years }) => (
                    <li key={label}>
                      {label}
                      {fiscal_years.length > 0 && ' (' + yearRanges(fiscal_years) + ')'}
                    </li>
                  ))}
                </ul>
              </Disclosure>
            ))}
          </div>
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
