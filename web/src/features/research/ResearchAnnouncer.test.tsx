import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { ResearchAnnouncer } from './ResearchAnnouncer.tsx'
import { judgment, section } from './testing.ts'

const unwritten = section('business', { state: 'missing', saved_at: null })

describe('ResearchAnnouncer', () => {
  it('says nothing about the first read', () => {
    const { rerender } = render(<ResearchAnnouncer items={undefined} />)

    rerender(<ResearchAnnouncer items={[section()]} />)

    expect(screen.getByRole('status')).toBeEmptyDOMElement()
  })

  it('names what is new and what was replaced since the last read', () => {
    const old = judgment('panel:1', { title: 'Revenue', saved_at: '2026-12-01T00:00:00Z' })
    const { rerender } = render(<ResearchAnnouncer items={[unwritten, old]} />)

    rerender(<ResearchAnnouncer items={[section(), judgment('panel:1', { title: 'Revenue' })]} />)

    expect(screen.getByRole('status')).toHaveTextContent('New research: Business. Replaced: Revenue.')
  })

  it('counts many instead of naming them', () => {
    const { rerender } = render(<ResearchAnnouncer items={[]} />)

    rerender(<ResearchAnnouncer items={['a', 'b', 'c', 'd'].map((key) => section(key))} />)

    expect(screen.getByRole('status')).toHaveTextContent('New research: 4 items.')
  })
})
