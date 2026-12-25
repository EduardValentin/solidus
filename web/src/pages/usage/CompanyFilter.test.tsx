import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'

import { company, renderWithClient, serve } from '../home/testing.tsx'
import { CompanyFilter } from './CompanyFilter.tsx'

function Address() {
  return <output>{useLocation().search}</output>
}

function open(address: string) {
  serve(() => [company(), company({ ticker: 'DECK', name: 'Deckers' })])
  renderWithClient(
    <MemoryRouter initialEntries={[address]}>
      <CompanyFilter />
      <Address />
    </MemoryRouter>,
  )
  return screen.getByRole('combobox', { name: 'Company' })
}

describe('CompanyFilter', () => {
  it('keeps the chosen company in the address', async () => {
    const select = open('/usage')
    const user = userEvent.setup()
    await screen.findByRole('option', { name: 'DECK' })

    await user.selectOptions(select, 'DECK')
    expect(screen.getByRole('status')).toHaveTextContent('?company=DECK')
    expect(select).toHaveValue('DECK')

    await user.selectOptions(select, 'All companies')
    expect(screen.getByRole('status')).toHaveTextContent(/^$/)
  })

  it('offers a company of the address that the list does not hold', () => {
    expect(open('/usage?company=ZZZ')).toHaveValue('ZZZ')
  })
})
