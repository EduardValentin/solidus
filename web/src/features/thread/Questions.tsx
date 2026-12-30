import type { QuestionScope } from '../../api/thread.ts'
import { SegmentedControl } from '../../ui/SegmentedControl.tsx'
import { QuestionHistory } from './QuestionHistory.tsx'

type Props = {
  ticker: string
  scope: QuestionScope
  onChange: (scope: QuestionScope) => void
  docked?: boolean
}

export function Questions({ ticker, scope, onChange, docked }: Props) {
  return (
    <div className={docked ? 'flex h-full flex-col' : 'grid gap-4'}>
      <div className={docked ? 'shrink-0 px-4 pt-3 medium:px-5' : undefined}>
        <SegmentedControl<QuestionScope>
          label="Question topic"
          equal={docked}
          options={[{ label: 'Company', value: 'company' }, { label: 'Projection', value: 'projection' }]}
          value={scope}
          onChange={onChange}
        />
      </div>
      <QuestionHistory key={scope} ticker={ticker} scope={scope} docked={docked} />
    </div>
  )
}
