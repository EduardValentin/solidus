import type { Run } from '../../api/runs.ts'

export const run = (changes: Partial<Run> = {}): Run => ({
  id: 7,
  kind: 'close_gaps',
  company: 'NKE',
  request: {},
  status: 'running',
  status_label: 'running',
  error: null,
  result: null,
  conversation: null,
  budget_usd: 3,
  estimated_usd: 0,
  estimate_note: 'Estimated at API list prices; the run draws on the subscription.',
  usage: [],
  steps: [],
  cancel_requested: false,
  created_at: '2026-12-25T12:00:00Z',
  started_at: '2026-12-25T12:00:01Z',
  finished_at: null,
  last_event: 0,
  ...changes,
})
