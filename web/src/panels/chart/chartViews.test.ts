import { act, renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { chartViewKey, chooseRange, forgetChartViews, showAllSeries, toggleSeries, useChartView } from './chartViews.ts'
import { panelData } from '../testing.ts'

const annual = chartViewKey(panelData())
const both = ['cash', 'debt']
const read = (key: string) => renderHook(() => useChartView(key)).result

describe('the views of the charts', () => {
  it('start with every series and five years', () => {
    expect(read(annual).current).toEqual({ off: [], range: { last: 5 } })
  })

  it('outlive the chart that changed them', () => {
    const { result, unmount } = renderHook(() => useChartView(annual))
    act(() => {
      toggleSeries(annual, 'cash', both)
      chooseRange(annual, 'all')
    })
    expect(result.current).toEqual({ off: ['cash'], range: 'all' })
    unmount()

    expect(read(annual).current).toEqual({ off: ['cash'], range: 'all' })
  })

  it('are kept apart by company, panel and frequency', () => {
    act(() => chooseRange(annual, { last: 1 }))

    for (const other of [{ company: 'KO' }, { panel_id: 8 }, { period_type: 'Q' }]) {
      expect(read(chartViewKey(panelData(other))).current.range).toEqual({ last: 5 })
    }
  })

  it('turn a series off and on, and all of them on', () => {
    const view = read(annual)
    act(() => toggleSeries(annual, 'cash', both))
    act(() => toggleSeries(annual, 'cash', both))
    expect(view.current.off).toEqual([])

    act(() => toggleSeries(annual, 'debt', both))
    act(() => showAllSeries(annual))
    expect(view.current.off).toEqual([])
  })

  it('never turn the last series off', () => {
    const view = read(annual)
    act(() => toggleSeries(annual, 'cash', both))
    act(() => toggleSeries(annual, 'debt', both))
    expect(view.current.off).toEqual(['cash'])
  })

  it('are forgotten together', () => {
    const view = read(annual)
    act(() => chooseRange(annual, 'all'))
    act(() => forgetChartViews())
    expect(view.current.range).toEqual({ last: 5 })
  })
})
