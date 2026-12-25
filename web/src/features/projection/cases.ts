import type { CaseName } from '../../api/projections.ts'

export const CASES: { value: CaseName; label: string }[] = [
  { value: 'bull', label: 'Bull' },
  { value: 'base', label: 'Base' },
  { value: 'bear', label: 'Bear' },
]
