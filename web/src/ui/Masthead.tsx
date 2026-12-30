import { Menu, type LucideIcon } from 'lucide-react'
import { createContext, useContext, type Ref, useState, type ReactNode } from 'react'
import { Link, useHref, useLocation } from 'react-router'

import { IconButton } from './Button.tsx'
import { Dialog } from './Dialog.tsx'

type Destination = { label: string; to: string; current: boolean; activity?: number; icon?: LucideIcon }

function BrandMark() {
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className="size-6">
      <path className="fill-accent" d="M1 17 10 2h21l-5 8H14l-4 7Z" />
      <path className="fill-series" d="M31 15 22 30H1l5-8h12l4-7Z" />
    </svg>
  )
}

export function ActivityDot() {
  return <span aria-hidden data-activity className="size-1.5 shrink-0 rounded-full bg-gain" />
}

function Navigation({ destinations, close, compact }: { destinations: Destination[]; close?: () => void; compact?: boolean }) {
  const { pathname } = useLocation()
  return (
    <nav aria-label="Main" className={compact ? 'flex flex-1 flex-wrap justify-around gap-1' : 'flex flex-col wide:flex-row wide:gap-6'}>
      {destinations.map(({ label, to, current, activity, icon: Icon }) => (
        <Link
          key={to}
          to={to}
          onClick={close}
          aria-current={current && !(close && to === '/' && pathname !== '/') ? 'page' : undefined}
          aria-label={activity ? label + ', ' + activity + ' waiting or working' : undefined}
          className={close
            ? `hit flex items-center gap-2 rounded-control font-medium text-secondary hover:bg-hover aria-[current=page]:bg-tint aria-[current=page]:text-accent ${compact ? 'px-1 text-control' : 'px-3 text-body'}`
            : "flex min-h-12 items-center gap-2 font-medium text-secondary hover:text-ink aria-[current=page]:text-ink wide:min-h-16 wide:border-b-2 wide:border-transparent wide:text-control wide:aria-[current=page]:border-accent"}
        >
          {close && !compact && Icon && <Icon aria-hidden size={20} />}
          {label}
          {!!activity && <ActivityDot />}
        </Link>
      ))}
    </nav>
  )
}

export function useMobileMenu() {
  const [open, setOpen] = useState(false)
  const [heading, setHeading] = useState<HTMLDivElement | null>(null)
  const [slot, setSlot] = useState<HTMLDivElement | null>(null)
  const [company, setCompany] = useState(false)
  return { open, setOpen, slot, setSlot, heading, setHeading, company, setCompany }
}

export const MobileMenu = createContext<ReturnType<typeof useMobileMenu> | null>(null)

export function Masthead({
  destinations,
  onSkip,
  children,
}: {
  destinations: Destination[]
  onSkip: () => void
  children?: ReactNode
}) {
  const { pathname, search } = useLocation()
  const here = useHref({ pathname, search })
  const standalone = useMobileMenu()
  const { open, setOpen, setSlot, setHeading, company: companyMenu } = useContext(MobileMenu) ?? standalone
  const active = destinations.some((item) => item.activity)
  return (
    <header className="border-b border-rule bg-canvas">
      <a
        href={here + '#main'}
        onClick={(event) => {
          event.preventDefault()
          onSkip()
        }}
        className="sr-only z-50 rounded-control bg-raised focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:p-3"
      >
        Skip to content
      </a>
      <div className="inset-page mx-auto flex min-h-13 max-w-[84rem] items-center gap-2 medium:min-h-16 wide:gap-12">
        <Link
          to="/"
          className="flex min-h-11 items-center gap-2 text-heading font-[650] tracking-[-.045em] medium:text-[1.25rem]"
        >
          <BrandMark />
          Solidus
        </Link>
        <div className="max-wide:hidden">
          <Navigation destinations={destinations} />
        </div>
        <div className="ml-auto">{children}</div>
        <div className="relative wide:hidden">
          <IconButton
            label={active ? 'Menu, Run in progress' : 'Menu'}
            icon={Menu}
            aria-haspopup="dialog"
            aria-expanded={open}
            onClick={() => setOpen(true)}
          />
          {active && (
            <span className="pointer-events-none absolute top-2 right-1 flex">
              <ActivityDot />
            </span>
          )}
        </div>
      </div>
      <Dialog
        title="Menu"
        open={open}
        onClose={() => setOpen(false)}
        headerContent={
          <div className="min-w-0 flex-1">
            <div ref={setHeading} />
            {!companyMenu && <div className="flex items-center gap-2 text-heading font-semibold">
              <BrandMark /> Solidus
            </div>}
          </div>
        }
        footer={companyMenu && (
          <div className="flex w-full items-center gap-3">
            <BrandMark />
            <Navigation destinations={destinations} close={() => setOpen(false)} compact />
          </div>
        )}
      >
        <div ref={setSlot} />
        {!companyMenu && <Navigation destinations={destinations} close={() => setOpen(false)} />}
      </Dialog>
    </header>
  )
}

export const MastheadSlot = createContext<HTMLElement | null>(null)

export function MastheadAction({
  icon: Icon,
  label,
  ref,
  onClick,
}: {
  icon: LucideIcon
  label: string
  ref?: Ref<HTMLButtonElement>
  onClick: () => void
}) {
  return (
    <button
      ref={ref}
      className="hit inline-flex items-center justify-center gap-2 rounded-control text-control text-secondary hover:bg-hover wide:border wide:border-rule wide:px-3"
      type="button"
      aria-haspopup="dialog"
      onClick={onClick}
    >
      <Icon aria-hidden size={18} />
      <span className="max-wide:sr-only">{label}</span>
    </button>
  )
}
