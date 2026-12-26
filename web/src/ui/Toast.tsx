import { Toast } from '@base-ui/react/toast'
import { CircleCheck } from 'lucide-react'
import type { ReactNode } from 'react'

export function ToastProvider({ children }: { children: ReactNode }) {
  return (
    <Toast.Provider timeout={3000} limit={1}>
      {children}
      <Toast.Portal>
        <Toast.Viewport className="fixed inset-x-4 bottom-[max(1rem,env(safe-area-inset-bottom))] z-50 mx-auto w-fit">
          <Confirmations />
        </Toast.Viewport>
      </Toast.Portal>
    </Toast.Provider>
  )
}

function Confirmations() {
  const { toasts } = Toast.useToastManager()
  return toasts.map((toast) => (
    <Toast.Root
      key={toast.id}
      toast={toast}
      className="flex items-center gap-2 rounded-control border border-rule bg-raised px-4 py-3 text-control shadow-floating"
    >
      <CircleCheck size={18} aria-hidden className="text-gain" />
      <Toast.Title />
    </Toast.Root>
  ))
}

export function useToast() {
  const { add } = Toast.useToastManager()
  return (title: string) => add({ title })
}
