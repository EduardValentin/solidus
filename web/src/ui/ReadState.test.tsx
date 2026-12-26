import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useRef } from 'react'
import { expect, it, vi } from 'vitest'

import { ReadState } from './ReadState.tsx'
import { ShowMore } from './ShowMore.tsx'

it('replaces an empty body on failure and keeps the last successful read during a retry', async () => {
  const refetch = vi.fn()
  const failure = new Error('Offline')
  const view = (data?: number, error: Error | null = null) => (
    <ReadState read={{ data, error, refetch }} what="Counts">
      {(count) => <p>Count {count}</p>}
    </ReadState>
  )
  const { rerender } = render(view())
  expect(screen.getByRole('status')).toHaveTextContent('Loading')
  rerender(view(undefined, failure))
  expect(screen.getByRole('alert')).toHaveTextContent('Counts could not be read: Offline')
  expect(screen.queryByText(/^Count /)).toBeNull()
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(refetch).toHaveBeenCalledOnce()
  rerender(view(0))
  const count = screen.getByText('Count 0')
  rerender(view(0, failure))
  expect(count).toBeVisible()
  expect(screen.getByRole('alert')).toHaveTextContent('Offline')
  rerender(view(1))
  expect(screen.queryByRole('alert')).toBeNull()
  expect(screen.getByText('Count 1')).toBeVisible()
})

it.each([true, false])('recovers focus when the last page arrives unless focus moved (moved %s)', async (moved) => {
  const onMore = vi.fn()
  function List({ more, pending = false }: { more: boolean; pending?: boolean }) {
    const target = useRef<HTMLDivElement>(null)
    return (
      <>
        <div ref={target} tabIndex={-1}>
          Results
        </div>
        <ShowMore more={more} pending={pending} target={target} onMore={onMore}>
          Show more
        </ShowMore>
        <button type="button">Elsewhere</button>
      </>
    )
  }
  const { rerender } = render(<List more />)
  await userEvent.click(screen.getByRole('button', { name: 'Show more' }))
  rerender(<List more pending />)
  await userEvent.click(screen.getByRole('button', { name: 'Show more' }))
  expect(onMore).toHaveBeenCalledOnce()
  rerender(<List more />)
  rerender(<List more pending />)
  if (moved) await userEvent.tab()
  rerender(<List more={false} />)
  expect(screen.getByText(moved ? 'Elsewhere' : 'Results')).toHaveFocus()
})

it('focuses the recovered content on retry, including after a custom skeleton', async () => {
  const view = (error: Error | null, data?: string) => (
    <ReadState read={{ error, data, refetch: vi.fn() }} skeleton={<p>Loading totals</p>}>
      {(text) => <p>{text}</p>}
    </ReadState>
  )
  const { rerender } = render(view(new Error('Offline')))
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
  rerender(view(null))
  expect(screen.getByText('Loading totals')).toBeVisible()
  rerender(view(null, 'Totals'))
  expect(document.activeElement).not.toBe(document.body)
  expect(document.activeElement).toHaveTextContent('Totals')
})
