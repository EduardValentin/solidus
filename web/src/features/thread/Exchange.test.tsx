import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithRouter } from '../../testing.tsx'
import { Exchange } from './Exchange.tsx'
import { message } from './testing.ts'

describe('Exchange', () => {
  it('shows just one progress cue while the answer is pending', () => {
    renderWithRouter(<Exchange ticker="NKE" message={message(3, 'Why?', 'working', null)} position={0} busy={false} onSent={() => {}} />)

    expect(screen.getByText('Working')).toBeVisible()
    expect(screen.queryByText('The reply is being written.')).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })
})
