import { createContext, useContext, useState, type ReactNode } from 'react'

import type { QuestionScope } from '../../api/thread.ts'
import type { Subject } from './passage.ts'

function useDraftState() {
  const question = useState('')
  const followUps = useState<Record<number, string>>({})
  const reply = useState<{ id: number; question: string }>()
  const quotes = useState<Record<number, string | undefined>>({})
  const subject = useState<Subject>()
  return { question, followUps, reply, quotes, subject }
}

const Drafts = createContext<Record<QuestionScope, ReturnType<typeof useDraftState>> | null>(null)

export function CompanyDrafts({ children }: { children: ReactNode }) {
  return <Drafts value={{ company: useDraftState(), projection: useDraftState() }}>{children}</Drafts>
}

export function useDrafts(scope: QuestionScope) {
  const local = useDraftState()
  return useContext(Drafts)?.[scope] ?? local
}
