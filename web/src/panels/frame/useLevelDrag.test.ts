import { fireEvent, render, screen } from '@testing-library/react'
import { createElement } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { Level } from '../../api/panels.ts'
import { useLevelDrag } from './useLevelDrag.ts'

function Plot({ level, choose }: { level: Level; choose: (level: Level) => void }) {
  return createElement(
    'div',
    useLevelDrag(level, choose),
    createElement('div', { 'data-chart': true }, 'plot'),
    createElement('p', null, 'table'),
  )
}

function drag(level: Level, dx: number, dy = 0, on = 'plot') {
  const choose = vi.fn()
  const view = render(createElement(Plot, { level, choose }))
  const target = screen.getByText(on)
  const from = { pointerId: 1, isPrimary: true, button: 0, clientX: 200, clientY: 200 }
  fireEvent.pointerDown(target, from)
  fireEvent.pointerUp(target, { ...from, clientX: 200 + dx, clientY: 200 + dy })
  view.unmount()
  return choose.mock.calls.flat()
}

describe('useLevelDrag', () => {
  it('moves one level right and left', () => {
    expect(drag('trend', 41)).toEqual(['all_data'])
    expect(drag('trend', -300)).toEqual(['glance'])
  })

  it('ignores a vertical drag and a short one', () => {
    expect(drag('trend', 0, 120)).toEqual([])
    expect(drag('trend', 90, 60)).toEqual([])
    expect(drag('trend', 40)).toEqual([])
  })

  it('stops at both ends', () => {
    expect(drag('all_data', 90)).toEqual([])
    expect(drag('glance', -90)).toEqual([])
  })

  it('does nothing when the pointer is cancelled', () => {
    const choose = vi.fn()
    render(createElement(Plot, { level: 'trend', choose }))
    const from = { pointerId: 1, isPrimary: true, button: 0, clientX: 200, clientY: 200 }

    fireEvent.pointerDown(screen.getByText('plot'), from)
    fireEvent.pointerCancel(screen.getByText('plot'), from)
    fireEvent.pointerUp(screen.getByText('plot'), { ...from, clientX: 300 })

    expect(choose).not.toHaveBeenCalled()
  })

  it('starts only on a chart', () => {
    expect(drag('trend', 90, 0, 'table')).toEqual([])
  })
})
