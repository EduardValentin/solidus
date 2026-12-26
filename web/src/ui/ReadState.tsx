import type { ReactNode } from 'react'

import { Button } from './Button.tsx'
import { Notice } from './Notice.tsx'
import { Skeleton, State } from './State.tsx'

type Failure = { what?: string; error: Error; onRetry: () => void; retained?: boolean }

/** A failure replaces the body with State. Use a Notice only when content remains usable beside the error. */
export function ReadFailure({ what, error, onRetry, retained }: Failure) {
  const message = (
    <>
      {what && what + ' could not be read: '}
      <span>{error.message}</span>
    </>
  )
  const retry = (
    <Button
      onClick={(event) => {
        if (!retained) {
          const content = event.currentTarget.closest<HTMLElement>('[tabindex="-1"]')
          content?.focus({ preventScroll: true })
        }
        onRetry()
      }}
    >
      Try again
    </Button>
  )
  return retained ? (
    <Notice tone="loss" action={retry}>
      {message}
    </Notice>
  ) : (
    <State kind="failure" action={retry}>
      {message}
    </State>
  )
}

type Read<T> = { data: T | undefined; error: Error | null; refetch: () => unknown }

export function ReadState<T>({
  read,
  what,
  skeleton,
  children,
}: {
  read: Read<T>
  what?: string
  skeleton?: ReactNode
  children: (data: T) => ReactNode
}) {
  const failure = read.error && (
    <ReadFailure error={read.error} what={what} onRetry={read.refetch} retained={read.data !== undefined} />
  )
  const loading = read.data === undefined && !failure
  return (
    <div tabIndex={-1} className="min-w-0">
      {failure}
      {loading && (skeleton ?? <Skeleton label="Loading" />)}
      {read.data !== undefined && children(read.data)}
    </div>
  )
}
