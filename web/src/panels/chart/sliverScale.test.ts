import { describe, expect, it } from 'vitest'

import type { Drawn } from './drawn.ts'
import { sliverScale } from './sliverScale.ts'

const bars = (...series: (number | null)[][]) => series.map((values) => ({ values }) as Drawn)

describe('sliverScale', () => {
  it('ends the axis at a negative value too small for a guide below zero', () => {
    const scale = sliverScale(bars([21_000e6, 20_000e6], [13_000e6, 13_000e6], [-97e6, 2e6]), true)

    expect(scale).toEqual({ domain: [-97e6, 40_000e6], ticks: [0, 10_000e6, 20_000e6, 30_000e6, 40_000e6] })
  })

  it('leaves the usual scale to bars with no negative value, or a large one', () => {
    expect(sliverScale(bars([1, 2]), false)).toBeNull()
    expect(sliverScale(bars([100, -40]), false)).toBeNull()
    expect(sliverScale(bars([null]), false)).toBeNull()
  })
})
