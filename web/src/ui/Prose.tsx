import type { ComponentProps, ReactNode } from 'react'

/** Running text at a comfortable measure. */
export function Prose({ children, compact }: { children: ReactNode; compact?: boolean }) {
  return (
    <div className={(compact
      ? 'gap-3 text-body leading-[1.65] wrap-anywhere [&_h4]:mt-2 [&_h4]:font-semibold [&_h4]:text-accent [&_li+li]:mt-2 [&_strong]:font-semibold [&_p>strong:first-child]:text-accent [&_p]:whitespace-pre-line '
      : 'gap-5 text-body leading-[1.6875rem] medium:text-reading ') +
      'grid min-w-0 max-w-[65ch] text-ink [&_blockquote]:border-l-2 [&_blockquote]:border-edge [&_blockquote]:pl-4 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5'}>
      {children}
    </div>
  )
}

/** A source named beside the sentence it supports. */
export function Cite({ children }: { children: ReactNode }) {
  return <span className="text-control text-quiet">{children}</span>
}

/** A source that can be opened, set within the sentence like any other. */
export function CiteButton(props: ComponentProps<'button'>) {
  return (
    <button
      type="button"
      className="rounded-inner text-left underline decoration-dotted underline-offset-2 hover:text-accent active:bg-tint"
      {...props}
    />
  )
}
