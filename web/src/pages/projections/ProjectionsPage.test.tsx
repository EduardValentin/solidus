import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { listed, projectionList } from '../../features/projection/testing.ts'
import { renderWithRouter, serve } from '../../testing.tsx'
import { ProjectionsPage } from './ProjectionsPage.tsx'

const openPage = () => renderWithRouter(<ProjectionsPage />, { at: '/projections' })

const asked = (fetched: ReturnType<typeof serve>) => new URL(fetched.mock.lastCall![0], 'http://host').searchParams

const row = () => screen.findByRole('row', { name: /NKE/ })

describe('ProjectionsPage', () => {
  it('lists returns and counts', async () => {
    serve(() => projectionList())
    openPage()

    const cells = within(await row())
      .getAllByRole('cell')
      .map((cell) => cell.textContent)
    expect(cells).toEqual(['+8.4%', 'Proposed', '1', '2', '3', '4'])
    expect(screen.getByRole('status')).toHaveTextContent('1 projection')
  })

  it('counts the chosen case, and reads a case it lacks as a dash', async () => {
    const whole = listed()
    serve(() => projectionList([{ ...whole, cases: whole.cases.filter((each) => each.case !== 'bull') }]))
    openPage()
    await row()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Case' }), 'Bear case')

    await waitFor(async () => expect(within(await row()).getByRole('cell', { name: '5' })).toBeVisible())
    expect(within(await row()).getAllByRole('cell')[0]).toHaveTextContent('−2.0%')

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Case' }), 'Bull case')

    await waitFor(async () => expect(within(await row()).getAllByRole('cell')[0]).toHaveTextContent('—'))
  })

  it('each filter asks the service again', async () => {
    const fetched = serve(() => projectionList())
    openPage()
    await row()
    expect(Object.fromEntries(asked(fetched))).toEqual({ case: 'base', offset: '0' })

    await userEvent.type(screen.getByRole('searchbox', { name: 'Company' }), 'nik')
    await waitFor(() => expect(asked(fetched).get('query')).toBe('nik'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Case' }), 'Bull case')
    await waitFor(() => expect(asked(fetched).get('case')).toBe('bull'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Tracking' }), 'Behind')
    await waitFor(() => expect(asked(fetched).get('status')).toBe('behind'))
    await userEvent.type(screen.getByRole('textbox', { name: 'Return at least (%)' }), '50')
    await waitFor(() => expect(asked(fetched).get('min_return_pct')).toBe('50'))
  })

  it('applies the whole phone draft with Enter in a single request', async () => {
    vi.stubGlobal('matchMedia', () => Object.assign(new EventTarget(), { matches: true }))
    const fetched = serve(() => projectionList())
    openPage()
    await row()
    const filters = screen.getByRole('button', { name: 'Filter projections' })
    await userEvent.click(filters)
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Tracking' }), 'Behind')
    await userEvent.type(screen.getByRole('textbox', { name: 'Return at least (%)' }), '5{Enter}')

    await waitFor(() => expect(asked(fetched).get('min_return_pct')).toBe('5'))
    expect(asked(fetched).get('status')).toBe('behind')
    expect(fetched).toHaveBeenCalledTimes(2)
    expect(filters).toHaveFocus()
  })

  it('does not send a return that is not a number', async () => {
    const fetched = serve(() => projectionList())
    openPage()
    await row()
    const field = screen.getByRole('textbox', { name: 'Return at least (%)' })

    await userEvent.type(field, '5')
    await waitFor(() => expect(asked(fetched).get('min_return_pct')).toBe('5'))
    await userEvent.type(field, 'x')

    await waitFor(() => expect(asked(fetched).get('min_return_pct')).toBeNull())
  })

  it('tells no projection at all from none matching the filters', async () => {
    serve(() => projectionList([]))
    openPage()
    expect(await screen.findByText('No projection yet.')).toBeVisible()

    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Tracking' }), 'Ahead')

    expect(await screen.findByText('No projection matches these filters.')).toBeVisible()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('Show more loads the next page', async () => {
    serve((_, url) =>
      url.includes('offset=1')
        ? projectionList([listed({ company: 'LULU', name: 'Lululemon' })])
        : projectionList([listed()], 1),
    )
    openPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Show more' }))

    expect(await screen.findByRole('row', { name: /LULU/ })).toBeVisible()
    expect(screen.getByRole('row', { name: /NKE/ })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
    expect(document.activeElement).not.toBe(document.body)
  })

  it('a row links to the projection', async () => {
    serve(() => projectionList())
    openPage()

    expect(await screen.findByRole('link', { name: 'NKE NIKE, Inc.' })).toHaveAttribute('href', '/companies/NKE/projection')
  })

  it('says why the list failed and tries again', async () => {
    let failing = true
    serve(() => (failing ? new Response('{"error":"the database is down"}', { status: 503 }) : projectionList()))
    openPage()

    expect(await screen.findByRole('alert')).toHaveTextContent('the database is down')
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await row()).toBeVisible()
  })
})
