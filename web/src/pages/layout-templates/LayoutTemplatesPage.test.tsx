import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { renderWithRouter, serve } from '../../testing.tsx'
import { LayoutTemplatesPage } from './LayoutTemplatesPage.tsx'

type Template = { id: number; name: string; is_default: boolean; panels: number; companies: number }

const STANDARD = { id: 1, name: 'Standard', is_default: true, panels: 12, companies: 2 }
const RETAIL = { id: 2, name: 'Retail', is_default: false, panels: 1, companies: 1 }

function service({ more = 0 } = {}) {
  let templates: Template[] = [STANDARD, RETAIL]
  const sent: { method: string; url: string; body?: unknown }[] = []
  const detail = (id: number) => ({
    ...templates.find((each) => each.id === id),
    companies: id === 2 ? ['DECK'] : [],
    grid: { columns: 12 },
    panels: [],
  })

  serve((method, url, raw) => {
    const body = raw === undefined ? undefined : JSON.parse(raw)
    if (method !== 'GET') sent.push({ method, url, body })
    const id = Number(url.match(/layout-templates\/(\d+)/)?.[1])
    if (method === 'GET') return id ? detail(id) : { templates, more }
    if (method === 'POST') {
      const existing = templates.find((each) => each.name === body.name)
      if (existing) return { ...detail(existing.id), created: false }
      const added = templates.length + 1
      templates = [...templates, { id: added, name: body.name, is_default: false, panels: 0, companies: 0 }]
      return { ...detail(added), created: true }
    }
    if (method === 'PUT') {
      if (body.name === 'Standard') {
        return Response.json(
          { error: 'the change was refused', reasons: ['a layout template named Standard exists; choose another name'] },
          { status: 422 },
        )
      }
      templates = templates.map((each) => ({
        ...each,
        is_default: body.is_default ? each.id === id : each.is_default,
        name: each.id === id && body.name ? body.name : each.name,
      }))
      return detail(id)
    }
    templates = templates.filter((each) => each.id !== id)
    return { template_id: id, deleted: true, companies_returned_to_default: ['DECK'] }
  })
  return sent
}

const open = (at = '/layout-templates') => renderWithRouter(<LayoutTemplatesPage />, { at })

const row = async (name: string) => (await screen.findByText(name, { selector: 'li span' })).closest('li')!

async function chooseAction(user: ReturnType<typeof userEvent.setup>, name: string, action: string) {
  await user.click(screen.getByRole('button', { name: `Actions for ${name}` }))
  await user.click(await screen.findByRole('button', { name: action }))
}

