import type { ReactNode } from 'react'

export const CELL = 'border-b border-border p-10'
export const ROW_HEADING = `${CELL} sticky left-0 min-w-row-label max-w-label-limit whitespace-normal bg-panel text-left font-label max-tablet:min-w-phone-label`
export const NEWEST = 'bg-[var(--color-current)] text-newest'

/** A table in a region that scrolls sideways and takes the keyboard; an opened explanation is as wide as the region. */
export function ScrollRegion({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div
      role="region"
      aria-label={label}
      // eslint-disable-next-line jsx-a11y-x/no-noninteractive-tabindex
      tabIndex={0}
      className="@container my-12 max-w-full overflow-auto p-4 focus-visible:[outline-offset:calc(-1*var(--size-focus))]"
    >
      <table className="w-full border-separate border-spacing-0 whitespace-nowrap text-right text-size-note wrap-normal">
        {children}
      </table>
    </div>
  )
}
