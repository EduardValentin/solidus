import type { CompanyEntry } from '../../api/companies.ts'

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

export { renderWithClient, serve } from '../../testing.tsx'
