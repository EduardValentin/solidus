import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { renderWithRouter, serve } from '../../testing.tsx'
import { SectionView } from './SectionView.tsx'
import { section } from './testing.ts'

const show = (changes: Parameters<typeof section>[1] = {}, key = 'business') => {
  serve(() => ({}))
  return renderWithRouter(<SectionView ticker="NKE" section={section(key, changes)} />)
}

describe('SectionView', () => {
  it("shows a section's title, period and state", () => {
    const { container } = show()

    expect(screen.getByRole('heading', { level: 2, name: 'Business' })).toBeVisible()
    expect(screen.getByText('FY2026')).toBeVisible()
    expect(screen.getByText('Passed')).toBeVisible()
    expect(screen.getByText('The stored text.')).toBeVisible()
    expect(screen.getByRole('link', { name: 'Contents ↑' })).toHaveAttribute('href', '/#contents')
    expect(container.querySelector('article')).toHaveAttribute('id', 'section-business')
  })

  it('shows no body for one not written', () => {
    show({ state: 'missing', rests_on: null, text: null }, 'calls/FY2026Q1')

    expect(screen.getByText('Not written')).toBeVisible()
    expect(screen.queryByText('The stored text.')).not.toBeInTheDocument()
    expect(screen.queryByText('FY2026')).not.toBeInTheDocument()
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('keeps the period of one that needs renewal in its mark', () => {
    show({ needs_renewal: true, rests_on: 'FY2025' })

    expect(screen.getByText('Needs renewal · rests on FY2025')).toBeVisible()
    expect(screen.queryByText('FY2025')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Confirm unchanged' })).not.toBeInTheDocument()
  })
})
