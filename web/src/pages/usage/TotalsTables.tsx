import type { ModelUsage, UsageReport, UsageTotal } from '../../api/usage.ts'
import { workName } from '../../features/runs/runTitle.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { dollars, tokens } from '../../ui/format.ts'
import { Panel } from '../../ui/Panel.tsx'
import { Stat, StatStrip } from '../../ui/Stat.tsx'
import { PRICE_COLUMN, usageRow } from './usageRows.tsx'

export function TotalsTables({ report }: { report: UsageReport }) {
  const { all, by_company, by_kind } = report.totals

  return (
    <>
      <StatStrip>
        <Stat label="Estimated spend" value={dollars(all.estimated_usd)} />
        <Stat label="Runs" value={all.runs.toLocaleString('en-US')} />
      </StatStrip>
      <PerModel usage={all.usage} />
      {report.company === null && (
        <Totals title="Per company" heading="Company" totals={by_company.map((total) => [total.company, total])} />
      )}
      <Totals
        title="Per kind of work"
        heading="Kind of work"
        totals={by_kind.map((total) => [workName(total.work), total])}
      />
    </>
  )
}

const TOKEN_COLUMNS = [
  { key: 'input', label: 'Input' },
  { key: 'output', label: 'Output' },
  { key: 'cache_read', label: 'Cache read' },
  { key: 'cache_write', label: 'Cache write' },
]

function PerModel({ usage }: { usage: ModelUsage[] }) {
  if (usage.length === 0) return null

  return (
    <Panel title="Tokens per model" inset="flush">
      <DataTable
        caption="Tokens per model"
        unit="Model"
        columns={TOKEN_COLUMNS}
        rows={usage.map((used) => ({
          key: used.model,
          label: <span className="wrap-anywhere">{used.model}</span>,
          values: {
            input: tokens(used.input_tokens),
            output: tokens(used.output_tokens),
            cache_read: tokens(used.cache_read_tokens),
            cache_write: tokens(used.cache_write_tokens),
          },
        }))}
      />
    </Panel>
  )
}

type Props = { title: string; heading: string; totals: [string, UsageTotal][] }

function Totals({ title, heading, totals }: Props) {
  return (
    <Panel title={title} inset="flush">
      <DataTable
        caption={title}
        unit={heading}
        columns={[PRICE_COLUMN, { key: 'runs', label: 'Runs' }]}
        rows={totals.map(([name, total]) =>
          usageRow({
            key: name,
            label: <span>{name}</span>,
            of: name,
            cells: { runs: total.runs },
            usage: total.usage,
            estimatedUsd: total.estimated_usd,
          }),
        )}
      />
    </Panel>
  )
}
