import type { ReplyState } from '../../api/thread.ts'
import { Badge, type Tone } from '../../ui/Badge.tsx'

const STATES: Record<ReplyState, { tone: Tone; symbol: string; word: string }> = {
  waiting: { tone: 'info', symbol: '◷', word: 'Waiting' },
  working: { tone: 'info', symbol: '▶', word: 'Working' },
  done: { tone: 'fine', symbol: '✓', word: 'Done' },
  failed: { tone: 'concern', symbol: '×', word: 'Failed' },
  cancelled: { tone: 'watch', symbol: '■', word: 'Cancelled' },
  budget_reached: { tone: 'watch', symbol: '⊣', word: 'Budget reached' },
}

export function ReplyBadge({ state }: { state: ReplyState }) {
  const { tone, symbol, word } = STATES[state]
  return (
    <Badge tone={tone} symbol={symbol}>
      {word}
    </Badge>
  )
}
