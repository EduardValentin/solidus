import { Scale } from 'lucide-react'

import type { Run } from '../../api/runs.ts'
import type { MenuItem } from '../../ui/Menu.tsx'
import { useRunAsk } from '../runs/useRunAsk.tsx'
import { judgeSentence } from './judgeSentence.ts'
import { useResearchWork } from './useResearchWork.ts'

export type JudgeTarget = {
  ticker: string
  /** `statement:<key>`, `line:<source>:<name>`, `panel:<id>` or `kpi:<name>`. */
  target: string
  /** What the dialog calls the target, in place of the target itself. */
  title?: string
  exists: boolean
  onStarted?: (run: Run) => void
}

export function useJudgeItem({ ticker, target, title, exists, onStarted }: JudgeTarget) {
  const { ask, dialog } = useRunAsk(onStarted)
  const { unavailable } = useResearchWork(ticker)
  const label = exists ? 'Judge again' : 'Judge this'
  const item = {
    label,
    icon: Scale,
    unavailable,
    onSelect: () =>
      ask({
        company: ticker,
        title: label,
        sentence: judgeSentence(title ?? target),
        kind: 'judgment',
        request: { target },
      }),
  } satisfies MenuItem
  return { item, dialog }
}
