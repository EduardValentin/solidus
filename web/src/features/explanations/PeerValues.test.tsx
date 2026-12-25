import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { PeerValues } from './PeerValues.tsx'
import { peer } from './testing.ts'

describe('PeerValues', () => {
  it('lists each peer with its value or the reason', () => {
    const unloaded = peer({
      company: 'LULU',
      name: 'lululemon',
      value: null,
      fiscal_year: null,
      text: null,
      missing: 'LULU is not loaded',
    })

    render(<PeerValues unit="USD" peers={[peer({ text: '4,986' }), unloaded]} />)

    expect(screen.getAllByRole('row').map((row) => row.textContent)).toEqual([
      'PeerValue',
      'Deckers Outdoor (DECK)4,986 USD millions (FY2025)',
      'lululemon (LULU)LULU is not loaded',
    ])
  })
})
