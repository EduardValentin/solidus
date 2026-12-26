import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { useProjection } from '../../api/projections.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { ProjectionTable } from './ProjectionTable.tsx'
import { projection, valuedCase } from './testing.ts'

afterEach(() => vi.unstubAllGlobals())

function StoredTable() {
  const { data } = useProjection('NKE')
  return data ? <ProjectionTable projection={data} case="base" /> : null
}

const changed = () => projection({ cases: [valuedCase('bull'), valuedCase('base', 90_000_000_000), valuedCase('bear')] })

async function show(save: () => unknown = changed) {
  const sent: string[] = []
  let stored = projection()
  serve(async (method, _url, body) => {
    if (method === 'GET') return stored
    sent.push(body!)
    const answered = await save()
    if (!(answered instanceof Response)) stored = answered as typeof stored
    return answered
  })
  renderWithRouter(<StoredTable />)
  await screen.findByRole('table')
  return sent
}

const button = () => screen.getByRole('button', { name: 'Growth, FY2027: 3.0%' })
const field = () => screen.getByRole('textbox', { name: 'Growth, FY2027' })
const row = (name: string) => within(document.getElementById(`row-${name}`)!.closest('tr')!)

async function type(entry: string) {
  button().focus()
  await userEvent.keyboard('{Enter}')
  await userEvent.clear(field())
  await userEvent.type(field(), `${entry}{Enter}`)
}

const refusal = () =>
  Response.json({ error: 'refused', reasons: ['growth is too high', 'revenue would be negative'] }, { status: 422 })

describe('AssumptionCell', () => {
  it('Enter opens the field and Enter saves one entry', async () => {
    const sent = await show()
    button().focus()

    await userEvent.keyboard('{Enter}')

    expect(field()).toHaveFocus()
    expect(field()).toHaveValue('3')
    expect(field()).toHaveAccessibleDescription('percent')

    await userEvent.clear(field())
    await userEvent.type(field(), '4.5{Enter}')

    expect(await screen.findByRole('button', { name: 'Growth, FY2027: 3.0%' })).toHaveFocus()
    expect(sent.map((body) => JSON.parse(body))).toEqual([
      { values: [{ node: 'growth', fiscal_year: 2027, value: 4.5 }] },
    ])
    expect(row('revenue').getByText('90,000')).toBeInTheDocument()
  })

  it('reads saving while it waits, changes no figure and sends once', async () => {
    let answer!: (value: unknown) => void
    const sent = await show(() => new Promise((resolve) => (answer = resolve)))

    await type('4.5')
    await userEvent.keyboard('{Enter}')

    expect(screen.getByRole('status')).toHaveTextContent('saving')
    expect(field()).toHaveFocus()
    expect(row('revenue').getByText('48,000')).toBeInTheDocument()
    expect(sent).toHaveLength(1)

    answer(changed())

    expect(await screen.findByRole('button', { name: 'Growth, FY2027: 3.0%' })).toHaveFocus()
  })

  it('leaves focus where the owner moved it while saving', async () => {
    let answer!: (value: unknown) => void
    await show(() => new Promise((resolve) => (answer = resolve)))

    await type('4.5')
    await userEvent.tab()
    const moved = document.activeElement
    answer(changed())

    await screen.findByRole('button', { name: 'Growth, FY2027: 3.0%' })
    expect(moved).toHaveFocus()
  })

  it('Escape cancels and returns focus', async () => {
    const sent = await show()
    await userEvent.click(button())
    await userEvent.type(field(), '9')

    await userEvent.keyboard('{Escape}')

    expect(button()).toHaveFocus()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it('keeps the typed entry when the owner tabs away', async () => {
    const sent = await show()
    await userEvent.click(button())
    await userEvent.type(field(), '9')

    await userEvent.tab()

    expect(field()).toHaveValue('39')
    expect(sent).toEqual([])
  })

  it('closes on an unchanged value and sends nothing', async () => {
    const sent = await show()

    await type('3')

    expect(button()).toHaveFocus()
    expect(sent).toEqual([])
  })

  it('a refused edit keeps the old value and shows the reasons', async () => {
    await show(refusal)

    await type('400')

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This value is not allowed: growth is too high; revenue would be negative',
    )
    expect(field()).toHaveValue('400')
    expect(field()).toHaveFocus()
    expect(field()).toBeInvalid()
    expect(field()).toHaveAccessibleDescription(/This value is not allowed/)
    expect(screen.getByText('Stored: 3')).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')

    expect(button()).toHaveFocus()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('a failed save says it could not be saved', async () => {
    await show(() => Response.json({ error: 'broken' }, { status: 500 }))

    await type('4')

    expect(await screen.findByRole('alert')).toHaveTextContent('This could not be saved. Try again.')
    expect(field()).toHaveValue('4')
    expect(screen.getByText('Stored: 3')).toBeInTheDocument()
  })

  it('a computed figure cannot be edited and says why', async () => {
    await show()

    for (const name of ['gross_profit', 'eps']) {
      expect(row(name).queryByRole('button', { name: /FY20/ })).not.toBeInTheDocument()
    }
    expect(row('growth').getAllByRole('button')).toHaveLength(5)

    await userEvent.click(screen.getByRole('button', { name: 'Explain Gross profit' }))

    expect(screen.getByRole('dialog')).toHaveTextContent('Computed from other figures')
  })

  it.each(['', 'ten', '1,000', 'Infinity'])('an entry that is not a number is not sent: "%s"', async (entry) => {
    const sent = await show()
    await userEvent.click(button())
    await userEvent.clear(field())

    await userEvent.type(field(), `${entry}{Enter}`)

    expect(screen.getByRole('alert')).toHaveTextContent('Enter a number.')
    expect(field()).toBeInvalid()
    expect(sent).toEqual([])
  })

  it('asks for US dollars, not millions', async () => {
    renderWithRouter(
      <ProjectionTable
        projection={projection({
          nodes: [{ ...projection().nodes[2], name: 'capex', label: 'Capex', unit: 'USD' }],
          cases: [{ ...valuedCase('base'), values: { capex: [1_500_000_000, 1, 1, 1, 1] } }],
        })}
        case="base"
      />,
    )

    await userEvent.click(screen.getByRole('button', { name: /^Capex, FY2027/ }))

    const capex = screen.getByRole('textbox', { name: 'Capex, FY2027' })
    expect(capex).toHaveValue('1500000000')
    expect(capex).toHaveAccessibleDescription('US dollars')
  })
})
