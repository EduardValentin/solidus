import { act, fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import type { Level } from '../../api/panels.ts'
import { DetailSlider } from './DetailSlider.tsx'
import { useLevel } from './useLevel.ts'

const slider = () => screen.getByRole<HTMLInputElement>('slider', { name: 'Revenue detail' })
const move = (value: string) => fireEvent.input(slider(), { target: { value } })
const release = () => act(() => void slider().dispatchEvent(new Event('change', { bubbles: true })))

function Stored({ level = 'trend', save }: { level?: Level; save: (level: Level) => Promise<unknown> }) {
  const held = useLevel(level, save)
  return (
    <>
      <DetailSlider title="Revenue" level={held.level} onLevel={held.choose} />
      <p>{held.error}</p>
    </>
  )
}

describe('DetailSlider', () => {
  it('names the level', () => {
    render(<DetailSlider title="Revenue" level="all_data" onLevel={vi.fn()} />)

    expect(slider()).toHaveAttribute('aria-valuetext', 'All data')
    expect(slider().value).toBe('2')
    expect(screen.getByText('All data')).toBeInTheDocument()
  })

  it('saves once on release', () => {
    const save = vi.fn(() => new Promise(() => {}))
    render(<Stored save={save} />)

    move('2')
    move('0')
    expect(slider()).toHaveAttribute('aria-valuetext', 'Glance')
    expect(save).not.toHaveBeenCalled()

    release()
    expect(save).toHaveBeenCalledExactlyOnceWith('glance')
    expect(screen.getByText('Glance')).toBeInTheDocument()
  })

  // jsdom moves no range by key; a key press in a browser fires this input and change pair.
  it('changes with the arrow keys', () => {
    const save = vi.fn(() => new Promise(() => {}))
    render(<Stored save={save} />)

    move('2')
    release()
    move('1')
    release()

    expect(save.mock.calls).toEqual([['all_data'], ['trend']])
    expect(slider().value).toBe('1')
  })

  it('keeps the new level after the save until the stored level says the same', async () => {
    const save = vi.fn(async () => {})
    const { rerender } = render(<Stored save={save} />)

    move('2')
    await act(async () => release())
    expect(slider().value).toBe('2')

    rerender(<Stored level="all_data" save={save} />)
    rerender(<Stored level="glance" save={save} />)
    expect(slider().value).toBe('0')
  })

  it('returns to the stored level when the save fails', async () => {
    render(<Stored save={() => Promise.reject(new Error('the service answered 500; try again'))} />)

    move('2')
    await act(async () => release())

    expect(slider().value).toBe('1')
    expect(slider()).toHaveAttribute('aria-valuetext', 'Trend')
    expect(screen.getByText('The level was not saved: the service answered 500; try again')).toBeInTheDocument()
  })
})
