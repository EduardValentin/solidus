import { useInfiniteQuery, useQuery } from '@tanstack/react-query'

import { apiUrl } from './basePath.ts'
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

export function useDocumentView(company: string, path: string) {
  return useQuery({
    queryKey: ['document-view', company, path],
    queryFn: async ({ signal }): Promise<Schemas['DocumentView'] & { pdf?: Blob }> => {
      const response = await fetch(apiUrl(`${documentsPath(company)}/view?path=${encodeURIComponent(path)}`), { signal })
      if (!response.ok) throw new Error('Original unavailable')
      if (response.headers.get('Content-Type') === 'application/pdf') {
        return {
          pdf: await response.blob(),
          url: decodeURIComponent(response.headers.get('X-Document-URL') ?? ''),
          html: null,
          fiscal_year: null,
        }
      }
      return response.json()
    },
    retry: false,
    staleTime: 60_000,
    gcTime: 60_000,
  })
}

type FiledRow = {
  position: number
  depth: number
  label: string
  is_total: boolean
  presented_value: number
  unit: string | null
}

export function useFiledStatement(company: string, year: number, statement: string) {
  return useQuery({
    queryKey: ['filed-statement', company, year, statement],
    queryFn: () => request<{ rows: FiledRow[] }>(
      'GET', `/companies/${encodeURIComponent(company)}/statements/${statement}/${year}/as-filed`,
    ),
  })
}
