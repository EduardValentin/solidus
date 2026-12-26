import { useState } from 'react'

import type { Layout } from '../../../api/panels.ts'
import { useChooseTemplate, useLayoutTemplate, useLayoutTemplates } from '../../../api/templates.ts'
import { Refusal } from '../../../ui/Refusal.tsx'
import { Button, ButtonLink } from '../../../ui/Button.tsx'
import { counted } from '../../../ui/format.ts'
import { Notice } from '../../../ui/Notice.tsx'
import { Panel } from '../../../ui/Panel.tsx'
import { ReadFailure } from '../../../ui/ReadState.tsx'
import { Skeleton } from '../../../ui/State.tsx'
import { SaveAsTemplateDialog } from './SaveAsTemplateDialog.tsx'
import { ScopeSelect, type Scope } from './ScopeSelect.tsx'
import { TemplateChooser } from './TemplateChooser.tsx'

type Props = {
  ticker: string
  layout: Layout
  scope: Scope
  unsaved: boolean
  onScope: (scope: Scope) => void
  onChosen: (layout: Layout) => void
}

/** Which template the company's page follows. It stays in place while the arranging above it starts again. */
export function LayoutTemplate({ ticker, layout, scope, unsaved, onScope, onChosen }: Props) {
  const templates = useLayoutTemplates()
  const { data: arrangement } = useLayoutTemplate(layout.template.id)
  const choice = useChooseTemplate(ticker)
  const [saving, setSaving] = useState(false)
  const [announced, setAnnounced] = useState('')

  function choose(id: number) {
    if (choice.isPending) return
    setAnnounced('')
    choice.mutateAsync(id).then(
      (chosen) => {
        onChosen(chosen)
        setAnnounced(`${ticker} now uses ${chosen.template.name}.`)
      },
      () => {},
    )
  }

  function closeSaving(use?: number) {
    setSaving(false)
    if (use !== undefined) choose(use)
  }

  return (
    <Panel
      title="Layout template"
      meta={arrangement && `${counted(arrangement.companies.length, 'company uses', 'companies use')} ${arrangement.name}.`}
    >
      <div className="grid gap-4">
        <div className="grid items-end gap-3 large:grid-cols-2">
          {templates.data && (
            <TemplateChooser
              layout={layout}
              templates={templates.data.templates}
              arrangement={arrangement}
              unsaved={unsaved}
              choosing={choice.isPending ? choice.variables : undefined}
              onChoose={choose}
            />
          )}
          <ScopeSelect scope={scope} unsaved={unsaved} onScope={onScope} />
        </div>
        {templates.error ? (
          <ReadFailure
            what="The templates"
            error={templates.error}
            onRetry={templates.refetch}
            retained={templates.data !== undefined}
          />
        ) : templates.data ? null : (
          <Skeleton label="Loading templates" lines={1} />
        )}
        <Refusal error={choice.error} />
        <Notice role="status">{announced}</Notice>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button onClick={() => setSaving(true)}>Save this page as a template</Button>
          <ButtonLink variant="plain" to={`/layout-templates?company=${encodeURIComponent(ticker)}`}>
            Manage templates
          </ButtonLink>
        </div>
      </div>
      {saving && (
        <SaveAsTemplateDialog
          ticker={ticker}
          unsaved={unsaved}
          hiddenCount={layout.hidden.length}
          onClose={closeSaving}
        />
      )}
    </Panel>
  )
}
