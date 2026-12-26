import type { ReactNode } from 'react'

import type { ModelUsage } from '../../api/usage.ts'
import type { TableRow } from '../../ui/DataTable.tsx'
import { dollars } from '../../ui/format.ts'
import { RowTokens } from './RowTokens.tsx'

type Row = {
  key: string
  label: ReactNode
  /** The row in words, to name the button that shows its tokens. */
  of: string
  cells: Record<string, ReactNode>
  usage: ModelUsage[]
  estimatedUsd: number
}

export const PRICE_COLUMN = { key: 'price', label: 'Estimated price' }

/** A run or a total as a row. Its price leads, so it is seen without scrolling. */
export function usageRow({ key, label, of, cells, usage, estimatedUsd }: Row): TableRow {
  return {
    key,
    label,
    info: <RowTokens of={of} usage={usage} />,
    values: { price: <span className="font-semibold text-ink">{dollars(estimatedUsd)}</span>, ...cells },
  }
}
