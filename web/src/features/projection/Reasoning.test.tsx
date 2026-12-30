import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Reasoning } from './Reasoning.tsx'
import { projection } from './testing.ts'

const reasoned = () => {
  const { nodes } = projection()
  return projection({
    lens: 'quality-growth',
    rationale: 'Returns on capital stay high.\n\nContradicts the lens: revenue fell.',
    nodes: nodes.map((each) => (each.name === 'growth' ? { ...each, basis: 'Stores open each year.' } : each)),
  })
}

describe('Reasoning', () => {
  it('shows the lens, the rationale and each basis', () => {
    render(<Reasoning projection={reasoned()} />)

    expect(screen.getByRole('heading', { name: 'Reasoning' })).toBeVisible()
    expect(screen.getByText('Lens: quality-growth')).toBeVisible()
    expect(screen.getByText('Returns on capital stay high.')).toBeVisible()
    expect(screen.getByRole('heading', { name: 'Evidence against the lens' })).toBeVisible()
    expect(screen.getByText('revenue fell.')).toBeVisible()
    expect(screen.getByRole('term')).toHaveTextContent('Growth')
    expect(screen.getByRole('definition')).toHaveTextContent('Stores open each year.')
  })

  it('shows nothing for a projection without a reason', () => {
    const { container } = render(<Reasoning projection={projection()} />)

    expect(container).toBeEmptyDOMElement()
  })
})
