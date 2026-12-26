import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithRouter } from '../../testing.tsx'
import { Exchange } from './Exchange.tsx'
import { message } from './testing.ts'

describe('Exchange', () => {
  it('links a reply to its run', () => {
    renderWithRouter(<Exchange ticker="NKE" message={message(3, 'Why?')} position={0} busy={false} onSent={() => {}} />)

    expect(screen.getByRole('link', { name: 'View run' })).toHaveAttribute('href', '/runs?run=103')
  })
})
