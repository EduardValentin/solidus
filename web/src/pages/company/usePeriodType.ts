import { useSearchParams } from 'react-router'

import type { PeriodType } from '../../api/panels.ts'
import { useSearchChange } from '../../features/company/useSearchChange.ts'

/** The period type the address names, as `?period=quarterly`, and how to choose the other. */
export function usePeriodType(): [PeriodType, (next: PeriodType) => void] {
  const [params] = useSearchParams()
  const changeSearch = useSearchChange()

  function choose(next: PeriodType) {
    changeSearch((current) => {
      if (next === 'Q') current.set('period', 'quarterly')
      else current.delete('period')
    })
  }

  return [params.get('period') === 'quarterly' ? 'Q' : 'FY', choose]
}
