import type { JudgmentItem, ResearchItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { RecordList } from '../../ui/RecordList.tsx'
import { judgmentAnchor, targetOf } from './anchors.ts'
import { JudgeAction } from './JudgeAction.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { JudgmentState } from './JudgmentState.tsx'

type Props = { ticker: string; items: ResearchItem[]; onStarted?: (run: Run) => void }

/** Every judgment in the service's order, each with its level; a reason opens in place. */
export function JudgmentList({ ticker, items, onStarted }: Props) {
  const judgments = items.filter((item): item is JudgmentItem => item.kind === 'judgment')

  return (
    <section id="judgments" tabIndex={-1} aria-label="Financial judgments" className="min-w-0 focus:outline-none">
      <RecordList aria-label="Financial judgments">
        {judgments.map((judgment) => (
          <li key={judgment.item}>
            <Entry ticker={ticker} judgment={judgment} onStarted={onStarted} />
          </li>
        ))}
      </RecordList>
    </section>
  )
}

function Entry({ ticker, judgment, onStarted }: { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }) {
  const { item, title, state, level } = judgment
  const anchor = judgmentAnchor(item)

  if (state !== 'passed' || !level) {
    return (
      <div id={anchor} tabIndex={-1} className="flex min-h-13 items-center gap-3 py-2">
        <div className="min-w-0 flex-1 text-control font-medium">
          <Named judgment={judgment} />
        </div>
        <JudgeAction
          ticker={ticker}
          target={targetOf(item)}
          title={title}
          exists={state === 'has_findings'}
          plain
          onStarted={onStarted}
        />
      </div>
    )
  }

  return (
    <Disclosure id={anchor} title={<Named judgment={judgment} />}>
      <JudgmentDetail ticker={ticker} judgment={judgment} onStarted={onStarted} />
    </Disclosure>
  )
}

/** The judgment's title with its state: under it on a phone, at the other end where there is room. */
function Named({ judgment }: { judgment: JudgmentItem }) {
  return (
    <span className="grid min-w-0 justify-items-start gap-1 medium:flex medium:items-center medium:justify-between medium:gap-3">
      <span>{judgment.title}</span>
      <JudgmentState judgment={judgment} />
    </span>
  )
}
