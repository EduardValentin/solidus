import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { citationsIn } from './citations.ts'
import { SourceReader } from './SourceReader.tsx'

const paths = ['business', 'risk_factors'].map((section) => ({ path: `NKE/annual-report-2025/${section}.md` }))

function filing() {
  return serve((_method, url) => {
    if (!url.includes('/lines')) return { documents: paths, more: 0 }
    const asked = new URL(url, 'http://localhost').searchParams
    const from = Number(asked.get('from_line'))
    const section = asked.get('path')!.includes('risk') ? 'Risk' : 'Business'
    return { from_line: from, to_line: from, total_lines: 2, lines: [{ line: from, text: `${section} line ${from}`, cut: false }] }
  })
}

async function open(inside: string) {
  renderWithClient(<SourceReader citation={citationsIn(inside, 'NKE')[0]!} />)
  await userEvent.click(screen.getByRole('button', { name: inside }))
  return screen.findByRole('dialog')
}

describe('SourceReader', () => {
  it('reads the filing text a page at a time and returns focus to the citation', async () => {
    const fetched = filing()
    const dialog = await open('annual report 2025, business')

    expect(await within(dialog).findByText('Business line 1')).toBeVisible()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Show more text' }))
    expect(await within(dialog).findByText('Business line 2')).toBeVisible()
    expect(within(dialog).queryByRole('button', { name: 'Show more text' })).not.toBeInTheDocument()
    expect(fetched.mock.calls[0]![0]).toContain('companies/NKE/documents?limit=200')

    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'annual report 2025, business' })).toHaveFocus()
  })

  it('offers each section a citation names', async () => {
    filing()
    const dialog = await open('annual report 2025, business and risk factors')

    await userEvent.click(await within(dialog).findByRole('radio', { name: 'Risk factors 2025' }))
    expect(await within(dialog).findByText('Risk line 1')).toBeVisible()
  })

  it.each(['annual report 2019, business', 'Reuters, Nike resets, 2026'])('says nothing is saved for %s', async (inside) => {
    filing()
    const dialog = await open(inside)

    expect(await within(dialog).findByText('No saved filing text matches this citation.')).toBeVisible()
  })

  it('says why the filings could not be read', async () => {
    serve(() => Response.json({ error: 'DECK is not loaded' }, { status: 404 }))
    const dialog = await open('DECK annual report 2025, business')

    expect(await within(dialog).findByRole('alert')).toHaveTextContent('DECK is not loaded')
  })
})
