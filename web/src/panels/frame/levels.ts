import type { Level, PanelData } from '../../api/panels.ts'

export const LEVELS: { level: Level; name: string }[] = [
  { level: 'glance', name: 'Glance' },
  { level: 'trend', name: 'Trend' },
  { level: 'all_data', name: 'All data' },
]

export const levelIndex = (level: Level) => LEVELS.findIndex((each) => each.level === level)

const LATEST_PERIODS = 5

/** The part of a list by period that a level draws: all of it at All data, else the latest five. */
export const periodsAt = <T>(level: Level, byPeriod: T[]) =>
  level === 'all_data' ? byPeriod : byPeriod.slice(-LATEST_PERIODS)

/** A panel's data cut to the periods a level shows. */
export function shownAt(level: Level, data: PanelData): PanelData {
  return {
    ...data,
    periods: periodsAt(level, data.periods),
    series: data.series.map((each) => ({ ...each, points: periodsAt(level, each.points) })),
  }
}
