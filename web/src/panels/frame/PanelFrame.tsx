import { useId, type ReactNode } from 'react'

import type { PanelData } from '../../api/panels.ts'
import { PanelBody, type BodyProps } from './PanelBody.tsx'

type Props = BodyProps & {
  ticker: string
  controls?: ReactNode
}

export function PanelFrame({ controls, ...body }: Props) {
  const { panel, data } = body
  const heading = useId()

  return (
    <section
      id={`panel-${panel.id}`}
      aria-labelledby={heading}
      className="@container flex h-full min-w-0 flex-col rounded-panel border border-border bg-panel px-20 pt-18 pb-12 max-tablet:px-14 max-tablet:pt-14 max-tablet:pb-9"
    >
      <div className="flex min-h-target flex-wrap items-center justify-between gap-9">
        <h2 id={heading} className="m-0">
          {panel.title}
        </h2>
        {controls}
      </div>
      <PanelBody {...body} />
      <div className="mt-auto flex flex-wrap items-center justify-between gap-4 border-t border-border bg-panel pt-6 text-size-caption text-muted">
        <span>{data && periodsWords(data.periods)}</span>
      </div>
    </section>
  )
}

function periodsWords(periods: PanelData['periods']) {
  const labels = new Set([periods.at(0)?.label, periods.at(-1)?.label])
  return [...labels].filter(Boolean).join(' – ')
}
