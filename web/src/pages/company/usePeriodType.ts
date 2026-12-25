import { useSearchParams } from 'react-router'

import type { PeriodType } from '../../api/panels.ts'

/** The period type the address names, as `?period=quarterly`, and how to choose the other. */
export function usePeriodType(): [PeriodType, (next: PeriodType) => void] {
  const [params, setParams] = useSearchParams()

  function choose(next: PeriodType) {
    setParams(
      (current) => {
        if (next === 'Q') current.set('period', 'quarterly')
        else current.delete('period')
        return current
      },
      { replace: true },
    )
  }

  return [params.get('period') === 'quarterly' ? 'Q' : 'FY', choose]
}
