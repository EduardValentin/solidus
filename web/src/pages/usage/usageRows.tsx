import type { ReactNode } from 'react'

import type { ModelUsage } from '../../api/usage.ts'
import type { TableRow } from '../../ui/DataTable.tsx'
import { price, tokens } from './format.ts'

type Row = { key: string; label: ReactNode; cells: ReactNode[]; usage: ModelUsage[]; estimatedUsd: number }

export const tokenColumns = [
  { key: 'model', label: 'Model' },
  { key: 'input', label: 'Input' },
  { key: 'output', label: 'Output' },
  { key: 'cache_read', label: 'Cache read' },
  { key: 'cache_write', label: 'Cache write' },
]

export const PRICE_COLUMN = { key: 'price', label: 'Estimated price' }

/** One line per model, level across the model's cells. */
const lines = (usage: ModelUsage[], shown: (used: ModelUsage) => string) =>
  usage.length > 0 && (
    <span className="grid gap-1">
      {usage.map((used) => (
        <span key={used.model}>{shown(used)}</span>
      ))}
    </span>
  )

/** A run or a total as a row. Its price leads, so it is seen without scrolling. */
export function usageRow({ key, label, cells, usage, estimatedUsd }: Row): TableRow {
  return {
    key,
    label,
    values: [
      <span className="font-semibold text-ink">{price(estimatedUsd)}</span>,
      ...cells,
      lines(usage, (used) => used.model) || <span className="text-quiet">No tokens used</span>,
      lines(usage, (used) => tokens(used.input_tokens)) || null,
      lines(usage, (used) => tokens(used.output_tokens)) || null,
      lines(usage, (used) => tokens(used.cache_read_tokens)) || null,
      lines(usage, (used) => tokens(used.cache_write_tokens)) || null,
    ],
  }
}
