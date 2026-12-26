import { MemoryRouter, Route, Routes, useLocation } from 'react-router'

import type { CompanyStatus, Job } from '../../api/companies.ts'
import type { Layout, Panel, PanelLine } from '../../api/panels.ts'
import { notOffered } from '../../features/quarter-update/testing.ts'
import { thread } from '../../features/thread/testing.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyPage } from './CompanyPage.tsx'

export const calm: CompanyStatus = { ...company(), gaps: { line_items: [], breakdowns: [] }, waiting: [], year_end_changes: [] }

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
  panel({ id: 2, key: 'statement', title: 'Income statement', basis: 'annual' }),
]

export const TABS: Layout['tabs'] = [
  { key: 'overview', label: 'Overview' },
  { key: 'growth-returns', label: 'Growth & returns' },
  { key: 'cash-debt', label: 'Cash & debt' },
  { key: 'sales-mix', label: 'Sales mix' },
  { key: 'statements', label: 'Statements' },
  { key: 'peers', label: 'Peers' },
  { key: 'insiders', label: 'Insiders' },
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

export const line = (changes: Partial<PanelLine> = {}): PanelLine => ({
  panel_id: 1,
  tab: 'overview',
  panel: 'Revenue',
  label: 'Revenue',
  kind: 'panel',
  key: null,
  row: null,
  abbreviations: [],
  annual_only: false,
  ...changes,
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
    if (url.includes('/tables/peer_links')) return { table: 'peer_links', rows: [], row_count: 0, truncated: false }
    return panelData({ follows_period_switch: !url.includes('/panels/2/') })
  })
  const rendered = renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/companies/:ticker/questions" element={<History />} />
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

function History() {
  const { pathname, hash } = useLocation()
  return <output data-testid="history">{pathname + hash}</output>
}

function Address() {
  const { search, hash } = useLocation()
  return <output data-testid="address">{search + hash}</output>
}
