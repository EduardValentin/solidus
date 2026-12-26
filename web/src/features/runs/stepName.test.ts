import { describe, expect, it } from 'vitest'

import { stepName } from './stepName.ts'
import { runStep } from './testing.ts'

const named = (key: string, agent: string | null = null) => stepName(runStep({ key, label: key, agent }))

describe('stepName', () => {
  it.each([
    ['peers.link', 'Link the peers'],
    ['peers.pick', 'Pick the peers'],
    ['peers.load', 'Load the peers'],
    ['collect.KDP', 'Close the gaps of KDP'],
    ['summary', 'Sum up the gaps'],
    ['write.business', 'Write the business sections'],
    ['write.calls.FY2026Q1', 'Write the earnings call FY2026 Q1'],
    ['review.call_trends.0.fact-checker', 'Check the facts of the trends across calls'],
    ['review.management.1.prose-reviewer', 'Review the prose of the management sections, round 2'],
    ['fix.competitors.2', 'Fix the competitors section, round 2'],
    ['withhold.business', 'Withhold failed text of the business sections'],
    ['cut.verdict', 'Cut failed statements from the verdict'],
    ['close.verdict', 'Finish the verdict'],
    ['judge.statement.income_statement', 'Judge the income statement'],
    ['judge.panel.4', 'Judge a panel'],
    ['judge.line.line_item.revenue', 'Judge revenue'],
    ['judge.kpi.stores_opened', 'Judge stores opened'],
    ['refresh', 'Refresh the data'],
    ['kpis_by_rule', 'Read KPIs by rule'],
    ['kpi_reader', 'Read KPIs from documents'],
    ['propose', 'Propose the projection'],
    ['fix', 'Fix the projection'],
    ['confirm', 'Confirm the result'],
  ])('names %s', (key, name) => {
    expect(named(key)).toBe(name)
  })

  it('names the step of a single agent by the agent', () => {
    expect(named('agent', 'data-collector')).toBe('Data collector')
  })

  it('keeps a label of the service', () => {
    expect(stepName(runStep({ key: 'collect.NKE', label: 'Collect NKE' }))).toBe('Collect NKE')
  })

  it('writes an unknown key in words', () => {
    expect(named('new_step.one')).toBe('New step one')
  })
})
