import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { ExplainControl, type ExplainTarget } from './ExplainControl.tsx'
import { explanation, term } from './testing.ts'

const FIGURE: ExplainTarget = {
  kind: 'figure',
  ticker: 'NKE',
  figure: { source: 'metric', name: 'return_on_equity' },
  periodType: 'FY',
}

const open = () => userEvent.click(screen.getByRole('button', { name: 'Explain Return on equity' }))

describe('ExplainControl', () => {
  it('is named after what it explains', () => {
    serve(() => explanation())

    renderWithClient(<ExplainControl label="Return on equity" target={FIGURE} />)

    expect(screen.getByRole('button', { name: 'Explain Return on equity' })).toBeInTheDocument()
    expect(screen.getByRole('button').querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })

  it('reads the explanation only after it is opened', async () => {
    const fetched = serve(() => explanation())
    renderWithClient(<ExplainControl label="Return on equity" target={FIGURE} />)
    expect(fetched).not.toHaveBeenCalled()

    await open()

    expect(await screen.findByRole('heading', { name: 'What it means' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledTimes(1)
  })

  it('opens a dialog named after its target and gives the focus back', async () => {
    serve(() => explanation())
    renderWithClient(<ExplainControl label="Return on equity" target={FIGURE} />)

    await open()
    expect(screen.getByRole('dialog', { name: 'Return on equity' })).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('button', { name: 'Explain Return on equity' })).toHaveFocus()
  })

  it("shows the service's sentence and a retry button when the read fails", async () => {
    let failing = true
    serve(() => (failing ? Response.json({ error: 'NKE is not loaded' }, { status: 404 }) : explanation()))
    renderWithClient(<ExplainControl label="Return on equity" target={FIGURE} />)

    await open()

    expect(await screen.findByRole('alert')).toHaveTextContent('NKE is not loaded')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('heading', { name: 'What it means' })).toBeInTheDocument()
  })

  it('opens a term from the entries of its kind', async () => {
    serve(() => ({ kind: 'panel_type', entries: [term()], more: 0 }))
    renderWithClient(<ExplainControl label="Revenue" target={{ kind: 'term', entryKind: 'panel_type', key: 'line' }} />)

    await userEvent.click(screen.getByRole('button', { name: 'Explain Revenue' }))

    expect(await screen.findByText('A value over time.')).toBeInTheDocument()
  })
})
