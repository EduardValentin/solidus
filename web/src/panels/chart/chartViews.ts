import { useSyncExternalStore } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { shownPeriodType } from '../../explanations/shownPeriodType.ts'
import { DEFAULT_RANGE, type ChartRange } from './chartRange.ts'

/** What the owner chose for one chart: the keys of the series turned off, and the range. */
export type ChartView = { off: string[]; range: ChartRange; tableOpen?: boolean }

const DEFAULT_VIEW: ChartView = { off: [], range: DEFAULT_RANGE }

// Outside React, so that a view outlives the panels of a closed tab. A reload empties it.
const views = new Map<string, ChartView>()
const listeners = new Set<() => void>()

const viewOf = (key: string) => views.get(key) ?? DEFAULT_VIEW

export const chartViewKey = (data: PanelData) => [data.company, data.panel_id, shownPeriodType(data)].join('/')

export const useChartView = (key: string) => useSyncExternalStore(subscribe, () => viewOf(key))

/** The series that are on, of all a chart can draw: every one when none would be left. */
export function seriesOn(off: string[], all: string[]): string[] {
  const on = all.filter((each) => !off.includes(each))
  return on.length > 0 ? on : all
}

/** Turns a series off or on; the last one that is on stays on. */
export function toggleSeries(key: string, series: string, all: string[]) {
  const on = seriesOn(viewOf(key).off, all)
  const next = on.includes(series) ? on.filter((each) => each !== series) : [...on, series]
  if (next.length > 0) change(key, { off: all.filter((each) => !next.includes(each)) })
}

export const showAllSeries = (key: string) => change(key, { off: [] })

export const chooseRange = (key: string, range: ChartRange) => change(key, { range })

export const toggleTable = (key: string) => change(key, { tableOpen: !viewOf(key).tableOpen })

export function forgetChartViews() {
  views.clear()
  notify()
}

function change(key: string, changes: Partial<ChartView>) {
  views.set(key, { ...viewOf(key), ...changes })
  notify()
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

const notify = () => listeners.forEach((listener) => listener())
