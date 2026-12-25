import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { panelData, series } from '../testing.ts'
import { DataTable } from './DataTable.tsx'

const headers = () => screen.getAllByRole('columnheader').map((cell) => cell.textContent)
const row = (name: RegExp) =>
  within(screen.getByRole('row', { name }))
    .getAllByRole('cell')
    .map((cell) => cell.textContent)

describe('DataTable', () => {
  it('draws series as rows and periods as columns, newest first, with the unit in the corner', () => {
    render(<DataTable title="Revenue" data={panelData()} />)

    expect(screen.getByRole('region', { name: 'Revenue' })).toHaveAttribute('tabindex', '0')
    expect(headers()).toEqual(['USD millions', 'FY2026', 'FY2025', 'FY2024'])
    expect(row(/Revenue/)).toEqual(['3', '2', '1'])
  })

  it('puts each unit in its row label when they differ, and leaves a missing series out', () => {
    render(
      <DataTable
        title="Revenue"
        data={panelData({
          series: [
            series([1, 2, 3]),
            series([4, 5, 6], { key: 'margin', label: 'Gross margin', unit: 'percent' }),
            series([], { key: 'stores', label: 'Stores', missing: 'NKE reports no stores' }),
          ],
        })}
      />,
    )

    expect(screen.getAllByRole('rowheader').map((cell) => cell.textContent)).toEqual([
      'Revenue (USD millions)',
      'Gross margin (%)',
    ])
    expect(headers()[0]).toBe('Figure')
  })
})
