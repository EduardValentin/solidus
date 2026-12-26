import type { PanelData } from '../../api/panels.ts'
import type { Drawn } from './drawn.ts'

type Period = PanelData['periods'][number]

const QUARTERS_IN_A_YEAR = 4

const placeInTime = ({ fiscal_year, fiscal_quarter }: Period) =>
  fiscal_quarter === null ? fiscal_year : fiscal_year * QUARTERS_IN_A_YEAR + fiscal_quarter

const followsOn = (period: Period, before: Period) =>
  !period.after_transition && placeInTime(period) - placeInTime(before) === 1

/** What a chart puts along its axis: the place of each period, and null where periods are missing between two. */
export function slotsOf(periods: Period[]): (number | null)[] {
  return periods.flatMap((period, index) =>
    index === 0 || followsOn(period, periods[index - 1]) ? [index] : [null, index],
  )
}

/** The periods and values of a chart with an empty slot at every break. */
export function withBreaks(periods: Period[], drawn: Drawn[]) {
  const slots = slotsOf(periods)
  return {
    periods: slots.map((index, slot) => (index === null ? breakBefore(periods[slots[slot + 1]!]) : periods[index])),
    drawn: drawn.map((each) => ({ ...each, values: slots.map((index) => (index === null ? null : each.values[index])) })),
    breaks: slots.map((index) => index === null),
  }
}

const breakBefore = (next: Period): Period => ({ ...next, label: `break before ${next.label}`, period_end: null })

/** What a chart's breaks stand for, such as `FY2016 – FY2021` or a transition period between two year ends. */
export function missingWords(periods: Period[]): string {
  return periods
    .slice(1)
    .flatMap((period, index) => {
      const before = periods[index]
      if (followsOn(period, before)) return []
      if (period.after_transition) return [`the transition period ${period.after_transition}`]
      const ends = new Set([labelAt(placeInTime(before) + 1, period), labelAt(placeInTime(period) - 1, period)])
      return [[...ends].join(' – ')]
    })
    .join(', ')
}

function labelAt(place: number, { fiscal_quarter }: Period) {
  if (fiscal_quarter === null) return `FY${place}`
  const year = Math.floor((place - 1) / QUARTERS_IN_A_YEAR)
  return `FY${year} Q${place - year * QUARTERS_IN_A_YEAR}`
}
