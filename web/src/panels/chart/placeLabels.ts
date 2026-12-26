const CHARACTER = 6.8
const PADDING = 6
const LABEL_HEIGHT = 16
const LINE_STEP = 3
// More than half the width of a mark's own box, so that the text clears the point it names.
const ASIDE = 6
const NEAR_STEPS = 2

export type Box = { left: number; right: number; top: number; bottom: number }

/**
 * A label to place around `x`, at the first of `centres` that is clear of the marks in `clearOf`, or else
 * to one side of the mark at `asideOf`.
 */
export type WantedLabel = {
  text: string
  x: number
  centres: number[]
  asideOf?: number
  clearOf: Box[]
  latest: boolean
}

const labelWidth = (text: string) => text.length * CHARACTER + PADDING

/** One label in how many periods has room, when each period is `slot` wide. */
export function labelStep(texts: string[], slot: number): number {
  return Math.max(1, Math.ceil(Math.max(0, ...texts.map(labelWidth)) / slot))
}

type Placed<Label> = Label & { box: Box }

/**
 * Places labels clear of marks and of each other, the latest first. The latest labels of one period's lines
 * read in the order of their marks: each near its own, over a line if it must, or else all in one column.
 */
export function placeLabels<Label extends WantedLabel>(wanted: Label[], plot: Box): Placed<Label>[] {
  const placed: Placed<Label>[] = []
  const latest = wanted.filter((each) => each.latest)
  const onLines = latest.filter((each) => each.asideOf !== undefined && each.centres.length > 0)

  for (const label of latest.filter((each) => !onLines.includes(each))) {
    const box = firstPlace(label, plot, placed, label.centres.length > 0)
    if (box) placed.push({ ...label, box })
  }
  for (const x of new Set(onLines.map((each) => each.x))) {
    const period = onLines.filter((each) => each.x === x).sort((one, other) => one.asideOf! - other.asideOf!)
    placed.push(...(nearTheirMarks(period, plot, placed) ?? inOneColumn(period, plot, placed)))
  }
  for (const label of wanted.filter((each) => !each.latest)) {
    const box = firstPlace(label, plot, placed, false)
    if (box) placed.push({ ...label, box })
  }
  return placed
}

const fits = (box: Box, plot: Box, others: Box[]) =>
  box.top >= plot.top && box.bottom <= plot.bottom && !others.some((other) => overlap(box, other))

const placesOf = (label: WantedLabel, plot: Box) => [
  ...label.centres.map((centre) => boxAround(label, centre, plot)),
  ...besides(label, plot),
]

function firstPlace(label: WantedLabel, plot: Box, placed: Placed<WantedLabel>[], mayMoveFurther: boolean) {
  const taken = placed.map((each) => each.box)
  const clear = [...taken, ...label.clearOf]
  const places = placesOf(label, plot)
  const further = mayMoveFurther ? nearby(places, Math.ceil((plot.bottom - plot.top) / LABEL_HEIGHT)) : []
  return (
    places.find((each) => fits(each, plot, clear)) ??
    further.find((each) => fits(each, plot, clear)) ??
    further.find((each) => fits(each, plot, taken))
  )
}

function nearTheirMarks<Label extends WantedLabel>(period: Label[], plot: Box, placed: Placed<Label>[]) {
  const own: Placed<Label>[] = []

  for (const label of period) {
    const taken = [...placed, ...own].map((each) => each.box)
    const near = nearby(placesOf(label, plot), NEAR_STEPS)
    const inOrder = (box: Box) => own.every((above) => box.top >= above.box.top)
    const box =
      near.find((each) => fits(each, plot, [...taken, ...label.clearOf]) && inOrder(each)) ??
      near.find((each) => fits(each, plot, taken) && inOrder(each))
    if (!box) return null
    own.push({ ...label, box })
  }
  return own
}

/** Stacked from above the highest mark, moved up to fit the plot, and aside from labels already there. */
function inOneColumn<Label extends WantedLabel>(period: Label[], plot: Box, placed: Placed<Label>[]): Placed<Label>[] {
  const taken = placed.map((each) => each.box)
  const lowest = plot.bottom - (period.length - 0.5) * LABEL_HEIGHT
  const first = Math.max(plot.top + LABEL_HEIGHT / 2, Math.min(period[0]!.centres[0]!, lowest))
  const from = (start: number) =>
    period.map((label, place) => ({ ...label, box: boxAround(label, start + place * LABEL_HEIGHT, plot) }))
  const steps = Math.ceil((plot.bottom - plot.top) / LABEL_HEIGHT)
  const starts = Array.from({ length: steps }, (_, step) => first - step * LABEL_HEIGHT)
  const free = starts.find((start) => from(start).every(({ box }) => fits(box, plot, taken)))
  return from(free ?? first)
}

export const overlap = (one: Box, other: Box) =>
  one.left < other.right && other.left < one.right && one.top < other.bottom && other.top < one.bottom

function boxAround({ text, x }: Pick<WantedLabel, 'text' | 'x'>, centre: number, plot: Box): Box {
  const half = labelWidth(text) / 2
  const middle = Math.min(Math.max(x, plot.left + half), plot.right - half)
  return {
    left: middle - half,
    right: middle + half,
    top: centre - LABEL_HEIGHT / 2,
    bottom: centre + LABEL_HEIGHT / 2,
  }
}

/** The line between two marks, as small boxes a label must not cover. */
export function alongLine(from: { x: number; y: number }, to: { x: number; y: number }): Box[] {
  const steps = Math.max(1, Math.ceil(Math.hypot(to.x - from.x, to.y - from.y) / LINE_STEP))
  return Array.from({ length: steps + 1 }, (_, step) => {
    const x = from.x + ((to.x - from.x) * step) / steps
    const y = from.y + ((to.y - from.y) * step) / steps
    return { left: x - 1, right: x + 1, top: y - 1, bottom: y + 1 }
  })
}

/** Left and right of the mark, where the text still lies wholly inside the plot. */
function besides({ text, x, asideOf }: WantedLabel, plot: Box): Box[] {
  if (asideOf === undefined) return []
  const away = labelWidth(text) / 2 + ASIDE
  return [x - away, x + away]
    .filter((middle) => middle - labelWidth(text) / 2 >= plot.left && middle + labelWidth(text) / 2 <= plot.right)
    .map((middle) => boxAround({ text, x: middle }, asideOf, plot))
}

function nearby(boxes: Box[], steps: number): Box[] {
  const further = Array.from({ length: steps }, (_, index) => (index + 1) * LABEL_HEIGHT)
  const moved = (box: Box, by: number) => ({ ...box, top: box.top + by, bottom: box.bottom + by })
  return [...boxes, ...further.flatMap((far) => boxes.flatMap((box) => [moved(box, -far), moved(box, far)]))]
}
