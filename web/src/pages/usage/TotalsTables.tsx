import type { UsageReport, UsageTotal } from '../../api/usage.ts'
import { UsageGroup, UsageTable } from './UsageTable.tsx'

export function TotalsTables({ report }: { report: UsageReport }) {
  const { all, by_company, by_kind } = report.totals
  const note = report.estimate_note

  return (
    <>
      <Totals title="All runs" heading="Total" note={note} totals={[['All runs', all]]} />
      {report.company === null && (
        <Totals
          title="Per company"
          heading="Company"
          note={note}
          totals={by_company.map((total) => [total.company, total])}
        />
      )}
      <Totals
        title="Per kind of work"
        heading="Kind of work"
        note={note}
        totals={by_kind.map((total) => [total.work, total])}
      />
    </>
  )
}

type Props = { title: string; heading: string; note: string; totals: [string, UsageTotal][] }

function Totals({ title, heading, note, totals }: Props) {
  return (
    <UsageTable title={title} note={note} headings={[heading, 'Runs']}>
      {totals.map(([name, total]) => (
        <UsageGroup
          key={name}
          name={name}
          cells={[total.runs]}
          usage={total.usage}
          estimatedUsd={total.estimated_usd}
        />
      ))}
    </UsageTable>
  )
}
