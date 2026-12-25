import { act, renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { layout } from './testing.ts'
import { useArrangementDraft, type ArrangementDraft } from './useArrangementDraft.ts'

function open() {
  const { result, rerender } = renderHook(({ read }) => useArrangementDraft(read), {
    initialProps: { read: layout() },
  })
  const change = (make: (draft: ArrangementDraft) => void) => act(() => make(result.current))
  const shown = () => result.current.shown.map(({ id }) => id)
  const hidden = () => result.current.hidden.map(({ id }) => id)
  return { result, rerender, change, shown, hidden }
}

const NOTHING = { arrangement: null, removed: [] }

describe('useArrangementDraft', () => {
  it('moves a panel and makes room', () => {
    const { result, change, shown } = open()

    change((draft) => draft.move(9, 0))
    expect(shown()).toEqual([9, 2, 1, 3])

    change((draft) => draft.move(2, 3))
    expect(shown()).toEqual([9, 1, 3, 2])
    expect(result.current.changes()).toEqual({ arrangement: { order: [9, 1, 3, 2] }, removed: [] })
  })

  it('reports only what changed', () => {
    const { result, change } = open()
    expect(result.current.changes()).toEqual(NOTHING)

    change((draft) => draft.setLevel(1, 'glance'))
    change((draft) => draft.rename(1, 'Sales'))
    change((draft) => draft.rename(3, 'Returns'))
    change((draft) => draft.hide(2))

    expect(result.current.changes()).toEqual({
      arrangement: {
        panels: [
          { panel_id: 1, level: 'glance', title: 'Sales' },
          { panel_id: 2, hidden: true },
        ],
      },
      removed: [],
    })
  })

  it('reports nothing when a change is undone by hand', () => {
    const { result, change } = open()

    change((draft) => draft.move(2, 2))
    change((draft) => draft.move(2, 0))
    change((draft) => draft.setLevel(3, 'glance'))
    change((draft) => draft.setLevel(3, 'trend'))
    change((draft) => draft.restore(4))
    change((draft) => draft.hide(4))

    expect(result.current.changes()).toEqual(NOTHING)
  })

  it('restores a hidden panel last, named by its key, and sends the order', () => {
    const { result, change, shown, hidden } = open()

    change((draft) => draft.restore(4))

    expect(shown()).toEqual([2, 1, 3, 9, 4])
    expect(hidden()).toEqual([])
    expect(result.current.shown.at(-1)).toMatchObject({ title: 'balance', level: 'glance' })
    expect(result.current.changes()).toEqual({
      arrangement: { order: [2, 1, 3, 9, 4], panels: [{ panel_id: 4, hidden: false }] },
      removed: [],
    })
  })

  it("lists the company's own deleted panels apart, without their other changes", () => {
    const { result, change, shown } = open()

    change((draft) => draft.rename(9, 'Shops'))
    change((draft) => draft.remove(9))

    expect(shown()).toEqual([2, 1, 3])
    expect(result.current.changes()).toEqual({ arrangement: null, removed: [9] })
  })

  it('reset returns the default order and levels and keeps titles', () => {
    const { result, change, shown, hidden } = open()

    change((draft) => draft.rename(1, 'Sales'))
    change((draft) => draft.move(9, 0))
    change((draft) => draft.reset())

    expect(shown()).toEqual([1, 2, 3, 9])
    expect(hidden()).toEqual([4])
    expect(result.current.shown[0]).toMatchObject({ title: 'Sales', level: 'trend' })
    expect(result.current.hidden[0].level).toBe('trend')
    expect(result.current.changes()).toEqual({
      arrangement: { reset: true, panels: [{ panel_id: 1, title: 'Sales' }] },
      removed: [],
    })
  })

  it('sends the reset with the changes made after it', () => {
    const { result, change } = open()

    change((draft) => draft.reset())
    change((draft) => draft.setLevel(1, 'all_data'))
    change((draft) => draft.move(3, 0))

    expect(result.current.changes()).toEqual({
      arrangement: { reset: true, order: [3, 1, 2, 9], panels: [{ panel_id: 1, level: 'all_data' }] },
      removed: [],
    })
  })

  it('compares with what was saved once the changes are stored, a reset included', () => {
    const { result, change } = open()
    change((draft) => draft.rename(1, 'Sales'))
    change((draft) => draft.hide(2))
    change((draft) => draft.reset())

    change((draft) => draft.markSaved())
    expect(result.current.changes()).toEqual(NOTHING)

    change((draft) => draft.rename(1, 'Revenue'))
    change((draft) => draft.setLevel(1, 'all_data'))
    change((draft) => draft.restore(2))
    expect(result.current.changes().arrangement).toEqual({
      order: [1, 3, 9, 2],
      panels: [
        { panel_id: 1, level: 'all_data', title: 'Revenue' },
        { panel_id: 2, hidden: false },
      ],
    })
  })

  it('keeps the draft when the layout is read again', () => {
    const { result, rerender, change, shown } = open()
    change((draft) => draft.move(9, 0))

    rerender({ read: { ...layout(), panels: [] } })

    expect(shown()).toEqual([9, 2, 1, 3])
    expect(result.current.changes().arrangement).toEqual({ order: [9, 2, 1, 3] })
  })
})
