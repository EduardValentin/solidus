import { useRef, useState, type ComponentProps } from 'react'

import type { Run } from '../../api/runs.ts'
import { StartRunDialog } from './StartRunDialog.tsx'

/** The run the owner is asked to confirm. */
export type RunAsk = Omit<ComponentProps<typeof StartRunDialog>, 'onStarted' | 'onClose' | 'finalFocus'>

/**
 * The one way to start a run: `ask` opens the confirmation of its budget, and `dialog` is that confirmation,
 * which the caller renders. `onClosed` is called when it goes, started or not.
 */
export function useRunAsk(onStarted?: (run: Run) => void, onClosed?: () => void) {
  const [asked, setAsked] = useState<RunAsk>()
  const started = useRef(false)
  const ask = (run: RunAsk) => {
    started.current = false
    setAsked(run)
  }
  const close = () => {
    setAsked(undefined)
    onClosed?.()
  }

  return {
    ask,
    dialog: asked && (
      <StartRunDialog
        {...asked}
        // Whoever follows the started run takes the focus, so the closing dialog leaves it there.
        finalFocus={() => !(started.current && onStarted)}
        onStarted={(run) => {
          started.current = true
          close()
          onStarted?.(run)
        }}
        onClose={close}
      />
    ),
  }
}
