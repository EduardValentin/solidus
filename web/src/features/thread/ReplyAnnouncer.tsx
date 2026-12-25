import { useState } from 'react'

import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'

/** Says to a screen reader that a reply started and that it ended. */
export function ReplyAnnouncer({ runId }: { runId: number | null }) {
  const [seen, setSeen] = useState<number | null>(null)
  const [said, setSaid] = useState('')

  if (runId !== seen) {
    setSeen(runId)
    setSaid(runId === null ? 'The reply has ended.' : 'A reply is being written.')
  }

  return (
    <VisuallyHidden>
      <span aria-live="polite">{said}</span>
    </VisuallyHidden>
  )
}
