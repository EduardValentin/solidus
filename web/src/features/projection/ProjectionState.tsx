import type { Projection } from '../../api/projections.ts'
import { Text } from '../../ui/Text.tsx'
import { day } from '../../ui/format.ts'

type Props = { state: Projection['state']; settledAt: Projection['settled_at'] }

export function ProjectionState({ state, settledAt }: Props) {
  const on = settledAt === null ? '' : ` on ${day(settledAt)}`
  const words = {
    proposed: 'Proposed',
    settled: `Settled${on}`,
    changed_since_settled: `Changed since it was settled${on}`,
  }[state]

  return <Text as="p" kind="support">{words}</Text>
}
