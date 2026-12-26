import { useState } from 'react'
import { Link } from 'react-router'

import type { Layout } from '../../../api/panels.ts'
import { useChooseTemplate, useLayoutTemplate, useLayoutTemplates } from '../../../api/templates.ts'
import { Refusal } from '../../../features/runs/Refusal.tsx'
import { boxStyle } from '../../../ui/boxStyle.ts'
import { Button } from '../../../ui/Button.tsx'
import { counted } from '../../../ui/format.ts'
import { linkStyle } from '../../../ui/linkStyle.ts'
import { Notice } from '../../../ui/Notice.tsx'
import { Spinner } from '../../../ui/Spinner.tsx'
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
    <section aria-labelledby="layout-template" className={`w-full ${boxStyle}`}>
      <h2 id="layout-template" className="mt-0 mb-14">
        Layout template
      </h2>
      <div className="flex flex-wrap items-center gap-16">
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
      {templates.data ? null : templates.error ? (
        <Notice role="alert" tone="concern">
          <p className="mb-8">The templates could not be read: {templates.error.message}</p>
          <Button onClick={() => templates.refetch()}>Try again</Button>
        </Notice>
      ) : (
        <Notice>
          <Spinner label="Loading templates" />
        </Notice>
      )}
      {arrangement && (
        <p className="my-14 text-size-note text-muted">
          {counted(arrangement.companies.length, 'company uses', 'companies use')} {arrangement.name}.
        </p>
      )}
      <Refusal error={choice.error} />
      <Notice role="status">{announced}</Notice>
      <div className="flex flex-wrap items-center justify-between gap-10 border-t border-border py-14 max-tablet:gap-9">
        <Button onClick={() => setSaving(true)}>Save this page as a template</Button>
        <Link to={`/layout-templates?company=${encodeURIComponent(ticker)}`} className={linkStyle}>
          Manage templates
        </Link>
      </div>
      {saving && (
        <SaveAsTemplateDialog
          ticker={ticker}
          unsaved={unsaved}
          hiddenCount={layout.hidden.length}
          onClose={closeSaving}
        />
      )}
    </section>
  )
}
