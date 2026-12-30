import { Search, type LucideIcon } from 'lucide-react'
import { useContext, useEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { createPortal } from 'react-dom'
import { useParams, type To } from 'react-router'

import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { MastheadSlot, MastheadAction, MobileMenu } from '../../ui/Masthead.tsx'
import { NavList, NavTrigger } from '../../ui/NavList.tsx'
import { AssistantControls } from './CompanyWorkspace.tsx'

export type Subject = { label: string; to: To; icon: LucideIcon; divider?: boolean }
type IndexProps = { subjects: Subject[]; current: string }

export function CompanyIndex({ subjects, current, onChoose }: IndexProps & { onChoose?: () => void }) {
  return (
    <NavList
      label="Company"
      location="page"
      tiles={!!onChoose}
      horizontal={!onChoose}
      items={subjects.map((item) => ({ ...item, key: item.label }))}
      current={current}
      onChoose={onChoose}
    />
  )
}

type PickerProps = IndexProps & { onSearch?: () => void }

export function SubjectPicker({ current, subjects, onSearch }: PickerProps) {
  const { ticker } = useParams()
  const menu = useContext(MobileMenu)
  const [local, setLocal] = useState(false)
  const { open, setOpen } = menu ?? { open: local, setOpen: setLocal }
  const close = () => setOpen(false)
  const contents = (
    <>
      <div className="mb-1 flex items-center justify-between gap-2">
        <h3 className="text-heading font-semibold">{ticker?.toUpperCase() ?? 'Company'}</h3>
        {onSearch && (
          <Button icon={Search} variant="plain" aria-label="Search companies and figures" onClick={() => {
            close()
            onSearch()
          }}>
            Search
          </Button>
        )}
      </div>
      <CompanyIndex {...{ subjects, current }} onChoose={close} />
    </>
  )
  return (
    <>
      <h2><NavTrigger current={current} open={open} onOpen={() => setOpen(true)} /></h2>
      {menu ? menu.slot && createPortal(contents, menu.slot) : (
        <Dialog open={open} title="Menu" onClose={close}>{contents}</Dialog>
      )}
    </>
  )
}

type CompanyProps = PickerProps & {
  searchRef?: Ref<HTMLButtonElement>
  controls?: ReactNode
  children: ReactNode
}

export function CompanyLayout({ subjects, current, onSearch, searchRef, controls, children }: CompanyProps) {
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
          createPortal(<MastheadAction label="Search companies and figures" icon={Search} ref={searchRef} onClick={onSearch} />, host)
        ) : (
          <MastheadAction label="Search companies and figures" icon={Search} ref={searchRef} onClick={onSearch} />
        ))}
      <div ref={toolbar} className={`top-0 z-40 mb-1 border-b border-rule bg-canvas medium:mb-3 wide:border-b-0 tall:sticky ${controls ? '' : 'company-toolbar'}`}>
        <div className="max-wide:hidden">
          <CompanyIndex {...{ subjects, current }} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 medium:py-1 wide:ml-auto wide:justify-end">
          <div className="wide:hidden">
            <SubjectPicker {...{ subjects, current, onSearch }} />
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
