import { useState } from 'react'

import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { ListRow } from '../../ui/ListRow.tsx'
import { SectionHeading } from '../../ui/Panel.tsx'
import { Text } from '../../ui/Text.tsx'
import { stepName } from './stepName.ts'

/** How many findings stand beside the work, where there is room for them. */
const PREVIEWED = 2

/** What the reviewers of a run recorded: the first of it at a glance, all of it one action away. */
export function RunFindings({ steps }: { steps: Run['steps'] }) {
  const [open, setOpen] = useState(false)
  const found = steps.filter((step) => step.findings.length > 0)
  const findings = found.flatMap((step) => step.findings)

  if (findings.length === 0) return null

  const all = (
    <Dialog
      open={open}
      title="Findings"
      onOpen={() => setOpen(true)}
      onClose={() => setOpen(false)}
      trigger={<Button>All findings</Button>}
      wide
    >
      <div className="grid gap-5 text-control wrap-anywhere">
        {found.map((step) => (
          <section key={step.key} className="grid gap-2">
            <SectionHeading size="group" title={stepName(step)} />
            <ul className="grid list-disc gap-2 pl-5">
              {step.findings.map((finding, place) => (
                <li key={place} className="whitespace-pre-line">
                  {finding}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </Dialog>
  )

  return (
    <ListRow
      density="compact"
      title="Findings"
      detail={findings.length}
      trailing={all}
      note={
        <Text kind="support" as="div" className="hidden @4xl:block">
          <ul className="grid gap-4 pb-2 wrap-anywhere">
            {findings.slice(0, PREVIEWED).map((finding, place) => (
              <li key={place} className="line-clamp-6 whitespace-pre-line">
                {finding}
              </li>
            ))}
          </ul>
        </Text>
      }
    />
  )
}
