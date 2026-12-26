import { useQuery } from '@tanstack/react-query'
import { useMemo } from 'react'

import { request } from './client.ts'
import { useInQuarters } from './research.ts'
import type { components } from './schema'

export type QuarterUpdate = components['schemas']['QuarterUpdatePreview']

/** What an update for the company's new quarter would renew, and whether one is offered. */
export function useQuarterUpdate(ticker: string) {
  const preview = useQuery({
    queryKey: ['quarter-update', ticker],
    queryFn: () => request<QuarterUpdate>('GET', `/companies/${encodeURIComponent(ticker)}/quarter-update`),
  })
  const listed = [...(preview.data?.sections ?? []), ...(preview.data?.judgments ?? [])]
  const inWords = useInQuarters(
    ticker,
    listed.map((each) => each.rests_on),
  )
  const data = useMemo(() => {
    if (!preview.data) return preview.data
    const worded = <Item extends { rests_on?: string | null }>(items: Item[]) =>
      items.map((item) => ({ ...item, rests_on: inWords(item.rests_on) }))
    const { sections, judgments } = preview.data
    return { ...preview.data, sections: worded(sections), judgments: worded(judgments) }
  }, [preview.data, inWords])
  return { ...preview, data }
}
