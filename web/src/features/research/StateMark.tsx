import type { ResearchItem } from '../../api/research.ts'
import { Status, type StatusName } from '../../ui/Status.tsx'

const STATES: Record<ResearchItem['state'], StatusName> = {
  passed: 'passed',
  has_findings: 'withheld',
  missing: 'not_written',
}

export function StateMark({ state }: { state: ResearchItem['state'] }) {
  return <Status status={STATES[state]} />
}
