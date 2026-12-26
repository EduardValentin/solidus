import { useId } from 'react'
import { Link } from 'react-router'

import type { JudgmentItem, ResearchItem } from '../../api/research.ts'
import { Badge } from '../../ui/Badge.tsx'
import { boxStyle } from '../../ui/boxStyle.ts'
import { judgmentAnchor } from './anchors.ts'
import { LevelBadge } from './LevelBadge.tsx'
import { LISTED_LINK } from './listedLink.ts'
import { RenewalMark } from './RenewalMark.tsx'
import { standardJudgments } from './standardJudgments.ts'
import { withheldWords } from './withheldWords.ts'

/** The standard judgments by name with their levels, each leading to its reason. */
export function JudgmentLinks({ ticker, items }: { ticker: string; items: ResearchItem[] }) {
  const headingId = useId()

  return (
    <div className={boxStyle}>
      <h3 id={headingId} className="m-0">
        Financial judgments
      </h3>
      <ul aria-labelledby={headingId} className="m-0 list-none p-0">
        {standardJudgments(items).map((judgment) => (
          <li key={judgment.item} className="border-b border-border last:border-0">
            <Link
              to={{ pathname: `/companies/${ticker}/research`, hash: `#${judgmentAnchor(judgment.item)}` }}
              className={LISTED_LINK}
            >
              <span className="text-accent">{judgment.title}</span>
              <span className="flex flex-wrap justify-end gap-4">
                <Level judgment={judgment} />
                {judgment.needs_renewal && <RenewalMark restsOn={judgment.rests_on} />}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Level({ judgment }: { judgment: JudgmentItem }) {
  const { state, level, findings_count } = judgment
  if (state === 'passed' && level) return <LevelBadge level={level} />
  if (state === 'has_findings') {
    return (
      <Badge tone="concern" symbol="×" wraps>
        {withheldWords(findings_count)}
      </Badge>
    )
  }
  return (
    <Badge tone="info" symbol="○">
      Missing
    </Badge>
  )
}
