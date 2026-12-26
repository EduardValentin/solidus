import { fireEvent, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { LEVELS } from '../../panels/frame/levels.ts'
import { openArrange } from './openArrange.tsx'
import { layout, standard, tabbedLayout } from './testing.ts'

const button = (name: string) => screen.getByRole('button', { name })
const ready = () => screen.findByRole('button', { name: 'Done' })

async function rename(title: string) {
  const field = screen.getByRole('textbox', { name: 'Title' })
  await userEvent.clear(field)
  await userEvent.type(field, `${title}{Enter}`)
}

const chooseLevel = (name: string) =>
  fireEvent.change(screen.getByRole('slider'), {
    target: { value: String(LEVELS.findIndex((each) => each.name === name)) },
  })

async function editTemplate() {
  await userEvent.selectOptions(await screen.findByRole('combobox', { name: 'Apply to' }), 'The template')
  await screen.findByRole('button', { name: /^Save for/ })
}

describe('ArrangePage', () => {
  it('opens with the first row selected', async () => {
    openArrange()
    await ready()

    expect(screen.getByRole('heading', { level: 1, name: 'Arrange panels' })).toHaveFocus()
    expect(button('Move Free cash flow')).toHaveAttribute('aria-pressed', 'true')
  })

  it('moves the focus to the next handle, else the previous, else the first Restore', async () => {
    openArrange()
    await ready()

    await userEvent.click(button('Move Returns'))
    await userEvent.click(button('Hide'))
    expect(button('Move Stores')).toHaveFocus()
    expect(screen.getByText('Returns hidden')).toBeInTheDocument()

    await userEvent.click(button('Delete'))
    await userEvent.click(button('Delete the panel'))
    expect(button('Move Revenue')).toHaveFocus()

    await userEvent.click(button('Hide'))
    expect(button('Move Free cash flow')).toHaveFocus()
    await userEvent.click(button('Hide'))
    expect(button('Restore balance')).toHaveFocus()
  })

  it('announces a new title, level and the reset', async () => {
    openArrange()
    await ready()

    await rename('Cash')
    expect(screen.getByText('Renamed to Cash')).toBeInTheDocument()

    chooseLevel('All data')
    expect(screen.getByText('Cash · All data')).toBeInTheDocument()

    await userEvent.click(button('Reset'))
    expect(screen.getByText('Default tabs, order and detail levels restored')).toBeInTheDocument()
  })

  it('Done sends a changed title and level', async () => {
    const { writes } = openArrange()
    await ready()

    await rename('Cash')
    chooseLevel('All data')
    await userEvent.click(button('Done'))

    expect(await screen.findByTestId('company')).toBeInTheDocument()
    expect(writes()).toEqual([
      ['PUT', '/companies/NKE/layout', { panels: [{ panel_id: 2, level: 'all_data', title: 'Cash' }] }],
    ])
  })

  it('Done sends a reset with the title kept and the level chosen after it', async () => {
    const { writes } = openArrange()
    await ready()

    await rename('Cash')
    chooseLevel('Glance')
    await userEvent.click(button('Reset'))
    expect(screen.getByRole('slider')).toHaveAttribute('aria-valuetext', 'Trend')
    await userEvent.click(button('Move Returns'))
    chooseLevel('All data')
    await userEvent.click(button('Done'))

    expect(await screen.findByTestId('company')).toBeInTheDocument()
    expect(writes()).toEqual([
      [
        'PUT',
        '/companies/NKE/layout',
        {
          reset: true,
          panels: [
            { panel_id: 2, title: 'Cash' },
            { panel_id: 3, level: 'all_data' }, { panel_id: 4, hidden: false },
          ],
        },
      ],
    ])
  })

  it('Done sends one request with what changed', async () => {
    const { writes } = openArrange()
    await ready()

    await userEvent.click(button('Move Stores'))
    await userEvent.click(button('Delete'))
    await userEvent.click(button('Delete the panel'))
    await userEvent.click(button('Move Returns up'))
    await userEvent.click(button('Done'))

    expect(await screen.findByTestId('company')).toHaveTextContent('?period=quarterly#overview {"focus":"arrange"}')
    expect(writes()).toEqual([
      ['PUT', '/companies/NKE/layout', { order: [2, 3, 1] }],
      ['DELETE', '/companies/NKE/panels/9', undefined],
    ])
  })

  it('Done without a change sends nothing', async () => {
    const { writes } = openArrange()
    await ready()

    await userEvent.click(button('Done'))

    expect(await screen.findByTestId('company')).toBeInTheDocument()
    expect(writes()).toEqual([])
  })

  it('leaving sends nothing', async () => {
    const { writes, unmount } = openArrange()
    await ready()

    await userEvent.click(button('Move Returns up'))
    unmount()

    expect(writes()).toEqual([])
  })

  it('a refused save stays and lists the reasons', async () => {
    const reasons = ['panel cash: the title must have 1 to 80 characters', 'panel 3 is not on NKE’s page']
    openArrange((method) =>
      method === 'PUT' ? Response.json({ error: 'refused', reasons }, { status: 422 }) : undefined,
    )
    await ready()

    await userEvent.click(button('Move Returns up'))
    await userEvent.click(button('Done'))

    const alert = await screen.findByRole('alert')
    reasons.forEach((reason) => expect(alert).toHaveTextContent(reason))
    expect(screen.queryByTestId('company')).toBeNull()
    expect(button('Done')).toBeEnabled()
  })

  it('does not delete again what was already deleted when a save is repeated', async () => {
    const two = layout()
    two.panels[0] = { ...two.panels[0], origin: 'company' }
    let refused = false
    const { writes } = openArrange((method, url) => {
      if (method === 'GET') return url.includes('/layout?') ? two : undefined
      if (!url.endsWith('/panels/2') || refused) return undefined
      refused = true
      return Response.json({ error: 'try again' }, { status: 503 })
    })
    await ready()

    for (const name of ['Move Stores', 'Move Free cash flow']) {
      await userEvent.click(button(name))
      await userEvent.click(button('Delete'))
      await userEvent.click(button('Delete the panel'))
    }
    await userEvent.click(button('Done'))
    expect(await screen.findByRole('alert')).toHaveTextContent('try again')
    await userEvent.click(button('Done'))
    expect(await screen.findByTestId('company')).toBeInTheDocument()

    expect(writes().map(([, path]) => path)).toEqual([
      '/companies/NKE/panels/9',
      '/companies/NKE/panels/2',
      '/companies/NKE/panels/2',
    ])
  })

  it('sends what the owner undoes after a save whose deletion failed', async () => {
    let refused = false
    const { writes } = openArrange((method) => {
      if (method !== 'DELETE' || refused) return undefined
      refused = true
      return Response.json({ error: 'try again' }, { status: 503 })
    })
    await ready()

    await userEvent.click(button('Move Stores'))
    await userEvent.click(button('Delete'))
    await userEvent.click(button('Delete the panel'))
    await userEvent.click(button('Move Returns up'))
    chooseLevel('Glance')
    await userEvent.click(button('Done'))
    expect(await screen.findByRole('alert')).toHaveTextContent('try again')

    await userEvent.click(button('Move Returns down'))
    chooseLevel('Trend')
    await userEvent.click(button('Done'))
    expect(await screen.findByTestId('company')).toBeInTheDocument()

    expect(writes()).toEqual([
      ['PUT', '/companies/NKE/layout', { order: [2, 3, 1], panels: [{ panel_id: 3, level: 'glance' }] }],
      ['DELETE', '/companies/NKE/panels/9', undefined],
      ['PUT', '/companies/NKE/layout', { order: [2, 1, 3], panels: [{ panel_id: 3, level: 'trend' }] }],
      ['DELETE', '/companies/NKE/panels/9', undefined],
    ])
  })

  it("saves a template's arrangement and says how many companies it reaches", async () => {
    const { writes } = openArrange((method, url) =>
      method === 'PUT' && url.endsWith('/layout-templates/1') ? standard() : undefined,
    )
    await editTemplate()
    expect(screen.queryByRole('button', { name: 'Done' })).toBeNull()

    await userEvent.click(button('Move Returns up'))
    await rename('Returns on capital')
    chooseLevel('Glance')
    await userEvent.click(button('Save for 3 companies'))

    expect(await screen.findByTestId('company')).toHaveTextContent('?period=quarterly#overview {"focus":"arrange"}')
    expect(writes()).toEqual([
      [
        'PUT',
        '/layout-templates/1',
        { order: [1, 3, 2, 4], panels: [{ panel_id: 3, level: 'glance', title: 'Returns on capital' }] },
      ],
    ])
  })

  it("moves a template's panel to another tab", async () => {
    const { writes } = openArrange((method, url) =>
      method === 'PUT' && url.endsWith('/layout-templates/1') ? standard() : undefined,
    )
    await editTemplate()

    await userEvent.click(button('Move Returns'))
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Move to tab' }), 'Statements')
    await userEvent.click(button('Save for 3 companies'))

    expect(await screen.findByTestId('company')).toHaveTextContent('#statements')
    expect(writes()).toEqual([['PUT', '/layout-templates/1', { panels: [{ panel_id: 3, tab: 'statements' }] }]])
  })

  it("confirms before removing a template's panel", async () => {
    const { client, writes } = openArrange()
    client.setQueryData(['layout', 'DECK'], layout())
    await editTemplate()

    await userEvent.click(button('Move Balance'))
    await userEvent.click(button('Delete'))
    const dialog = screen.getByRole('dialog', { name: 'Delete Balance?' })
    expect(dialog).toHaveTextContent('Standard and the pages of 3 companies lose this panel.')
    await userEvent.click(button('Close'))
    expect(button('Move Balance')).toBeVisible()

    await userEvent.click(button('Delete'))
    await userEvent.click(button('Delete the panel'))
    expect(screen.queryByRole('button', { name: 'Move Balance' })).toBeNull()
    expect(button('Move Returns')).toHaveFocus()
    expect(writes()).toEqual([])
    await userEvent.click(button('Save for 3 companies'))

    expect(await screen.findByTestId('company')).toBeInTheDocument()
    expect(writes()).toEqual([['DELETE', '/companies/NKE/panels/4', undefined]])
    expect(client.getQueryState(['layout', 'DECK'])?.isInvalidated).toBe(true)
  })

  it('names one company in the singular', async () => {
    openArrange((_method, url) =>
      url.endsWith('/layout-templates/1') ? { ...standard(), companies: ['NKE'] } : undefined,
    )
    await editTemplate()

    expect(button('Save for 1 company')).toBeVisible()
    expect(screen.getByText('1 company uses Standard.')).toBeVisible()
  })

  it('says why the page of an unknown company cannot be arranged', async () => {
    openArrange(() => Response.json({ error: 'XXX is not loaded' }, { status: 404 }))

    expect(await screen.findByRole('alert')).toHaveTextContent('XXX is not loaded')
    expect(screen.getByRole('link', { name: 'Companies' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Done' })).toBeNull()
  })

  it('starts from a layout read after it opened', async () => {
    let answer = () => {}
    const held = new Promise<void>((resolve) => (answer = resolve))
    const { client } = openArrange(async (_method, url) => {
      if (!url.includes('/layout?')) return undefined
      await held
      return layout()
    })
    client.setQueryData(['layout', 'NKE'], { panels: [], hidden: [], defaults: [] })

    expect(screen.queryByRole('button', { name: 'Done' })).toBeNull()
    answer()
    expect(await ready()).toBeEnabled()
    expect(button('Move Free cash flow')).toBeVisible()
  })
})

describe('ArrangePage with tabs', () => {
  const open = (hash = '') =>
    openArrange(
      (method, url) => (method !== 'DELETE' && /\/layout(\?|$)/.test(url) ? tabbedLayout() : undefined),
      `/companies/NKE/arrange${hash}`,
    )
  const arrangeTab = () => screen.getByRole('combobox', { name: 'Arrange tab' })
  const moveTo = () => screen.getByRole('combobox', { name: 'Move to tab' })
  const rows = () => screen.queryAllByRole('button', { name: /^Move .*(?<! up| down)$/ })
  const titles = () => rows().map((handle) => handle.getAttribute('aria-label')!.replace('Move ', ''))

  it('offers all seven tabs and starts on the one the address names', async () => {
    open('#cash-debt')
    await ready()

    expect(within(arrangeTab()).getAllByRole('option')).toHaveLength(7)
    expect(arrangeTab()).toHaveValue('cash-debt')
    expect(titles()).toEqual(['Returns'])
  })

  it('starts on the first tab with panels when the address names none', async () => {
    open('#tab-nowhere')
    await ready()

    expect(arrangeTab()).toHaveValue('overview')
    expect(titles()).toEqual(['Free cash flow', 'Revenue', 'Stores'])
  })

  it('counts positions and moves within the tab', async () => {
    const { writes } = open()
    await ready()

    expect(button('Move Stores down')).toBeDisabled()
    await userEvent.click(button('Move Stores up'))
    expect(screen.getByText('Stores, position 2 of 3')).toBeInTheDocument()
    await userEvent.click(button('Done'))

    expect(await screen.findByTestId('company')).toBeInTheDocument()
    expect(writes()).toEqual([['PUT', '/companies/NKE/layout', { order: [2, 9, 3, 1] }]])
  })

  it('moves the selected panel to another tab, follows it there and returns to that tab', async () => {
    const { writes } = open()
    await ready()

    await userEvent.selectOptions(moveTo(), 'cash-debt')

    expect(arrangeTab()).toHaveValue('cash-debt')
    expect(titles()).toEqual(['Returns', 'Free cash flow'])
    expect(button('Move Free cash flow')).toHaveAttribute('aria-pressed', 'true')
    expect(moveTo()).toHaveFocus()
    expect(screen.getByText('Free cash flow moved to Cash & debt')).toBeInTheDocument()

    await userEvent.click(button('Done'))
    expect(await screen.findByTestId('company')).toHaveTextContent('#cash-debt')
    expect(writes()).toEqual([['PUT', '/companies/NKE/layout', { panels: [{ panel_id: 2, tab: 'cash-debt' }] }]])
  })

  it('says a tab is empty and gives the focus to the tab chooser when nothing else is left', async () => {
    open()
    await ready()
    await userEvent.selectOptions(arrangeTab(), 'insiders')
    expect(screen.getByText('No panel is on this tab.')).toBeVisible()

    await userEvent.selectOptions(arrangeTab(), 'overview')
    await userEvent.click(button('Move Stores'))
    await userEvent.click(button('Delete'))
    await userEvent.click(button('Delete the panel'))
    expect(button('Move Revenue')).toHaveFocus()
  })

  it('restores a hidden panel to its own tab and follows it there', async () => {
    const { writes } = open()
    await ready()

    await userEvent.click(button('Restore balance'))

    expect(arrangeTab()).toHaveValue('cash-debt')
    expect(titles()).toEqual(['Returns', 'balance'])
    expect(button('Move balance')).toHaveFocus()
    await userEvent.click(button('Done'))
    expect(await screen.findByTestId('company')).toHaveTextContent('#cash-debt')
    expect(writes()).toEqual([
      ['PUT', '/companies/NKE/layout', { order: [2, 1, 3, 9, 4], panels: [{ panel_id: 4, hidden: false }] }],
    ])
  })
})
