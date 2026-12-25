import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { CaseSummary } from './CaseSummary.tsx'
import { projection, unvaluedCase, valuedCase } from './testing.ts'

const column = (name: string) => screen.getByText(name, { selector: 'dt' }).parentElement!

describe('CaseSummary', () => {
  it('shows the return with its sign and the last year beneath each case', () => {
    const bear = { ...valuedCase('bear'), yearly_return_pct: -2 }
    render(<CaseSummary projection={projection({ cases: [valuedCase('bull'), valuedCase('base'), bear] })} />)

    expect(column('Base')).toHaveTextContent('+8.4%')
    expect(column('Base')).toHaveTextContent('Share price$100.00')
    expect(column('Base')).toHaveTextContent('Revenue52,000')
    expect(column('Base')).toHaveTextContent('EPS$2.40')
    expect(column('Bear')).toHaveTextContent('−2.0%')
    expect(screen.getByText(/FY2031/)).toBeInTheDocument()
  })

  it('shows dashes for a case without values', () => {
    render(<CaseSummary projection={projection({ cases: [unvaluedCase('bull'), valuedCase('base')] })} />)

    expect(column('Bull')).toHaveTextContent('Bull—Share price—Revenue—EPS—')
    expect(column('Bear')).toHaveTextContent('Bear—Share price—Revenue—EPS—')
  })

  it('lists no warnings when the service gives none', () => {
    render(<CaseSummary projection={projection()} />)

    expect(screen.queryByRole('list')).not.toBeInTheDocument()
  })
})
