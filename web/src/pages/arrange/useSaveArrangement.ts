import { useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { useArrangeLayout, useRemovePanel, type Tab } from '../../api/panels.ts'
import type { ArrangementChanges } from './useArrangementDraft.ts'

/**
 * What "Done" does: one save of what changed, then one deletion for each of the company's own panels, then
 * back to the company's page on the given tab. `onArranged` is called once the save is stored, also when a deletion then fails.
 * A repeated "Done" deletes nothing a second time.
 */
export function useSaveArrangement(ticker: string) {
  const arrange = useArrangeLayout(ticker)
  const remove = useRemovePanel(ticker)
  const navigate = useNavigate()
  const { search } = useLocation()
  const deleted = useRef(new Set<number>())
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  async function done({ arrangement, removed }: ArrangementChanges, onArranged: () => void, tab: Tab) {
    setSaving(true)
    setError(null)
    try {
      if (arrangement) {
        await arrange.mutateAsync(arrangement)
        onArranged()
      }
      for (const id of removed.filter((each) => !deleted.current.has(each))) {
        await remove.mutateAsync(id)
        deleted.current.add(id)
      }
    } catch (failure) {
      setError(failure as Error)
      setSaving(false)
      return
    }
    const company = { pathname: `/companies/${ticker}`, search, hash: tab }
    navigate(company, { replace: true, state: { focus: 'arrange' } })
  }

  return { done, saving, error }
}
