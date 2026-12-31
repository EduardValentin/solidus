import { describe, expect, it } from 'vitest'

import { askSubject } from './askSubject.ts'
import { projection } from './testing.ts'

const answer = () => {
  const stored = projection({ lens: 'value' })
  return { ...stored, nodes: stored.nodes.map((node) => node.name === 'growth' ? { ...node, basis: 'New stores.' } : node) }
}

describe('askSubject', () => {
  it('names the case, the assumption, its years, path, evidence and the need to confirm', () => {
    const { title, context } = askSubject(answer(), 'base', 'growth')

    expect(title).toBe('Base case · Growth · FY2027–FY2031')
    expect(context).toContain('Company: NKE. Case: base. Lens: value.')
    expect(context).toContain('KPI: Growth (growth, percent): FY2027 3.0%')
    expect(context).toContain('Value path: cases.base.values.growth')
    expect(context).toContain('Saved basis: New stores.')
    expect(context).toContain('Used by: revenue = prior(revenue) * (1 + growth / 100)')
    expect(context).toContain('Do not change or settle anything until I explicitly confirm.')
  })

  it('keeps the confirmation instruction with long evidence and identifies case totals', () => {
    const stored = answer()
    const growth = stored.nodes.find((node) => node.name === 'growth')!
    growth.basis = 'Evidence. '.repeat(400)
    const { context } = askSubject(stored, 'bull', 'growth')
    expect(context.length).toBeLessThanOrEqual(3000)
    expect(context).toContain('until I explicitly confirm')
    const price = askSubject(stored, 'bull', 'share_price').context
    expect(price).not.toContain('Reported base')
    expect(price).toContain('cases.bull.share_price (calculated)')
  })

  it('narrows to one year and gives the assumptions a calculated figure rests on', () => {
    const { title, context } = askSubject(answer(), 'bear', 'gross_profit', 2028)

    expect(title).toBe('Bear case · Gross profit · FY2028')
    expect(context).toContain('cases.bear.years[].figures.gross_profit (calculated)')
    expect(context).toContain('Related assumption: Growth (growth, percent): FY2028 3.0%. Basis: New stores.')
    expect(context).toContain('Related assumption: Gross margin')
    expect(context).not.toContain('FY2029')
  })
})
