import { Info } from 'lucide-react'
import { useState } from 'react'

import type { ModelUsage } from '../../api/usage.ts'
import { ModelTokens } from '../../features/runs/TokenUsage.tsx'
import { IconButton } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'

/** A row's tokens per model, behind its button so that the row stays one line. */
export function RowTokens({ of, usage }: { of: string; usage: ModelUsage[] }) {
  const [open, setOpen] = useState(false)

  if (usage.length === 0) return null

  return (
    <Dialog
      open={open}
      title={`Tokens of ${of}`}
      onOpen={() => setOpen(true)}
      onClose={() => setOpen(false)}
      trigger={<IconButton icon={Info} label={`Tokens of ${of}`} />}
    >
      <ModelTokens usage={usage} />
    </Dialog>
  )
}
