import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { company } from '../../pages/home/testing.tsx'
import { renderWithClient, serve } from '../../testing.tsx'
import { AskQuestion } from './AskQuestion.tsx'
import { QuestionHistory } from './QuestionHistory.tsx'
import { group, message, thread } from './testing.ts'

const NEW_QUESTION = 'Ask a new question about NIKE'
const CASH = group(message(1, 'Did cash cover it?'))
const ASKED = message(2, 'What about debt?', 'waiting', null)

describe('AskQuestion', () => {
  it('clears only the sent draft and focuses the new group', async () => {
    let stored = false
    const fetched = serve((method, url) => {
      if (url === '/api/companies') return [company({ name: 'NIKE' })]
      if (method === 'POST') {
        stored = true
        return { message: ASKED, question_id: 2, run_id: ASKED.reply.run_id }
      }
      return thread(stored ? [group(ASKED), CASH] : [CASH])
    })
    renderWithClient(<QuestionHistory ticker="NKE" />)
    const followUp = await screen.findByRole('textbox', { name: /Did cash cover it/ })
    await userEvent.type(followUp, 'kept draft')
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter' }), 'cash')

    const box = await screen.findByRole('textbox', { name: NEW_QUESTION })
    await userEvent.type(box, 'What about debt?')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))

    const summary = () => screen.getByText('What about debt?', { selector: 'summary b' }).closest('summary')!
    await waitFor(() => expect(summary()).toHaveFocus())
    expect(summary().closest('details')).toHaveAttribute('open')
    expect(box).toHaveValue('')
    expect(screen.getByRole('searchbox', { name: 'Filter' })).toHaveValue('')
    expect(screen.getByRole('textbox', { name: /Did cash cover it/ })).toHaveValue('kept draft')
    expect(fetched).toHaveBeenCalledWith(
      '/api/companies/NKE/thread',
      expect.objectContaining({ method: 'POST', body: '{"text":"What about debt?"}' }),
    )
  })

  it('shows a refusal beside the box and keeps the draft', async () => {
    const refusal = 'NKE is not loaded; load it with request_load first'
    const onSent = vi.fn()
    serve((method, url) => {
      if (url === '/api/companies') return [company({ name: 'NIKE' })]
      if (method === 'POST') return Response.json({ error: refusal, reasons: [refusal] }, { status: 422 })
      return thread([])
    })
    renderWithClient(<AskQuestion ticker="NKE" onSent={onSent} />)
    const box = await screen.findByRole('textbox', { name: NEW_QUESTION })

    await userEvent.type(box, 'What about debt?')
    await userEvent.click(screen.getByRole('button', { name: 'Send' }))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(refusal)
    expect(box.closest('form')).toContainElement(alert)
    expect(box).toHaveValue('What about debt?')
    expect(onSent).not.toHaveBeenCalled()
  })
})
