import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Verdict } from '../../api/projections.ts'
import { renderWithRouter } from '../../testing.tsx'
import { noVerdict, verdict } from './testing.ts'
import { VerdictSummary } from './VerdictSummary.tsx'

const CHANGED = 'The projection changed after this verdict.'

const show = (changes: Partial<Verdict> = {}) => renderWithRouter(<VerdictSummary verdict={verdict(changes)} />)

describe('VerdictSummary', () => {
  it('shows an investable verdict with both judgments and a link to its text', () => {
    show()

    expect(screen.getByText('Investable')).toBeVisible()
    expect(screen.getByText('Business fundamentals: passes')).toBeVisible()
    expect(screen.getByText('Management: passes')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Read the verdict' })).toHaveAttribute(
      'href',
      '/companies/NKE/research#section-verdict',
    )
    expect(screen.queryByText('Needs renewal')).toBeNull()
    expect(screen.queryByText(CHANGED)).toBeNull()
  })

  it('shows an uninvestable verdict and the judgment that failed', () => {
    show({ conclusion: 'uninvestable', management: 'fails' })

    expect(screen.getByText('Uninvestable')).toBeVisible()
    expect(screen.getByText('Business fundamentals: passes')).toBeVisible()
    expect(screen.getByText('Management: fails')).toBeVisible()
  })

  it('shows neither the conclusion nor the judgments of a verdict with findings', () => {
    show({ state: 'has_findings' })

    expect(screen.getByText('This verdict has findings and is not shown as passed.')).toBeVisible()
    expect(screen.queryByText('Investable')).toBeNull()
    expect(screen.queryByText(/^(Business fundamentals|Management):/)).toBeNull()
    expect(screen.getByRole('link', { name: 'Read the verdict' })).toBeVisible()
  })

  it('says that there is no verdict yet, and still shows the returns', () => {
    show(noVerdict())

    expect(screen.getByText('No verdict yet.')).toBeVisible()
    expect(screen.getByText('+8.4%')).toBeVisible()
    expect(screen.queryByRole('link')).toBeNull()
  })

  it('names the period of a verdict that needs renewal', () => {
    show({ needs_renewal: true, rests_on: 'FY2025' })

    expect(screen.getByText('Needs renewal')).toBeVisible()
    expect(screen.getByText('Rests on FY2025')).toBeVisible()
  })

  it('shows the returns with the sentence', () => {
    show({ returns: { bull: 12, base: null, bear: -2 } })

    expect(screen.getAllByRole('term').map((term) => term.textContent)).toEqual(['Bull', 'Base', 'Bear'])
    expect(screen.getAllByRole('definition').map((value) => value.textContent)).toEqual(['+12.0%', '—', '−2.0%'])
    expect(screen.getByText(verdict().returns_note)).toBeVisible()
  })

  it('marks a changed projection', () => {
    show({ projection_changed_since: true })

    expect(screen.getByText(CHANGED)).toBeVisible()
    expect(screen.getByText('Investable')).toBeVisible()
  })
})
