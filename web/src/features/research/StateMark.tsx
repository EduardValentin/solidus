import type { ResearchItem } from '../../api/research.ts'
import { Badge, type Tone } from '../../ui/Badge.tsx'

const STATES: Record<ResearchItem['state'], { tone: Tone; symbol: string; words: string }> = {
  passed: { tone: 'fine', symbol: '✓', words: 'Passed' },
  has_findings: { tone: 'concern', symbol: '×', words: 'Withheld' },
  missing: { tone: 'info', symbol: '○', words: 'Not written' },
}

export function StateMark({ state }: { state: ResearchItem['state'] }) {
  const { tone, symbol, words } = STATES[state]
  return (
    <Badge tone={tone} symbol={symbol}>
      {words}
    </Badge>
  )
}
