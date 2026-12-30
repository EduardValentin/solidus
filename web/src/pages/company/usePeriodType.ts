import { useSearchParams } from 'react-router'

import type { PeriodType } from '../../api/panels.ts'
import { useSearchChange } from '../../features/company/useSearchChange.ts'

export function setPeriod(params: URLSearchParams, id: number, next: PeriodType) {
  const key = 'period-' + id
  const quarterly = next === 'Q'
  if (quarterly === (params.get('period') === 'quarterly')) params.delete(key)
  else params.set(key, quarterly ? 'quarterly' : 'annual')
}

export function usePeriodType(id: number): [PeriodType, (next: PeriodType) => void] {
  const [params] = useSearchParams()
  const changeSearch = useSearchChange()
  const period = params.get('period-' + id) ?? params.get('period')
  return [period === 'quarterly' ? 'Q' : 'FY', (next) => changeSearch((current) => setPeriod(current, id, next))]
}
