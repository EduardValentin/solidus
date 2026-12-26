import type { Drawn } from './drawn.ts'

const patternId = (id: string, drawn: Drawn, latest: boolean) => `${id}-${drawn.key}${latest ? '-latest' : ''}`

/** The fill of a bar: its colour, or the hatch that tells a repeated colour apart. */
export function hatched(id: string, drawn: Drawn, latest: boolean): string {
  if (drawn.mark.repeat > 0) return `url(#${patternId(id, drawn, latest)})`
  return latest ? drawn.mark.latest : drawn.mark.color
}

/** Slanted stripes for the second use of a colour, level ones for the third. */
export function Hatches({ id, drawn }: { id: string; drawn: Drawn[] }) {
  const repeated = drawn.filter((each) => each.shape === 'bar' && each.mark.repeat > 0)
  return (
    <defs>
      {repeated.flatMap((each) =>
        [false, true].map((latest) => (
          <pattern
            key={patternId(id, each, latest)}
            id={patternId(id, each, latest)}
            width={5}
            height={5}
            patternUnits="userSpaceOnUse"
            patternTransform={each.mark.repeat % 2 === 1 ? 'rotate(45)' : undefined}
          >
            <rect width={5} height={5} fill={latest ? each.mark.latest : each.mark.color} />
            <rect width={5} height={2} className="fill-surface" />
          </pattern>
        )),
      )}
    </defs>
  )
}
