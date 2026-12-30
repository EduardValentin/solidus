import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { BookOpen, ChartColumn } from 'lucide-react'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { Page } from '../../ui/Page.tsx'
import { SubjectPicker } from './CompanyLayout.tsx'

it('names the page, exposes the current subject and offers search from the picker', async () => {
  const search = vi.fn()
  render(
    <MemoryRouter>
      <Page layout="wide" title="QZRX" meta="Quarry Finch Works">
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
  await userEvent.click(screen.getByRole('button', { name: 'Search companies and figures' }))
  expect(search).toHaveBeenCalledOnce()
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
})
