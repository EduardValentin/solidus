import { useLayout, usePanelData, type Panel as LayoutPanel } from '../../api/panels.ts'
import { rangeWords } from '../../panels/chart/chartRange.ts'
import { periodsAt, readingLevel } from '../../panels/frame/levels.ts'
import { PanelBody } from '../../panels/frame/PanelBody.tsx'
import { ButtonLink } from '../../ui/Button.tsx'
import { Notice } from '../../ui/Notice.tsx'
import { Panel } from '../../ui/Panel.tsx'
import { ReadState } from '../../ui/ReadState.tsx'
import { Skeleton } from '../../ui/State.tsx'

/** A panel a section refers to: the company's panel, with its period and a link to it on the company page. */
export function PanelReference({ ticker, panelId }: { ticker: string; panelId: number }) {
  const read = useLayout(ticker)
  return (
    <ReadState read={read} what="The panel" skeleton={<Skeleton label="Loading the panel" />}>
      {(layout) => {
        const panel = layout.panels.find(({ id }) => id === panelId)
        return panel ? <Referred ticker={ticker} panel={panel} /> : <Notice>This panel is no longer on the page</Notice>
      }}
    </ReadState>
  )
}

function Referred({ ticker, panel }: { ticker: string; panel: LayoutPanel }) {
  const level = readingLevel(panel)
  const { data, error, refetch } = usePanelData(ticker, panel, 'FY')

  return (
    <Panel
      title={panel.title}
      as="h3"
      meta={data && rangeWords(periodsAt(level, data.periods))}
      actions={
        <ButtonLink to={{ pathname: `/companies/${ticker}`, hash: `#panel-${panel.id}` }} variant="plain">
          View panel
        </ButtonLink>
      }
    >
      <PanelBody panel={panel} level={level} data={data} error={error} onRetry={() => refetch()} />
    </Panel>
  )
}
