import { createContext, useContext, useState, type ReactNode } from 'react'

function useDraftState() {
  const question = useState('')
  const followUps = useState<Record<number, string>>({})
  const reply = useState<{ id: number; question: string }>()
  return { question, followUps, reply }
}

const Drafts = createContext<ReturnType<typeof useDraftState> | null>(null)

export function CompanyDrafts({ children }: { children: ReactNode }) {
  return <Drafts value={useDraftState()}>{children}</Drafts>
}

export function useDrafts() {
  const local = useDraftState()
  return useContext(Drafts) ?? local
}
