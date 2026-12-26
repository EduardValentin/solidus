import type { UsageReport, UsageTotal } from '../../api/usage.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { PRICE_COLUMN, tokenColumns, usageRow } from './usageRows.tsx'

export function TotalsTables({ report }: { report: UsageReport }) {
  const { all, by_company, by_kind } = report.totals

  return (
    <>
      <Totals title="All runs" heading="Total" totals={[['All runs', all]]} />
      {report.company === null && (
        <Totals title="Per company" heading="Company" totals={by_company.map((total) => [total.company, total])} />
      )}
      <Totals title="Per kind of work" heading="Kind of work" totals={by_kind.map((total) => [total.work, total])} />
    </>
  )
}

type Props = { title: string; heading: string; totals: [string, UsageTotal][] }

function Totals({ title, heading, totals }: Props) {
  return (
    <Panel title={title} inset="flush">
      <DataTable
        caption={title}
        unit={heading}
        columns={[PRICE_COLUMN, { key: 'runs', label: 'Runs' }, ...tokenColumns]}
        rows={totals.map(([name, total]) =>
          usageRow({
            key: name,
            label: <span className="wrap-anywhere">{name}</span>,
            cells: [total.runs],
            usage: total.usage,
            estimatedUsd: total.estimated_usd,
          }),
        )}
      />
    </Panel>
  )
}
