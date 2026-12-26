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

const section = (name: string) => screen.findByRole('region', { name })

describe('LayoutTemplatesPage', () => {
  it('lists templates with their counts', async () => {
    service({ more: 3 })
    open('/layout-templates?company=NKE')

    const standard = await section('Standard · Default')
    expect(standard).toHaveTextContent('12 panels · 2 companies')
    expect(standard).toHaveTextContent('Used for new companies')
    expect(await section('Retail')).toHaveTextContent('1 panel · 1 company')
    expect(screen.getByText('3 more templates are not shown.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Arrange NKE' })).toHaveAttribute('href', '/companies/NKE/arrange')
  })

  it('creates, renames and copies a template', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()
    await section('Retail')
    const create = within(await section('Create a template')).getByRole('textbox', { name: 'Name' })

    await user.type(create, 'Banks{Enter}')
    expect(await section('Banks')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Banks was created.')

    await user.type(create, 'Retail{Enter}')
    await vi.waitFor(() =>
      expect(screen.getByRole('status')).toHaveTextContent('A template named Retail exists. Nothing was created.'),
    )

    const retail = within(await section('Retail'))
    const name = retail.getByRole('textbox', { name: 'Name' })
    await user.clear(name)
    await user.type(name, 'Standard{Enter}')
    const refusal = await retail.findByRole('alert')
    expect(refusal).toHaveTextContent('the change was refused')
    expect(refusal).toHaveTextContent('a layout template named Standard exists; choose another name')

    await user.clear(name)
    await user.type(name, 'Shoes{Enter}')
    expect(await section('Shoes')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Retail was renamed to Shoes.')

    const copy = within(await section('Shoes')).getByRole('button', { name: 'Copy Shoes' })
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
    open()

    const standard = within(await section('Standard · Default'))
    expect(standard.queryByRole('button', { name: /Rename|Delete|Make/ })).toBeNull()
    expect(standard.queryByRole('textbox')).toBeNull()
    expect(standard.getByRole('button', { name: 'Copy Standard' })).toBeInTheDocument()
    const retail = within(await section('Retail'))
    expect(retail.getByRole('button', { name: 'Delete Retail' })).toBeInTheDocument()
    expect(retail.getByRole('button', { name: 'Rename Retail' })).toBeInTheDocument()
  })

  it('names the companies a delete returns to the default', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()

    await user.click(within(await section('Retail')).getByRole('button', { name: 'Delete Retail' }))
    const dialog = within(screen.getByRole('dialog', { name: 'Delete Retail?' }))
    expect(await dialog.findByText('DECK returns to the default template, Standard.')).toBeInTheDocument()

    await user.click(dialog.getByRole('button', { name: 'Delete the template' }))

    await vi.waitFor(() => expect(screen.queryByRole('region', { name: 'Retail' })).toBeNull())
    expect(screen.getByRole('status')).toHaveTextContent('Retail was deleted. DECK returns to Standard.')
    expect(screen.getByRole('group', { name: 'Templates' })).toHaveFocus()
    expect(sent).toContainEqual({ method: 'DELETE', url: '/api/layout-templates/2', body: undefined })
    const readTheTemplate = vi.mocked(fetch).mock.calls.filter(([url, init]) => String(url).endsWith('/2') && init?.method === 'GET')
    expect(readTheTemplate, 'a deleted template is not read again').toHaveLength(1)
  })

  it('marks another template as the default', async () => {
    const sent = service()
    const user = userEvent.setup()
    open()

    await user.click(within(await section('Retail')).getByRole('button', { name: 'Make Retail the default' }))

    const retail = await section('Retail · Default')
    expect(within(retail).queryByRole('button', { name: 'Delete Retail' })).toBeNull()
    expect(within(retail).getByRole('heading')).toHaveFocus()
    expect(screen.getByRole('status')).toHaveTextContent('Retail is now the default.')
    expect(await section('Standard')).not.toHaveTextContent('Used for new companies')
    expect(sent).toEqual([{ method: 'PUT', url: '/api/layout-templates/2', body: { is_default: true } }])
  })
})
