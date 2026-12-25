import { boxStyle } from '../../ui/boxStyle.ts'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { VisuallyHidden } from '../../ui/VisuallyHidden.tsx'
import type { DraftPanel } from './useArrangementDraft.ts'

type Props = { panels: DraftPanel[]; onRestore: (id: number) => void }

export function HiddenPanels({ panels, onRestore }: Props) {
  return (
    <section aria-labelledby="hidden-panels" className={boxStyle}>
      <h2 id="hidden-panels" className="mt-0 mb-14">
        Hidden panels
      </h2>
      {panels.length === 0 && <Notice>No panel is hidden.</Notice>}
      <ul className="flex flex-col gap-8">
        {panels.map((panel) => (
          <li key={panel.id} className="flex items-center justify-between gap-8 rounded-control border border-border px-6 py-5 text-size-control max-tablet:text-size-note">
            <span className="min-w-0">{panel.title}</span>
            <Button data-control="restore" onClick={() => onRestore(panel.id)}>
              Restore <VisuallyHidden>{panel.title}</VisuallyHidden>
            </Button>
          </li>
        ))}
      </ul>
    </section>
  )
}
