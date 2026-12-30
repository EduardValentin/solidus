import { MemoryRouter, Route, Routes, useLocation } from 'react-router'

import type { Layout, Panel } from '../../api/panels.ts'
import { notOffered } from '../../features/quarter-update/testing.ts'
import { thread } from '../../features/thread/testing.ts'
import { calm, TABS } from '../../features/company/testing.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyWorkspace } from '../../features/company/CompanyWorkspace.tsx'
import { CompanyPage } from './CompanyPage.tsx'

export { calm, job, line, TABS } from '../../features/company/testing.ts'

export const PANELS = [
  panel({ id: 1, key: 'revenue', title: 'Revenue' }),
  panel({ id: 2, key: 'statement', title: 'Income statement', basis: 'annual' }),
]

export const layoutOf = (panels: Panel[]): Layout => ({
  company: 'NKE',
  template: { id: 1, name: 'Standard', is_default: true },
  grid: { columns: 12 },
  latest_periods: {
    FY: { label: 'FY2026', period_end: '2026-05-31' },
    Q: { label: 'FY2027 Q1', period_end: '2026-08-31' },
  },
  tabs: TABS,
  panels,
  hidden: [],
  defaults: panels.map(({ id, level, tab }) => ({ id, level, tab })),
  more: 0,
})

type Answer = (method: string, url: string) => unknown

/** The company page over a mocked api; `answer` wins over the usual answers when it returns something. */
export function openCompany(answer: Answer = () => undefined, path = '/companies/NKE') {
  const fetched = serve((method, url) => {
    const own = answer(method, url)
    if (own !== undefined) return own
    if (url.endsWith('/api/companies/NKE')) return calm
    if (url.includes('/api/runs?')) return { runs: [], more: 0 }
    if (url.endsWith('/api/run-kinds')) return { kinds: [], budget_limit_usd: 50 }
    if (url.includes('/layout')) return layoutOf(PANELS)
    if (url.endsWith('/quarter-update')) return notOffered
    if (url.includes('/research?')) return { latest: {}, items: [], more: 0 }
    if (url.includes('/thread?')) return thread([])
    if (url.endsWith('/api/companies')) return [company()]
    if (url.includes('/tables/price_history')) return { rows: [] }
    if (url.includes('/tables/peer_links')) return { table: 'peer_links', rows: [], row_count: 0, truncated: false }
    return panelData({ follows_period_switch: !url.includes('/panels/2/') })
  })
  const rendered = renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/companies/:ticker/questions" element={<History />} />
        <Route path="/companies/:ticker" element={<CompanyWorkspace />}>
          <Route
            index
            element={
              <>
                <CompanyPage />
                <Address />
              </>
            }
          />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
  const asked = (part: string) => fetched.mock.calls.map(([url]) => url).filter((url) => url.includes(part))
  return { ...rendered, fetched, asked }
}

function History() {
  const { pathname, hash } = useLocation()
  return <output data-testid="history">{pathname + hash}</output>
}

function Address() {
  const { search, hash } = useLocation()
  return <output data-testid="address">{search + hash}</output>
}
