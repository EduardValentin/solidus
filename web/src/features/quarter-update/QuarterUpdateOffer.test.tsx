import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { QuarterUpdate } from '../../api/quarterUpdate.ts'
import type { Run } from '../../api/runs.ts'
import { notified, renderWithClient, serve } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { QuarterUpdateOffer } from './QuarterUpdateOffer.tsx'
import { notOffered, quarterUpdate } from './testing.ts'

async function show({ preview = quarterUpdate(), active = [] }: { preview?: QuarterUpdate; active?: Run[] | Promise<never> } = {}) {
  serve(async (_, url) => (url.endsWith('/quarter-update') ? preview : { runs: await active, more: 0 }))
  const onToggle = vi.fn()
  const { client } = renderWithClient(<QuarterUpdateOffer ticker="NKE" open={false} onToggle={onToggle} />)
  await waitFor(() => expect(client.getQueryData(['quarter-update', 'NKE'])).toBeDefined())
  if (Array.isArray(active)) await waitFor(() => expect(client.getQueryData(['runs', 'active'])).toBeDefined())
  await notified()
  return { onToggle }
}

describe('QuarterUpdateOffer', () => {
  it('shows nothing when no update is offered', async () => {
    await show({ preview: notOffered })

    expect(screen.queryByRole('button')).toBeNull()
    expect(screen.queryByText(/FY2027Q1/)).toBeNull()
  })

  it('offers the update with its quarter', async () => {
    const { onToggle } = await show()

    const button = await screen.findByRole('button', { name: 'Update for FY2027Q1' })
    expect(button).toHaveAttribute('aria-expanded', 'false')
    expect(screen.getByText('The research can be brought up to FY2027Q1.')).toBeVisible()
    await userEvent.click(button)
    expect(onToggle).toHaveBeenCalledOnce()
  })

  it('is hidden while a run works', async () => {
    await show({ active: [run({ kind: 'close_gaps', status: 'queued' })] })

    expect(screen.queryByRole('button')).toBeNull()
  })

  it('is offered while a run works for another company', async () => {
    await show({ active: [run({ company: 'DECK' })] })

    expect(await screen.findByRole('button', { name: 'Update for FY2027Q1' })).toBeVisible()
  })

  it('is hidden until the working runs are read', async () => {
    await show({ active: new Promise<never>(() => {}) })

    expect(screen.queryByRole('button')).toBeNull()
  })
})
