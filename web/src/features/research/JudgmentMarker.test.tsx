import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { CircleCheck, OctagonAlert, TriangleAlert, type LucideIcon } from 'lucide-react'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'

import type { JudgmentItem } from '../../api/research.ts'
import { renderWithClient } from '../../testing.tsx'
import { JudgmentMarker } from './JudgmentMarker.tsx'
import { judgment, serveRuns } from './testing.ts'

function draw(changes: Partial<JudgmentItem> = {}, onStarted = vi.fn()) {
  const fetched = serveRuns()
  renderWithClient(
    <JudgmentMarker ticker="NKE" judgment={judgment('statement:balance_sheet', changes)} onStarted={onStarted} />,
  )
  return { fetched, onStarted }
}

function shapeOf(Icon: LucideIcon) {
  const holder = document.createElement('div')
  holder.innerHTML = renderToStaticMarkup(createElement(Icon))
  return holder.querySelector('svg')!.innerHTML
}

const marker = () => screen.getByRole('button', { name: /judgment of Balance sheet$/ })
const detail = () => screen.queryByRole('dialog', { name: 'Balance sheet' })

describe('JudgmentMarker', () => {
  it.each([
    ['fine', 'Fine', CircleCheck],
    ['watch', 'Watch', TriangleAlert],
    ['concern', 'Concern', OctagonAlert],
  ] as const)('shows %s with its word and cue', (level, word, cue) => {
    draw({ level })

    expect(marker()).toHaveAccessibleName(`${word} judgment of Balance sheet`)
    expect(within(marker()).getByText(word)).toBeVisible()
    expect(marker().querySelector('svg')!.innerHTML).toBe(shapeOf(cue))
  })

  it('opens its detail with the keyboard and closes it with Escape', async () => {
    const { fetched } = draw({ text: 'Cash covers the debt.' })
    expect(detail()).toBeNull()

    await userEvent.tab()
    expect(marker()).toHaveFocus()
    await userEvent.keyboard('{Enter}')
    expect(detail()).toHaveTextContent('Cash covers the debt.')

    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(detail()).toBeNull())
    expect(marker()).toHaveFocus()
    expect(fetched.mock.calls.every(([, init]) => (init?.method ?? 'GET') === 'GET')).toBe(true)
  })

  it('never opens by hover', async () => {
    draw()

    await userEvent.hover(marker())
    fireEvent.mouseEnter(marker())

    expect(detail()).toBeNull()
  })

  it('shows each source', async () => {
    draw({
      sources: [
        { kind: 'figure', ref: 'line_item:total_debt:FY', note: '' },
        { kind: 'document', ref: 'NKE/notes.md', note: 'note 7, long-term debt' },
      ],
    })

    await userEvent.click(marker())

    const sources = within(screen.getByRole('list', { name: 'Sources' })).getAllByRole('listitem')
    expect(sources.map((each) => each.textContent)).toEqual([
      'Figure: Total debt',
      'Document: Notes, note 7, long-term debt',
    ])
  })

  it('shows the renewal mark with the period it rests on', async () => {
    draw({ needs_renewal: true, rests_on: 'FY2025 Q4' })

    await userEvent.click(marker())

    expect(detail()).toHaveTextContent('Needs renewal · rests on FY2025 Q4')
  })

  it('closes its detail once a run has started', async () => {
    const { onStarted } = draw()

    await userEvent.click(marker())
    await userEvent.click(await screen.findByRole('button', { name: 'Judge again' }))
    await waitFor(() => expect(screen.getByRole('spinbutton')).toHaveValue(2))
    await userEvent.click(screen.getByRole('button', { name: 'Start' }))

    await waitFor(() => expect(onStarted).toHaveBeenCalledWith(expect.objectContaining({ id: 9 })))
    await waitFor(() => expect(detail()).toBeNull())
  })
})
