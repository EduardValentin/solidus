import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { panelData, series } from '../testing.ts'
import { Glance } from './Glance.tsx'

describe('Glance', () => {
  it('shows the figure, its change and bars', () => {
    const { container } = render(<Glance title="Revenue" data={panelData()} />)

    expect(container).toHaveTextContent('$46.4B')
    expect(screen.getByText('Up 0.2% vs FY2025')).toHaveClass('text-fine')
    expect(container.querySelectorAll('rect')).toHaveLength(3)
    expect(container.querySelector('[data-chart]')).not.toBeNull()
  })

  it('puts a label that differs from the title in front of the change', () => {
    const headline = { ...panelData().headline!, label: 'Wholesale', unit: 'percent', value: 58.4 }
    render(<Glance title="Channels" data={panelData({ headline: { ...headline, previous: 57.8, change_pct: null } })} />)

    expect(screen.getByText('Wholesale, up from 57.8% in FY2025')).toHaveClass('text-fine')
  })

  it('shows the number of rows without a headline', () => {
    const { container, rerender } = render(
      <Glance title="Revenue" data={panelData({ headline: null, series: [series([1]), series([2])] })} />,
    )
    expect(screen.getByText('2 rows')).toBeInTheDocument()
    expect(container.querySelector('rect')).toBeNull()

    const table = { name: 't', title: 'T', columns: ['a'], rows: [{ figure: null, cells: [] }], preview_rows: [], notes: [] }
    rerender(<Glance title="Revenue" data={panelData({ headline: null, series: [], table })} />)
    expect(screen.getByText('1 row')).toBeInTheDocument()
  })
})
