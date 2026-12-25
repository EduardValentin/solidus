import { MemoryRouter, Route, Routes, useLocation } from 'react-router'

import type { CompanyStatus, Job } from '../../api/companies.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyPage } from './CompanyPage.tsx'

export const calm: CompanyStatus = { ...company(), gaps: { line_items: [], breakdowns: [] }, waiting: [] }

export const job = (changes: Partial<Job> = {}): Job => ({
  id: 7,
  kind: 'refresh_company',
  company: 'NKE',
  status: 'queued',
  progress: null,
  error: null,
  created_at: '2026-12-25T12:00:00Z',
  started_at: null,
  finished_at: null,
  ...changes,
})

export const PANELS = [
  panel({ id: 1, key: 'revenue', title: 'Revenue' }),
  panel({ id: 2, key: 'statement', title: 'Income statement' }),
]

type Answer = (method: string, url: string) => unknown

/** The company page over a mocked api; `answer` wins over the usual answers when it returns something. */
export function openCompany(answer: Answer = () => undefined, path = '/companies/NKE') {
  const fetched = serve((method, url) => {
    const own = answer(method, url)
    if (own !== undefined) return own
    if (url.endsWith('/api/companies/NKE')) return calm
    if (url.includes('/api/runs?')) return { runs: [], more: 0 }
    if (url.endsWith('/api/run-kinds')) return { kinds: [], budget_limit_usd: 50 }
    if (url.includes('/layout')) return { company: 'NKE', grid: { columns: 12 }, panels: PANELS, hidden: [], more: 0 }
    if (url.includes('/tables/peer_links')) return { table: 'peer_links', rows: [], row_count: 0, truncated: false }
    return panelData({ follows_period_switch: !url.includes('/panels/2/') })
  })
  const rendered = renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route
          path="/companies/:ticker"
          element={
            <>
              <CompanyPage />
              <Address />
            </>
          }
        />
      </Routes>
    </MemoryRouter>,
  )
  const asked = (part: string) => fetched.mock.calls.map(([url]) => url).filter((url) => url.includes(part))
  return { ...rendered, fetched, asked }
}

function Address() {
  return <output data-testid="address">{useLocation().search}</output>
}
