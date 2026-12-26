import type { ReactNode } from 'react'

/** Running text at a comfortable measure. */
export function Prose({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-w-0 max-w-[65ch] gap-5 text-body text-ink leading-[1.6875rem] medium:text-reading [&_blockquote]:border-l-2 [&_blockquote]:border-edge [&_blockquote]:pl-4 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5">
      {children}
    </div>
  )
}

/** A source named beside the sentence it supports. */
export function Cite({ children }: { children: ReactNode }) {
  return <span className="text-control text-quiet">{children}</span>
}
