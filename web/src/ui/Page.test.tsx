import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BookOpen, ChartColumn } from 'lucide-react'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { Masthead } from './Masthead.tsx'
import { Page, SubjectPicker } from './Page.tsx'

it('uses the menu on narrow screens and carries activity into its links', async () => {
  render(
    <MemoryRouter>
      <Masthead onSkip={vi.fn()} destinations={[{ label: 'Runs', to: '/runs', current: true, activity: 2 }]} />
    </MemoryRouter>,
  )
  const trigger = screen.getByRole('button', { name: 'Menu, Run in progress' })
  await userEvent.click(trigger)
  const dialog = screen.getByRole('dialog', { name: 'Menu' })
  const runs = within(dialog).getByRole('link', { name: 'Runs, 2 waiting or working' })
  expect(runs).toHaveAttribute('aria-current', 'page')
  await userEvent.click(runs)
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})

it('names the page, exposes the current subject and offers search from the picker', async () => {
  const search = vi.fn()
  render(
    <MemoryRouter>
      <Page layout="company" title="QZRX" meta="Quarry Finch Works">
        <SubjectPicker
          current="Overview"
          onSearch={search}
          subjects={[
            { label: 'Overview', icon: ChartColumn, to: '#overview' },
            { label: 'Research', icon: BookOpen, to: '#research' },
          ]}
        />
      </Page>
    </MemoryRouter>,
  )
  expect(document.title).toBe('QZRX · Solidus')
  expect(screen.getByRole('heading', { level: 1 })).toHaveFocus()
  await userEvent.click(screen.getByRole('button', { name: 'Overview' }))
  expect(screen.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
  await userEvent.click(screen.getByRole('button', { name: 'Find a figure' }))
  expect(search).toHaveBeenCalledOnce()
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})
