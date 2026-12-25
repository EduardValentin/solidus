import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'

export function serve(answer: (method: string, url: string, body?: string) => unknown) {
  const fetched = vi.fn(async (url: string, init?: RequestInit) => {
    const answered = await answer(init?.method ?? 'GET', url, init?.body as string | undefined)
    return answered instanceof Response ? answered : Response.json(answered)
  })
  vi.stubGlobal('fetch', fetched)
  return fetched
}

export function renderWithClient(ui: ReactNode, { at = '/' }: { at?: string } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter>
      </QueryClientProvider>,
    ),
  }
}
