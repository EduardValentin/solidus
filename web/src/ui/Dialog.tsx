import { Dialog as Base } from '@base-ui/react/dialog'
import { cx } from 'class-variance-authority'
import { X } from 'lucide-react'
import { createContext, useContext, useRef, type ComponentProps, type ReactElement, type ReactNode, type RefObject } from 'react'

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

export function Dialog({ trigger, open, title, onOpen, onClose, wide, initialFocus, finalFocus, footer, children, closeBesideTitle }: Props) {
  const nested = useContext(InDialog)
  const heading = useRef<HTMLHeadingElement>(null)
  return (
    <Base.Root disablePointerDismissal open={open} onOpenChange={(next) => next ? onOpen?.() : onClose()}>
      {trigger && <Base.Trigger render={trigger} />}
      <Base.Portal>
        <Base.Backdrop forceRender onClick={onClose} data-testid="backdrop" className={cx('fixed inset-0 z-50', !nested && 'bg-scrim')} />
        <Base.Popup initialFocus={initialFocus ?? heading} finalFocus={finalFocus}
          className={cx('data-nested-dialog-open:invisible fixed inset-x-0 bottom-0 z-50 mx-auto flex max-h-[88dvh] flex-col rounded-t-sheet border border-rule bg-surface pb-[env(safe-area-inset-bottom)] text-ink shadow-floating medium:inset-x-4 medium:bottom-auto medium:top-1/2 medium:max-h-[80dvh] medium:-translate-y-1/2 medium:rounded-panel',
            wide ? 'medium:max-w-[67.5rem]' : 'medium:max-w-[30rem]')}>
          <header className="inset-panel flex min-h-15 shrink-0 items-center justify-between gap-2 border-b border-rule py-2">
            <Base.Title ref={heading} tabIndex={-1} className="text-heading font-semibold tracking-[-.025em]">{title}</Base.Title>
            <Base.Close render={<IconButton icon={X} label={closeBesideTitle ?? 'Close'} />} />
          </header>
          <div data-dialog-body="" className="inset-panel min-h-0 overflow-auto overscroll-contain py-4 medium:py-5"><InDialog.Provider value>{children}</InDialog.Provider></div>
          {footer && <footer className="inset-panel flex shrink-0 flex-wrap items-center justify-end gap-2 border-t border-rule py-3">{footer}</footer>}
        </Base.Popup>
      </Base.Portal>
    </Base.Root>
  )
}
