import { useState } from 'react'

import { Button } from '../../ui/Button.tsx'
import { counted } from '../../ui/format.ts'
import { Timeline, type TimelineEntry } from '../../ui/Timeline.tsx'

/** A long step shows its latest events, this many at a time. */
const AT_A_TIME = 100

export function StepEvents({ name, entries }: { name: string; entries: TimelineEntry[] }) {
  const [shown, setShown] = useState(AT_A_TIME)
  const earlier = entries.length - shown

  return (
    <div className="grid justify-items-start gap-2">
      {earlier > 0 && (
        <Button variant="plain" onClick={() => setShown(shown + AT_A_TIME)}>
          Show earlier ({counted(earlier, 'event', 'events')})
        </Button>
      )}
      <div role="log" aria-label={`Events of ${name}`} className="w-full">
        <Timeline entries={entries.slice(-shown)} />
      </div>
    </div>
  )
}
