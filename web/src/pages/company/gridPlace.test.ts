import { describe, expect, it } from 'vitest'

import { gridPlace } from './gridPlace.ts'

describe('gridPlace', () => {
  it.each([
    { w: 3, share: 0.25, middle: 0.5 },
    { w: 6, share: 0.5, middle: 1 },
    { w: 12, share: 1, middle: 1 },
  ])('gives $w of 12 columns their share of a wide and of a middle row', ({ w, share, middle }) => {
    expect(gridPlace({ w, h: 10 }, 12).style).toMatchObject({ '--share': share, '--middle-share': middle })
  })

  it('sets the least height from the rows', () => {
    expect(gridPlace({ w: 6, h: 30 }, 12).style.minHeight).toBe('calc(30 * var(--size-row))')
  })

  it('takes the whole row unless the screen is wider than a phone', () => {
    const bases = gridPlace({ w: 3, h: 10 }, 12).className.split(' ').filter((name) => name.includes('basis-'))

    expect(bases.filter((name) => !/^(tablet|desktop):/.test(name))).toEqual(['basis-full'])
  })

  it('gives a panel of only words no least height', () => {
    const place = gridPlace({ w: 12, h: 50 }, 12, true)

    expect(place.style).not.toHaveProperty('minHeight', expect.any(String))
    expect(place.className).toContain('self-start')
  })
})
