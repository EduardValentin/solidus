import { cx } from 'class-variance-authority'
import { useId, type ReactNode, type Ref } from 'react'

const sizes = {
  page: 'text-[1.625rem]/8 tracking-[-.035em] medium:text-display',
  subject: 'text-heading tracking-[-.025em] wide:text-section',
  panel: 'text-heading tracking-[-.025em]',
  group: 'text-body',
}

type HeadingProps = {
  title: ReactNode
  size?: keyof typeof sizes
  meta?: ReactNode
  actions?: ReactNode
  id?: string
  as?: 'h1' | 'h2' | 'h3' | 'h4'
  headingRef?: Ref<HTMLHeadingElement>
}

export function SectionHeading({ title, size = 'panel', as, id, headingRef, meta, actions }: HeadingProps) {
  const Heading = as ?? (size === 'page' ? 'h1' : size === 'group' ? 'h3' : 'h2')
  return (
    <div className="flex min-w-0 flex-wrap items-center justify-between gap-2">
      <div className="flex min-w-[min(100%,8rem)] flex-1 flex-wrap items-baseline gap-x-3 gap-y-1">
        <Heading
          id={id}
          ref={headingRef}
          tabIndex={headingRef ? -1 : undefined}
          className={cx('font-semibold', sizes[size])}
        >
          {title}
        </Heading>
        {meta && (
          <div className={cx('text-control text-secondary', size === 'page' && 'max-medium:basis-full')}>{meta}</div>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

type PanelProps = Omit<HeadingProps, 'size'> & {
  /** Without any, the panel is its heading alone. */
  children?: ReactNode
  footer?: ReactNode
  ref?: Ref<HTMLElement>
  tabIndex?: number
  inset?: 'normal' | 'flush'
  className?: string
}

export function Panel({ title, as, id, meta, actions, children, footer, inset = 'normal', className, ref, tabIndex, headingRef }: PanelProps) {
  const label = useId()
  return (
    <section
      ref={ref}
      tabIndex={tabIndex}
      id={id}
      aria-labelledby={label}
      className={cx('min-w-0 rounded-panel border border-rule bg-surface', className)}
    >
      <header className="inset-panel grid min-h-15 items-center py-2">
        <SectionHeading id={label} {...{ title, as, meta, actions, headingRef }} />
      </header>
      {children != null && (
        <div className={inset === 'normal' ? 'inset-panel pb-4 medium:pb-5' : 'rounded-b-panel'}>{children}</div>
      )}
      {footer && (
        <footer className="inset-panel border-t border-rule py-3 text-caption text-secondary">{footer}</footer>
      )}
    </section>
  )
}
