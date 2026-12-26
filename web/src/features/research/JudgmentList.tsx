import { useId, type KeyboardEvent } from 'react'

import type { JudgmentItem, ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Badge } from '../../ui/Badge.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { judgmentAnchor, targetOf } from './anchors.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { LevelBadge } from './LevelBadge.tsx'
import { RenewalMark } from './RenewalMark.tsx'
import { withheldWords } from './withheldWords.ts'

const ROW = 'scroll-mt-16 border-t border-border target:border-accent'
const HEAD = 'flex min-h-target flex-wrap items-center justify-between gap-8 py-8'

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void }

/** Every judgment in the service's order, each with its level; a reason opens in place. */
export function JudgmentList({ ticker, items, onStarted }: Props) {
  const headingId = useId()
  const judgments = items.filter((item): item is JudgmentItem => item.kind === 'judgment')

  return (
    <section id="judgments" tabIndex={-1} className={`${boxStyle} scroll-mt-16`}>
      <h2 id={headingId} className="mt-0">
        Financial judgments
      </h2>
      <ul aria-labelledby={headingId} className="m-0 list-none p-0">
        {judgments.map((judgment) => (
          <li key={judgment.item}>
            <Row ticker={ticker} judgment={judgment} onStarted={onStarted} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Row({ ticker, judgment, onStarted }: { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }) {
  const { item, title, state, level, needs_renewal, rests_on, findings_count } = judgment
  const anchor = judgmentAnchor(item)
  const name = <span className="flex-1 basis-row-label font-label">{title}</span>

  if (state !== 'passed' || !level) {
    const withheld = state === 'has_findings'
    return (
      <div id={anchor} tabIndex={-1} className={ROW}>
        <div className={HEAD}>
          {name}
          {withheld ? (
            <Badge tone="concern" symbol="×" wraps>
              {withheldWords(findings_count)}
            </Badge>
          ) : (
            <Badge tone="info" symbol="○">
              Missing
            </Badge>
          )}
          {needs_renewal && <RenewalMark restsOn={rests_on} />}
          <JudgeAction
            ticker={ticker}
            target={targetOf(item)}
            title={title}
            exists={withheld}
            onStarted={onStarted}
          />
        </div>
      </div>
    )
  }

  return (
    // eslint-disable-next-line jsx-a11y-x/no-noninteractive-element-interactions
    <details id={anchor} className={ROW} onKeyDown={closeOnEscape}>
      <summary className={`${HEAD} cursor-pointer`}>
        {name}
        <LevelBadge level={level} />
        {needs_renewal && <RenewalMark restsOn={rests_on} />}
      </summary>
      <div className="max-w-[65ch] pb-14">
        <JudgmentDetail ticker={ticker} judgment={judgment} onStarted={onStarted} />
      </div>
    </details>
  )
}

/** Escape closes the reason, unless it was pressed in a dialog opened from it. */
function closeOnEscape(event: KeyboardEvent<HTMLDetailsElement>) {
  const details = event.currentTarget
  if (event.key !== 'Escape' || !details.open || (event.target as Element).closest('dialog')) return
  details.open = false
  details.querySelector('summary')!.focus()
}
