import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { BookOpen, TriangleAlert } from 'lucide-react'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { Text } from '../../ui/Text.tsx'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { useCloseGaps } from './useCloseGaps.tsx'

type Props = { open: boolean; setOpen: (open: boolean) => void; company: CompanyStatus; onStarted: (run: Run) => void }

/** The company's gaps as a count of entries; it opens them all, from which they are closed. */
export function Gaps({ open, setOpen, company, onStarted }: Props) {
  const groups = company.gaps?.groups ?? []
  const entries = groups.reduce((total, group) => total + group.entries.length, 0)
  if (!entries && !company.gaps?.evidence?.length) return null
  const count = !entries ? 'Filing evidence' : `${entries} data gap${entries === 1 ? '' : 's'}`

  return (
    <>
      <Button
        aria-label={count}
        variant="plain"
        icon={entries ? TriangleAlert : BookOpen}
        aria-haspopup="dialog"
        onClick={() => setOpen(true)}
      >
        {entries ? <>{entries}<span className="max-medium:hidden"> data gap{entries === 1 ? '' : 's'}</span></> : count}
      </Button>
      {open && <GapsDialog count={count} company={company} setOpen={setOpen} onStarted={onStarted} />}
    </>
  )
}

function GapsDialog({ count, company, setOpen, onStarted }: Omit<Props, 'open'> & { count: string }) {
  const { groups, evidence = [] } = company.gaps!
  const { action, history, confirmation } = useCloseGaps(company.ticker, (run) => {
    setOpen(false)
    onStarted(run)
  })
  return (
    <Dialog open title={count} onClose={() => setOpen(false)} footer={groups.length > 0 && action}>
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
        {evidence.length > 0 && (
          <Disclosure title={`Annual report citations (${evidence.length})`} open={!groups.length}>
            <ul className="grid gap-4">
              {evidence.map(({ label, fiscal_year, outcome, value, accession, passage, scale_passage }) => (
                <li key={`${label}-${fiscal_year}`} className="grid min-w-0 gap-1">
                  <Text kind="strong">{label} · FY{fiscal_year}</Text>
                  <Text kind="support">
                    {outcome === 'confirmed_zero' ? 'Confirmed zero' : value === null
                      ? 'Not separately disclosed'
                      : `Reported $${value.toLocaleString('en-US')}`}
                  </Text>
                  <blockquote className="wrap-anywhere">
                    {scale_passage && <p>{scale_passage}</p>}
                    <p>{passage}</p>
                  </blockquote>
                  <Text kind="note">Form 10-K · {accession}</Text>
                </li>
              ))}
            </ul>
          </Disclosure>
        )}
      </div>
      {history}
      {confirmation}
    </Dialog>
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
