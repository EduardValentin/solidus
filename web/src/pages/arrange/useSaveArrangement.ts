import { useRef, useState } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { useArrangeLayout, useRemovePanel, type Arrangement, type Tab } from '../../api/panels.ts'
import { useUpdateTemplate } from '../../api/templates.ts'
import type { ArrangementChanges } from './useArrangementDraft.ts'

/**
 * What "Done" does: one save of what changed, then one deletion for each removed panel, then back to the
 * company's page on the given tab. With a template's id, what changed is the template's. `onArranged` is
 * called once the save is stored, also when a deletion then fails.
 * A repeated "Done" deletes nothing a second time.
 */
export function useSaveArrangement(ticker: string, templateId?: number) {
  const arrangeLayout = useArrangeLayout(ticker)
  const updateTemplate = useUpdateTemplate()
  const remove = useRemovePanel(ticker)
  const navigate = useNavigate()
  const { search } = useLocation()
  const deleted = useRef(new Set<number>())
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<Error | null>(null)

  const arrange = (arrangement: Arrangement): Promise<unknown> =>
    templateId === undefined
      ? arrangeLayout.mutateAsync(arrangement)
      : updateTemplate.mutateAsync({ id: templateId, ...arrangement })

  async function done({ arrangement, removed }: ArrangementChanges, onArranged: () => void, tab: Tab) {
    setSaving(true)
    setError(null)
    try {
      if (arrangement) {
        await arrange(arrangement)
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
