import { useMemo } from 'react'

import { useLayout } from '../../api/panels.ts'
import { useResearch } from '../../api/research.ts'
import { withJudgmentTitles } from './judgmentTitles.ts'

/** A company's research, in which every judgment has the name of what it judges. */
export function useTitledResearch(ticker: string) {
  const research = useResearch(ticker)
  const { data: layout } = useLayout(ticker)
  const read = research.data
  const items = useMemo(
    () => read && withJudgmentTitles(read.items, layout ? [...layout.panels, ...layout.hidden] : []),
    [read, layout],
  )
  return { items, error: research.error, refetch: research.refetch }
}
