import type { QuarterUpdate } from '../../api/quarterUpdate.ts'

export const quarterUpdate = (changes: Partial<QuarterUpdate> = {}): QuarterUpdate => ({
  company: 'NKE',
  offered: true,
  reason: null,
  quarter: 'FY2027Q1',
  period_end: '2026-08-31',
  sections: [
    { key: 'calls/FY2027Q1', title: 'Earnings call FY2027 Q1', why: 'new', rests_on: null, selected: true },
    { key: 'call_trends', title: 'Earnings trends', why: 'needs renewal', rests_on: 'FY2026 Q4', selected: true },
  ],
  judgments: [
    { target: 'statement:balance_sheet', title: 'Balance sheet', rests_on: 'FY2026 Q4', selected: true },
    { target: 'panel:1', title: '1', rests_on: 'FY2026 Q3', selected: true },
  ],
  kpis_waiting: [
    { name: 'stores_opened', label: 'Stores opened' },
    { name: 'digital_share', label: 'Digital share of sales' },
  ],
  annual_report_items: 3,
  annual_report_note: '3 items wait for a research run, because they are renewed by the annual report',
  budget_usd: 5,
  ...changes,
})

export const notOffered = quarterUpdate({
  offered: false,
  reason: "NKE's research already rests on FY2027Q1",
  sections: [],
  judgments: [],
  kpis_waiting: [],
})
