import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { renderWithClient } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { ResearchAction } from './ResearchAction.tsx'
import { serveRuns, startedWith } from './testing.ts'

const SENTENCE =
  'Writes every section and the nine standard judgments. It uses the linked peers, or picks three or four from the annual report when none is linked.'

describe('ResearchAction', () => {
  it('offers research for a loaded company', async () => {
    const fetched = serveRuns()
    const onStarted = vi.fn()
    renderWithClient(<ResearchAction ticker="NKE" researched={false} onStarted={onStarted} />)

    await userEvent.click(await screen.findByRole('button', { name: 'Research this company' }))
    expect(screen.getByRole('dialog', { name: 'Research this company' })).toHaveTextContent(SENTENCE)
    expect(startedWith(fetched)).toEqual([])
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(15))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await vi.waitFor(() => expect(onStarted).toHaveBeenCalledWith(expect.objectContaining({ id: 9 })))
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(startedWith(fetched)).toEqual([
      ['/api/runs', { kind: 'research', company: 'NKE', request: {}, budget_usd: 15 }],
    ])
  })

  it('offers research again for a researched one', async () => {
    serveRuns()
    renderWithClient(<ResearchAction ticker="NKE" researched />)

    await userEvent.click(await screen.findByRole('button', { name: 'Research again' }))

    expect(screen.getByRole('dialog', { name: 'Research again' })).toHaveTextContent(SENTENCE)
  })

  it.each(['research', 'judgment'])('is disabled while a run works, %s', async (kind) => {
    serveRuns([run({ kind, status: 'queued' })])
    renderWithClient(<ResearchAction ticker="NKE" researched />)
    const button = screen.getByRole('button', { name: 'Research again' })

    await vi.waitFor(() => expect(button).toHaveAccessibleDescription('A run is working for this company'))
    expect(button).toHaveAttribute('aria-disabled', 'true')
    await userEvent.click(button)

    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it("stays offered while another kind of run or another company's works", async () => {
    const fetched = serveRuns([run({ kind: 'close_gaps' }), run({ id: 8, kind: 'research', company: 'LULU' })])
    renderWithClient(<ResearchAction ticker="NKE" researched />)
    const button = screen.getByRole('button', { name: 'Research again' })

    await vi.waitFor(() => expect(button).not.toHaveAttribute('aria-disabled', 'true'))
    expect(fetched).toHaveBeenCalled()
    expect(screen.queryByText('A run is working for this company')).toBeNull()
  })
})
