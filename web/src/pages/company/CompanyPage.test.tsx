import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import type { CompanyStatus } from '../../api/companies.ts'
import type { Run } from '../../api/runs.ts'
import { fakeStreams, run } from '../../features/runs/testing.ts'
import { judgment } from '../../features/research/testing.ts'
import { notOffered, quarterUpdate } from '../../features/quarter-update/testing.ts'
import { group, message, thread } from '../../features/thread/testing.ts'
import { panel, panelData } from '../../panels/testing.ts'
import { company, renderWithClient, serve } from '../../testing.tsx'
import { CompanyPage } from './CompanyPage.tsx'
import { layoutOf, openCompany } from './testing.tsx'

const calm: CompanyStatus = { ...company(), gaps: { groups: [] }, waiting: [], year_end_changes: [] }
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
  vi.stubGlobal(
    'ResizeObserver',
    class {
      observe() {}
      disconnect() {}
    },
  )
  const fetched = serve((method, url) => {
    if (method === 'PUT') return save()
    if (url.endsWith('/api/companies/NKE')) return status instanceof Response ? status.clone() : status
    if (url.includes('/price_history')) return { rows: [] }
    if (url.includes('/peer_links')) return { rows: [] }
    if (url.includes('/api/runs?')) return { runs: [], more: 0 }
    if (url.endsWith('/api/run-kinds')) return { kinds: [], budget_limit_usd: 50 }
    if (url.includes('/layout')) return layoutOf(PANELS)
    if (url.endsWith('/quarter-update')) return notOffered
    if (url.includes('/research?')) return { latest: {}, items: [], more: 0 }
    if (url.includes('/thread?')) return thread([])
    if (url === '/api/companies') return [company()]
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

const panelMenu = (title: string) => screen.getByRole('button', { name: title + ' actions' })
const companyMenu = () => panelMenu('Company')
async function choose(title: string, level: string) {
  await userEvent.click(panelMenu(title))
  await userEvent.click(screen.getByRole('radio', { name: level }))
}

describe('CompanyPage', () => {
  it('links to the projection', () => {
    open()

    expect(screen.getByRole('link', { name: 'Projection' })).toHaveAttribute('href', '/companies/NKE/projection')
  })

  it('links to the arranging of its page, before the company has answered, keeping the period', async () => {
    open({ status: new Promise<CompanyStatus>(() => {}), path: '/companies/nke?period=quarterly' })

    await userEvent.click(companyMenu())
    const link = screen.getByRole('link', { name: 'Arrange panels' })
    expect(link).toHaveAttribute('href', '/companies/NKE/arrange?period=quarterly')
  })

  it('keeps the tab in the link to arranging', async () => {
    open({ path: '/companies/nke?period=quarterly#cash-debt' })

    await userEvent.click(companyMenu())
    const link = screen.getByRole('link', { name: 'Arrange panels' })
    expect(link).toHaveAttribute('href', '/companies/NKE/arrange?period=quarterly#cash-debt')
  })

  it('takes the focus to Arrange when arranging ends here', async () => {
    open({ path: { pathname: '/companies/NKE', state: { focus: 'arrange' } } })

    await screen.findByText('NIKE, Inc.')
    expect(companyMenu()).toHaveFocus()
  })

  it('draws the other panels when one fails', async () => {
    open({ data: (id) => (id === 2 ? new Response('{"error":"the database is down"}', { status: 500 }) : panelData()) })

    const failed = await screen.findByRole('region', { name: 'Returns' })
    expect(await within(failed).findByRole('alert')).toHaveTextContent('the database is down')
    expect(within(failed).getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    const drawn = screen.getByRole('region', { name: 'Revenue' })
    expect(await within(drawn).findByRole('slider', { name: /FY2024 – FY2026/ })).toBeInTheDocument()
    expect(within(drawn).queryByRole('alert')).toBeNull()
  })

  it('keeps the order of the layout', async () => {
    open()

    expect(await screen.findByText('NIKE, Inc.')).toBeInTheDocument()
    await screen.findByRole('region', { name: 'Growth' })
    const regions = screen.getAllByRole('region', { name: /^(Revenue|Returns|Growth)$/ })
    expect(regions.map((region) => region.id)).toEqual(['panel-1', 'panel-2', 'panel-3'])
  })

  it('shows the banner only when there is something to say', async () => {
    open()
    await screen.findByRole('region', { name: 'Growth' })
    await screen.findByText('NIKE, Inc.')

    expect(screen.queryByRole('region', { name: 'Status' })).toBeNull()
  })

  it('shows the banner when the company has a warning', async () => {
    open({ status: { ...calm, warning: 'A bank does not fit the standard rows.' } })

    const banner = await screen.findByRole('region', { name: 'Status' })
    expect(banner).toHaveTextContent('A bank does not fit the standard rows.')
  })

  it('saves a chosen level for this company', async () => {
    const fetched = open({
      save: () => layoutOf([{ ...PANELS[0], level: 'all_data' }, ...PANELS.slice(1)]),
    })
    await screen.findByRole('region', { name: 'Revenue' })

    await choose('Revenue', 'All data')

    await vi.waitFor(() =>
      expect(fetched).toHaveBeenCalledWith(
        '/api/companies/NKE/layout',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({ panels: [{ panel_id: 1, level: 'all_data' }] }),
        }),
      ),
    )
    await userEvent.click(panelMenu('Revenue'))
    expect(screen.getByRole('radio', { name: 'All data' })).toBeChecked()
  })

  it('sizes a panel by its level', async () => {
    open({ save: () => layoutOf([{ ...PANELS[0], level: 'all_data' }, ...PANELS.slice(1)]) })
    const slot = (await screen.findByRole('region', { name: 'Revenue' })).parentElement!
    expect(slot.children).toHaveLength(2)
    await choose('Revenue', 'All data')
    await vi.waitFor(() =>
      expect(screen.getByRole('region', { name: 'Revenue' }).parentElement!.children).toHaveLength(1),
    )
  })

  it("leaves the focus where the owner put it when the company's name arrives late", async () => {
    let answer: (status: CompanyStatus) => void = () => {}
    open({ status: new Promise((resolve) => (answer = resolve)) })
    await screen.findByRole('region', { name: 'Revenue' })
    expect(screen.getByRole('heading', { level: 1, name: 'NKE' })).toHaveFocus()
    act(() => panelMenu('Revenue').focus())

    answer(calm)

    expect(await screen.findByText('NIKE, Inc.')).toBeInTheDocument()
    expect(document.title).toBe('NKE · Solidus')
    expect(panelMenu('Revenue')).toHaveFocus()
  })

  it('returns to the stored level when the save fails', async () => {
    open({ save: () => new Response('{"error":"the database is down"}', { status: 503 }) })
    await screen.findByRole('region', { name: 'Revenue' })

    await choose('Revenue', 'Glance')

    expect(await screen.findByRole('alert')).toHaveTextContent('The level was not saved')
    await userEvent.click(panelMenu('Revenue'))
    expect(screen.getByRole('radio', { name: 'Trend' })).toBeChecked()
  })

  it('says that a company is unknown and links to the list', async () => {
    open({ status: new Response('{"error":"NKE is not a known company; load it first"}', { status: 404 }) })

    expect(await screen.findByRole('alert')).toHaveTextContent('NKE is not a known company; load it first')
    expect(screen.getByRole('link', { name: 'Companies' })).toHaveAttribute('href', '/')
  })

  const gapped: CompanyStatus = {
    ...calm,
    gaps: {
      groups: [
        {
          sentence: '1 revenue breakdown is missing',
          entries: [{ label: 'No revenue breakdown by region', fiscal_years: [] }],
        },
      ],
    },
  }
  const runView = () => screen.findByRole('region', { name: 'NKE · Close gaps' })

  function openRuns({ runs, active = () => [], path }: { runs: () => Run[]; active?: () => Run[]; path?: string }) {
    let listed = active
    return openCompany((method, url) => {
      if (method === 'POST') {
        listed = () => [runs()[0]]
        return runs()[0]
      }
      if (url.includes('active=true')) return { runs: listed(), more: 0 }
      if (url.includes('/api/runs?')) return { runs: [], more: 0 }
      if (url.endsWith('/run-kinds'))
        return { kinds: [{ kind: 'close_gaps', default_budget_usd: 3 }], budget_limit_usd: 50 }
      const id = /\/api\/runs\/(\d+)$/.exec(url)?.[1]
      if (id) return runs().find((each) => each.id === Number(id))
      if (url.endsWith('/api/companies/NKE')) return gapped
      return undefined
    }, path)
  }

  const openActivity = async () => {
    expect(screen.queryByRole('region', { name: 'NKE · Close gaps' })).toBeNull()
    await userEvent.click(await screen.findByRole('button', { name: /Close gaps · running/i }))
  }

  it("shows the company's working run on demand", async () => {
    fakeStreams()
    const working = run()
    openRuns({ runs: () => [working], active: () => [run({ id: 8, status: 'queued' }), working] })

    await openActivity()
    expect(await runView()).toHaveTextContent('Running')
    expect(screen.getAllByRole('region', { name: 'NKE · Close gaps' })).toHaveLength(1)
  })

  it('shows the run named in the address', async () => {
    fakeStreams()
    const ended = run({ id: 5, status: 'completed', status_label: 'completed', result: 'One gap closed.' })
    openRuns({ runs: () => [ended], path: '/companies/NKE?run=5' })

    expect(await runView()).toHaveTextContent('One gap closed.')
  })

  it('reads the banner and the panels again when the run ends', async () => {
    const streams = fakeStreams()
    let shown = run()
    const { asked } = openRuns({ runs: () => [shown], active: () => [shown] })
    await openActivity()
    await runView()
    await screen.findByRole('region', { name: 'Revenue' })
    await vi.waitFor(() => expect(streams).toHaveLength(1))
    const reads = () => [asked('/api/companies/NKE/layout'), asked('/panels/1/data')].map((urls) => urls.length)
    const statusReads = () => asked('/api/companies/NKE').filter((url) => url.endsWith('/NKE')).length
    const [before, statusBefore] = [reads(), statusReads()]

    shown = run({ status: 'completed', status_label: 'completed', result: 'Done.' })
    streams[0].end()

    await vi.waitFor(() => expect(reads()).toEqual(before.map((count) => count + 1)))
    expect(statusReads()).toBeGreaterThan(statusBefore)
    expect(await runView()).toHaveTextContent('Done.')
  })

  it.each([
    { next: 'waits', status: 'queued' as const },
    { next: 'already works', status: 'running' as const },
  ])('keeps a run until its end is seen when another run $next', async ({ status }) => {
    const streams = fakeStreams()
    const waiting = run({ id: 8, status: 'queued', status_label: 'waiting' })
    let [first, second] = [run(), waiting]
    let listed = [second, first]
    const { client, asked } = openRuns({ runs: () => [first, second], active: () => listed })
    await openActivity()
    await runView()
    await screen.findByRole('region', { name: 'Revenue' })
    await vi.waitFor(() => expect(streams).toHaveLength(1))
    const layoutReads = () => asked('/api/companies/NKE/layout').length
    const before = layoutReads()

    first = run({ status: 'completed', status_label: 'done', result: 'First run done.' })
    second = { ...waiting, status }
    listed = [second]
    await act(() => client.invalidateQueries({ queryKey: ['runs', 'active'] }))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(streams.map(({ url }) => url)).toEqual([expect.stringContaining('/runs/7/')])

    streams[0].end()
    await vi.waitFor(() => expect(layoutReads()).toBeGreaterThan(before))
    if (status === 'queued') {
      expect(await screen.findByRole('button', { name: /Close gaps · waiting/i })).toBeVisible()
      expect(screen.getByText('First run done.')).toBeVisible()
      second = { ...waiting, status: 'running' }
      listed = [second]
      await act(() => client.invalidateQueries({ queryKey: ['runs', 'active'] }))
    }

    await vi.waitFor(() => expect(streams.at(-1)!.url).toContain('/runs/8/'))
    await vi.waitFor(() => expect(screen.queryByText('First run done.')).toBeNull())
  })

  it('leaves a waiting run for the one that works', async () => {
    const streams = fakeStreams()
    const newest = run({ id: 9, status: 'queued', status_label: 'waiting' })
    const older = run({ id: 8, status: 'queued', status_label: 'waiting' })
    let listed = [newest, older]
    const { client } = openRuns({ runs: () => [newest, older], active: () => listed })
    await vi.waitFor(() => expect(streams.at(-1)?.url).toContain('/runs/9/'))

    listed = [newest, { ...older, status: 'running' }]
    await act(() => client.invalidateQueries({ queryKey: ['runs', 'active'] }))

    await vi.waitFor(() => expect(streams.at(-1)!.url).toContain('/runs/8/'))
  })

  it('keeps the period in the address and moves to the run it starts', async () => {
    fakeStreams()
    openRuns({
      runs: () => [run({ id: 9, status: 'queued', status_label: 'queued' })],
      path: '/companies/NKE?period=quarterly#overview',
    })

    await userEvent.click(await screen.findByRole('button', { name: '1 data gap' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Close gaps' }))
    await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(3))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    expect(screen.queryByRole('dialog')).toBeNull()
    await vi.waitFor(async () => expect(within(await runView()).getByRole('heading', { level: 2 })).toHaveFocus())
    await vi.waitFor(() => expect(screen.getByTestId('address')).toHaveTextContent('?period=quarterly&run=9#overview'))
  })

  const questions: Parameters<typeof openCompany>[0] = (method, url) => {
    if (url === '/api/companies') return [company()]
    if (method === 'POST')
      return { message: message(2, 'What about debt?', 'waiting', null), question_id: 2, run_id: 102 }
    if (url.includes('/thread?')) return thread([group(message(1, 'Did cash cover it?'))])
    if (url.includes('/research?')) return { latest: {}, items: [], more: 0 }
  }

  it('shows the latest questions and the box to ask', async () => {
    openCompany(questions)

    expect(await screen.findByRole('link', { name: 'Did cash cover it?' })).toHaveAttribute(
      'href',
      '/companies/NKE/questions#question-1',
    )
    expect(screen.getByRole('textbox', { name: 'Ask a new question about NIKE, Inc.' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'Research this company' })).toBeVisible()
  })

  it('shows no questions for a company that is not loaded', async () => {
    const { asked } = openCompany((_method, url) =>
      url.endsWith('/api/companies/NKE') ? { ...calm, loaded_at: null, depth: null } : undefined,
    )

    await screen.findByRole('region', { name: 'Revenue' })
    expect(screen.queryByRole('textbox', { name: /Ask a new question/ })).not.toBeInTheDocument()
    expect(asked('/thread')).toEqual([])
  })

  it('opens the history at the question that was sent', async () => {
    openCompany(questions)
    const user = userEvent.setup()

    await user.type(await screen.findByRole('textbox', { name: /Ask a new question/ }), 'What about debt?')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    expect(await screen.findByTestId('history')).toHaveTextContent('/companies/NKE/questions#question-2')
  })

  it('announces a new item without moving focus', async () => {
    let written = false
    const { client } = openCompany((_method, url) => {
      if (url.includes('/research?')) {
        return { latest: {}, items: written ? [judgment('panel:1', { title: 'Revenue' })] : [], more: 0 }
      }
      if (url.includes('/thread?')) return thread([])
      if (url === '/api/companies') return [company()]
    })
    const arrange = companyMenu()
    await screen.findByRole('button', { name: 'Research this company' })
    arrange.focus()

    written = true
    await act(() => client.invalidateQueries({ queryKey: ['research', 'NKE'] }))

    expect(await screen.findByText('New research: Revenue.')).toHaveAttribute('role', 'status')
    expect(arrange).toHaveFocus()
  })

  describe('a quarter update', () => {
    const updateRun = run({ id: 9, kind: 'quarter_update' })

    function openOffered() {
      const streams = fakeStreams()
      let shown: Run | undefined
      const page = openCompany((method, url) => {
        if (method === 'POST') return (shown = updateRun)
        if (url.endsWith('/quarter-update')) return shown?.status === 'completed' ? notOffered : quarterUpdate()
        if (url.includes('/api/runs?')) return { runs: shown?.status === 'running' ? [shown] : [], more: 0 }
        if (url.endsWith('/api/runs/9')) return shown
        if (url.endsWith('/run-kinds'))
          return { kinds: [{ kind: 'quarter_update', default_budget_usd: 5 }], budget_limit_usd: 50 }
      })
      const end = () => {
        shown = { ...updateRun, status: 'completed', status_label: 'completed', result: 'nothing needs renewal' }
        streams.at(-1)!.end()
      }
      return { ...page, streams, end }
    }

    const offer = () => screen.findByRole('button', { name: 'Update for FY2027Q1' })

    it('is offered beside Refresh, opens and gives the focus back when cancelled', async () => {
      openOffered()
      const button = await offer()
      await userEvent.click(companyMenu())
      const menu = within(screen.getByRole('dialog', { name: 'Company actions' }))
      expect(menu.getByRole('button', { name: 'Refresh' })).toBeVisible()
      expect(menu.getByRole('button', { name: 'Update for FY2027Q1' })).toBeVisible()
      await userEvent.keyboard('{Escape}')
      await userEvent.click(button)
      expect(button).toHaveAttribute('aria-expanded', 'true')
      expect(screen.getByRole('heading', { level: 2, name: 'Update for FY2027Q1' })).toHaveFocus()
      await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))

      expect(screen.queryByRole('form', { name: 'Update for FY2027Q1' })).toBeNull()
      expect(button).toHaveFocus()
    })

    it('moves to the run it starts, and reads the offer and the research again when that ends', async () => {
      const { asked, streams, end } = openOffered()
      await userEvent.click(await offer())
      await userEvent.click(screen.getByRole('button', { name: 'Start the update' }))
      await vi.waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(5))
      await userEvent.click(screen.getByRole('button', { name: 'Start' }))

      const view = await screen.findByRole('region', { name: 'NKE · Quarter update' })
      await vi.waitFor(() => expect(within(view).getByRole('heading', { level: 2 })).toHaveFocus())
      expect(screen.queryByRole('form', { name: 'Update for FY2027Q1' })).toBeNull()
      await vi.waitFor(() => expect(screen.queryByRole('button', { name: 'Update for FY2027Q1' })).toBeNull())
      await vi.waitFor(() => expect(streams).toHaveLength(1))
      const reads = () => ['/quarter-update', '/research?'].map((part) => asked(part).length)
      const before = reads()

      end()

      await vi.waitFor(() => expect(reads()).toEqual(before.map((count) => count + 1)))
      expect(await screen.findByText('nothing needs renewal')).toBeVisible()
      expect(screen.queryByRole('button', { name: 'Update for FY2027Q1' })).toBeNull()
    })

    it('is not asked about for a company that is not loaded', async () => {
      const { asked } = openCompany((_method, url) =>
        url.endsWith('/api/companies/NKE') ? { ...calm, loaded_at: null, depth: null } : undefined,
      )

      await screen.findByRole('region', { name: 'Revenue' })
      expect(asked('/quarter-update')).toEqual([])
    })
  })
})
