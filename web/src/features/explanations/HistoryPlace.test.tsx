import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { HistoryPlace } from './HistoryPlace.tsx'
import { history } from './testing.ts'

describe('HistoryPlace', () => {
  it.each([
    ['lowest', 'The latest value is the lowest of the last 10 years.'],
    ['below_median', 'The latest value is below the median of the last 10 years.'],
    ['at_median', 'The latest value is at the median of the last 10 years.'],
    ['above_median', 'The latest value is above the median of the last 10 years.'],
    ['highest', 'The latest value is the highest of the last 10 years.'],
  ])('says where the latest value sits: %s', (position, sentence) => {
    render(<HistoryPlace ticker="NKE" unit="percent" history={history({ position })} />)

    expect(screen.getByText(sentence)).toBeInTheDocument()
  })

  it('counts quarters when the history is not annual', () => {
    render(<HistoryPlace ticker="NKE" unit="percent" history={history({ period_type: 'Q', periods: 8 })} />)

    expect(screen.getByText('The latest value is below the median of the last 8 quarters.')).toBeInTheDocument()
  })

  it('shows the lowest, median, highest and latest with their years', () => {
    render(<HistoryPlace ticker="NKE" unit="percent" history={history()} />)

    expect(screen.getAllByRole('definition').map((each) => each.textContent)).toEqual([
      '17.4% (FY2018)',
      '31.2%',
      '55.6% (FY2021)',
      '23.1% (FY2026)',
    ])
  })
})
