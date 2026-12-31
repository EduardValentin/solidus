import { useState } from 'react'
import { useParams } from 'react-router'

import { useLayout, type Layout } from '../../api/panels.ts'
import { useLayoutTemplate } from '../../api/templates.ts'
import { ButtonLink } from '../../ui/Button.tsx'
import { Page } from '../../ui/Page.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'
import { Arranging } from './Arranging.tsx'
import { LayoutTemplate } from './templates/LayoutTemplate.tsx'
import type { Scope } from './templates/ScopeSelect.tsx'
import { TemplateArranging } from './templates/TemplateArranging.tsx'

export function ArrangePage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Arrange key={ticker} ticker={ticker} />
}

/** What is being arranged. A new number starts the draft again. */
type Opening = { layout: Layout; scope: Scope; number: number }

function Arrange({ ticker }: { ticker: string }) {
  const layout = useLayout(ticker)
  const [opened, setOpened] = useState<Opening>()
  const [unsaved, setUnsaved] = useState(false)
  const [actions, setActions] = useState<HTMLDivElement | null>(null)
  // A layout kept from before may be older than what another device has saved.
  if (!opened && layout.isSuccess && layout.isFetchedAfterMount) open(layout.data)

  function open(from: Layout, scope: Scope = 'company') {
    setUnsaved(false)
    setOpened((before) => ({ layout: from, scope, number: (before?.number ?? 0) + 1 }))
  }

  return (
    <Page title="Arrange panels" meta={ticker} actions={<div ref={setActions} className="flex gap-2" />}>
      {opened ? (
        <div className="grid min-w-0 items-start gap-4 medium:grid-cols-12 medium:gap-x-6">
          {opened.scope === 'template' ? (
            <TemplateArranging
              key={opened.number}
              ticker={ticker}
              templateId={opened.layout.template.id}
              tabs={opened.layout.tabs}
              onUnsaved={setUnsaved}
              actions={actions}
            />
          ) : (
            <CompanyArranging
              key={opened.number}
              ticker={ticker}
              start={opened.layout}
              onUnsaved={setUnsaved}
              actions={actions}
            />
          )}
          <div className="min-w-0 medium:col-span-7 medium:col-start-1">
            <LayoutTemplate
              ticker={ticker}
              layout={opened.layout}
              scope={opened.scope}
              unsaved={unsaved}
              onScope={(scope) => open(layout.data ?? opened.layout, scope)}
              onChosen={open}
            />
          </div>
        </div>
      ) : layout.error ? (
        <div className="grid justify-items-center gap-2">
          <ReadFailure what="The panels" error={layout.error} onRetry={layout.refetch} />
          <ButtonLink to="/" variant="plain">
            Companies
          </ButtonLink>
        </div>
      ) : (
        <Skeleton label="Loading panels" lines={6} />
      )}
    </Page>
  )
}

function CompanyArranging(props: React.ComponentProps<typeof Arranging> & { start: Layout }) {
  const { data } = useLayoutTemplate(props.start.template.id)
  return <Arranging {...props} templatePanels={data?.panels} />
}
