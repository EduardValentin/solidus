import type { PanelData } from '../../api/panels.ts'
import { MiniBars } from '../../ui/MiniBars.tsx'
import { Headline } from './Headline.tsx'

export function Glance({ title, data }: { title: string; data: PanelData }) {
  const { headline } = data

  if (!headline) {
    const rows = data.table?.rows.length ?? data.series.length
    return <p className="my-9 text-size-note text-muted">{rows === 1 ? '1 row' : `${rows} rows`}</p>
  }

  return (
    <>
      <Headline title={title} headline={headline} />
      {headline.history.some((value) => value !== null) && (
        <div data-chart className="my-auto flex justify-center pb-10">
          <MiniBars values={headline.history} className="w-full max-w-spark" />
        </div>
      )}
    </>
  )
}
