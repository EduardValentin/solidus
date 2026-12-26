import { describe, expect, it } from 'vitest'

import type { Basis, Tab } from '../../api/panels.ts'
import { panel } from '../../panels/testing.ts'
import { basisWords, periodWords } from './tabPeriods.ts'
import { layoutOf } from './testing.tsx'

const latest = layoutOf([]).latest_periods
const panels = (...bases: Basis[]) => bases.map((basis, id) => panel({ id, basis }))
const words = (tab: Tab, bases: Basis[], periodType: 'FY' | 'Q' = 'FY') =>
  periodWords(tab, panels(...bases), periodType, latest)

describe('basisWords', () => {
  it.each<[Basis[], string | null]>([
    [['trades'], 'Reported trades'],
    [['annual', 'annual'], 'Annual only'],
    [['annual', 'quarterly', 'as_filed'], 'Periods as filed'],
    [[], null],
  ])('says %j as %s', (bases, said) => {
    expect(basisWords(panels(...bases))).toBe(said)
  })
})

describe('periodWords', () => {
  it('dates a tab that switches by the chosen period', () => {
    expect(words('overview', ['switches', 'annual'])).toBe('FY2026 · Year ended 31 May 2026')
    expect(words('overview', ['switches', 'annual'], 'Q')).toBe('FY2027 Q1 · Ended 31 Aug 2026')
  })

  it('dates an annual tab by its year whatever is chosen', () => {
    expect(words('sales-mix', ['annual'], 'Q')).toBe('FY2026 · Year ended 31 May 2026')
  })

  it('names the kind of periods where one date does not fit', () => {
    expect(words('statements', ['annual', 'quarterly'])).toBe('Annual and quarterly')
    expect(words('peers', ['annual'])).toBe('Latest fiscal years')
    expect(words('insiders', ['trades'])).toBe('Open market')
    expect(words('peers', [])).toBeNull()
  })

  it('leaves out what the company does not have', () => {
    const none = { FY: { label: 'FY2026', period_end: null }, Q: null }

    expect(periodWords('overview', panels('switches'), 'FY', none)).toBe('FY2026')
    expect(periodWords('overview', panels('switches'), 'Q', none)).toBeNull()
  })
})
