import { describe, expect, it } from 'vitest'

import { judgmentAnchor, sectionAnchor } from './anchors.ts'

describe('anchors', () => {
  it('makes an anchor of a call and of a line judgment', () => {
    expect(sectionAnchor('calls/FY2026Q1')).toBe('section-calls-FY2026Q1')
    expect(judgmentAnchor('judgment:line:breakdown:segments/North America')).toBe(
      'judgment-line-breakdown-segments-North-America',
    )
    expect(judgmentAnchor('judgment:statement:balance_sheet')).toBe('judgment-statement-balance_sheet')
  })
})
