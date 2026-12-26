import type { JudgmentItem, ResearchItem, SectionItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { serve } from '../../testing.tsx'
import { run } from '../runs/testing.ts'

const item = {
  state: 'passed',
  level: null,
  shown_with: null,
  renewed_by: 'annual_report',
  needs_renewal: false,
  rests_on: 'FY2026',
  findings_count: 0,
  words: 40,
  saved_at: '2026-12-20T12:00:00Z',
  run_id: 7,
  text: 'The stored text.',
  sources: [],
  findings: [],
  fields: {},
} as const satisfies Partial<ResearchItem>

export const judgment = (target = 'statement:balance_sheet', changes: Partial<JudgmentItem> = {}): JudgmentItem => ({
  ...item,
  item: `judgment:${target}`,
  kind: 'judgment',
  title: 'Balance sheet',
  level: 'fine',
  shown_with: 'balance_sheet',
  sources: [],
  findings: [],
  fields: {},
  ...changes,
})

export const section = (key = 'business', changes: Partial<SectionItem> = {}): SectionItem => ({
  ...item,
  item: `section:${key}`,
  kind: 'section',
  title: 'Business',
  sources: [],
  findings: [],
  fields: {},
  ...changes,
})

export const kinds = {
  kinds: [
    { kind: 'research', default_budget_usd: 15 },
    { kind: 'judgment', default_budget_usd: 2 },
  ],
  budget_limit_usd: 50,
}

/** The service as the request actions see it, with `active` the company's waiting and working runs. */
export function serveRuns(active: Run[] = []) {
  return serve((method, url) => {
    if (method === 'POST') return run({ id: 9, status: 'queued' })
    if (url.includes('/run-kinds')) return kinds
    return { runs: active, more: 0 }
  })
}

export const startedWith = (fetched: ReturnType<typeof serve>) =>
  fetched.mock.calls.filter(([, init]) => init?.method === 'POST').map(([url, init]) => [url, JSON.parse(String(init!.body))])
