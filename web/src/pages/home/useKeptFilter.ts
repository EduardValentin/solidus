import { useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { NO_FILTER, type Filter } from './filter.ts'

const kept = new WeakMap<QueryClient, Filter>()

/** The filters of the list, as they were left when the owner went to a company. */
export function useKeptFilter() {
  const client = useQueryClient()
  const [filter, setFilter] = useState(() => kept.get(client) ?? NO_FILTER)
  return [
    filter,
    (next: Filter) => {
      kept.set(client, next)
      setFilter(next)
    },
  ] as const
}
