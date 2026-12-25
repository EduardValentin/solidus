import { act, createEvent, fireEvent, render, screen } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useRowDrag } from './useRowDrag.ts'

const IDS = [1, 2, 3, 4]
const ROW = 50
const PITCH = 60

const onPickUp = vi.fn()
const onDrop = vi.fn()

function List() {
  const { list, dragged, handleProps } = useRowDrag({ onPickUp, onDrop })
  return createElement(
    'ol',
    { ref: list, 'data-dragged': JSON.stringify(dragged) },
    IDS.map((id) =>
      createElement('li', { key: id }, createElement('button', handleProps(id), `handle ${id}`)),
    ),
  )
}

const handle = (id: number) => screen.getByRole('button', { name: `handle ${id}` })
const dragged = () => JSON.parse(screen.getByRole('list').dataset.dragged!)
const at = (clientY: number, pointerType = 'mouse') => ({
  pointerId: 1,
  isPrimary: true,
  button: 0,
  pointerType,
  clientY,
})

/** Whether the browser may still scroll with a touch that moves now. */
function scrolls(id: number) {
  const move = createEvent.touchMove(handle(id), { cancelable: true })
  fireEvent(handle(id), move)
  return !move.defaultPrevented
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(ROW)
  vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
    return [...this.parentElement!.children].indexOf(this) * PITCH
  })
  render(createElement(List))
})

afterEach(() => {
  vi.restoreAllMocks()
  onPickUp.mockReset()
  onDrop.mockReset()
})

describe('useRowDrag', () => {
  it('drops at the row under the middle', () => {
    fireEvent.pointerDown(handle(1), at(10))
    expect(onPickUp).toHaveBeenCalledWith(1)

    fireEvent.pointerMove(handle(1), at(10 + 84))
    expect(dragged()).toEqual({ id: 1, offset: 84, to: 1 })
    fireEvent.pointerMove(handle(1), at(10 + 86))
    expect(dragged()).toEqual({ id: 1, offset: 86, to: 2 })

    fireEvent.pointerUp(handle(1), at(10 + 86))
    expect(onDrop).toHaveBeenCalledExactlyOnceWith(1, 2)
    expect(dragged()).toBeNull()
  })

  it('stops at both ends of the list', () => {
    fireEvent.pointerDown(handle(2), at(70))
    fireEvent.pointerMove(handle(2), at(2000))
    expect(dragged().to).toBe(3)
    fireEvent.pointerMove(handle(2), at(-2000))
    expect(dragged().to).toBe(0)
  })

  it('keeps the row under the pointer when the page scrolls below it', () => {
    fireEvent.pointerDown(handle(1), at(10))
    vi.spyOn(screen.getByRole('list'), 'getBoundingClientRect').mockReturnValue({ top: -60 } as DOMRect)
    fireEvent.pointerMove(handle(1), at(10))

    expect(dragged()).toEqual({ id: 1, offset: 60, to: 1 })
  })

  it('drops nothing when the row was not moved', () => {
    fireEvent.pointerDown(handle(1), at(10))
    fireEvent.pointerMove(handle(1), at(14))
    fireEvent.pointerUp(handle(1), at(14))

    expect(onDrop).not.toHaveBeenCalled()
  })

  it('scrolls when a touch moves before it is held', () => {
    fireEvent.pointerDown(handle(1), at(10, 'touch'))
    expect(scrolls(1)).toBe(true)
    fireEvent.pointerMove(handle(1), at(16, 'touch'))
    act(() => vi.advanceTimersByTime(1000))
    fireEvent.pointerMove(handle(1), at(120, 'touch'))

    expect(scrolls(1)).toBe(true)
    expect(onPickUp).not.toHaveBeenCalled()
    expect(dragged()).toBeNull()
  })

  it('picks the row up when a touch is held, and stops the scrolling and the menu', () => {
    expect(fireEvent.contextMenu(handle(1))).toBe(true)

    fireEvent.pointerDown(handle(1), at(10, 'touch'))
    fireEvent.pointerMove(handle(1), at(15, 'touch'))
    act(() => vi.advanceTimersByTime(259))
    expect(onPickUp).not.toHaveBeenCalled()
    act(() => vi.advanceTimersByTime(1))
    expect(onPickUp).toHaveBeenCalledWith(1)

    expect(scrolls(1)).toBe(false)
    expect(fireEvent.contextMenu(handle(1))).toBe(false)
    fireEvent.pointerMove(handle(1), at(10 + 60, 'touch'))
    fireEvent.pointerUp(handle(1), at(10 + 60, 'touch'))
    expect(onDrop).toHaveBeenCalledExactlyOnceWith(1, 1)
    expect(scrolls(1)).toBe(true)
  })

  it('cancels with Escape', () => {
    fireEvent.pointerDown(handle(1), at(10))
    fireEvent.pointerMove(handle(1), at(100))
    fireEvent.keyDown(document.body, { key: 'Escape' })
    expect(dragged()).toBeNull()

    fireEvent.pointerUp(handle(1), at(100))
    expect(onDrop).not.toHaveBeenCalled()
  })

  it('cancels when the browser takes the pointer', () => {
    fireEvent.pointerDown(handle(1), at(10))
    fireEvent.pointerMove(handle(1), at(100))
    fireEvent.pointerCancel(handle(1), at(100))
    fireEvent.pointerUp(handle(1), at(100))

    expect(dragged()).toBeNull()
    expect(onDrop).not.toHaveBeenCalled()
  })

  it('starts with the main button only', () => {
    fireEvent.pointerDown(handle(1), { ...at(10), button: 2 })
    expect(onPickUp).not.toHaveBeenCalled()
  })
})
