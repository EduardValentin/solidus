import { describe, expect, it } from 'vitest'

import { runEvent } from './testing.ts'
import { timelines } from './timelineEntries.ts'

const call = (args: object | string) =>
  runEvent(1, {
    kind: 'tool_call',
    payload: { tool: 'search_documents', text: typeof args === 'string' ? args : JSON.stringify(args) },
  })

const only = (event: ReturnType<typeof runEvent>) => timelines([event]).get('collect:NKE')![0]

describe('timelines', () => {
  it('groups the shown events under their steps, in order', () => {
    const steps = timelines([
      runEvent(1, { payload: { text: 'Reading' } }),
      runEvent(2, { step: 'collect:DECK', payload: { text: 'Other company' } }),
      runEvent(3, { kind: 'usage', payload: { estimated_usd: 0.2 } }),
      runEvent(4, { kind: 'tool_result', payload: { tool: 'read_data', text: 'rows', failed: false } }),
    ])

    expect(steps.get('collect:NKE')!.map((entry) => entry.action)).toEqual(['Reading'])
    expect(steps.get('collect:DECK')!.map((entry) => entry.action)).toEqual(['Other company'])
  })

  it('names a tool call in words and what it was made on', () => {
    expect(only(call({ company: 'NKE', query: 'risk factors' }))).toMatchObject({
      action: 'Search documents',
      target: 'risk factors',
    })
  })

  it.each([
    [{ company: 'NKE', peer: 'DECK' }, 'DECK'],
    [{ path: 'NKE/annual-report-2025/risk-factors.md' }, 'risk factors'],
    [{ company: 'NKE', statement: 'cash_flow', fiscal_year: 2025 }, 'cash flow FY2025'],
    [{ company: 'NKE', line_item: 'capital_expenditure' }, 'capital expenditure'],
    [{ table: 'text_figure' }, 'text figure'],
    [{ ticker: 'NKE' }, 'NKE'],
  ])('takes the target from the named arguments of %o', (args, target) => {
    expect(only(call(args)).target).toBe(target)
  })

  it('shows no argument it does not name, and nothing of a call it cannot read', () => {
    expect(only(call({ expression: 'a + b' })).target).toBeUndefined()
    expect(only(call('{"cut'))).not.toHaveProperty('target', expect.anything())
  })

  it('shows what a refused tool answered', () => {
    const refused = runEvent(1, {
      kind: 'tool_result',
      payload: { tool: 'propose_mapping', text: 'no such row', failed: true },
    })

    expect(only(refused)).toMatchObject({ action: 'Propose mapping failed', detail: 'no such row', failed: true })
  })
})
