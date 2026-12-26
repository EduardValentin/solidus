import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { panelData, series } from '../testing.ts'
import { Glance } from './Glance.tsx'

describe('Glance', () => {
  it('uses the panel empty check for a named series with no periods', () => {
    const data = panelData({ headline: null, periods: [], series: [series([])] })
    render(<Glance title="Revenue" data={data} />)
    expect(screen.getByText('—')).toBeVisible()
  })

  it('shows the figure, its change and bars', () => {
    const { container } = render(<Glance title="Revenue" data={panelData()} />)

    expect(container).toHaveTextContent('$46.4B')
    expect(screen.getByText('+0.2%').closest('[data-direction]')).toHaveAttribute('data-direction', 'gain')
    expect(container).toHaveTextContent('+0.2% vs FY2025')
    expect(container.querySelectorAll('rect')).toHaveLength(3)
    expect(screen.getByRole('term')).toHaveTextContent('Revenue')
  })

  it('puts a label that differs from the title in front of the change', () => {
    const headline = { ...panelData().headline!, label: 'Wholesale', unit: 'percent', value: 58.4 }
    render(
      <Glance title="Channels" data={panelData({ headline: { ...headline, previous: 57.8, change_pct: null } })} />,
    )

    expect(screen.getByText('↑ from 57.8%').closest('[data-direction]')).toHaveAttribute('data-direction', 'gain')
    expect(screen.getByText('Wholesale').parentElement).toHaveTextContent('Wholesale ↑ from 57.8% · FY2025')
  })

  it.each([
    [-3.4, null, '−3.4%', 'loss'],
    [-0.04, null, '0.0%', 'neutral'],
    [null, 60.1, '↓ from 60.1%', 'loss'],
    [null, 58.41, 'No change', 'neutral'],
  ])('takes a change’s direction from its numbers', (change_pct, previous, words, direction) => {
    const headline = { ...panelData().headline!, unit: 'percent', value: 58.4, previous, change_pct }
    render(<Glance title="Margin" data={panelData({ headline })} />)

    expect(screen.getByText(words).closest('[data-direction]')).toHaveAttribute('data-direction', direction)
  })

  it('uses the lead row without a headline, then the count for a blank row', () => {
    const { container, rerender } = render(
      <Glance title="Revenue" data={panelData({ headline: null, series: [series([1]), series([2])] })} />,
    )
    expect(container).toHaveTextContent('1 Revenue')
    expect(container.querySelector('rect')).toBeNull()

    const table = {
      name: 't',
      title: 'T',
      columns: ['a'],
      rows: [{ figure: null, cells: [] }],
      preview_rows: [],
      notes: [],
    }
    rerender(<Glance title="Revenue" data={panelData({ headline: null, series: [], table })} />)
    expect(screen.getByText('1 row')).toBeInTheDocument()
  })
})
