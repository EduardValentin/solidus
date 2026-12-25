import type { Drawn } from './drawn.ts'

const STEPS_ABOVE_ZERO = 4
const ROUND_STEPS = [1, 2, 2.5, 5, 10]

/**
 * The scale of bars whose negative values are too small to deserve a guide below zero, such as −42M beside
 * 46B: it ends at the lowest of them. Null when the usual scale does.
 */
export function sliverScale(bars: Drawn[], stacked: boolean): { domain: [number, number]; ticks: number[] } | null {
  const periods = bars[0]?.values.map((_, period) => bars.map((bar) => bar.values[period] ?? 0)) ?? []
  const reach = (side: (value: number) => number) =>
    periods.map((values) => (stacked ? values.reduce((sum, value) => sum + side(value), 0) : side(Math.max(...values.map(side)))))
  const top = Math.max(0, ...reach((value) => Math.max(0, value)))
  const bottom = Math.min(0, ...periods.flatMap((values) =>
    stacked ? [values.reduce((sum, value) => sum + Math.min(0, value), 0)] : values))
  const step = roundStep(top / STEPS_ABOVE_ZERO)
  if (bottom === 0 || top === 0 || -bottom >= step / STEPS_ABOVE_ZERO) return null

  const ticks = Array.from({ length: Math.ceil(top / step) + 1 }, (_, index) => index * step)
  return { domain: [bottom, ticks.at(-1)!], ticks }
}

function roundStep(least: number): number {
  const magnitude = 10 ** Math.floor(Math.log10(least))
  return ROUND_STEPS.find((each) => each * magnitude >= least)! * magnitude
}
