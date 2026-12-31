import type { CaseName } from '../../api/projections.ts'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { CASES } from './cases.ts'

export function CaseSwitch({ value, onChange }: { value: CaseName; onChange: (shown: CaseName) => void }) {
  return <SegmentedControl equal label="Case" options={CASES} value={value} onChange={onChange} />
}
