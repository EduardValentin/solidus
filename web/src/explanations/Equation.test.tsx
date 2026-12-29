import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { Equation } from './Equation.tsx'

it.each(['a-b / c', 'a / b*c', 'a / b/c', 'a + b / c'])('keeps %s inline to preserve precedence', (text) => {
  render(<Equation text={text} />)

  expect(screen.getByText('÷')).toBeVisible()
})

it('stacks a grouped numerator above its denominator and keeps the percentage multiplier outside', () => {
  render(<Equation text="(Operating cash flow − Capital expenditures) ÷ Revenue × 100" />)

  expect(screen.getByText('Revenue')).toBeVisible()
  expect(screen.getByText('× 100')).toBeVisible()
  expect(screen.queryByText('÷')).toBeNull()
})
