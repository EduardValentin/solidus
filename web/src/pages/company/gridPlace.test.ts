import { describe, expect, it } from 'vitest'

import { gridPlace } from './gridPlace.ts'

const phoneBases = (place: ReturnType<typeof gridPlace>) =>
  place.className.split(' ').filter((name) => name.startsWith('basis-'))

describe('gridPlace', () => {
  it.each([
    { w: 3, share: 0.25, middle: 0.5 },
    { w: 4, share: 1 / 3, middle: 1 },
    { w: 8, share: 2 / 3, middle: 1 },
    { w: 12, share: 1, middle: 1 },
  ])('gives $w of 12 columns their share of a wide and of a middle row', ({ w, share, middle }) => {
    expect(gridPlace({ w }, 12).style).toEqual({ '--share': share, '--middle-share': middle })
  })

  it('takes the whole row of a phone, or half of it when compact', () => {
    expect(phoneBases(gridPlace({ w: 3 }, 12))).toEqual(['basis-full'])
    expect(phoneBases(gridPlace({ w: 3 }, 12, true))).toEqual(['basis-[calc(50%-var(--space-6))]'])
  })
})
