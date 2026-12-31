import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { useResearch, type JudgmentItem } from '../../api/research.ts'
import { term } from '../../explanations/testing.ts'
import { renderWithClient, serve } from '../../testing.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { judgment } from './testing.ts'

function Read() {
  const item = useResearch('NKE').data?.items[0]
  return item ? <JudgmentDetail ticker="NKE" judgment={item as JudgmentItem} /> : null
}

function open(needsRenewal: boolean, confirm?: () => unknown) {
  let confirmed = false
  const fetched = serve((method, url) => {
    if (method === 'POST') {
      confirmed = true
      return confirm?.() ?? {}
    }
    if (url.includes('/research')) {
      return { items: [judgment(undefined, { needs_renewal: needsRenewal && !confirmed, rests_on: 'FY2025' })] }
    }
    if (url.includes('/explanations')) {
      return { kind: 'judgment_level', entries: [term({ key: 'fine', label: 'Fine', what: 'Nothing to act on.' })], more: 0 }
    }
    return { runs: [], more: 0 }
  })
  renderWithClient(<Read />)
  return () => fetched.mock.calls.filter(([, init]) => init?.method === 'POST').map(([url, init]) => [url, init?.body])
}

describe('JudgmentDetail', () => {
  it('confirms unchanged and drops the mark', async () => {
    const posted = open(true)
    expect(await screen.findByText(/Needs renewal/)).toBeVisible()

    await userEvent.click(screen.getByRole('button', { name: 'Confirm unchanged' }))

    await waitFor(() => expect(screen.queryByText(/Needs renewal/)).toBeNull())
    expect(screen.queryByRole('button', { name: 'Confirm unchanged' })).toBeNull()
    expect(screen.getByText('The stored text.').closest('[tabindex="-1"]')).toHaveFocus()
    expect(posted()).toEqual([
      ['/api/companies/NKE/judgments/confirm', JSON.stringify({ target: 'statement:balance_sheet' })],
    ])
  })

  it('offers no confirmation for one that holds', async () => {
    open(false)

    expect(await screen.findByText('Rests on FY2025')).toBeVisible()
    expect(screen.getByRole('button', { name: 'Judge again' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Confirm unchanged' })).toBeNull()
  })

  it("shows the service's reasons when the confirmation is refused", async () => {
    open(true, () => Response.json({ error: 'refused', reasons: ['it has findings'] }, { status: 422 }))

    await userEvent.click(await screen.findByRole('button', { name: 'Confirm unchanged' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('it has findings')
  })

  it('names each source in words, a figure as the page labels it', async () => {
    const sources = [
      { kind: 'figure' as const, ref: 'metric:fcf:FY', note: 'FY2024 and FY2026' },
      { kind: 'document' as const, ref: 'NKE/press-release-2026-12-17.md', note: '' },
    ]
    serve((_method, url) => {
      if (url.includes('/documents/lines')) return { lines: [{ line: 1, text: 'Reported sales.' }], total_lines: 1, to_line: 1 }
      if (url.endsWith('/figures')) {
        return [{ address: { company: 'NKE', source: 'metric', name: 'fcf', period_type: 'FY' }, label: 'Free cash flow', unit: 'USD' }]
      }
      if (url.includes('/research')) return { items: [judgment(undefined, { sources })] }
      return { runs: [], more: 0 }
    })
    renderWithClient(<Read />)

    expect(await screen.findByText('Free cash flow')).toBeVisible()
    expect(screen.getByText('FY2024 and FY2026')).toBeVisible()
    await userEvent.click(screen.getByRole('button', { name: 'Press release, 17 Dec 2026' }))
    expect(await screen.findByText('Reported sales.')).toBeVisible()
  })

  it('offers the explain control for the level', async () => {
    open(false)

    await userEvent.click(await screen.findByRole('button', { name: 'Explain Fine' }))

    expect(await screen.findByText('Nothing to act on.')).toBeVisible()
  })
})
