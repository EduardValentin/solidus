import type { UsageReport, UsageRun, UsageTotal } from '../../api/usage.ts'

export const NOTE = 'estimated at API list prices; the subscription is not charged per run'

export const HAIKU = {
  model: 'claude-haiku-5-5',
  input_tokens: 32400,
  output_tokens: 1200,
  cache_read_tokens: 50000,
  cache_write_tokens: 700,
}

export const SONNET = {
  model: 'claude-sonnet-5-6',
  input_tokens: 15000,
  output_tokens: 900,
  cache_read_tokens: 0,
  cache_write_tokens: 0,
}

export function usageRun(changes: Partial<UsageRun> = {}): UsageRun {
  return {
    run_id: 1,
    kind: 'single_agent',
    work: 'single_agent/data-collector',
    company: 'NKE',
    ran_at: '2026-12-25T12:00:00+00:00',
    finished_at: '2026-12-25T12:05:00+00:00',
    status: 'completed',
    status_label: 'done',
    usage: [HAIKU],
    estimated_usd: 6.5,
    ...changes,
  }
}

export function usageTotal(changes: Partial<UsageTotal> = {}): UsageTotal {
  return { runs: 1, usage: [HAIKU], estimated_usd: 6.5, ...changes }
}

export function usageReport(changes: Partial<UsageReport> = {}): UsageReport {
  return {
    company: null,
    runs: [usageRun()],
    more: false,
    totals: {
      all: usageTotal(),
      by_company: [{ company: 'NKE', ...usageTotal() }],
      by_kind: [{ work: 'single_agent/data-collector', ...usageTotal() }],
    },
    estimate_note: NOTE,
    ...changes,
  }
}
