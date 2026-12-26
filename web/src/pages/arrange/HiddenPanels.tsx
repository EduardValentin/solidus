import { RotateCcw } from 'lucide-react'

import { Button } from '../../ui/Button.tsx'
import { Disclosure } from '../../ui/Disclosure.tsx'
import { ListRow, RecordList } from '../../ui/ListRow.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import type { DraftPanel } from './useArrangementDraft.ts'

type Props = { panels: DraftPanel[]; onRestore: (id: number) => void }

export function HiddenPanels({ panels, onRestore }: Props) {
  if (panels.length === 0) return null
  return (
    <Disclosure title="Hidden panels" meta={panels.length} open>
      <RecordList frame="plain">
        {panels.map((panel) => (
          <ListRow
            key={panel.id}
            title={panel.title}
            trailing={
              <Button icon={RotateCcw} data-control="restore" onClick={() => onRestore(panel.id)}>
                Restore <VisuallyHidden>{panel.title}</VisuallyHidden>
              </Button>
            }
          />
        ))}
      </RecordList>
    </Disclosure>
  )
}
