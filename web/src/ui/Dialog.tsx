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

const InDialog = createContext(false)

type Props = {
  trigger?: ReactElement
  open: boolean
  title: string
  onOpen?: () => void
  onClose: () => void
  wide?: boolean
  initialFocus?: RefObject<HTMLElement | null>
  finalFocus?: ComponentProps<typeof Base.Popup>['finalFocus']
  footer?: ReactNode
  children: ReactNode
  closeBesideTitle?: string
}

/**
 * Base UI focuses a tick later, when the first letters typed are lost and a phone keeps its keyboard shut. What
 * had focus is kept, to give it back. Only such a dialog names it: a named element takes the focus back even from
 * whatever has it by then.
 */
function focusAtOnce(target: RefObject<HTMLElement | null> | undefined, invoker: RefObject<HTMLElement | null>) {
  if (!target?.current) return
  invoker.current = document.activeElement as HTMLElement | null
  target.current.focus()
}

export function Dialog({
  trigger,
  open,
  title,
  onOpen,
  onClose,
  wide,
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
      if (node) focusAtOnce(initialFocus, invoker)
    },
    [initialFocus],
  )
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
  }, [open])
  return (
    <Base.Root disablePointerDismissal open={open} onOpenChange={(next) => (next ? onOpen?.() : onClose())}>
      {trigger && <Base.Trigger render={trigger} />}
      <Base.Portal>
        <Base.Backdrop
          forceRender
          onClick={onClose}
          data-testid="backdrop"
          className={cx('fixed inset-0 z-50', !nested && 'bg-scrim')}
        />
        <Base.Popup
          ref={attach}
          initialFocus={initialFocus ?? heading}
          finalFocus={finalFocus ?? (initialFocus ? invoker : undefined)}
          className={cx(
            'data-nested-dialog-open:invisible fixed inset-x-0 bottom-[var(--keyboard,0px)] z-50 mx-auto flex max-h-[min(88dvh,var(--visible-height,100dvh))] flex-col rounded-t-sheet border border-rule bg-surface pl-[env(safe-area-inset-left)] pr-[env(safe-area-inset-right)] pb-[env(safe-area-inset-bottom)] text-ink shadow-floating medium:inset-x-4 medium:bottom-auto medium:top-[calc(50%-var(--keyboard,0px)/2)] medium:max-h-[min(80dvh,var(--visible-height,100dvh))] medium:-translate-y-1/2 medium:rounded-panel',
            wide ? 'medium:max-w-[67.5rem]' : 'medium:max-w-[30rem]',
          )}
        >
          <header className="inset-panel flex min-h-15 shrink-0 items-center justify-between gap-2 border-b border-rule py-2">
            <Base.Title ref={heading} tabIndex={-1} className="text-heading font-semibold tracking-[-.025em]">
              {title}
            </Base.Title>
            <Base.Close render={<IconButton icon={X} label={closeBesideTitle ?? 'Close'} />} />
          </header>
          <div data-dialog-body="" className="inset-panel min-h-0 overflow-auto overscroll-contain py-4 medium:py-5">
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
