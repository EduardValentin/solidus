import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { ProjectionTracking } from '../../api/projections.ts'
import { TrackingStatus } from './TrackingStatus.tsx'
import { projection, tracked, tracking } from './testing.ts'

const show = (answer: ProjectionTracking) =>
  render(<TrackingStatus projection={projection()} tracking={answer} case="base" />)

const rows = () => screen.getAllByRole('row').slice(1)

const growth = () => screen.getByRole('rowheader', { name: /^Growth/ }).closest('tr')!

const cells = (row: HTMLElement) =>
  within(row)
    .getAllByRole('cell')
    .map((cell) => cell.textContent)

const completed = { fiscal_year: 2027, assumed: 3, reported: 4, status: 'ahead' } as const
const inProgress = {
  fiscal_year: 2028,
  fiscal_quarter: 2,
  assumed: 3,
  reported: 1,
  status: 'behind',
  in_progress: true,
} as const

describe('TrackingStatus', () => {
  it.each([
    ['ahead', '↑', 'Ahead'],
    ['on_track', '✓', 'On track'],
    ['behind', '↓', 'Behind'],
    ['no_data', '∅', 'No data'],
  ] as const)('shows %s with its cue and word', (status, cue, word) => {
    show(tracking([tracked('growth', { status, completed: { ...completed, status } })]))

    expect(cells(growth())).toEqual(['FY2027', '3.0%', '4.0%', `${cue}${word}`])
    expect(within(growth()).getByText(cue)).toHaveAttribute('aria-hidden', 'true')
  })

  it('a year in progress is labelled', () => {
    show(tracking([tracked('growth', { status: 'ahead', completed, in_progress: inProgress })]))

    const [first, second] = rows()
    expect(cells(first)).toEqual(['FY2027', '3.0%', '4.0%', '↑Ahead'])
    expect(cells(second)).toEqual([
      'in progress, trailing twelve months through Q2 FY2028',
      '3.0%',
      '1.0%',
      '↓Behind',
    ])
  })

  it('shows a year in progress alone when no year has completed', () => {
    show(tracking([tracked('growth', { status: 'behind', in_progress: inProgress })]))

    expect(cells(growth())[0]).toBe('in progress, trailing twelve months through Q2 FY2028')
    expect(screen.getAllByRole('rowheader', { name: /^Growth/ })).toHaveLength(1)
  })

  it('gives the reason when nothing is reported', () => {
    show(tracking([tracked('growth', { reason: 'nothing was reported after FY2026' })]))

    expect(cells(growth())).toEqual(['—', '—', 'nothing was reported after FY2026', '∅No data'])
  })

  it('an untracked assumption reads Not tracked', () => {
    show(tracking([tracked('growth')]))

    const margin = screen.getByRole('rowheader', { name: /^Gross margin/ }).closest('tr')!
    expect(cells(margin)).toEqual(['Not tracked'])
    expect(screen.queryByRole('rowheader', { name: /^Revenue/ })).not.toBeInTheDocument()
  })

  it("the rule is shown in the service's words", () => {
    show(tracking([tracked('growth')]))

    expect(screen.getByText('The rule, exactly as the service words it.')).toBeInTheDocument()
  })

  it('shows nothing for a case without values', () => {
    const { container } = render(
      <TrackingStatus projection={projection()} tracking={tracking([tracked('growth')])} case="bear" />,
    )

    expect(container).toBeEmptyDOMElement()
  })
})
