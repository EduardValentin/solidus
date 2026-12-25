import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { useLayout, type Layout } from '../../api/panels.ts'
import { PageHeading } from '../../app/PageHeading.tsx'
import { Button } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'
import { Arranging } from './Arranging.tsx'
import { LayoutTemplate } from './templates/LayoutTemplate.tsx'

export function ArrangePage() {
  const ticker = useParams().ticker!.toUpperCase()
  return <Arrange key={ticker} ticker={ticker} />
}

/** What is being arranged. A new number starts the draft again. */
type Opening = { layout: Layout; number: number }

function Arrange({ ticker }: { ticker: string }) {
  const layout = useLayout(ticker)
  const [opened, setOpened] = useState<Opening>()
  const [unsaved, setUnsaved] = useState(false)
  // A layout kept from before may be older than what another device has saved.
  if (!opened && layout.isSuccess && layout.isFetchedAfterMount) open(layout.data)

  function open(from: Layout) {
    setOpened((before) => ({ layout: from, number: (before?.number ?? 0) + 1 }))
  }

  return (
    <div className="mx-auto flex max-w-order flex-wrap items-center justify-between gap-x-9 desktop:px-32 [&_h1]:text-size-brand max-tablet:[&_h1]:text-[length:var(--space-20)]">
      <PageHeading title="Arrange panels" />
      {opened ? (
        <>
          <Arranging key={opened.number} ticker={ticker} layout={opened.layout} onUnsaved={setUnsaved} />
          <LayoutTemplate ticker={ticker} layout={opened.layout} unsaved={unsaved} onChosen={open} />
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
