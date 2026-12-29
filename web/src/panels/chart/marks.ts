const token = (name: string) => `var(--color-${name})`

const SERIES = ['series', 'teal', 'warn']
const LATEST = ['accent', 'gain', 'warn'].map(token)
const OVERLAID = [token('teal'), token('warn')]

/** How a series looks: `repeat` counts how often its colour was used before, and gives it a second or third mark. */
export type Mark = { color: string; latest: string; repeat: number }

const DASHES = [undefined, '6 4', '2 4']

export const dashOf = (mark: Mark) => DASHES[mark.repeat % DASHES.length]

export const barMark = (index: number): Mark => ({
  ...lineMark(index),
  color: token(SERIES[index % SERIES.length]),
})

export const lineMark = (index: number) => cycled(LATEST, index)

export const pairedBarMark = (index: number): Mark =>
  index === 1 ? { color: token('blue'), latest: token('blue'), repeat: 0 } : barMark(index)

export const overlaidMark = (index: number) => cycled(OVERLAID, index)

export const ASSUMED_MARK = overlaidMark(1)

function cycled(colors: string[], index: number): Mark {
  const color = colors[index % colors.length]
  return { color, latest: color, repeat: Math.floor(index / colors.length) }
}
