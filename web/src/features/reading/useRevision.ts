import { useCallback, useState } from 'react'

import { useEditorialRun, type Copy } from '../../api/notebook.ts'
import { isActive, useStartRun } from '../../api/runs.ts'
import { complex, excerpt, integrate, original, refusal, replace, type Passage } from './revisions.ts'

export type Revision = {
  owner: string
  destination?: string
  action: string
  passage: Passage
  revision: number
  target?: Passage
  group?: Copy[]
  conversation?: Copy[]
}

export const isBlock = (action: string) => ['Table', 'Bullets', 'Short paragraphs'].includes(action)

export function changes({ action, passage, target, group }: Revision, value: string) {
  const { copy, start, end } = passage
  if (action === 'Glossary') return [{ ...original('mark:' + crypto.randomUUID(), copy.title, excerpt(passage), copy.key), detail: action, text: value }]
  if (action === 'Takeaway') {
    const folds = copy.folds.filter((fold) => fold.end <= start || fold.start >= end)
    return [{ ...copy, folds: [...folds, { start, end, label: value }].sort((a, b) => a.start - b.start) }]
  }
  if (group) return group.map((answer, index) => ({ ...answer, folds: [], text: index === 0 ? value : '' }))
  if (target) return integrate(passage, target, value, action === 'Promote to research')
  return [replace(passage, isBlock(action) ? '\n\n' + value + '\n\n' : value)]
}

function sources({ passage, target, group }: Revision) {
  return group ? group.map(answer => answer.text) : target ? [excerpt(passage), excerpt(target)] : [excerpt(passage)]
}

export function useRevision(ticker: string) {
  const [job, setJob] = useState<Revision>()
  const start = useStartRun()
  const run = useEditorialRun(start.data?.id)
  const picking = job?.action === 'Fold into' && !job.target
  const pending = start.isPending || !!start.data && (run.isPending || !!run.data && isActive(run.data))
  const result = run.data?.status === 'completed' ? run.data.result?.trim() ?? '' : undefined
  const warning = job && result !== undefined ? refusal(job.action, sources(job).join('\n\n'), result) : undefined

  function begin(next: Revision) {
    setJob(next)
    if (next.action === 'Fold into' && !next.target) return
    const { action, group, passage: { copy, start: from, end } } = next
    start.mutate({ company: ticker, kind: 'single_agent', request: {
      agent: complex.includes(action) ? 'research-editor' : 'prose-editor',
      input: JSON.stringify({ action, passages: sources(next), context: group ? group.map(answer => answer.title) :
        { before: copy.text.slice(Math.max(0, from - 500), from), after: copy.text.slice(end, end + 500) } }),
    } })
  }

  const reset = start.reset
  const dismiss = useCallback(() => {
    reset()
    setJob(undefined)
  }, [reset])

  return { job, picking, begin, dismiss, pending, result, warning, error: start.error ?? run.error,
    failed: run.data && !pending && result === undefined ? run.data.error || run.data.status_label : undefined,
    evidence: job && sources(job).join('\n\n') }
}
