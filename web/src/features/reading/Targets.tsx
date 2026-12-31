import { useState } from 'react'

import type { Copy } from '../../api/notebook.ts'
import { useResearch } from '../../api/research.ts'
import { useThread } from '../../api/thread.ts'
import { Button } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { answers, current, excerpt, hasPanel, original, paragraphs, whole, type Passage } from './revisions.ts'

type Props = {
  ticker: string
  copies: Map<string, Copy>
  from: Passage
  promote: boolean
  choose: (target: Passage) => void
}

export function Targets({ ticker, copies, from, promote, choose }: Props) {
  const [query, setQuery] = useState('')
  const research = useResearch(ticker)
  const scope = from.copy.key.startsWith('projection:') || from.copy.key.startsWith('answer:projection:') ? 'projection' : 'company'
  const thread = useThread(ticker, '', scope)
  const sections = (research.data?.items ?? []).flatMap((item) =>
    item.kind === 'section' && item.state === 'passed' && item.text && !item.needs_renewal
      ? [original(item.item, item.title, item.text)] : [])
  const replies = thread.data?.pages.flatMap((page) => page.groups.flatMap((group) => answers(group, scope))) ?? []
  const sources = promote ? sections : [from.copy, ...sections, ...replies]
  const targets = [...new Map(sources.map((copy) => [copy.key, current(copies, copy)])).values()].flatMap((copy) => {
    if (promote && !hasPanel(copy.text)) return [whole(copy)]
    if (copy.key.startsWith('answer:') && copy.key !== from.copy.key) return [whole(copy)]
    return paragraphs(copy).filter((part) => copy.key !== from.copy.key || part.end <= from.start || part.start >= from.end)
  }).filter((part) => excerpt(part).trim() && !hasPanel(excerpt(part))
    && (part.copy.title + ' ' + excerpt(part)).toLowerCase().includes(query.toLowerCase()))
  return <>
    <Field type="search" label={promote ? 'Choose research section' : 'Choose a paragraph or answer'} value={query} onChange={(event) => setQuery(event.target.value)} />
    <Refusal error={research.error ?? (!promote ? thread.error : null)} />
    {targets.map((part) => <Button key={part.copy.key + '/' + part.start} onClick={() => choose(part)}>
      <span className="grid min-w-0 gap-1 text-left">
        <span className="truncate">{part.copy.title}</span>
        <span className="line-clamp-2 font-normal text-secondary">{excerpt(part)}</span>
      </span>
    </Button>)}
    {!promote && thread.hasNextPage && <Button pending={thread.isFetchingNextPage} onClick={() => thread.fetchNextPage()}>Older answers</Button>}
    {!targets.length && <p role="status">{research.isPending || thread.isPending ? 'Loading destinations…' : 'No matching destinations.'}</p>}
  </>
}
