import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import type { CaseName } from '../../api/projections.ts'
import { renderWithRouter } from '../../testing.tsx'
import { CaseSwitch } from './CaseSwitch.tsx'
import { ProjectionTable } from './ProjectionTable.tsx'
import { projection } from './testing.ts'

function SwitchedTable() {
  const [shown, setShown] = useState<CaseName>('base')
  return (
    <>
      <CaseSwitch value={shown} onChange={setShown} />
      <ProjectionTable projection={projection()} case={shown} />
    </>
  )
}

const firstProjectedRevenue = () =>
  within(document.getElementById('row-revenue')!.closest('tr')!).getAllByRole('cell')[1]

describe('CaseSwitch', () => {
  it('is a group of three radios named Case', () => {
    renderWithRouter(<SwitchedTable />)

    const group = screen.getByRole('group', { name: 'Case' })
    expect(within(group).getAllByRole('radio')).toHaveLength(3)
    expect(within(group).getByRole('radio', { name: 'Base' })).toBeChecked()
  })

  it("switching the case shows that case's values", async () => {
    renderWithRouter(<SwitchedTable />)
    expect(firstProjectedRevenue()).toHaveTextContent('48,000')

    await userEvent.click(screen.getByRole('radio', { name: 'Bull' }))

    expect(firstProjectedRevenue()).toHaveTextContent('52,000')
    expect(screen.getByRole('region', { name: 'Bull case projection' })).toBeInTheDocument()
  })
})
