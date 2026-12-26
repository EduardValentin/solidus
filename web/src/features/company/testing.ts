import type { CompanyStatus, Job } from '../../api/companies.ts'
import type { Layout, PanelLine } from '../../api/panels.ts'
import { company } from '../../testing.tsx'

export const calm: CompanyStatus = { ...company(), gaps: { groups: [] }, waiting: [], year_end_changes: [] }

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

export const TABS: Layout['tabs'] = [
  { key: 'overview', label: 'Overview' },
  { key: 'growth-returns', label: 'Growth & returns' },
  { key: 'cash-debt', label: 'Cash & debt' },
  { key: 'sales-mix', label: 'Sales mix' },
  { key: 'statements', label: 'Statements' },
  { key: 'peers', label: 'Peers' },
  { key: 'insiders', label: 'Insiders' },
]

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
