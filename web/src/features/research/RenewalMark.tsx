import type { ResearchItem } from '../../api/research.ts'
import { Badge } from '../../ui/Badge.tsx'

/** Says that an item rests on a period the company has reported past, in the service's words for that period. */
export function RenewalMark({ restsOn }: { restsOn: ResearchItem['rests_on'] }) {
  return (
    <Badge tone="watch" symbol="↻" wraps>
      Needs renewal{restsOn && ` · rests on ${restsOn}`}
    </Badge>
  )
}
