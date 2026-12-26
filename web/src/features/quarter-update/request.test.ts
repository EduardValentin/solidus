import { describe, expect, it } from 'vitest'

import { KPIS, updateRequest, updateTitle } from './request.ts'
import { quarterUpdate } from './testing.ts'

describe('updateRequest', () => {
  it('names everything when nothing is unchecked', () => {
    expect(updateRequest(quarterUpdate(), new Set())).toEqual({
      sections: ['calls/FY2027Q1', 'call_trends'],
      judgments: ['statement:balance_sheet', 'panel:1'],
      kpis: true,
    })
  })

  it('leaves out what is unchecked', () => {
    const unchecked = new Set(['call_trends', 'statement:balance_sheet', KPIS])

    expect(updateRequest(quarterUpdate(), unchecked)).toEqual({
      sections: ['calls/FY2027Q1'],
      judgments: ['panel:1'],
      kpis: false,
    })
  })

  it('sends empty lists, which the service would otherwise fill, when every item is unchecked', () => {
    const { sections, judgments } = quarterUpdate()
    const unchecked = new Set([...sections.map(({ key }) => key), ...judgments.map(({ target }) => target)])

    expect(updateRequest(quarterUpdate(), unchecked)).toEqual({ sections: [], judgments: [], kpis: true })
  })
})

describe('updateTitle', () => {
  it('names the quarter, else the period the company has reported', () => {
    expect(updateTitle(quarterUpdate())).toBe('Update for FY2027Q1')
    expect(updateTitle(quarterUpdate({ quarter: null }))).toBe('Update for 2026-08-31')
  })
})
