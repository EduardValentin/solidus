import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { useLayout, type Layout } from '../../api/panels.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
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
  // A layout kept from before may be older than what another device has saved.
  if (!opened && layout.isSuccess && layout.isFetchedAfterMount) open(layout.data)

  function open(from: Layout, scope: Scope = 'company') {
    setUnsaved(false)
    setOpened((before) => ({ layout: from, scope, number: (before?.number ?? 0) + 1 }))
  }

  return (
    <div className="mx-auto flex max-w-order flex-wrap items-center justify-between gap-x-9 desktop:px-32 [&_h1]:text-size-brand max-tablet:[&_h1]:text-[length:var(--space-20)]">
      <PageHeading title="Arrange panels" />
      {opened ? (
        <>
          {opened.scope === 'template' ? (
            <TemplateArranging
              key={opened.number}
              ticker={ticker}
              templateId={opened.layout.template.id}
              tabs={opened.layout.tabs}
              onUnsaved={setUnsaved}
            />
          ) : (
            <Arranging key={opened.number} ticker={ticker} start={opened.layout} onUnsaved={setUnsaved} />
          )}
          <LayoutTemplate
            ticker={ticker}
            layout={opened.layout}
            scope={opened.scope}
            unsaved={unsaved}
            onScope={(scope) => open(layout.data ?? opened.layout, scope)}
            onChosen={open}
          />
        </>
      ) : layout.error ? (
        <Notice role="alert" tone="concern" className="w-full">
          <p className="mb-8">{layout.error.message}</p>
          <Button onClick={() => layout.refetch()}>Try again</Button>
          <Link to="/" className="ml-14 inline-flex min-h-target items-center text-accent underline">
            Companies
          </Link>
        </Notice>
      ) : (
        <Notice className="w-full">
          <Spinner label="Loading panels" />
        </Notice>
      )}
    </div>
  )
}
