import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusMarker } from './StatusMarker.tsx'

describe('StatusMarker', () => {
  it.each([
    ['ahead', 'Ahead', 'text-gain'],
    ['on_track', 'On track', 'text-gain'],
    ['behind', 'Behind', 'text-loss'],
    ['no_data', 'No data', 'text-quiet'],
  ] as const)('shows %s with its word, cue and colour', (status, word, colour) => {
    render(<StatusMarker status={status} />)

    const marker = screen.getByText(word)
    expect(marker).toHaveClass(colour)
    expect(marker.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
  })
})
