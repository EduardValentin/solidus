import type { Level } from '../../api/panels.ts'

export const LEVELS: { level: Level; name: string; icon: string }[] = [
  { level: 'glance', name: 'Glance', icon: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z' },
  { level: 'trend', name: 'Trend', icon: 'M4 20V4m0 16h16M8 16l4-6 3 3 5-7' },
  { level: 'all_data', name: 'All data', icon: 'M3 4h18v16H3zM3 10h18M3 15h18M10 4v16' },
]

export const levelIndex = (level: Level) => LEVELS.findIndex((each) => each.level === level)
