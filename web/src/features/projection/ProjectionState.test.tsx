import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ProjectionState } from './ProjectionState.tsx'

const settled = '2026-12-20T12:00:00+00:00'

describe('ProjectionState', () => {
  it.each([
    ['proposed', null, 'Proposed'],
    ['settled', settled, 'Settled on 20 Dec 2026'],
    ['changed_since_settled', settled, 'Changed since it was settled on 20 Dec 2026'],
  ] as const)('says a %s projection is so', (state, settledAt, words) => {
    render(<ProjectionState state={state} settledAt={settledAt} />)

    expect(screen.getByText(words)).toBeInTheDocument()
  })
})
