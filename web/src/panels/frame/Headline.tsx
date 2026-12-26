import type { PanelData } from '../../api/panels.ts'
import { changeWords, shortFigure } from '../../ui/format.ts'
import { headlineDirection } from './direction.tsx'

type Props = { title: string; headline: NonNullable<PanelData['headline']> }

const TONES = { gain: 'text-gain', loss: 'text-loss', neutral: 'text-secondary' }

export function Headline({ title, headline }: Props) {
  if (headline.value === null) return <NoLatestValue title={title} headline={headline} />

  const figure = shortFigure(headline.value, headline.unit ?? '')
  const words = changeWords({ ...headline, value: headline.value })
  const labelled =
    headline.label === title
      ? words
      : [headline.label, words && words[0].toLowerCase() + words.slice(1)].filter(Boolean).join(', ')
  const direction = headlineDirection(headline)

  return (
    <p className="my-2 flex flex-wrap items-center gap-2">
      <span className="text-section font-semibold">{figure}</span>
      {labelled && (
        <span data-direction={direction} className={`text-control font-medium ${TONES[direction]}`}>
          {labelled}
        </span>
      )}
    </p>
  )
}

function NoLatestValue({ title, headline }: Props) {
  const { label, unit, period, last_known } = headline
  const none = `No ${period} figure.`
  const known = last_known && ` Last known: ${shortFigure(last_known.value, unit ?? '')} in ${last_known.period}.`

  return (
    <p className="my-2 text-control font-medium text-secondary">
      {label === title ? none : `${label}: ${none[0].toLowerCase()}${none.slice(1)}`}
      {known}
    </p>
  )
}
