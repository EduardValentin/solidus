import { useState } from 'react'

import type { Layout } from '../../../api/panels.ts'
import { useLayoutTemplate, type Template } from '../../../api/templates.ts'
import { Button } from '../../../ui/Button.tsx'
import { Notice } from '../../../ui/Notice.tsx'
import { Skeleton } from '../../../ui/State.tsx'
import { Arranging } from '../Arranging.tsx'
import type { DraftStart } from '../useArrangementDraft.ts'

type Props = {
  ticker: string
  templateId: number
  tabs: Layout['tabs']
  onUnsaved: (unsaved: boolean) => void
  actions: HTMLElement | null
}

/** The arranging of a template itself, from its arrangement as read when this opened. */
export function TemplateArranging({ ticker, templateId, tabs, onUnsaved, actions }: Props) {
  const read = useLayoutTemplate(templateId)
  const [opened, setOpened] = useState<Template>()
  if (!opened && read.isSuccess && read.isFetchedAfterMount) setOpened(read.data)

  if (opened) {
    return (
      <Arranging
        ticker={ticker}
        start={startOf(opened, tabs)}
        template={read.data ?? opened}
        onUnsaved={onUnsaved}
        actions={actions}
      />
    )
  }
  if (read.error) {
    return (
      <Notice
        role="alert"
        tone="concern"
        className="medium:col-span-7 medium:col-start-1"
        action={<Button onClick={() => read.refetch()}>Try again</Button>}
      >
        The template could not be read: {read.error.message}
      </Notice>
    )
  }
  return (
    <div className="medium:col-span-7 medium:col-start-1">
      <Skeleton label="Loading the template" />
    </div>
  )
}

/** A template is its own default and hides nothing. */
const startOf = ({ panels }: Template, tabs: Layout['tabs']): DraftStart => ({
  tabs,
  panels,
  hidden: [],
  defaults: panels.map(({ id, level, tab }) => ({ id, level, tab })),
})
