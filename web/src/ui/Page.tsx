import { cx } from 'class-variance-authority'
import { useEffect, useRef, type ReactNode } from 'react'
import { useLocation } from 'react-router'

import { SectionHeading } from './Panel.tsx'

type PageProps = {
  title: string
  meta?: ReactNode
  actions?: ReactNode
  children: ReactNode
  layout?: 'global' | 'reading' | 'wide'
  /** The way back to what this page was opened from, above the title. */
  back?: ReactNode
}

export function Page({ title, meta, actions, children, layout = 'global', back }: PageProps) {
  const { pathname } = useLocation()
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    document.title = title + ' · Solidus'
  }, [title])
  useEffect(() => {
    heading.current?.focus()
  }, [pathname])
  return (
    <div
      className={cx(
        'inset-page mx-auto grid min-w-0 gap-3 pt-5 pb-[calc(3rem+env(safe-area-inset-bottom))] medium:gap-6 medium:pt-8',
        { global: 'max-w-[74rem]', reading: 'max-w-[55rem]', wide: 'max-w-[84rem] max-medium:gap-1 max-medium:pt-2' }[layout],
      )}
    >
      {back && <div className="-mx-3 -mb-3 flex justify-between gap-2">{back}</div>}
      <SectionHeading
        size="page"
        headingRef={heading}
        title={title}
        actions={actions}
        meta={layout === 'wide' && meta ? <span className="block max-medium:line-clamp-2 text-caption medium:text-heading">{meta}</span> : meta}
      />
      {children}
    </div>
  )
}

export function Reading({ children, contents }: { children: ReactNode; contents?: ReactNode }) {
  return (
    <div
      className={cx(
        'grid min-w-0 gap-6',
        contents && 'wide:grid-cols-[minmax(0,1fr)_12.5rem] large:grid-cols-[minmax(0,1fr)_16rem]',
      )}
    >
      <article className="w-full min-w-0 max-w-[65ch]">{children}</article>
      {contents && <aside className="self-start wide:sticky wide:top-4">{contents}</aside>}
    </div>
  )
}
