import { useId, useRef, useState } from 'react'

import type { JudgmentItem } from '../../api/research.ts'
import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import { JudgmentDetail } from './JudgmentDetail.tsx'
import { LevelBadge } from './LevelBadge.tsx'

type Props = { ticker: string; judgment: JudgmentItem; onStarted?: (run: Run) => void }

/** A judgment's level beside what it judges; pressing it opens the reason in a native popover. */
export function JudgmentMarker({ ticker, judgment, onStarted }: Props) {
  const [open, setOpen] = useState(false)
  const popover = useRef<HTMLDivElement>(null)
  const popoverId = useId()
  const titleId = useId()
  if (!judgment.level) return null

  return (
    <>
      <Button variant="plain" popoverTarget={popoverId} aria-haspopup="dialog">
        <LevelBadge level={judgment.level} />{' '}
        <VisuallyHidden>judgment of {judgment.title}</VisuallyHidden>
      </Button>
      <div
        ref={popover}
        id={popoverId}
        popover="auto"
        role="dialog"
        aria-labelledby={titleId}
        // React passes on the toggle events of a dialog opened inside this one. The detail stays until the popover has
        // closed, because the browser gives the focus back only when it was inside.
        onBeforeToggle={(event) => event.target === event.currentTarget && event.newState === 'open' && setOpen(true)}
        onToggle={(event) => event.target === event.currentTarget && event.newState === 'closed' && setOpen(false)}
        className="m-auto max-h-[90%] w-[min(var(--size-popover),94%)] overflow-auto rounded-panel border border-border bg-panel p-22 text-left text-size-body font-body whitespace-normal text-text backdrop:bg-scrim"
      >
        {open && (
          <>
            <h2 id={titleId} className="m-0">
              {judgment.title}
            </h2>
            <JudgmentDetail
              ticker={ticker}
              judgment={judgment}
              onStarted={(run) => {
                popover.current?.hidePopover()
                onStarted?.(run)
              }}
            />
          </>
        )}
      </div>
    </>
  )
}
