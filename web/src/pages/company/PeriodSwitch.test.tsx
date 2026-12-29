import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { openCompany } from './testing.tsx'

const radio = (name: string) => screen.getByRole('radio', { name })
const drawn = () => vi.waitFor(() => expect(screen.getAllByRole('slider', { name: /FY2024 – FY2026/ })).toHaveLength(2))

describe('PeriodSwitch', () => {
  it('asks every following panel again with the other period type', async () => {
    const { asked } = openCompany()
    await drawn()

    await userEvent.click(radio('Quarterly'))

    await vi.waitFor(() => expect(asked('/panels/1/data?period_type=Q')).toHaveLength(1))
    expect(radio('Quarterly')).toBeChecked()
    expect(screen.getByTestId('address')).toHaveTextContent('?period=quarterly')
  })

  it('does not ask a panel that stays annual', async () => {
    const { asked } = openCompany()
    await drawn()

    await userEvent.click(radio('Quarterly'))
    await vi.waitFor(() => expect(asked('/panels/1/data?period_type=Q')).toHaveLength(1))
    await userEvent.click(radio('Annual'))

    expect(asked('/panels/2/data')).toEqual([expect.stringContaining('period_type=FY')])
    expect(screen.getByTestId('address')).toHaveTextContent('')
  })

  it('reads its choice from the address', async () => {
    const { asked } = openCompany(undefined, '/companies/NKE?period=quarterly')
    await drawn()

    expect(radio('Quarterly')).toBeChecked()
    expect(asked('/panels/1/data')).toEqual([expect.stringContaining('period_type=Q')])
  })
})
