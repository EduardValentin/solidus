import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { TermExplanation } from './TermExplanation.tsx'
import { term } from './testing.ts'

const answer = () => ({ kind: 'panel_type', entries: [term()], more: 0 })

describe('TermExplanation', () => {
  it("shows a panel type's entry", async () => {
    serve(answer)

    renderWithClient(<TermExplanation entryKind="panel_type" entryKey="line" />)

    expect(await screen.findByRole('heading', { name: 'Line chart' })).toBeInTheDocument()
    expect(screen.getByText('A value over time.')).toBeInTheDocument()
    expect(screen.getByText('It shows the direction.')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Watch out' })).not.toBeInTheDocument()
  })

  it('says when there is no entry', async () => {
    serve(answer)

    renderWithClient(<TermExplanation entryKind="panel_type" entryKey="radar" />)

    expect(await screen.findByText('There is no explanation of this yet.')).toBeInTheDocument()
  })
})
