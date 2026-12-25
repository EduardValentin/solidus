import type { PanelData } from '../../api/panels.ts'
import { changeWords, shortFigure } from '../../ui/format.ts'

type Props = { title: string; headline: NonNullable<PanelData['headline']> }

export function Headline({ title, headline }: Props) {
  const figure = shortFigure(headline.value, headline.unit ?? '')
  const [, amount, letter] = /^(.*?)([KMB]?)$/.exec(figure)!
  const words = changeWords(headline)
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
