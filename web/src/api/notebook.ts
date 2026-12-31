import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'
import { threadKey } from './thread.ts'
import { isActive, type Run } from './runs.ts'

export type Copy = components['schemas']['ReadingCopy']
export type Edit = components['schemas']['ReadingEdit']
type Notebook = components['schemas']['Notebook']

export function useNotebook(ticker: string) {
  const client = useQueryClient()
  const key = ['notebook', ticker]
  const path = '/companies/' + encodeURIComponent(ticker) + '/notebook'
  const read = useQuery({
    queryKey: key,
    queryFn: () => request<Notebook>('GET', path),
  })
  const save = useMutation({
    mutationFn: async ({ change, revision }: { change: Edit; revision: number }) => {
      if (change.action === 'Fold into' || change.action === 'Promote to research') {
        for (const copy of change.copies.filter((entry) => entry.key.startsWith('section:'))) {
          const item = await request<components['schemas']['ResearchItem']>('GET',
            '/companies/' + encodeURIComponent(ticker) + '/research/item?item=' + encodeURIComponent(copy.key))
          if (item.state !== 'passed' || item.text !== copy.original || item.needs_renewal)
            throw new Error('The research has changed or needs renewal. Refresh and choose a current passage.')
        }
      }
      await request('POST', path, { change, revision })
      await client.cancelQueries({ queryKey: key })
      client.setQueryData<Notebook>(key, (book) =>
        book?.edits.length === revision ? { edits: [...book.edits, change] } : book)
    },
    onSettled: async (_, __, { change }) => {
      if (change.copies.some((copy) => copy.key.startsWith('title:')))
        await client.invalidateQueries({ queryKey: threadKey(ticker) })
      await client.invalidateQueries({ queryKey: key })
    },
  })
  return { read, save }
}

export function useEditorialRun(id?: number) {
  return useQuery({
    queryKey: ['run', id],
    queryFn: () => request<Run>('GET', '/runs/' + id),
    enabled: id !== undefined,
    refetchInterval: ({ state }) => state.data && isActive(state.data) ? 1500 : false,
  })
}
