import { cx } from 'class-variance-authority'
import { ChevronDown, Search, type LucideIcon } from 'lucide-react'
import { createContext, useContext, useEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { createPortal } from 'react-dom'
import { Link, useLocation, type To } from 'react-router'

import { Button } from './Button.tsx'
import { Dialog } from './Dialog.tsx'
import { SectionHeading } from './Panel.tsx'

export const MastheadSlot = createContext<HTMLElement | null>(null)

type PageProps = {
  title: string
  meta?: ReactNode
  actions?: ReactNode
  children: ReactNode
  layout?: 'global' | 'reading' | 'company'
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
      data-page=""
      className={cx(
        'inset-page mx-auto grid min-w-0 gap-3 pt-5 pb-[calc(3rem+env(safe-area-inset-bottom))] medium:gap-6 medium:pt-8',
        { global: 'max-w-[74rem]', reading: 'max-w-[55rem]', company: 'max-w-[84rem]' }[layout],
      )}
    >
      {back && <div className="-mx-3 -mb-3 flex justify-between gap-2">{back}</div>}
      <SectionHeading
        size="page"
        headingRef={heading}
        title={title}
        actions={actions}
        meta={layout === 'company' && meta ? <span className="text-body medium:text-heading">{meta}</span> : meta}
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

export type Subject = { label: string; to: To; icon: LucideIcon; divider?: boolean }
type IndexProps = { subjects: Subject[]; current: string }

export function CompanyIndex({ subjects, current, onChoose }: IndexProps & { onChoose?: () => void }) {
  return (
    <nav aria-label="Company" className="grid gap-1">
      {subjects.map(({ label, to, icon: Icon, divider }) => (
        <div key={label} className={divider ? 'mt-2 border-t border-rule pt-3' : undefined}>
          <Link
            to={to}
            onKeyDown={(event) => {
              const links = [...event.currentTarget.closest('nav')!.querySelectorAll('a')]
              const index = links.indexOf(event.currentTarget)
              const key = event.key
              const next =
                key === 'Home'
                  ? 0
                  : key === 'End'
                    ? links.length - 1
                    : ['ArrowUp', 'ArrowLeft'].includes(key)
                      ? (index + links.length - 1) % links.length
                      : ['ArrowDown', 'ArrowRight'].includes(key)
                        ? (index + 1) % links.length
                        : undefined
              if (next !== undefined) {
                event.preventDefault()
                links[next].focus()
              }
            }}
            onClick={onChoose}
            aria-current={label === current ? 'page' : undefined}
            className="flex min-h-12 items-center gap-3 rounded-control px-3 py-2 font-medium text-secondary hover:bg-hover focus-visible:-outline-offset-2 aria-[current=page]:bg-tint aria-[current=page]:text-accent wide:min-h-10 wide:text-control pointer-coarse:min-h-11"
          >
            <Icon aria-hidden size={18} />
            {label}
          </Link>
        </div>
      ))}
    </nav>
  )
}

type PickerProps = IndexProps & { onSearch?: () => void }

export function SubjectPicker({ current, subjects, onSearch }: PickerProps) {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  return (
    <>
      <h2>
        <button
          type="button"
          className="hit flex items-center gap-2 rounded-control text-heading font-semibold tracking-[-.025em] hover:bg-hover max-[23rem]:gap-1 max-[23rem]:text-control"
          aria-expanded={open}
          aria-haspopup="dialog"
          onClick={() => setOpen(true)}
        >
          {current}
          <ChevronDown size={18} aria-hidden />
        </button>
      </h2>
      <Dialog open={open} title="Company" onClose={close}>
        <CompanyIndex {...{ subjects, current }} onChoose={close} />
        {onSearch && (
          <Button
            icon={Search}
            variant="plain"
            onClick={() => {
              close()
              onSearch()
            }}
          >
            Find a figure
          </Button>
        )}
      </Dialog>
    </>
  )
}

type CompanyProps = PickerProps & {
  searchRef?: Ref<HTMLButtonElement>
  controls?: ReactNode
  children: ReactNode
}

function FindFigureButton({ onSearch, ref }: { onSearch: () => void; ref?: Ref<HTMLButtonElement> }) {
  return (
    <button
      ref={ref}
      className="hit inline-flex items-center justify-center gap-2 rounded-control text-control text-secondary hover:bg-hover wide:border wide:border-rule wide:px-3"
      type="button"
      aria-haspopup="dialog"
      onClick={onSearch}
    >
      <Search aria-hidden size={18} />
      <span className="max-wide:sr-only">Find a figure</span>
    </button>
  )
}

export function PeriodControls({ date, children }: { date?: string | null; children: ReactNode }) {
  return (
    <div className="@container flex min-w-41 flex-1 items-center justify-end max-[23rem]:min-w-36">
      {date && (
        <span className="text-caption text-secondary">
          <span className="max-wide:sr-only wide:mr-2">{date}</span>
          <span aria-hidden className="mr-2 hidden @min-[15.5rem]:max-wide:inline">
            {date.split(' · ')[0]}
          </span>
        </span>
      )}
      {children}
    </div>
  )
}

export function CompanyLayout({ subjects, current, onSearch, searchRef, controls, children }: CompanyProps) {
  const host = useContext(MastheadSlot)
  const toolbar = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = toolbar.current!
    if (!window.ResizeObserver) return
    const resize = new ResizeObserver(() => {
      const sticky = getComputedStyle(element).position === 'sticky'
      document.documentElement.style.scrollPaddingTop = sticky ? Math.max(84, element.offsetHeight + 8) + 'px' : ''
      document.documentElement.style.setProperty('--pinned-subject', sticky ? element.offsetHeight + 'px' : '0px')
    })
    resize.observe(element)
    return () => {
      resize.disconnect()
      document.documentElement.style.scrollPaddingTop = ''
      document.documentElement.style.removeProperty('--pinned-subject')
    }
  }, [])
  return (
    <div className="grid min-w-0 gap-5 wide:grid-cols-[10.75rem_1fr] large:grid-cols-[12rem_1fr] large:gap-8">
      {onSearch &&
        (host ? (
          createPortal(<FindFigureButton ref={searchRef} onSearch={onSearch} />, host)
        ) : (
          <FindFigureButton ref={searchRef} onSearch={onSearch} />
        ))}
      <div className="sticky top-4 max-h-[calc(100dvh-2rem)] self-start overflow-auto max-wide:hidden">
        <CompanyIndex {...{ subjects, current }} />
      </div>
      <div className="min-w-0">
        <div
          ref={toolbar}
          className="top-0 z-40 mb-2 flex flex-wrap items-center justify-between gap-2 bg-canvas py-1 [@media(max-width:1000px)_and_(min-height:30rem)]:sticky"
        >
          <div className="wide:hidden">
            <SubjectPicker {...{ subjects, current, onSearch }} />
          </div>
          <div className="max-wide:hidden">
            <SectionHeading size="subject" title={current} />
          </div>
          {controls}
        </div>
        {children}
      </div>
    </div>
  )
}

export function PanelRow({ kind, children }: { kind: 'single' | 'pair' | 'feature'; children: ReactNode }) {
  return (
    <div
      className={cx(
        'grid min-w-0 items-start gap-3 medium:gap-4',
        kind === 'pair' && '@min-[56rem]:grid-cols-2',
        kind === 'feature' && 'large:grid-cols-[3fr_minmax(22.5rem,2fr)]',
      )}
    >
      {children}
    </div>
  )
}
