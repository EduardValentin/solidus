import { Check, Search, type LucideIcon } from 'lucide-react'
import { useContext, useEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { createPortal } from 'react-dom'
import { Link, useParams, type To } from 'react-router'

import { moveFocus } from '../../ui/moveFocus.ts'
import { IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { MastheadSlot, MastheadAction, MobileMenu } from '../../ui/Masthead.tsx'
import { NavList, NavTrigger } from '../../ui/NavList.tsx'
import { AssistantControls } from './CompanyWorkspace.tsx'

export type Subject = { label: string; to: To; icon: LucideIcon; divider?: boolean }
type IndexProps = { subjects: Subject[]; current: string }

export function CompanyIndex({ subjects, current }: IndexProps) {
  return (
    <NavList
      label="Company"
      location="page"
      horizontal
      items={subjects.map((item) => ({ ...item, key: item.label }))}
      current={current}
    />
  )
}

function CompanyLinks({ subjects, current, close }: IndexProps & { close: () => void }) {
  const split = subjects.findIndex((subject) => subject.divider)
  return (
    <nav aria-label="Company">
      <ul className="grid grid-cols-3 [@media(min-height:721px)]:gap-y-0.5">
        {subjects.map(({ label, to, icon: Icon }, index) => {
          const tool = split >= 0 && index >= split
          const active = label === current
          return (
            <li key={label} className={tool ? 'mt-2 border-t border-rule pt-2' : 'col-span-full'}>
              <Link
                to={to}
                onClick={close}
                onKeyDown={moveFocus}
                aria-current={active ? 'page' : undefined}
                className={`group flex items-center rounded-panel font-medium hover:bg-hover focus-visible:-outline-offset-2
                  ${tool ? 'min-h-14 flex-col justify-center gap-1.5 text-caption' : 'min-h-11 [@media(min-height:721px)]:min-h-12 gap-4 px-4 text-body'}
                  ${active ? 'bg-linear-to-r from-tint to-tint/40 text-accent ring-1 ring-accent/20 ring-inset' : 'text-ink'}`}
              >
                <Icon aria-hidden size={20} strokeWidth={1.7} className={tool || active ? 'text-accent' : 'text-quiet group-hover:text-ink'} />
                {label}
                {active && !tool && <Check aria-hidden className="ml-auto" size={18} />}
              </Link>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

type PickerProps = IndexProps & { name?: string; onSearch?: () => void }

export function SubjectPicker({ current, subjects, name, onSearch }: PickerProps) {
  const { ticker } = useParams()
  const menu = useContext(MobileMenu)
  const setCompany = menu?.setCompany
  useEffect(() => {
    setCompany?.(true)
    return () => setCompany?.(false)
  }, [setCompany])
  const [local, setLocal] = useState(false)
  const { open, setOpen } = menu ?? { open: local, setOpen: setLocal }
  const close = () => setOpen(false)
  const identity = (
    <div className="relative isolate flex min-w-0 items-center gap-2 py-1">
      <svg aria-hidden viewBox="0 0 220 80" preserveAspectRatio="none"
        className="pointer-events-none absolute inset-y-0 right-0 -z-10 h-full w-3/5 text-series [mask-image:linear-gradient(90deg,transparent,black_55%,transparent)]">
        {Array.from({ length: 16 }, (_, i) => (
          <path key={i} d={`M0 ${32+i*3} C70 ${-25+i*5} 85 ${106-i*4} 148 ${29+i*2} S200 ${44+i*4} 230 ${8+i*2}`}
            stroke="currentColor" strokeOpacity=".36" strokeWidth=".8" fill="none" />
        ))}
      </svg>
      <div className="min-w-0 flex-1">
        <h3 className="text-title font-semibold">{ticker?.toUpperCase() ?? 'Company'}</h3>
        {name && <p className="truncate text-control text-secondary">{name}</p>}
      </div>
      {onSearch && (
        <IconButton icon={Search} label="Search" onClick={() => {
          close()
          onSearch()
        }} />
      )}
    </div>
  )
  const links = <CompanyLinks {...{ subjects, current, close }} />
  return (
    <>
      <h2><NavTrigger current={current} open={open} onOpen={() => setOpen(true)} /></h2>
      {menu?.heading && createPortal(identity, menu.heading)}
      {menu?.slot && createPortal(links, menu.slot)}
      {!menu && (
        <Dialog open={open} title="Menu" headerContent={identity} onClose={close}>{links}</Dialog>
      )}
    </>
  )
}

type CompanyProps = PickerProps & {
  searchRef?: Ref<HTMLButtonElement>
  controls?: ReactNode
  children: ReactNode
}

export function CompanyLayout({ subjects, current, name, onSearch, searchRef, controls, children }: CompanyProps) {
  const host = useContext(MastheadSlot)
  const toolbar = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = toolbar.current!
    if (!window.ResizeObserver) return
    const measure = () => {
      const sticky = getComputedStyle(element).position === 'sticky'
      document.documentElement.style.scrollPaddingTop = sticky ? element.offsetHeight + 8 + 'px' : ''
      document.documentElement.style.setProperty('--pinned-subject', sticky ? element.offsetHeight + 'px' : '0px')
    }
    const resize = new ResizeObserver(measure)
    resize.observe(element)
    window.addEventListener('resize', measure)
    return () => {
      resize.disconnect()
      window.removeEventListener('resize', measure)
      document.documentElement.style.scrollPaddingTop = ''
      document.documentElement.style.removeProperty('--pinned-subject')
    }
  }, [])
  return (
    <div className="min-w-0">
      {onSearch &&
        (host ? (
          createPortal(<MastheadAction label="Search" icon={Search} ref={searchRef} onClick={onSearch} />, host)
        ) : (
          <MastheadAction label="Search" icon={Search} ref={searchRef} onClick={onSearch} />
        ))}
      <div ref={toolbar} className={`top-0 z-40 mb-3 border-b border-rule bg-canvas medium:mb-4 wide:border-b-0 tall:sticky ${controls ? '' : 'company-toolbar'}`}>
        <div className="max-wide:hidden">
          <CompanyIndex {...{ subjects, current }} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 medium:py-1 wide:ml-auto wide:justify-end">
          <div className="wide:hidden">
            <SubjectPicker {...{ subjects, current, name, onSearch }} />
          </div>
          <h2 className="max-wide:hidden wide:sr-only">{current}</h2>
          {controls}
          <AssistantControls />
        </div>
      </div>
      {children}
    </div>
  )
}

export function PanelRow({ kind, children }: { kind: 'single' | 'pair'; children: ReactNode }) {
  const grid = { pair: '@pair:grid-cols-2 @pair:paired-charts', single: '' }
  return <div className={'grid min-w-0 items-start gap-6 medium:gap-10 ' + grid[kind]}>{children}</div>
}
