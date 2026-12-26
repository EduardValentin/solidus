import type { ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { Skeleton } from '../../ui/State.tsx'

type Read<T> = { data: T | undefined; error: Error | null; refetch: () => unknown }

/** What a read shows while it runs and when it fails, and `children` of its answer. */
export function ReadState<T>({ read, children }: { read: Read<T>; children: (data: T) => ReactNode }) {
  if (read.data !== undefined) return children(read.data)
  if (!read.error) return <Skeleton label="Loading" />
  return (
    <div role="alert">
      <p className="mb-2 text-loss">{read.error.message}</p>
      <Button onClick={() => read.refetch()}>Try again</Button>
    </div>
  )
}
