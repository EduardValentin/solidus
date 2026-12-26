import { Search, type LucideIcon } from 'lucide-react'
import { useContext, useEffect, useRef, useState, type ReactNode, type Ref } from 'react'
import { createPortal } from 'react-dom'
import type { To } from 'react-router'

import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { MastheadSlot, MastheadAction } from '../../ui/Masthead.tsx'
import { NavList, NavTrigger } from '../../ui/NavList.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'
import { Text } from '../../ui/Text.tsx'

export type Subject = { label: string; to: To; icon: LucideIcon; divider?: boolean }
type IndexProps = { subjects: Subject[]; current: string }

export function CompanyIndex({ subjects, current, onChoose }: IndexProps & { onChoose?: () => void }) {
  return (
    <NavList
      label="Company"
      location="page"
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

export function PeriodControls({
  date,
  shortDate,
  children,
}: {
  date?: string | null
  shortDate?: string
  children: ReactNode
}) {
  return (
    <div className="@container flex min-w-41 flex-1 items-center justify-end max-small:min-w-36">
      {date && (
        <Text kind="note">
          <span className="max-wide:sr-only wide:mr-2">{date}</span>
          <span aria-hidden className="mr-2 hidden @dated:max-wide:inline">
            {shortDate}
          </span>
        </Text>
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
    <div className="grid min-w-0 gap-5 wide:grid-cols-index large:grid-cols-index-wide large:gap-8">
      {onSearch &&
        (host ? (
          createPortal(<MastheadAction label="Find a figure" icon={Search} ref={searchRef} onClick={onSearch} />, host)
        ) : (
          <MastheadAction label="Find a figure" icon={Search} ref={searchRef} onClick={onSearch} />
        ))}
      <div className="sticky top-4 max-h-index self-start overflow-auto max-wide:hidden">
        <CompanyIndex {...{ subjects, current }} />
      </div>
      <div className="min-w-0">
        <div
          ref={toolbar}
          className="top-0 z-40 mb-2 flex flex-wrap items-center justify-between gap-2 bg-canvas py-1 max-wide:tall:sticky"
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
  const grid = { pair: '@pair:grid-cols-2', feature: 'large:grid-cols-feature', single: '' }
  return <div className={'grid min-w-0 items-start gap-3 medium:gap-4 ' + grid[kind]}>{children}</div>
}
