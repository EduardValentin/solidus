import { Dialog as Base } from '@base-ui/react/dialog'
import { cx } from 'class-variance-authority'
import { X } from 'lucide-react'
import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useRef,
  type ComponentProps,
  type ReactElement,
  type ReactNode,
  type RefObject,
} from 'react'

import { IconButton } from './Button.tsx'

export const InDialog = createContext(false)

type Props = {
  trigger?: ReactElement
  open: boolean
  title: string
  headerContent?: ReactNode
  onOpen?: () => void
  onClose: () => void
  wide?: boolean | 'screen' | 'viewer'
  pending?: boolean
  initialFocus?: RefObject<HTMLElement | null>
  finalFocus?: ComponentProps<typeof Base.Popup>['finalFocus']
  footer?: ReactNode
  children: ReactNode
  closeBesideTitle?: string
}

// WebKit leaves focus where it was when a button is pressed. Keep the opener only for this click.
let pressed: HTMLElement | null = null
function rememberPress(event: MouseEvent) {
  if (!(event.target instanceof Element)) return
  const control = event.target.closest<HTMLElement>('button, a[href], summary')
  if (!control) return
  pressed = control
  setTimeout(() => {
    if (pressed === control) pressed = null
  }, 0)
}
if (typeof document !== 'undefined') document.addEventListener('click', rememberPress, true)
if (import.meta.hot) import.meta.hot.dispose(() => document.removeEventListener('click', rememberPress, true))

function focusInput(field?: RefObject<HTMLElement | null>) {
  field?.current?.focus()
}

function useDialogViewport(popup: RefObject<HTMLElement | null>, open: boolean) {
  useLayoutEffect(() => {
    const viewport = window.visualViewport
    if (!open || !viewport) return
    const resize = () => {
      const element = popup.current
      if (!element || viewport.scale !== 1) return
      const bottom = Math.max(0, window.innerHeight - viewport.offsetTop - viewport.height)
      element.style.setProperty('--keyboard', bottom + 'px')
      element.style.setProperty('--visible-height', viewport.height + 'px')
    }
    resize()
    viewport.addEventListener('resize', resize)
    viewport.addEventListener('scroll', resize)
    return () => {
      viewport.removeEventListener('resize', resize)
      viewport.removeEventListener('scroll', resize)
    }
  }, [open, popup])
}

export function FullScreenDialog({ enabled, open, label, onClose, children, initialFocus }: {
  enabled: boolean
  initialFocus?: ComponentProps<typeof Base.Popup>['initialFocus']
  label: string
  open: boolean
  onClose: () => void
  children: ReactNode
}) {
  const popup = useRef<HTMLDivElement>(null)
  useDialogViewport(popup, enabled && open)
  if (!enabled) return children
  return (
    <Base.Root open={open} onOpenChange={(next) => { if (!next) onClose() }}>
      <Base.Portal keepMounted>
        <Base.Popup
          ref={popup}
          aria-label={label}
          initialFocus={initialFocus}
          className="fixed inset-x-0 bottom-[var(--keyboard,0px)] z-50 h-[var(--visible-height,100dvh)] bg-surface pt-[env(safe-area-inset-top)] pr-[env(safe-area-inset-right)] pb-[env(safe-area-inset-bottom)] pl-[env(safe-area-inset-left)]"
        >
          {children}
        </Base.Popup>
      </Base.Portal>
    </Base.Root>
  )
}

export function Dialog({
  trigger,
  open,
  title,
  headerContent,
  onOpen,
  onClose,
  wide,
  pending,
  initialFocus,
  finalFocus,
  footer,
  children,
  closeBesideTitle,
}: Props) {
  const nested = useContext(InDialog)
  const heading = useRef<HTMLHeadingElement>(null)
  const popup = useRef<HTMLDivElement>(null)
  const invoker = useRef<HTMLElement>(null)
  const attach = useCallback(
    (node: HTMLDivElement | null) => {
      popup.current = node
      if (!node) return
      invoker.current = pressed ?? (document.activeElement as HTMLElement | null)
      // Focus while the opening gesture can still bring up the phone keyboard.
      focusInput(initialFocus)
    },
    [initialFocus],
  )
  const dismiss = () => {
    if (!pending) onClose()
  }
  useDialogViewport(popup, open)
  return (
    <Base.Root disablePointerDismissal open={open} onOpenChange={(next) => (next ? onOpen?.() : dismiss())}>
      {trigger && <Base.Trigger render={trigger} />}
      <Base.Portal>
        <Base.Backdrop
          forceRender
          onClick={dismiss}
          data-testid="backdrop"
          className={cx('fixed inset-0 z-50', !nested && 'bg-scrim')}
        />
        <Base.Popup
          ref={attach}
          initialFocus={initialFocus ?? heading}
          finalFocus={(type) => {
            const target = typeof finalFocus === 'function' ? finalFocus(type) : (finalFocus ?? true)
            if (target !== true) return target && 'current' in target ? target.current : target
            const opener = invoker.current
            if (!opener?.isConnected || opener === document.body) return true
            // A new route, dialog or run may take focus in the same commit.
            queueMicrotask(() => {
              if (document.activeElement === document.body) opener.focus({ preventScroll: true })
            })
            return false
          }}
          className={cx(
            'data-nested-dialog-open:invisible fixed inset-x-0 bottom-[var(--keyboard,0px)] z-50 mx-auto flex flex-col pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)] pb-[env(safe-area-inset-bottom)] text-ink',
            wide === 'screen' || wide === 'viewer'
              ? 'h-[var(--visible-height,100dvh)] bg-canvas'
              : 'max-h-[min(88dvh,var(--visible-height,100dvh))] rounded-t-sheet border border-rule bg-surface shadow-floating medium:inset-x-4 medium:bottom-auto medium:top-[calc(50%-var(--keyboard,0px)/2)] medium:max-h-[min(80dvh,var(--visible-height,100dvh))] medium:-translate-y-1/2 medium:rounded-panel',
            wide === true && 'medium:max-w-[67.5rem]',
            !wide && 'medium:max-w-[30rem]',
          )}
        >
          <header className="inset-panel flex min-h-15 shrink-0 items-center justify-between gap-2 border-b border-rule py-2">
            <Base.Title ref={heading} tabIndex={-1} className={headerContent ? 'sr-only' : 'text-heading font-semibold'}>
              {title}
            </Base.Title>
            {headerContent}
            <IconButton icon={X} label={closeBesideTitle ?? 'Close'} unavailable={pending} onClick={dismiss} />
          </header>
          <div data-dialog-body="" className={wide === 'viewer' ? 'min-h-0 flex-1 overflow-hidden' : 'inset-panel min-h-0 overflow-auto overscroll-contain py-4 medium:py-5'}>
            <InDialog.Provider value>{children}</InDialog.Provider>
          </div>
          {footer && (
            <footer className="inset-panel flex shrink-0 flex-wrap items-center justify-end gap-2 border-t border-rule py-3">
              {footer}
            </footer>
          )}
        </Base.Popup>
      </Base.Portal>
    </Base.Root>
  )
}
