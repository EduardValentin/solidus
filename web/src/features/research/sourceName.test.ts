import { describe, expect, it } from 'vitest'

import { sourceName } from './sourceName.ts'

const labels = new Map([['metric:fcf:FY', 'Free cash flow'], ['line_item:revenue:Q', 'Revenue']])
const named = (kind: 'figure' | 'document' | 'table', ref: string) => sourceName({ kind, ref, note: '' }, labels)

describe('sourceName', () => {
  it.each([
    ['metric:fcf:FY', 'Free cash flow'],
    ['line_item:revenue:Q', 'Revenue, quarterly'],
    ['line_item:dividends_paid:FY', 'Dividends paid'],
    ['breakdown:segments/North America:FY', 'North America'],
  ])('names the figure %s', (ref, name) => {
    expect(named('figure', ref)).toBe(name)
  })

  it.each([
    ['NKE/annual-report-2026/management_discussion.md', 'Annual report 2026, management discussion'],
    ['NKE/press-release-2026-12-17.md', 'Press release, 17 Dec 2026'],
    ['NKE/press-release-2026-12-17-0000320187-26-000001.md', 'Press release, 17 Dec 2026'],
    ['NKE/executive-change-2026-01-05.md', 'Executive change filing, 5 Jan 2026'],
    ['NKE/proxy-statement-2026-07-20.md', 'Proxy statement, 20 Jul 2026'],
    ['NKE/web/q1-call-transcript.md', 'Web page, q1 call transcript'],
  ])('names the document %s', (ref, name) => {
    expect(named('document', ref)).toBe(name)
  })

  it('drops the file ending of a data document', () => {
    expect(named('document', 'NKE/insider-transactions.json')).toBe('Insider transactions')
  })

  it('writes a table in words', () => {
    expect(named('table', 'cash_spent')).toBe('Cash spent')
  })
})
