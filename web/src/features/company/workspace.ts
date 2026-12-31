import { useNavigate } from 'react-router'
import { createContext, useContext } from 'react'

import type { JudgmentItem } from '../../api/research.ts'
import type { QuestionScope } from '../../api/thread.ts'
import type { Run } from '../../api/runs.ts'
import type { Subject } from '../thread/passage.ts'

export type AssistantView = 'ask' | 'actions' | 'activity' | 'judgment'

export const Workspace = createContext<{
  view: AssistantView | null
  viewRun: (id: number) => void
  /** `from` takes the focus back when the assistant closes. */
  ask: (scope: QuestionScope, about?: { subject: Subject; passage?: boolean; from: HTMLElement | null }) => void
  inspect: (item: JudgmentItem) => void
  follow: (run: Run) => void
  activity: () => void
  runId?: number
} | null>(null)

export function useFollowRun() {
  const navigate = useNavigate()
  return useContext(Workspace)?.follow ?? ((run: Run) => navigate('/runs?run=' + run.id))
}
