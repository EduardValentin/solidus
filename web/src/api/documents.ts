import { useInfiniteQuery, useQuery } from '@tanstack/react-query'

import { request } from './client.ts'
import type { components } from './schema'

type Schemas = components['schemas']

const PAGE_SIZE = 200

const documentsPath = (company: string) => `/companies/${encodeURIComponent(company)}/documents`

export function useDocuments(company: string) {
  return useQuery({
    queryKey: ['documents', company],
    queryFn: async () => {
      const documents: Schemas['DocumentList']['documents'] = []
      for (;;) {
        const page = await request<Schemas['DocumentList']>(
          'GET', `${documentsPath(company)}?limit=${PAGE_SIZE}&offset=${documents.length}`,
        )
        documents.push(...page.documents)
        if (!page.more || !page.documents.length) return documents
      }
    },
  })
}

/** A saved document's lines, read a page of the service's limit at a time. */
export function useDocumentText(company: string, path: string) {
  return useInfiniteQuery({
    queryKey: ['documents', company, path],
    queryFn: ({ pageParam }) =>
      request<Schemas['DocumentLines']>(
        'GET',
        `${documentsPath(company)}/lines?path=${encodeURIComponent(path)}&from_line=${pageParam}`,
      ),
    initialPageParam: 1,
    getNextPageParam: ({ to_line, total_lines }) => (to_line < total_lines ? to_line + 1 : undefined),
  })
}
