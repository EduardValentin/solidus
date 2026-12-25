import type { CaseName } from '../../api/projections.ts'
import { Radio } from '../../ui/Radio.tsx'

const CASES: { value: CaseName; label: string }[] = [
  { value: 'bull', label: 'Bull' },
  { value: 'base', label: 'Base' },
  { value: 'bear', label: 'Bear' },
]

export function CaseSwitch({ value, onChange }: { value: CaseName; onChange: (shown: CaseName) => void }) {
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="p-0 text-size-note font-label text-muted">Case</legend>
      <div className="flex flex-wrap gap-x-20 gap-y-8">
        {CASES.map((each) => (
          <Radio
            key={each.value}
            label={each.label}
            name="projection-case"
            checked={value === each.value}
            onChange={() => onChange(each.value)}
          />
        ))}
      </div>
    </fieldset>
  )
}
