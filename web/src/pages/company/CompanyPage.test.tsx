import { act, fireEvent, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyPage } from './CompanyPage.tsx'

const calm: CompanyStatus = { ...company(), gaps: { line_items: [], breakdowns: [] }, waiting: [] }
const PANELS = [
  panel({ id: 1, key: 'revenue', title: 'Revenue' }),
  panel({ id: 2, key: 'returns', title: 'Returns' }),
  panel({ id: 3, key: 'growth', title: 'Growth', level: 'glance' }),
]

type Answers = {
  status?: CompanyStatus | Response | Promise<CompanyStatus>
  data?: (id: number) => unknown
  save?: () => unknown
  path?: string | { pathname: string; state: unknown }
}

function open({ status = calm, data = () => panelData(), save = () => ({}), path = '/companies/nke' }: Answers = {}) {
  const fetched = serve((method, url) => {
    if (method === 'PUT') return save()
    if (url.endsWith('/api/companies/NKE')) return status instanceof Response ? status.clone() : status
    if (url.includes('/peer_links')) return { rows: [] }
    if (url.includes('/layout')) return { company: 'NKE', grid: { columns: 12 }, panels: PANELS, hidden: [], more: 0 }
    return data(Number(/panels\/(\d+)\/data/.exec(url)![1]))
  })
  renderWithClient(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/companies/:ticker" element={<CompanyPage />} />
      </Routes>
    </MemoryRouter>,
  )
  return fetched
}

const titles = () => screen.getAllByRole('heading', { level: 2 }).map((heading) => heading.textContent)
const slider = (title: string) => screen.getByRole<HTMLInputElement>('slider', { name: `${title} detail` })

function choose(title: string, value: number) {
  fireEvent.input(slider(title), { target: { value: String(value) } })
  fireEvent.change(slider(title))
}

describe('CompanyPage', () => {
  it('links to the arranging of its page, before the company has answered, keeping the period', () => {
    open({ status: new Promise<CompanyStatus>(() => {}), path: '/companies/nke?period=quarterly' })

    const link = screen.getByRole('link', { name: 'Arrange' })
    expect(link).toHaveAttribute('href', '/companies/NKE/arrange?period=quarterly')
  })

  it('takes the focus to Arrange when arranging ends here', async () => {
    open({ path: { pathname: '/companies/NKE', state: { focus: 'arrange' } } })

    await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc.' })
    expect(screen.getByRole('link', { name: 'Arrange' })).toHaveFocus()
  })

  it('draws the other panels when one fails', async () => {
    open({ data: (id) => (id === 2 ? new Response('{"error":"the database is down"}', { status: 500 }) : panelData()) })

    const failed = await screen.findByRole('region', { name: 'Returns' })
    expect(await within(failed).findByRole('alert')).toHaveTextContent('the database is down')
    expect(within(failed).getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    const drawn = screen.getByRole('region', { name: 'Revenue' })
    expect(await within(drawn).findByText('FY2024 – FY2026')).toBeInTheDocument()
    expect(within(drawn).queryByRole('alert')).toBeNull()
  })

  it('keeps the order of the layout', async () => {
    open()

    expect(await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc.' })).toBeInTheDocument()
    await screen.findByRole('region', { name: 'Growth' })
    expect(titles()).toEqual(['Revenue', 'Returns', 'Growth', 'Peers'])
  })

  it('shows the banner only when there is something to say', async () => {
    open()
    await screen.findByRole('region', { name: 'Growth' })
    await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc.' })

    expect(screen.queryByRole('region', { name: 'Status' })).toBeNull()
  })

  it('shows the banner when the company has a warning', async () => {
    open({ status: { ...calm, warning: 'A bank does not fit the standard rows.' } })

    const banner = await screen.findByRole('region', { name: 'Status' })
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })

  it('saves a chosen level for this company', async () => {
    const fetched = open({
      save: () => ({
        company: 'NKE',
        grid: { columns: 12 },
        panels: [{ ...PANELS[0], level: 'all_data' }, ...PANELS.slice(1)],
        hidden: [],
        more: 0,
      }),
    })
    await screen.findByRole('region', { name: 'Revenue' })

    choose('Revenue', 2)

    await vi.waitFor(() =>
      expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/layout', expect.objectContaining({
        method: 'PUT',
        body: JSON.stringify({ panels: [{ panel_id: 1, level: 'all_data' }] }),
      })),
    )
    expect(slider('Revenue')).toHaveAttribute('aria-valuetext', 'All data')
  })

  it('sizes a panel by its level', async () => {
    open({ save: () => new Promise(() => {}) })
    const slot = (await screen.findByRole('region', { name: 'Revenue' })).parentElement!
    expect(slot.style.getPropertyValue('--share')).toBe('0.5')
    expect(slot.style.minHeight).toBe('calc(30 * var(--size-row))')

    choose('Revenue', 2)

    await vi.waitFor(() => expect(slot.style.getPropertyValue('--share')).toBe('1'))
    expect(slot.style.minHeight).toBe('calc(50 * var(--size-row))')
  })

  it("leaves the focus where the owner put it when the company's name arrives late", async () => {
    let answer: (status: CompanyStatus) => void = () => {}
    open({ status: new Promise((resolve) => (answer = resolve)) })
    await screen.findByRole('region', { name: 'Revenue' })
    expect(screen.getByRole('heading', { level: 1, name: 'NKE' })).toHaveFocus()
    act(() => slider('Revenue').focus())

    answer(calm)

    expect(await screen.findByRole('heading', { level: 1, name: 'NIKE, Inc.' })).toBeInTheDocument()
    expect(document.title).toBe('NIKE, Inc. · Solidus')
    expect(slider('Revenue')).toHaveFocus()
  })

  it('returns to the stored level when the save fails', async () => {
    open({ save: () => new Response('{"error":"the database is down"}', { status: 503 }) })
    const revenue = await screen.findByRole('region', { name: 'Revenue' })

    choose('Revenue', 0)

    expect(await within(revenue).findByRole('alert')).toHaveTextContent('The level was not saved')
    expect(slider('Revenue')).toHaveAttribute('aria-valuetext', 'Trend')
  })

  it('says that a company is unknown and links to the list', async () => {
    open({ status: new Response('{"error":"NKE is not a known company; load it first"}', { status: 404 }) })

    expect(await screen.findByRole('alert')).toHaveTextContent('NKE is not a known company; load it first')
    expect(screen.getByRole('link', { name: 'Companies' })).toHaveAttribute('href', '/')
  })
})
