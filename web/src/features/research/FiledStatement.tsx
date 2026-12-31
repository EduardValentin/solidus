import { useFiledStatement } from '../../api/documents.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { ReadState } from '../../ui/ReadState.tsx'
import { State } from '../../ui/State.tsx'

export const statements = {
  income: 'Income statement',
  balance: 'Balance sheet',
  cash_flow: 'Cash flow statement',
}

type Props = { company: string; year: number; statement: keyof typeof statements }

function amount(value: number, unit: string | null) {
  const number = value.toLocaleString('en-US', {
    style: unit === 'USD' || unit === 'USD/shares' ? 'currency' : 'decimal',
    currency: 'USD',
    minimumFractionDigits: unit === 'USD/shares' ? 2 : 0,
    maximumFractionDigits: 12,
  })
  if (unit === 'USD') return number
  if (unit === 'USD/shares') return number + ' / share'
  return unit ? number + ' ' + unit : number
}

export function FiledStatement({ company, year, statement }: Props) {
  const read = useFiledStatement(company, year, statement)
  const title = statements[statement]
  return (
    <div className="inset-panel mx-auto w-full max-w-4xl overflow-auto bg-surface py-4">
      <ReadState read={read} what={title}>
        {({ rows }) => rows.length ? (
          <DataTable
            caption={`${company} · ${title} · FY${year}`}
            unit={title}
            columns={[{ key: 'amount', label: `FY${year}` }]}
            rows={rows.map((row) => {
              const value = amount(row.presented_value, row.unit)
              return {
                key: String(row.position),
                label: (
                  <span className={['block', 'block pl-2', 'block pl-4', 'block pl-6'][row.depth] ?? 'block pl-8'}>
                    {row.is_total ? <strong>{row.label}</strong> : row.label}
                  </span>
                ),
                values: { amount: row.is_total ? <strong>{value}</strong> : value },
              }
            })}
          />
        ) : <State kind="empty">No {title.toLowerCase()} is available for FY{year}.</State>}
      </ReadState>
    </div>
  )
}
