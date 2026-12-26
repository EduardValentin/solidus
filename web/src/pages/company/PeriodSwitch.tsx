import type { PeriodType } from '../../api/panels.ts'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'

const choices = [
  { value: 'FY', label: 'Annual' },
  { value: 'Q', label: 'Quarterly' },
] as const

export function PeriodSwitch({
  periodType,
  onChange,
}: {
  periodType: PeriodType
  onChange: (next: PeriodType) => void
}) {
  return <SegmentedControl label="Period" value={periodType} options={choices} onChange={onChange} />
}
