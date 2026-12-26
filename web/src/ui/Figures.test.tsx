import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { MemoryRouter } from 'react-router'
import { expect, it, vi } from 'vitest'

import { ChartTooltip, Legend, RangeTrigger, type ChartSeries } from './ChartFrame.tsx'
import { DataTable } from './DataTable.tsx'
import { ListRow } from './ListRow.tsx'
import { RowTable } from './RowTable.tsx'
import { Stat, StatStrip } from './Stat.tsx'

const series: ChartSeries[] = [
  { key: 'r', label: 'Revenue', swatch: null },
  { key: 'm', label: 'Margin', swatch: null },
]

it('keeps a series visible and shares inspection values and the range action', async () => {
  const open = vi.fn()
  function Chart() {
    const [hidden, setHidden] = useState<string[]>([])
    return (
      <>
        <Legend series={series} hidden={hidden} onChange={setHidden} />
        <ChartTooltip period="FY2025" values={[{ ...series[1], value: '10%' }]} />
        <RangeTrigger range="FY2025" onOpen={open} />
      </>
    )
  }
  render(<Chart />)
  await userEvent.click(screen.getByRole('button', { name: 'Revenue' }))
  const margin = screen.getByRole('button', { name: 'Margin' })
  await userEvent.click(margin)
  expect(margin).toHaveAttribute('aria-pressed', 'true')
  await userEvent.click(screen.getByRole('button', { name: 'Show all' }))
  expect(screen.getByRole('button', { name: 'Revenue', pressed: true })).toBeVisible()
  expect(screen.getByText('10%')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Chart range FY2025' }))
  expect(open).toHaveBeenCalledOnce()
})

it('distinguishes zero from missing data and keeps row actions independent of links', async () => {
  const open = vi.fn()
  render(
    <MemoryRouter>
      <StatStrip>
        <Stat label="Sales" value="$0" />
        <Stat label="Debt" value={null} onOpen={open} />
      </StatStrip>
      <ul>
        <ListRow title="Example" to="/example" trailing={<button onClick={open}>Remove</button>} />
      </ul>
    </MemoryRouter>,
  )
  expect(screen.getByText('$0')).toBeVisible()
  await userEvent.click(screen.getByRole('button', { name: 'Debt Data gaps' }))
  expect(screen.getByRole('link', { name: 'Example' })).toHaveAttribute('href', '/example')
  await userEvent.click(screen.getByRole('button', { name: 'Remove' }))
  expect(open).toHaveBeenCalledTimes(2)
})

it('names the scroll region and scoped headers and preserves zero', async () => {
  render(
    <DataTable
      caption="Income"
      unit="USD"
      columns={[{ key: 'date', label: '2025' }]}
      rows={[{ key: 'sales', label: 'Sales', values: { date: 0 } }]}
    />,
  )
  await userEvent.tab()
  const region = screen.getByRole('region', { name: 'Income' })
  expect(region).toHaveFocus()
  expect(within(region).getByRole('rowheader', { name: 'Sales' })).toHaveAttribute('scope', 'row')
  expect(within(region).getByRole('columnheader', { name: '2025' })).toHaveAttribute('scope', 'col')
  expect(within(region).getByRole('cell')).toHaveTextContent('0')
})

it('matches values to the key even when headings move', () => {
  render(
    <DataTable
      caption="Results"
      unit="Measure"
      columns={[
        { key: 'last', label: 'Latest' },
        { key: 'first', label: 'Prior' },
      ]}
      rows={[{ key: 'size', label: 'Size', values: { first: '1 USD', last: '2 USD' } }]}
    />,
  )
  expect(screen.getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['2 USD', '1 USD'])
})

it('refuses columns that would overlap in a stacked row', () => {
  expect(() =>
    render(
      <RowTable
        label="Companies"
        columns={[
          { key: 'name', head: 'Name', stacked: 'title' },
          { key: 'status', head: 'Status', stacked: 'beside' },
          { key: 'price', head: 'Price', stacked: 'beside' },
        ]}
        rows={[]}
      />,
    ),
  ).toThrow('Repeated stacked column in Companies')
})
