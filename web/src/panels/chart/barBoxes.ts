import type { Drawn } from './drawn.ts'
import type { Box } from './placeLabels.ts'
import { isColumn } from './shapes.tsx'

const BAR_GAP = 2
const LONE_SHARE = 0.59
const GROUP_SHARE = 0.78

const shareOfSlot = (across: number) => (across === 1 ? LONE_SHARE : GROUP_SHARE)
const barsAcross = (bars: number, stacked: boolean) => (stacked ? 1 : Math.max(1, bars))

/** The spacing a Recharts chart takes for these bars. */
export function barSpacing(drawn: Drawn[], stacked = false) {
  const across = barsAcross(drawn.filter(isColumn).length, stacked)
  return { barGap: BAR_GAP, barCategoryGap: `${50 * (1 - shareOfSlot(across))}%` }
}

/** Where the chart draws each bar, by series and period, so that labels can keep clear of them. */
export function barBoxes(
  bars: Drawn[],
  stacked: boolean,
  at: { x: (period: number) => number; y: (value: number) => number; slot: number },
): (Box | null)[][] {
  const across = barsAcross(bars.length, stacked)
  const whole = at.slot * shareOfSlot(across)
  const size = (whole - (across - 1) * BAR_GAP) / across
  const reached = new Map<string, number>()

  return bars.map((bar, place) =>
    bar.values.map((value, period) => {
      if (value === null) return null
      const stack = `${period}${value < 0 ? '−' : '+'}`
      const from = stacked ? (reached.get(stack) ?? 0) : 0
      reached.set(stack, from + value)
      const left = at.x(period) - whole / 2 + (stacked ? 0 : place * (size + BAR_GAP))
      const [top, bottom] = [at.y(from), at.y(from + value)].sort((one, other) => one - other)
      return { left, right: left + size, top, bottom }
    }),
  )
}
