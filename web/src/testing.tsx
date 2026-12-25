import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'

import type { CompanyEntry } from './api/companies.ts'

export function company(changes: Partial<CompanyEntry> = {}): CompanyEntry {
  return {
    ticker: 'NKE',
    name: 'NIKE, Inc.',
    favourite: false,
    depth: 'loaded',
    loaded_at: '2026-12-20T12:00:00Z',
    refreshed_at: null,
    warning: null,
    jobs: [],
    attention: [],
    revenue: null,
    ...changes,
  }
}

export function serve(answer: (method: string, url: string, body?: string) => unknown) {
  const fetched = vi.fn(async (url: string, init?: RequestInit) => {
    const answered = await answer(init?.method ?? 'GET', url, init?.body as string | undefined)
    return answered instanceof Response ? answered : Response.json(answered)
  })
  vi.stubGlobal('fetch', fetched)
  return fetched
}

export function renderWithClient(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return { client, ...render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>) }
}

export function renderWithRouter(ui: ReactNode, { at = '/' }: { at?: string } = {}) {
  return renderWithClient(<MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter>)
}
