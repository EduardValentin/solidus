import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { Refusal } from './Refusal.tsx'

const refused = (message: string, reasons: string[]) => Object.assign(new Error(message), { reasons })

describe('Refusal', () => {
  it('shows the message and every reason', () => {
    const error = refused('the run was refused', ['NKE is not loaded', 'budget_usd must be above 0'])

    render(<Refusal error={error} />)

    expect(screen.getByRole('alert')).toHaveTextContent('the run was refused')
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual(error.reasons)
  })

  it('shows nothing without an error', () => {
    const { container } = render(<Refusal error={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})

it('says each reason once when the message only joins them', () => {
  render(
    <Refusal
      error={refused('the name is taken; the level is unknown', ['the name is taken', 'the level is unknown'])}
    />,
  )

  expect(screen.getByRole('alert')).toHaveTextContent(/^the name is taken\s*the level is unknown$/)
})
