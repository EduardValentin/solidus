import type { PanelData } from '../../api/panels.ts'
import { changeWords, shortFigure } from '../../ui/format.ts'

type Props = { title: string; headline: NonNullable<PanelData['headline']> }

export function Headline({ title, headline }: Props) {
  if (headline.value === null) return <NoLatestValue title={title} headline={headline} />

  const figure = shortFigure(headline.value, headline.unit ?? '')
  const [, amount, letter] = /^(.*?)([KMB]?)$/.exec(figure)!
  const words = changeWords({ ...headline, value: headline.value })
  const labelled =
    headline.label === title
      ? words
      : [headline.label, words && words[0].toLowerCase() + words.slice(1)].filter(Boolean).join(', ')
  const tone = words.startsWith('Up') ? 'text-fine' : words.startsWith('Down') ? 'text-concern' : 'text-muted'

  return (
    <p className="my-9 flex flex-wrap items-center gap-10">
      <span className="text-size-small-figure font-heading leading-title tracking-[-0.035em] @min-[441px]:text-size-figure">
        {amount}
        {letter && <span className="text-[0.64em]">{letter}</span>}
      </span>
      {labelled && <span className={`text-size-control font-label ${tone}`}>{labelled}</span>}
    </p>
  )
}

function NoLatestValue({ title, headline }: Props) {
  const { label, unit, period, last_known } = headline
  const none = `No ${period} figure.`
  const known = last_known && ` Last known: ${shortFigure(last_known.value, unit ?? '')} in ${last_known.period}.`

  return (
    <p className="my-9 text-size-control font-label text-muted">
      {label === title ? none : `${label}: ${none[0].toLowerCase()}${none.slice(1)}`}
      {known}
    </p>
  )
}
