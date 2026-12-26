import type { ResearchItem } from '../../api/research.ts'
import { ListRow } from '../../ui/ListRow.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { RecordList } from '../../ui/RecordList.tsx'
import { judgmentAnchor } from './anchors.ts'
import { JudgmentState } from './JudgmentState.tsx'
import { standardJudgments } from './standardJudgments.ts'

/** The standard judgments by name with their levels, each leading to its reason. */
export function JudgmentLinks({ ticker, items }: { ticker: string; items: ResearchItem[] }) {
  return (
    <Panel title="Financial judgments" as="h3" inset="flush">
      <RecordList bare aria-label="Financial judgments">
        {standardJudgments(items).map((judgment) => (
          <ListRow
            density="compact"
            key={judgment.item}
            to={{ pathname: `/companies/${ticker}/research`, hash: `#${judgmentAnchor(judgment.item)}` }}
            title={judgment.title}
            trailing={<JudgmentState judgment={judgment} />}
          />
        ))}
      </RecordList>
    </Panel>
  )
}
