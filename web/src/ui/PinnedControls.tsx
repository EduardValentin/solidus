import type { ReactNode } from 'react'

/**
 * Controls that stay in view while what they change scrolls past, under the company page's subject row where that
 * row is pinned too.
 */
export function PinnedControls({ controls, children }: { controls: ReactNode; children: ReactNode }) {
  return (
    <div className="grid min-w-0 gap-2">
      <div className="sticky top-(--pinned-subject,0px) z-35 flex justify-end bg-canvas py-1">{controls}</div>
      <div className="grid min-w-0 gap-4">{children}</div>
    </div>
  )
}
