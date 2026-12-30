import { Search, type LucideIcon } from 'lucide-react'
import { useContext, useEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { createPortal } from 'react-dom'
import type { To } from 'react-router'

import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { MastheadSlot, MastheadAction } from '../../ui/Masthead.tsx'
import { NavList, NavTrigger } from '../../ui/NavList.tsx'
import { AssistantControls } from './CompanyWorkspace.tsx'
import { Text } from '../../ui/Text.tsx'

export type Subject = { label: string; to: To; icon: LucideIcon; divider?: boolean }
type IndexProps = { subjects: Subject[]; current: string }

export function CompanyIndex({ subjects, current, onChoose }: IndexProps & { onChoose?: () => void }) {
  return (
    <NavList
      label="Company"
      location="page"
      horizontal={!onChoose}
      items={subjects.map((item) => ({ ...item, key: item.label }))}
      current={current}
      onChoose={onChoose}
    />
  )
}

type PickerProps = IndexProps & { onSearch?: () => void }

export function SubjectPicker({ current, subjects, onSearch }: PickerProps) {
  const [open, setOpen] = useState(false)
  const close = () => setOpen(false)
  return (
    <>
      <h2>
        <NavTrigger current={current} open={open} onOpen={() => setOpen(true)} />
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

export function PeriodControls({ date, children }: { date?: string | null; children: ReactNode }) {
  return (
    <>
      {date && (
        <Text kind="note" className="max-medium:order-last max-medium:-mt-2 max-medium:basis-full medium:ml-auto">
          {date}
        </Text>
      )}
      {children}
    </>
  )
}

export function CompanyLayout({ subjects, current, onSearch, searchRef, controls, children }: CompanyProps) {
  const host = useContext(MastheadSlot)
  const toolbar = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = toolbar.current!
    if (!window.ResizeObserver) return
    const measure = () => {
      const sticky = getComputedStyle(element).position === 'sticky'
      document.documentElement.style.scrollPaddingTop = sticky ? Math.max(84, element.offsetHeight + 8) + 'px' : ''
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
          createPortal(<MastheadAction label="Find a figure" icon={Search} ref={searchRef} onClick={onSearch} />, host)
        ) : (
          <MastheadAction label="Find a figure" icon={Search} ref={searchRef} onClick={onSearch} />
        ))}
      <div ref={toolbar} className={`top-0 z-40 mb-3 bg-canvas tall:sticky ${controls ? '' : 'company-toolbar'}`}>
        <div className="max-wide:hidden">
          <CompanyIndex {...{ subjects, current }} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 py-1 wide:ml-auto wide:justify-end">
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
