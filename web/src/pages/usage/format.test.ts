import { describe, expect, it } from 'vitest'

import { price, runTime, tokens } from './format.ts'

describe('usage format', () => {
  it('writes a token count with thousands separators', () => {
    expect(tokens(1234567)).toBe('1,234,567')
    expect(tokens(0)).toBe('0')
  })

  it('writes a price as dollars to the cent', () => {
    expect(price(6.5)).toBe('$6.50')
    expect(price(1234)).toBe('$1,234.00')
    expect(price(0)).toBe('$0.00')
  })

  it('writes the day and the time of a run', () => {
    expect(runTime('2026-12-25T12:00:00+00:00')).toMatch(/25 Dec 2026, \d\d:00/)
  })
})
