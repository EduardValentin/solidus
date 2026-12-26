import { useState } from 'react'

import type { Run } from '../../api/runs.ts'
import { Button } from '../../ui/Button.tsx'
import { Dialog } from '../../ui/Dialog.tsx'
import { Facts } from '../../ui/Facts.tsx'
import { Panel, SectionHeading } from '../../ui/Panel.tsx'

const tokens = (count: number) => count.toLocaleString('en-US')

/** The tokens a run has used, per model, one action away. */
export function TokenUsage({ usage, as }: { usage: Run['usage']; as?: 'h2' | 'h3' }) {
  const [open, setOpen] = useState(false)

  if (usage.length === 0) return null

  const byModel = (
    <Dialog
      open={open}
      title="Token usage"
      onOpen={() => setOpen(true)}
      onClose={() => setOpen(false)}
      trigger={<Button>By model</Button>}
    >
      <div className="grid gap-5">
        {usage.map((each) => (
          <section key={each.model} className="grid gap-2">
            <SectionHeading size="group" title={each.model} />
            <Facts
              facts={[
                ['Input', tokens(each.input_tokens)],
                ['Output', tokens(each.output_tokens)],
                ['Cache read', tokens(each.cache_read_tokens)],
                ['Cache write', tokens(each.cache_write_tokens)],
              ]}
            />
          </section>
        ))}
      </div>
    </Dialog>
  )

  return <Panel title="Token usage" as={as} actions={byModel} />
}
