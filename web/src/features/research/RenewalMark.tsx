import type { ResearchItem } from '../../api/research.ts'
import { Status } from '../../ui/Status.tsx'

/** Says that an item rests on a period the company has reported past, in the service's words for that period. */
export function RenewalMark({ restsOn }: { restsOn: ResearchItem['rests_on'] }) {
  return <Status status="needs_renewal" period={restsOn ? `rests on ${restsOn}` : undefined} />
}
