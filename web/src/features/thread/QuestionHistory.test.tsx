import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { company } from '../../pages/home/testing.tsx'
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

describe('QuestionHistory', () => {
  beforeEach(() => {
    Element.prototype.scrollIntoView = vi.fn()
  })

  it('opens the group its address names', async () => {
    serve((_, url) => answering(url))
    renderWithClient(<QuestionHistory ticker="NKE" />, { at: '/companies/NKE/questions#question-3' })

    await screen.findByText('An old one?', { selector: 'summary b' })

    await waitFor(() => expect(groupOf('An old one?')).toHaveAttribute('open'))
    expect(groupOf('An old one?')).toHaveAttribute('id', 'question-3')
    expect(groupOf('Did cash cover it?')).not.toHaveAttribute('open')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  })

  it('opens the groups that match and restores them when the filter clears', async () => {
    serve((_, url) => answering(url))
    renderWithClient(<QuestionHistory ticker="NKE" />)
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
    renderWithClient(<QuestionHistory ticker="NKE" />)

    await userEvent.click(await screen.findByRole('button', { name: 'Show older questions (1)' }))

    expect(await screen.findByText('An old one?', { selector: 'summary b' })).toBeInTheDocument()
    expect(fetched).toHaveBeenCalledWith('/api/companies/NKE/thread?limit=20&offset=2', { method: 'GET' })
    expect(screen.queryByRole('button', { name: /Show older/ })).not.toBeInTheDocument()
  })
})
