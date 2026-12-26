import { useState } from 'react'

import type { ResearchItem } from '../../api/research.ts'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

const MOST_NAMED = 3

function named(label: string, items: ResearchItem[]) {
  if (items.length === 0) return []
  const what = items.length > MOST_NAMED ? `${items.length} items` : items.map((item) => item.title).join(', ')
  return [`${label}: ${what}.`]
}

function changes(before: ResearchItem[], after: ResearchItem[]) {
  const savedAt = new Map(before.map((item) => [item.item, item.saved_at]))
  const written = after.filter((item) => item.saved_at && item.saved_at !== savedAt.get(item.item))
  return [
    ...named('New research', written.filter((item) => !savedAt.get(item.item))),
    ...named('Replaced', written.filter((item) => savedAt.get(item.item))),
  ].join(' ')
}

/** Says to a screen reader what was written since the research was last read. */
export function ResearchAnnouncer({ items }: { items: ResearchItem[] | undefined }) {
  const [seen, setSeen] = useState(items)
  const [said, setSaid] = useState('')

  if (items !== seen) {
    setSeen(items)
    const sentence = seen && items ? changes(seen, items) : ''
    if (sentence) setSaid(sentence)
  }

  return (
    <VisuallyHidden>
      <span role="status">{said}</span>
    </VisuallyHidden>
  )
}