describe('LayoutTemplatesPage', () => {
  it('lists templates with their counts', async () => {
    service({ more: 3 })
    open('/layout-templates?company=NKE')

    expect(await row('Standard')).toHaveTextContent('Default · 12 panels · 2 companies')
    expect(await row('Retail')).toHaveTextContent('1 panel · 1 company')
    expect(screen.getByText('3 more templates are not shown.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Arrange NKE' })).toHaveAttribute('href', '/companies/NKE/arrange')
  })

  it('creates, renames and copies a template', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()
    await row('Retail')

    await user.click(screen.getByRole('button', { name: 'Create template' }))
    const creating = within(screen.getByRole('dialog', { name: 'Create a template' }))
    await user.type(creating.getByRole('textbox', { name: 'Name' }), 'Retail{Enter}')
    expect(await creating.findByText('A template named Retail exists. Nothing was created.')).toBeInTheDocument()
    await user.clear(creating.getByRole('textbox', { name: 'Name' }))
    await user.type(creating.getByRole('textbox', { name: 'Name' }), 'Banks{Enter}')
    expect(await row('Banks')).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(screen.getByRole('status')).toHaveTextContent('Banks was created.')

    await chooseAction(user, 'Retail', 'Rename')
    const renaming = within(screen.getByRole('dialog', { name: 'Rename Retail' }))
    const name = renaming.getByRole('textbox', { name: 'Name' })
    await user.clear(name)
    await user.type(name, 'Standard{Enter}')
    const refusal = await renaming.findByRole('alert')
    expect(refusal).toHaveTextContent('the change was refused')
    expect(refusal).toHaveTextContent('a layout template named Standard exists; choose another name')

    await user.clear(name)
    await user.type(name, 'Shoes{Enter}')
    expect(await row('Shoes')).toBeInTheDocument()
    await vi.waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Retail was renamed to Shoes.'))

    const copy = screen.getByRole('button', { name: 'Copy Shoes' })
    await user.click(copy)
    const dialog = within(screen.getByRole('dialog', { name: 'Copy Shoes' }))
    await user.type(dialog.getByRole('textbox', { name: 'Name for the copy' }), 'Banks{Enter}')
    expect(await dialog.findByText('A template named Banks exists. Nothing was created.')).toBeInTheDocument()

    await user.clear(dialog.getByRole('textbox', { name: 'Name for the copy' }))
    await user.type(dialog.getByRole('textbox', { name: 'Name for the copy' }), 'Boots{Enter}')
    await vi.waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(copy).toHaveFocus()
    expect(screen.getByRole('status')).toHaveTextContent('Boots was created as a copy of Shoes.')
    expect(sent.at(-1)).toEqual({ method: 'POST', url: '/api/layout-templates', body: { name: 'Boots', copy_of: 2 } })
  })

  it('offers no delete for the default and no rename for Standard', async () => {
    service()
    const user = userEvent.setup()
    open()
    await row('Standard')

    expect(screen.queryByRole('button', { name: 'Actions for Standard' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Copy Standard' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Actions for Retail' }))
    expect(await screen.findByRole('button', { name: 'Delete' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Rename' })).toBeInTheDocument()
  })

  it('names the companies a delete returns to the default', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()
    await row('Retail')

    await chooseAction(user, 'Retail', 'Delete')
    const dialog = within(screen.getByRole('dialog', { name: 'Delete Retail?' }))
    expect(await dialog.findByText('DECK returns to the default template, Standard.')).toBeInTheDocument()

    await user.click(dialog.getByRole('button', { name: 'Delete the template' }))

    await vi.waitFor(() => expect(screen.queryByText('Retail', { selector: 'li span' })).toBeNull())
    expect(screen.getByRole('status')).toHaveTextContent('Retail was deleted. DECK returns to Standard.')
    await vi.waitFor(() => expect(screen.getByRole('list', { name: 'Templates' })).toHaveFocus())
    expect(sent).toContainEqual({ method: 'DELETE', url: '/api/layout-templates/2', body: undefined })
    const readTheTemplate = vi.mocked(fetch).mock.calls.filter(([url, init]) => String(url).endsWith('/2') && init?.method === 'GET')
    expect(readTheTemplate, 'a deleted template is not read again').toHaveLength(1)
  })

  it('reads the companies of a template again, and keeps deleting unavailable until it has them', async () => {
    service()
    const answered = vi.mocked(fetch).getMockImplementation()!
    let failing = true
    vi.mocked(fetch).mockImplementation(async (url, init) =>
      failing && String(url).endsWith('/layout-templates/2')
        ? Response.json({ error: 'the database is down' }, { status: 503 })
        : answered(url, init),
    )
    const user = userEvent.setup()
    open()
    await row('Retail')

    await chooseAction(user, 'Retail', 'Delete')
    const dialog = within(screen.getByRole('dialog', { name: 'Delete Retail?' }))
    expect(await dialog.findByRole('alert')).toHaveTextContent('Its companies could not be read: the database is down')
    expect(dialog.getByRole('button', { name: 'Delete the template' })).toHaveAttribute('aria-disabled', 'true')

    failing = false
    await user.click(dialog.getByRole('button', { name: 'Try again' }))

    expect(await dialog.findByText('DECK returns to the default template, Standard.')).toBeInTheDocument()
  })

  it('marks another template as the default', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()
    await row('Retail')

    await chooseAction(user, 'Retail', 'Make default')

    await vi.waitFor(async () => expect(await row('Retail')).toHaveTextContent('Default'))
    await vi.waitFor(() => expect(screen.getByText('Retail', { selector: 'li span[tabindex]' })).toHaveFocus())
    expect(screen.getByRole('status')).toHaveTextContent('Retail is now the default.')
    expect(await row('Standard')).not.toHaveTextContent('Default ·')
    expect(sent).toEqual([{ method: 'PUT', url: '/api/layout-templates/2', body: { is_default: true } }])
  })
})
