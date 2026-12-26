import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { kinds, serveRuns, startedWith } from './testing.ts'

describe('JudgeAction', () => {
  it('starts a judgment run with the target', async () => {
    const fetched = serveRuns()
    const onStarted = vi.fn()
    renderWithClient(<JudgeAction ticker="NKE" target="panel:7" title="Revenue" exists={false} onStarted={onStarted} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Judge this' }))
    expect(screen.getByRole('dialog', { name: 'Judge this' })).toHaveTextContent(
      'Judges Revenue from the stored figures and documents.',
    )
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(2))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await vi.waitFor(() => expect(onStarted).toHaveBeenCalled())
    expect(startedWith(fetched)).toEqual([
      ['/api/runs', { kind: 'judgment', company: 'NKE', request: { target: 'panel:7' }, budget_usd: 2 }],
    ])
  })

  it('offers to judge again where a judgment exists, and names a target with no title', async () => {
    serveRuns()
    renderWithClient(<JudgeAction ticker="NKE" target="line:metric:roic_pct" exists />)

    await userEvent.click(await screen.findByRole('button', { name: 'Judge again' }))

    expect(screen.getByRole('dialog', { name: 'Judge again' })).toHaveTextContent(
      'Judges line:metric:roic_pct from the stored figures and documents.',
    )
  })

  it('is disabled while a run works, and says why', async () => {
    serveRuns([run({ kind: 'judgment' })])
    renderWithClient(<JudgeAction ticker="NKE" target="panel:7" exists={false} />)
    const button = screen.getByRole('button', { name: 'Judge this' })

    await vi.waitFor(() => expect(button).toHaveAccessibleDescription('A run is working for this company'))
    expect(screen.getByText('A run is working for this company')).toBeVisible()
    await userEvent.click(button)

    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('adds no line to a panel title row while a run works, and still says why to a screen reader', async () => {
    serveRuns([run({ kind: 'judgment' })])
    renderWithClient(<JudgeAction ticker="NKE" target="panel:7" exists={false} plain />)
    const button = screen.getByRole('button', { name: 'Judge this' })

    await vi.waitFor(() => expect(button).toHaveAccessibleDescription('A run is working for this company'))

    expect(screen.getByText('A run is working for this company')).not.toBeVisible()
  })

  it("shows the service's reasons when the start is refused", async () => {
    serve((method, url) => {
      if (method === 'POST') {
        return Response.json({ error: 'refused', reasons: ['a run is already queued'] }, { status: 422 })
      }
      return url.includes('/run-kinds') ? kinds : { runs: [], more: 0 }
    })
    renderWithClient(<JudgeAction ticker="NKE" target="panel:7" exists={false} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Judge this' }))
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(2))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('a run is already queued')
  })
})
