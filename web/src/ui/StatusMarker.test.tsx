import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusMarker } from './StatusMarker.tsx'

describe('StatusMarker', () => {
  it.each([
    ['ahead', '↑', 'Ahead', 'text-fine'],
    ['on_track', '✓', 'On track', 'text-fine'],
    ['behind', '↓', 'Behind', 'text-concern'],
    ['no_data', '∅', 'No data', 'text-info'],
  ] as const)('shows %s with its word, cue and colour', (status, cue, word, colour) => {
    render(<StatusMarker status={status} />)

    const marker = screen.getByText(word)
    expect(marker).toHaveClass(colour)
    expect(screen.getByText(cue)).toHaveAttribute('aria-hidden', 'true')
  })
})
