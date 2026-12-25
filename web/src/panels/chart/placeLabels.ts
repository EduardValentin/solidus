const CHARACTER = 6.8
const PADDING = 6
const LABEL_HEIGHT = 16

export type Box = { left: number; right: number; top: number; bottom: number }

/** A label to place around `x`, at the first of `centres` that is clear of the marks in `clearOf`. */
export type WantedLabel = { text: string; x: number; centres: number[]; clearOf: Box[]; latest: boolean }

const labelWidth = (text: string) => text.length * CHARACTER + PADDING

/** One label in how many periods has room, when each period is `slot` wide. */
export function labelStep(texts: string[], slot: number): number {
  return Math.max(1, Math.ceil(Math.max(0, ...texts.map(labelWidth)) / slot))
}

/** Places labels clear of marks and of each other, the latest first; a latest label moves until it is free. */
export function placeLabels<Label extends WantedLabel>(wanted: Label[], plot: Box): (Label & { box: Box })[] {
  const placed: (Label & { box: Box })[] = []

  for (const label of [...wanted.filter((each) => each.latest), ...wanted.filter((each) => !each.latest)]) {
    const isFree = (box: Box, others: Box[]) =>
      box.top >= plot.top && box.bottom <= plot.bottom && !others.some((other) => overlap(box, other))
    const taken = placed.map((each) => each.box)
    const boxes = label.centres.map((centre) => boxAround(label, centre, plot))
    const box =
      boxes.find((each) => isFree(each, [...taken, ...label.clearOf])) ??
      (label.latest ? nearby(boxes, plot).find((each) => isFree(each, taken)) : undefined)
    if (box) placed.push({ ...label, box })
  }
  return placed
}

export const overlap = (one: Box, other: Box) =>
  one.left < other.right && other.left < one.right && one.top < other.bottom && other.top < one.bottom

function boxAround({ text, x }: WantedLabel, centre: number, plot: Box): Box {
  const half = labelWidth(text) / 2
  const middle = Math.min(Math.max(x, plot.left + half), plot.right - half)
  return {
    left: middle - half,
    right: middle + half,
    top: centre - LABEL_HEIGHT / 2,
    bottom: centre + LABEL_HEIGHT / 2,
  }
}

function nearby(boxes: Box[], plot: Box): Box[] {
  const steps = Math.ceil((plot.bottom - plot.top) / LABEL_HEIGHT)
  const further = Array.from({ length: steps }, (_, index) => (index + 1) * LABEL_HEIGHT)
  const moved = (box: Box, by: number) => ({ ...box, top: box.top + by, bottom: box.bottom + by })
  return [...boxes, ...boxes.slice(0, 1).flatMap((box) => further.flatMap((far) => [moved(box, -far), moved(box, far)]))]
}
