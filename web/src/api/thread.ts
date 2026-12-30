import { keepPreviousData, useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

export type QuestionScope = NonNullable<components['schemas']['MessageSend']['scope']>
export type Thread = components['schemas']['Thread']
export type QuestionGroup = components['schemas']['QuestionGroup']
export type Message = components['schemas']['ThreadMessage']
export type ReplyState = Message['reply']['state']
export type SentMessage = components['schemas']['SentMessage']

const PAGE_GROUPS = 20

export const threadKey = (ticker: string) => ['thread', ticker]

const threadPath = (ticker: string) => `/companies/${encodeURIComponent(ticker)}/thread`

export function useThread(ticker: string, search = '', scope: QuestionScope = 'company') {
  return useInfiniteQuery({
    queryKey: [...threadKey(ticker), scope, search],
    queryFn: async ({ pageParam }) => {
      const asked = new URLSearchParams({ limit: String(PAGE_GROUPS), offset: String(pageParam) })
      if (scope === 'projection') asked.set('scope', scope)
      if (search) asked.set('search', search)
      const page = await request<Thread>('GET', `${threadPath(ticker)}?${asked}`)
      // Says what the groups shown were filtered by while the next search is still on its way.
      return { ...page, search }
    },
    initialPageParam: 0,
    getNextPageParam: (page, _pages, offset) => (page.more > 0 ? offset + page.groups.length : undefined),
    placeholderData: keepPreviousData,
  })
}

export function useSendMessage(ticker: string, scope?: QuestionScope) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ text, followUpTo }: { text: string; followUpTo?: number }) =>
      request<SentMessage>('POST', threadPath(ticker), { text, follow_up_to: followUpTo, scope }),
    // A refusal can mean a reply was started elsewhere, so the history is read again either way.
    onSettled: () => client.invalidateQueries({ queryKey: threadKey(ticker) }),
  })
}

export function useRetryMessage(ticker: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (messageId: number) => request<SentMessage>('POST', `${threadPath(ticker)}/${messageId}/retry`),
    onSettled: () => client.invalidateQueries({ queryKey: threadKey(ticker) }),
  })
}
