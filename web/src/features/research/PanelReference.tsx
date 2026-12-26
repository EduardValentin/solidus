import { useLayout, usePanelData, type Panel as LayoutPanel } from '../../api/panels.ts'
import { rangeWords } from '../../panels/chart/chartRange.ts'
import { periodsAt } from '../../panels/frame/levels.ts'
import { PanelBody } from '../../panels/frame/PanelBody.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { ReadFailure } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'

/** A panel a section refers to: the company's panel at Glance, with its period and a link to it on the company page. */
export function PanelReference({ ticker, panelId }: { ticker: string; panelId: number }) {
  const { data: layout, error, refetch } = useLayout(ticker)

  if (!layout) {
    return error ? (
      <ReadFailure what="The panel" error={error} onRetry={refetch} />
    ) : (
      <Skeleton label="Loading the panel" />
    )
  }
  const panel = layout.panels.find(({ id }) => id === panelId)
  return panel ? <Referred ticker={ticker} panel={panel} /> : <Notice>This panel is no longer on the page</Notice>
}

function Referred({ ticker, panel }: { ticker: string; panel: LayoutPanel }) {
  const { data, error, refetch } = usePanelData(ticker, panel, 'FY')

  return (
    <Panel
      title={panel.title}
      as="h3"
      meta={data && rangeWords(periodsAt('glance', data.periods))}
      actions={
        <ButtonLink to={{ pathname: `/companies/${ticker}`, hash: `#panel-${panel.id}` }} variant="plain">
          View panel
        </ButtonLink>
      }
    >
      <PanelBody panel={panel} level="glance" data={data} error={error} onRetry={() => refetch()} />
    </Panel>
  )
}
