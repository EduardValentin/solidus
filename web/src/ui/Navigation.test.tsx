import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { Button } from './Button.tsx'
import { Disclosure } from './Disclosure.tsx'
import { Menu } from './Menu.tsx'
import { NavTabs, Tabs } from './Tabs.tsx'
import { ToastProvider, useToast } from './Toast.tsx'

it.each([false, true])('navigates enabled menu rows, selects and dismisses (phone %s)', async (phone) => {
  vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: phone }))
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  )
  const choose = vi.fn()
  render(
    <MemoryRouter>
      <Menu
        title="Actions"
        trigger={<Button>Open</Button>}
        items={[
          { label: 'First', to: '/' },
          { label: 'Unavailable', unavailable: 'Already running', onSelect: choose },
          { label: 'Last', onSelect: choose },
        ]}
      />
    </MemoryRouter>,
  )
  const user = userEvent.setup()
  const trigger = screen.getByRole('button', { name: 'Open' })
  await user.click(trigger)
  const first = await screen.findByRole('link', { name: 'First' })
  first.focus()
  await user.keyboard('{ArrowDown}')
  const unavailable = screen.getByRole('button', { name: 'Unavailable' })
  expect(unavailable).toHaveFocus()
  expect(unavailable).toHaveAccessibleDescription('Already running')
  await user.keyboard('{Enter}')
  expect(choose).not.toHaveBeenCalled()
  await user.keyboard('{ArrowDown}')
  expect(screen.getByRole('button', { name: 'Last' })).toHaveFocus()
  await user.keyboard('{Enter}')
  expect(choose).toHaveBeenCalledOnce()
  await waitFor(() => expect(first).not.toBeInTheDocument())
  await user.click(trigger)
  await user.keyboard('{Escape}')
  await waitFor(() => expect(trigger).toHaveFocus())
})

it('keeps tab form state while switching panels and uses links for routes', async () => {
  function Example() {
    const [value, setValue] = useState('a')
    return (
      <Tabs
        value={value}
        onChange={setValue}
        label="Items"
        items={[
          { value: 'a', label: 'First', content: <input aria-label="Draft" /> },
          { value: 'b', label: 'Last', content: 'Other' },
        ]}
      />
    )
  }
  render(
    <MemoryRouter>
      <Example />
      <NavTabs label="Pages" items={[{ value: 'runs', label: 'Runs', to: '/runs' }]} value="runs" />
    </MemoryRouter>,
  )
  expect(screen.getByRole('link', { name: 'Runs' })).toHaveAttribute('aria-current', 'page')
  await userEvent.type(screen.getByLabelText('Draft'), 'Keep')
  await userEvent.click(screen.getByRole('tab', { name: 'First' }))
  await userEvent.keyboard('{End}{Enter}')
  expect(screen.getByRole('tabpanel')).toHaveTextContent('Other')
  await userEvent.keyboard('{Home}{Enter}')
  expect(screen.getByLabelText('Draft')).toHaveValue('Keep')
})

it('returns from a disclosure to its summary with Escape', async () => {
  render(
    <Disclosure title="More">
      <Button>Inside</Button>
    </Disclosure>,
  )
  const summary = screen.getByText('More')
  await userEvent.click(summary)
  await userEvent.click(screen.getByRole('button', { name: 'Inside' }))
  await userEvent.keyboard('{Escape}')
  expect(summary.closest('summary')).toHaveFocus()
  expect(summary.closest('details')).not.toHaveAttribute('open')
})

it('announces confirmation without stealing focus', async () => {
  function Action() {
    const toast = useToast()
    return <Button onClick={() => toast('Saved')}>Save</Button>
  }
  render(
    <ToastProvider>
      <Action />
    </ToastProvider>,
  )
  const action = screen.getByRole('button', { name: 'Save' })
  await userEvent.click(action)
  expect(await screen.findByText('Saved')).toBeVisible()
  expect(action).toHaveFocus()
})

it('keeps the anchor, focus target and action of a disclosure without content', async () => {
  const request = vi.fn()
  render(<Disclosure id="entry" tabIndex={-1} title="Entry" action={<Button onClick={request}>Judge</Button>} />)
  document.getElementById('entry')!.focus()
  expect(document.getElementById('entry')).toHaveFocus()
  await userEvent.click(screen.getByRole('button', { name: 'Judge' }))
  expect(request).toHaveBeenCalledOnce()
})
