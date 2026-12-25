import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, renderHook } from '@testing-library/react'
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

const quietClient = () => new QueryClient({ defaultOptions: { queries: { retry: false } } })

export function renderWithClient(ui: ReactNode) {
  const client = quietClient()
  return { client, ...render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>) }
}

export function renderHookWithClient<T>(hook: () => T, client = quietClient()) {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { client, ...renderHook(hook, { wrapper }) }
}

/** Resolves once hooks have heard of a change to the query cache, which reaches them a timer later. */
export const notified = () => new Promise<void>((resolve) => setTimeout(resolve, 5))

export function renderWithRouter(ui: ReactNode, { at = '/' }: { at?: string } = {}) {
  return renderWithClient(<MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter>)
}
