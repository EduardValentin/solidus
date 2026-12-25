import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithClient, serve } from '../../testing.tsx'
import { LatestQuestions } from './LatestQuestions.tsx'
import { group, message, thread } from './testing.ts'

describe('LatestQuestions', () => {
  it('links each latest question to its group', async () => {
    serve(() =>
      thread([
        group(message(7, 'Fourth?'), message(8, 'And?', 'failed', null)),
        group(message(5, 'Third?')),
        group(message(3, 'Second?')),
        group(message(1, 'First?')),
      ]),
    )
    renderWithClient(<LatestQuestions ticker="NKE" />)

    const latest = await screen.findByRole('link', { name: 'Fourth?' })

    expect(latest).toHaveAttribute('href', '/companies/NKE/questions#question-7')
    expect(latest.closest('li')).toHaveTextContent('1 follow-up')
    expect(latest.closest('li')).toHaveTextContent('Failed')
    expect(screen.getByRole('link', { name: 'Third?' })).toHaveAttribute('href', '/companies/NKE/questions#question-5')
    expect(screen.queryByRole('link', { name: 'First?' })).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'All questions' })).toHaveAttribute('href', '/companies/NKE/questions')
  })
})
