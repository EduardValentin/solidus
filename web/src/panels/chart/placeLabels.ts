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

/**
 * Places labels clear of marks and of each other, the latest first and in the order of their marks.
 * A latest label stays near its mark, over a line if it must, and moves further only when nothing near is free.
 */
export function placeLabels<Label extends WantedLabel>(wanted: Label[], plot: Box): (Label & { box: Box })[] {
  const placed: (Label & { box: Box })[] = []
  const latestFirst = wanted
    .filter((each) => each.latest)
    .sort((one, other) => (one.asideOf ?? 0) - (other.asideOf ?? 0))

  for (const label of [...latestFirst, ...wanted.filter((each) => !each.latest)]) {
    const isFree = (box: Box, others: Box[]) =>
      box.top >= plot.top && box.bottom <= plot.bottom && !others.some((other) => overlap(box, other))
    const taken = placed.map((each) => each.box)
    const boxes = label.centres.map((centre) => boxAround(label, centre, plot))
    const places = [...boxes, ...besides(label, plot)]
    const clear = [...taken, ...label.clearOf]
    let box = places.find((each) => isFree(each, clear))

    if (label.latest && boxes.length > 0) {
      const inOrder = (each: Box) => placed.every((other) => keepsOrder(label, each, other))
      const near = nearby(places, NEAR_STEPS)
      const far = nearby(places, Math.ceil((plot.bottom - plot.top) / LABEL_HEIGHT))
      box =
        (box && inOrder(box) ? box : undefined) ??
        near.find((each) => isFree(each, clear) && inOrder(each)) ??
        near.find((each) => isFree(each, taken) && inOrder(each)) ??
        far.find((each) => isFree(each, clear)) ??
        far.find((each) => isFree(each, taken))
    }
    if (box) placed.push({ ...label, box })
  }
  return placed
}

/** Whether two latest labels of one period sit one above the other as their marks do. */
function keepsOrder(label: WantedLabel, box: Box, other: WantedLabel & { box: Box }) {
  if (!other.latest || other.x !== label.x || label.asideOf === undefined || other.asideOf === undefined) return true
  return (box.top - other.box.top) * (label.asideOf - other.asideOf) >= 0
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
