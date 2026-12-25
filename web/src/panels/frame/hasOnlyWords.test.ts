import { describe, expect, it } from 'vitest'

import { panel, panelData, series } from '../testing.ts'
import { hasOnlyWords } from './PanelBody.tsx'

describe('hasOnlyWords', () => {
  it('holds for a panel that is broken, unavailable, empty or without any value', () => {
    expect(hasOnlyWords(panel({ broken: 'no such figure' }), undefined)).toBe(true)
    expect(hasOnlyWords(panel(), panelData({ unavailable: 'not available for this company' }))).toBe(true)
    expect(hasOnlyWords(panel(), panelData({ periods: [], series: [], headline: null }))).toBe(true)
    expect(hasOnlyWords(panel(), panelData({ series: [series([null, null, null])] }))).toBe(true)
  })

  it('does not hold while loading or with something to draw', () => {
    expect(hasOnlyWords(panel(), undefined)).toBe(false)
    expect(hasOnlyWords(panel(), panelData())).toBe(false)
  })
})
