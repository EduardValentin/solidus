import type { CSSProperties } from 'react'

const GLANCE_COLUMNS = 3

/**
 * A panel's width: its columns out of the grid's on a wide screen, half or all of the row on a middle one, all
 * of it on a phone, where a compact one takes half. Panels of a row share what is spare and are as tall as the tallest.
 */
export function gridPlace({ w }: { w: number }, columns: number, compact = false) {
  return {
    className:
      (compact ? 'basis-[calc(50%-var(--space-6))] ' : 'basis-full ') +
      'flex min-w-0 grow flex-col *:flex-1 tablet:basis-[calc(var(--middle-share)*(100%+var(--space-16))-var(--space-16))] desktop:basis-[calc(var(--share)*(100%+var(--space-16))-var(--space-16))]',
    style: { '--share': w / columns, '--middle-share': w === GLANCE_COLUMNS ? 0.5 : 1 } as CSSProperties,
  }
}
