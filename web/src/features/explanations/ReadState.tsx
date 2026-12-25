import type { ReactNode } from 'react'

import { Button } from '../../ui/Button.tsx'
import { Spinner } from '../../ui/Spinner.tsx'

type Read<T> = { data: T | undefined; error: Error | null; refetch: () => unknown }

/** What a read shows while it runs and when it fails, and `children` of its answer. */
export function ReadState<T>({ read, children }: { read: Read<T>; children: (data: T) => ReactNode }) {
  if (read.data !== undefined) return children(read.data)
  if (!read.error) return <Spinner label="Loading" />
  return (
    <div role="alert">
      <p className="mb-8 text-concern">{read.error.message}</p>
      <Button onClick={() => read.refetch()}>Try again</Button>
    </div>
  )
}
