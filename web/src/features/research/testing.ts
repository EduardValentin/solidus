import type { JudgmentItem, ResearchItem, SectionItem } from '../../api/research.ts'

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
