import { useId } from 'react'
import { Link } from 'react-router'

import { useLayout, usePanelData, type Panel } from '../../api/panels.ts'
import { rangeWords } from '../../panels/chart/chartRange.ts'
import { periodsAt } from '../../panels/frame/levels.ts'
import { PanelBody } from '../../panels/frame/PanelBody.tsx'
import { linkStyle } from '../../ui/linkStyle.ts'
import { Notice } from '../../ui/Notice.tsx'
import { Spinner } from '../../ui/Spinner.tsx'

/** A panel a section refers to: the company's panel at Glance, with its period and a link to it on the company page. */
export function PanelReference({ ticker, panelId }: { ticker: string; panelId: number }) {
  const { data: layout, error } = useLayout(ticker)

  if (!layout) {
    return error ? (
      <Notice role="alert" tone="concern">
        The panel could not be read: {error.message}
      </Notice>
    ) : (
      <Notice>
        <Spinner label="Loading the panel" />
      </Notice>
    )
  }
  const panel = layout.panels.find(({ id }) => id === panelId)
  return panel ? <Referred ticker={ticker} panel={panel} /> : <Notice>This panel is no longer on the page</Notice>
}

function Referred({ ticker, panel }: { ticker: string; panel: Panel }) {
  const { data, error, refetch } = usePanelData(ticker, panel, 'FY')
  const titleId = useId()

  return (
    <section aria-labelledby={titleId} className="@container my-14 rounded-panel border border-border bg-hero px-20 py-14">
      <h3 id={titleId} className="m-0">
        {panel.title}
      </h3>
      <PanelBody panel={panel} level="glance" data={data} error={error} onRetry={() => refetch()} />
      <div className="flex flex-wrap items-center justify-between gap-4 border-t border-border text-size-caption text-muted">
        <span>{data && rangeWords(periodsAt('glance', data.periods))}</span>
        <Link to={{ pathname: `/companies/${ticker}`, hash: `#panel-${panel.id}` }} className={linkStyle}>
          View panel
        </Link>
      </div>
    </section>
  )
}
