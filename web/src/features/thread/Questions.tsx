import { useContext } from 'react'

import type { QuestionScope } from '../../api/thread.ts'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { SearchSlot } from './HistoryFilter.tsx'
import { QuestionHistory } from './QuestionHistory.tsx'

export const topics = [
  { label: 'Company', value: 'company' },
  { label: 'Projection', value: 'projection' },
] as const

type Props = {
  ticker: string
  scope: QuestionScope
  onChange: (scope: QuestionScope) => void
  docked?: boolean
}

export function Questions({ ticker, scope, onChange, docked }: Props) {
  const phoneHeader = useContext(SearchSlot)
  return (
    <div className={docked ? 'flex h-full flex-col' : 'grid gap-4'}>
      <div hidden={!!phoneHeader} className={docked ? 'shrink-0 px-5 pt-3' : undefined}>
        <SegmentedControl<QuestionScope>
          label="Question topic"
          equal={docked}
          options={topics}
          value={scope}
          onChange={onChange}
        />
      </div>
      <QuestionHistory key={scope} ticker={ticker} scope={scope} docked={docked} />
    </div>
  )
}
