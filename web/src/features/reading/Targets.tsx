import { useState } from 'react'

import type { Copy } from '../../api/notebook.ts'
import { useResearch } from '../../api/research.ts'
import { Button } from '../../ui/Button.tsx'
import { Field } from '../../ui/Field.tsx'
import { Refusal } from '../../ui/Refusal.tsx'
import { current, excerpt, hasPanel, original, paragraphs, whole, type Passage } from './revisions.ts'

type Props = {
  ticker: string
  copies: Map<string, Copy>
  choose: (target: Passage) => void
}

export function Targets({ ticker, copies, choose }: Props) {
  const [query, setQuery] = useState('')
  const research = useResearch(ticker)
  const sections = (research.data?.items ?? []).flatMap((item) =>
    item.kind === 'section' && item.state === 'passed' && item.text && !item.needs_renewal
      ? [original(item.item, item.title, item.text)] : [])
  const targets = sections.map((section) => current(copies, section)).flatMap((copy) =>
    hasPanel(copy.text) ? paragraphs(copy) : [whole(copy)]
  ).filter((part) => excerpt(part).trim() && !hasPanel(excerpt(part))
    && (part.copy.title + ' ' + excerpt(part)).toLowerCase().includes(query.toLowerCase()))
  return <>
    <Field type="search" label="Choose research section" value={query} onChange={(event) => setQuery(event.target.value)} />
    <Refusal error={research.error} />
    {targets.map((part) => <Button key={part.copy.key + '/' + part.start} onClick={() => choose(part)}>
      <span className="grid min-w-0 gap-1 text-left">
        <span className="truncate">{part.copy.title}</span>
        <span className="line-clamp-2 font-normal text-secondary">{excerpt(part)}</span>
      </span>
    </Button>)}
    {!targets.length && <p role="status">{research.isPending ? 'Loading destinations…' : 'No matching destinations.'}</p>}
  </>
}
