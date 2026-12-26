import { screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../testing.tsx'
import { Shell } from './Shell.tsx'
import { run } from '../features/runs/testing.ts'

function show(runs: ReturnType<typeof run>[]) {
  const fetched = serve(() => ({ runs, more: 0 }))
  renderWithClient(
    <MemoryRouter>
      <Shell />
    </MemoryRouter>,
  )
  return fetched
}

describe('RunsLink', () => {
  it('carries no mark when nothing works', async () => {
    const fetched = show([])

    await waitFor(() => expect(fetched).toHaveBeenCalledWith('/api/runs?active=true&limit=100', expect.anything()))

    const link = screen.getByRole('link', { name: 'Runs' })
    expect(link).toHaveAttribute('href', '/runs')
    expect(link.querySelector('[data-activity]')).toBeNull()
  })

  it('says how many runs work', async () => {
    show([run(), run({ id: 8, status: 'queued', status_label: 'waiting' })])

    const link = await screen.findByRole('link', { name: 'Runs, 2 waiting or working' })
    expect(link.querySelector('[data-activity]')).toHaveAttribute('aria-hidden', 'true')
  })
})
