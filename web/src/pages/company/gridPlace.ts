import type { CSSProperties } from 'react'

const NARROW_COLUMNS = 3

/**
 * A panel's width and least height from its size: its columns out of the grid's on a wide screen, half or
 * all of the row on a middle one, all of it on a phone. Panels of a row share what is spare.
 */
export function gridPlace({ w, h }: { w: number; h: number }, columns: number) {
  return {
    className:
      'flex min-w-0 grow basis-full flex-col *:flex-1 tablet:basis-[calc(var(--middle-share)*(100%+var(--space-16))-var(--space-16))] desktop:basis-[calc(var(--share)*(100%+var(--space-16))-var(--space-16))]',
    style: {
      '--share': w / columns,
      '--middle-share': w === NARROW_COLUMNS ? 0.5 : 1,
      minHeight: `calc(${h} * var(--size-row))`,
    } as CSSProperties,
  }
}
