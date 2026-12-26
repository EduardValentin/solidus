import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { section } from './testing.ts'
import { WithheldSection } from './WithheldSection.tsx'

const finding = (text: string) => ({ rule: 'unstored_figure', line: 1, text })

describe('WithheldSection', () => {
  it('shows the findings and not the body', () => {
    const findings = [finding('The first claim needs a source.'), finding('The second needs a period.')]
    render(<WithheldSection section={section('risks', { state: 'has_findings', findings, findings_count: 2 })} />)

    expect(screen.getByText('Written, but withheld: 2 findings')).toBeVisible()
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual(findings.map((each) => each.text))
    expect(screen.queryByText('The stored text.')).not.toBeInTheDocument()
  })
})
