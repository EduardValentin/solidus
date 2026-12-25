import { useId } from 'react'

import type { PeriodType } from '../../api/panels.ts'
import { Radio } from '../../ui/Radio.tsx'

const CHOICES: [PeriodType, string][] = [
  ['FY', 'Annual'],
  ['Q', 'Quarterly'],
]

export function PeriodSwitch({ periodType, onChange }: { periodType: PeriodType; onChange: (next: PeriodType) => void }) {
  const name = useId()

  return (
    <fieldset className="m-0 flex flex-wrap items-center gap-16 border-0 p-0">
      <legend className="sr-only">Period</legend>
      {CHOICES.map(([value, label]) => (
        <Radio key={value} name={name} label={label} checked={periodType === value} onChange={() => onChange(value)} />
      ))}
    </fieldset>
  )
}
