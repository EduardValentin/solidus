import type { Layout, Panel, PeriodType, Tab } from '../../api/panels.ts'
import { calendarDay } from '../../ui/format.ts'

type Latest = Layout['latest_periods']

export const followsSwitch = (panels: Panel[]) => panels.some((panel) => panel.basis === 'switches')

const all = (panels: Panel[], basis: Panel['basis']) => panels.every((panel) => panel.basis === basis)

/** What a tab says in place of the period switch, or null for one with nothing to say it about. */
export function basisWords(panels: Panel[]): string | null {
  if (panels.length === 0) return null
  if (all(panels, 'trades')) return 'Reported trades'
  if (all(panels, 'annual')) return 'Annual only'
  return 'Periods as filed'
}

/** The periods a tab shows, beside its heading. */
export function periodWords(tab: Tab, panels: Panel[], periodType: PeriodType, latest: Latest): string | null {
  if (panels.length === 0) return null
  if (followsSwitch(panels)) return datedWords(latest, periodType)
  if (all(panels, 'trades')) return 'Open market'
  if (!all(panels, 'annual')) return 'Annual and quarterly'
  return tab === 'peers' ? 'Latest fiscal years' : datedWords(latest, 'FY')
}

function datedWords(latest: Latest, periodType: PeriodType) {
  const period = latest[periodType]
  if (!period) return null
  if (!period.period_end) return period.label
  return `${period.label} · ${periodType === 'FY' ? 'Year ended' : 'Ended'} ${calendarDay(period.period_end)}`
}
