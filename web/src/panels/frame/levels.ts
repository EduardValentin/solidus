import type { Level, PanelData } from '../../api/panels.ts'

export const LEVELS: { level: Level; name: string; icon: string }[] = [
  { level: 'glance', name: 'Glance', icon: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z' },
  { level: 'trend', name: 'Trend', icon: 'M4 20V4m0 16h16M8 16l4-6 3 3 5-7' },
  { level: 'all_data', name: 'All data', icon: 'M3 4h18v16H3zM3 10h18M3 15h18M10 4v16' },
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
