import type { JudgmentItem } from '../../api/research.ts'
import { Status } from '../../ui/Status.tsx'
import { RenewalMark } from './RenewalMark.tsx'
import { StateMark } from './StateMark.tsx'
import { withheldWords } from './withheldWords.ts'

/** A judgment's level, or why it has none, and whether it needs renewal. */
export function JudgmentState({ judgment }: { judgment: JudgmentItem }) {
  const { state, level, findings_count, needs_renewal, rests_on } = judgment
  return (
    <span className="flex flex-wrap items-center justify-end gap-x-3 gap-y-1">
      {state === 'passed' && level ? (
        <Status status={level} />
      ) : state === 'has_findings' ? (
        <Status status="withheld" label={withheldWords(findings_count)} />
      ) : (
        <StateMark state="missing" />
      )}
      {needs_renewal && <RenewalMark restsOn={rests_on} />}
    </span>
  )
}
