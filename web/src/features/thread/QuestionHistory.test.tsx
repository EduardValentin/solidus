import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useLayout } from '../../api/panels.ts'
import { company, renderWithRouter, serve } from '../../testing.tsx'
import { run } from '../runs/testing.ts'
import { QuestionHistory } from './QuestionHistory.tsx'
import { group, message, thread } from './testing.ts'

const CASH = group(message(1, 'Did cash cover it?'))
const SHOES = group(message(2, 'How much is shoes?'))

const groupOf = (question: string) => screen.getByText(question, { selector: 'summary b' }).closest('details')!

function answering(url: string) {
  if (url === '/api/companies') return [company({ name: 'NIKE' })]
  const asked = new URL(url, 'http://localhost').searchParams
  if (asked.get('search')) return thread([SHOES])
  if (asked.get('offset') === '2') return thread([group(message(3, 'An old one?'))])
  return thread([SHOES, CASH], { more: 1 })
}

function LayoutReader() {
  useLayout('NKE')
  return null
}

describe('QuestionHistory', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn()
  })

  it('opens the group its address names', async () => {
    serve((_, url) => answering(url))
    renderWithRouter(<QuestionHistory ticker="NKE" />, { at: '/companies/NKE/questions#question-3' })

    await screen.findByText('An old one?', { selector: 'summary b' })

    await waitFor(() => expect(groupOf('An old one?')).toHaveAttribute('open'))
    expect(groupOf('An old one?')).toHaveAttribute('id', 'question-3')
    expect(groupOf('Did cash cover it?')).not.toHaveAttribute('open')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  })

  it('opens the groups that match and restores them when the filter clears', async () => {
    serve((_, url) => answering(url))
    renderWithRouter(<QuestionHistory ticker="NKE" />)
    await userEvent.click(await screen.findByText('Did cash cover it?', { selector: 'summary b' }))
    await waitFor(() => expect(groupOf('Did cash cover it?')).toHaveAttribute('open'))
    await userEvent.type(screen.getByRole('textbox', { name: /Did cash cover it/ }), 'kept draft')

    const filter = screen.getByRole('searchbox', { name: 'Filter' })
    await userEvent.type(filter, 'shoes')

    await waitFor(() => expect(screen.queryByText('Did cash cover it?', { selector: 'summary b' })).not.toBeInTheDocument())
    expect(groupOf('How much is shoes?')).toHaveAttribute('open')

    await userEvent.clear(filter)

    await waitFor(() => expect(groupOf('Did cash cover it?')).toHaveAttribute('open'))
    expect(groupOf('How much is shoes?')).not.toHaveAttribute('open')
    expect(screen.getByRole('textbox', { name: /Did cash cover it/ })).toHaveValue('kept draft')
  })

  it('asks for older questions', async () => {
    const fetched = serve((_, url) => answering(url))
    renderWithRouter(<QuestionHistory ticker="NKE" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Show older questions (1)' }))

    expect(await screen.findByText('An old one?', { selector: 'summary b' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/thread?limit=20&offset=2', { method: 'GET' })
    expect(screen.queryByRole('button', { name: /Show older/ })).not.toBeInTheDocument()
  })

  it('disables every send while a reply is written and keeps the drafts', async () => {
    const working = group(message(3, 'What is being asked?', 'working', null))
    const failed = group(message(4, 'What failed?', 'failed', null))
    serve((_, url) =>
      url === '/api/companies'
        ? [company({ name: 'NIKE' })]
        : thread([working, failed, CASH], { working: { question_id: 3, message_id: 3, run_id: 103 } }),
    )
    renderWithRouter(<QuestionHistory ticker="NKE" />)
    const followUp = await screen.findByRole('textbox', { name: /Did cash cover it/ })
    const box = screen.getByRole('textbox', { name: /Ask a new question/ })

    await userEvent.type(followUp, 'a follow-up')
    await userEvent.type(box, 'a question')

    const sends = screen.getAllByRole('button', { name: /^Send/ })
    expect(sends.map((each) => each.textContent)).toEqual(['Send', 'Send again', 'Send follow-up'])
    for (const send of sends) {
      expect(send).toHaveAttribute('aria-disabled', 'true')
      expect(send).toHaveAccessibleDescription('A reply is in progress. Your draft will stay here.')
    }
    expect(followUp).toHaveValue('a follow-up')
    expect(box).toHaveValue('a question')
  })

  it('announces a finished reply once and keeps the focus', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let done = false
    const fetched = serve((_, url) => {
      if (url === '/api/companies') return [company({ name: 'NIKE' })]
      if (url === '/api/runs/103') return run({ id: 103, status: done ? 'completed' : 'running' })
      return done
        ? thread([group(message(3, 'Still coming?')), CASH])
        : thread([group(message(3, 'Still coming?', 'working', null)), CASH], {
            working: { question_id: 3, message_id: 3, run_id: 103 },
          })
    })
    const { container } = renderWithRouter(<QuestionHistory ticker="NKE" />)
    const region = () => container.querySelector('[aria-live="polite"]')!
    await waitFor(() => expect(region()).toHaveTextContent('A reply is being written.'))
    const box = screen.getByRole('textbox', { name: /Ask a new question/ })
    await userEvent.type(box, 'half a ques')
    const said = vi.fn()
    new MutationObserver(said).observe(region(), { childList: true, characterData: true, subtree: true })

    done = true
    await vi.advanceTimersByTimeAsync(2000)
    await waitFor(() => expect(region()).toHaveTextContent('The reply has ended.'))
    const calls = fetched.mock.calls.length
    await vi.advanceTimersByTimeAsync(6000)

    expect(said).toHaveBeenCalledTimes(1)
    expect(container.querySelectorAll('[aria-live]')).toHaveLength(1)
    expect(fetched.mock.calls).toHaveLength(calls)
    expect(box).toHaveFocus()
    expect(box).toHaveValue('half a ques')
  })

  it('reads the layout again when a reply ends', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let done = false
    const fetched = serve((_, url) => {
      if (url === '/api/companies') return [company({ name: 'NIKE' })]
      if (url.startsWith('/api/companies/NKE/layout')) return { panels: [] }
      if (url === '/api/runs/103') return run({ id: 103, status: done ? 'completed' : 'running' })
      return done
        ? thread([group(message(3, 'Add a chart'))])
        : thread([group(message(3, 'Add a chart', 'working', null))], {
            working: { question_id: 3, message_id: 3, run_id: 103 },
          })
    })
    const asked = (path: string) => fetched.mock.calls.filter(([url]) => url.split('?')[0] === path).length
    renderWithRouter(
      <>
        <LayoutReader />
        <QuestionHistory ticker="NKE" />
      </>,
    )
    await waitFor(() => expect(asked('/api/runs/103')).toBe(1))
    await vi.advanceTimersByTimeAsync(1000)
    expect(asked('/api/companies/NKE/layout')).toBe(1)

    done = true
    await vi.advanceTimersByTimeAsync(2000)

    await waitFor(() => expect(asked('/api/companies/NKE/layout')).toBeGreaterThan(1))
  })
})
