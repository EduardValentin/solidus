import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Explanation } from './Explanation.tsx'
import { explanation } from './testing.ts'

const headings = () => screen.getAllByRole('heading').map((each) => each.textContent)

describe('Explanation', () => {
  it('shows what it means, why it matters and what to watch out for', () => {
    render(<Explanation explanation={explanation()} />)

    expect(headings()).toEqual([
      'Return on equity',
      'What it means',
      'Why it matters',
      'Watch out',
      'How it was worked out for NKE, FY2026',
      "In NKE's own history",
      'Peers',
    ])
    expect(screen.getByText('Profit earned on the money the owners have in the company.')).toBeInTheDocument()
    expect(screen.getByText('It shows how hard that money works.')).toBeInTheDocument()
    expect(screen.getByText('Buybacks can raise it.')).toBeInTheDocument()
  })

  it('leaves out a part the answer does not hold', () => {
    const entry = { what: 'The company sales.', why_it_matters: null, watch_out: null }

    render(<Explanation explanation={explanation({ entry, formula: null, history: null, peers: [] })} />)

    expect(headings()).toEqual(['Return on equity', 'What it means'])
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('does not repeat the name the place around it gives', () => {
    render(<Explanation explanation={explanation()} named="Return on equity" />)

    expect(headings()).not.toContain('Return on equity')
  })
})
